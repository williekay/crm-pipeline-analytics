import io, json, pathlib, tempfile, unittest
from contextlib import redirect_stdout
from crm_pipeline_analytics.api import PipelineAPI
from crm_pipeline_analytics.cli import main as cli_main
from crm_pipeline_analytics.config import Config
from crm_pipeline_analytics.errors import ConfigError
from crm_pipeline_analytics.service import PipelineService

BODY = {"id": "d1", "name": "Sample deal", "source": "referral",
        "amount": "2800", "owner": "amy", "created_on": "2026-01-01"}

class ServiceApiTests(unittest.TestCase):
    def setUp(self):
        self.svc = PipelineService()
        self.api = PipelineAPI(self.svc)
    def test_create_advance_flow_and_guards(self):
        status, deal = self.api.handle("POST", "/deals", body=dict(BODY))
        self.assertEqual((status, deal["current_stage"]), (201, "new"))
        self.assertEqual(self.api.handle("POST", "/deals", body=dict(BODY))[0], 409)
        status, deal = self.api.handle("POST", "/deals/d1/advance",
                                       body={"stage": "contacted",
                                             "on": "2026-01-03"})
        self.assertEqual(deal["current_stage"], "contacted")
        self.assertEqual(self.api.handle("POST", "/deals/d1/advance",
                                         body={"stage": "contacted",
                                               "on": "2026-01-04"})[0], 409)
        self.assertEqual(self.api.handle("POST", "/deals/d1/advance",
                                         body={"stage": "bogus"})[0], 400)
        self.api.handle("POST", "/deals/d1/advance",
                        body={"stage": "won", "on": "2026-01-20"})
        self.assertEqual(self.api.handle("POST", "/deals/d1/advance",
                                         body={"stage": "lost",
                                               "on": "2026-01-21"})[0], 409)
    def test_create_with_history_and_validation(self):
        body = dict(BODY, id="d2", history=[{"stage": "new", "on": "2026-01-01"},
                                            {"stage": "qualified",
                                             "on": "2026-01-05"}])
        status, deal = self.api.handle("POST", "/deals", body=body)
        self.assertEqual(deal["current_stage"], "qualified")
        self.assertEqual(self.api.handle("POST", "/deals", body={})[0], 400)
        self.assertEqual(self.api.handle("POST", "/deals",
                                         body=dict(BODY, id="d3",
                                                   amount="abc"))[0], 400)
    def test_seed_dashboard_stale_metrics(self):
        status, seeded = self.api.handle("POST", "/seed")
        self.assertEqual(seeded["seeded"], 120)
        self.assertIn("sample", seeded["note"])
        _, dash = self.api.handle("GET", "/dashboard",
                                  {"as_of": ["2025-12-31"], "stale_days": ["30"]})
        self.assertEqual(dash["deals"], 120)
        self.assertEqual(dash["pipeline"]["open_count"], 62)
        self.assertEqual(dash["stale_count"], 57)
        self.assertIn("conservative", dash["forecast_scenarios"])
        _, stale = self.api.handle("GET", "/stale",
                                   {"as_of": ["2025-12-31"], "stale_days": ["30"]})
        self.assertEqual(len(stale["items"]), 57)
        _, metrics = self.api.handle("GET", "/metrics",
                                     {"as_of": ["2025-12-31"]})
        self.assertEqual((metrics["open"], metrics["won"], metrics["lost"]),
                         (62, 10, 48))
    def test_list_filter_paginate(self):
        self.api.handle("POST", "/seed")
        _, page = self.api.handle("GET", "/deals", {"stage": ["won"]})
        self.assertEqual(page["total"], 10)
        _, page = self.api.handle("GET", "/deals",
                                  {"source": ["website"], "limit": ["2"]})
        self.assertEqual(len(page["items"]), 2)
        self.assertGreater(page["total"], 2)
        _, page = self.api.handle("GET", "/deals",
                                  {"owner": ["sample-owner-a"]})
        self.assertEqual(page["total"], 40)
        self.assertEqual(self.api.handle("GET", "/deals",
                                         {"stage": ["bogus"]})[0], 400)
        self.assertEqual(self.api.handle("GET", "/deals/nope")[0], 404)
        self.assertEqual(self.api.handle("GET", "/health")[1]["deals"], 120)
    def test_import_json_and_csv(self):
        status, out = self.api.handle("POST", "/deals/import", body={"deals": [
            dict(BODY), dict(BODY), {"id": "bad"}]})
        self.assertEqual((out["imported"], len(out["errors"])), (1, 2))
        csv_text = ("id,name,source,amount,owner,created_on\n"
                    "d9,CSV deal,website,1500,ben,2026-01-02\n")
        out = self.svc.import_csv(csv_text)
        self.assertEqual(out["imported"], 1)
        with self.assertRaises(Exception):
            self.svc.import_csv("a,b,c\n1,2,3\n")
        exported = self.svc.export_csv()
        self.assertIn("d9,CSV deal,website,ben", exported)
    def test_persistence_across_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Config(db_path=pathlib.Path(tmp) / "crm.sqlite3")
            svc = PipelineService.from_config(cfg)
            svc.create(dict(BODY))
            svc.advance("d1", "qualified", "2026-01-05")
            svc.close()
            reopened = PipelineService.from_config(cfg)
            try:
                deal = reopened.get("d1")
                self.assertEqual(deal["current_stage"], "qualified")
                self.assertEqual(len(deal["history"]), 2)
            finally:
                reopened.close()
    def test_config_validation(self):
        self.assertEqual(Config.from_env({"CRM_PORT": "9004"}).port, 9004)
        with self.assertRaises(ConfigError): Config.from_env({"CRM_PORT": "x"})
        with self.assertRaises(ConfigError):
            Config.from_env({"CRM_STALE_DAYS": "-1"})

