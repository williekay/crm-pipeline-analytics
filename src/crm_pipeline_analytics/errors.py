"""Typed errors mapped to HTTP statuses in the API layer."""


class PipelineError(Exception):
    status = 500
    code = "pipeline_error"


class ValidationError(PipelineError):
    status = 400
    code = "validation_error"


class NotFoundError(PipelineError):
    status = 404
    code = "not_found"


class ConflictError(PipelineError):
    status = 409
    code = "conflict"


class ConfigError(PipelineError):
    status = 500
    code = "config_error"
