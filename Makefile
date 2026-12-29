.PHONY: test demo serve docker-build docker-up clean
PYTHON ?= python3
export PYTHONPATH := src

test:
	$(PYTHON) -m unittest discover -s tests -v

demo:
	$(PYTHON) scripts/demo.py

serve:
	$(PYTHON) -m crm_pipeline_analytics serve

docker-build:
	docker build -t crm-pipeline-analytics .

docker-up:
	docker compose up --build

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