class CliTests(unittest.TestCase):
    def setUp(self): self.svc = PipelineService()
    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(argv, service=self.svc)
        return rc, buf.getvalue()
    def test_cli_flow(self):
        rc, out = self.run_cli(["seed", "--count", "120"])
        self.assertEqual(json.loads(out)["seeded"], 120)
        rc, out = self.run_cli(["dashboard", "--as-of", "2025-12-31"])
        self.assertEqual(json.loads(out)["deals"], 120)
        rc, out = self.run_cli(["list", "--stage", "won"])
        self.assertEqual(json.loads(out)["total"], 10)
        rc, out = self.run_cli(["stale", "--as-of", "2025-12-31",
                                "--stale-days", "30"])
        self.assertEqual(len(json.loads(out)["items"]), 57)
        rc, out = self.run_cli(["export"])
        self.assertEqual(len(out.strip().splitlines()), 121)
    def test_cli_create_advance_errors(self):
        rc, _ = self.run_cli(["create", json.dumps(BODY)])
        self.assertEqual(rc, 0)
        rc, out = self.run_cli(["advance", "d1", "contacted", "--on", "2026-01-03"])
        self.assertEqual(json.loads(out)["current_stage"], "contacted")
        rc, _ = self.run_cli(["create", "not json"])
        self.assertEqual(rc, 2)
        rc, _ = self.run_cli(["show", "nope"])
        self.assertEqual(rc, 2)

class ExtraServiceTests(unittest.TestCase):
    def setUp(self):
        self.svc = PipelineService()
        self.api = PipelineAPI(self.svc)
    def test_delete_deal(self):
        self.api.handle("POST", "/deals", body=dict(BODY))
        self.assertEqual(self.api.handle("DELETE", "/deals/d1")[0], 200)
        self.assertEqual(self.api.handle("GET", "/deals/d1")[0], 404)
        self.assertEqual(self.api.handle("DELETE", "/deals/d1")[0], 404)
    def test_dashboard_on_empty_pipeline(self):
        _, dash = self.api.handle("GET", "/dashboard", {"as_of": ["2026-01-31"]})
        self.assertEqual(dash["deals"], 0)
        self.assertEqual(dash["stale_count"], 0)
        self.assertTrue(all(r["rate"] is None for r in dash["conversion"]))
    def test_seed_is_idempotent(self):
        self.assertEqual(self.svc.seed()["seeded"], 120)
        self.assertEqual(self.svc.seed()["seeded"], 0)
        self.assertEqual(self.svc.health()["deals"], 120)
    def test_import_rejects_bad_history(self):
        out = self.svc.import_deals([
            dict(BODY, id="ok1"),
            dict(BODY, id="bad1", history=[
                {"stage": "won", "on": "2026-01-01"},
                {"stage": "new", "on": "2026-01-02"}]),
            dict(BODY, id="bad2", history=[{"stage": "nope", "on": "2026-01-01"}]),
        ])
        self.assertEqual(out["imported"], 1)
        self.assertEqual(len(out["errors"]), 2)
    def test_serialization_roundtrip(self):
        from crm_pipeline_analytics.serialization import (deal_from_dict,
                                                          deal_to_dict)
        self.svc.create(dict(BODY))
        self.svc.advance("d1", "proposal", "2026-01-10")
        data = self.svc.get("d1")
        restored = deal_from_dict(data)
        self.assertEqual(deal_to_dict(restored), data)
