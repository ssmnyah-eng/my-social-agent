# Runs the agent as a Google Cloud Run job. Build from the repo's top folder:
#   see deploy/google-cloud/cloudbuild.yaml and docs/START-HERE.md, Part 9
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && python -m playwright install --with-deps chromium
COPY deploy/google-cloud/run.sh /run.sh
ENTRYPOINT ["bash", "/run.sh"]
