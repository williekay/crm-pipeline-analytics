FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
COPY pyproject.toml README.md ./
COPY src ./src
COPY scripts ./scripts
RUN useradd --create-home appuser \
    && mkdir -p /data && chown appuser /data
RUN chmod -R a+rX /app
USER appuser
ENV CRM_DB=/data/pipeline.sqlite3 CRM_HOST=0.0.0.0 CRM_PORT=8094
EXPOSE 8094
HEALTHCHECK --interval=30s --timeout=3s \
  CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:'+os.environ['CRM_PORT']+'/health')" || exit 1
CMD ["python", "-m", "crm_pipeline_analytics", "serve"]
