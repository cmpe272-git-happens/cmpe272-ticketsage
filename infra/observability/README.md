# Observability: Prometheus + Grafana

Local metrics dashboard for TicketSage (#47, #76). Both services are in `infra/docker-compose.yml` under the `observability` profile:

```bash
docker compose -f infra/docker-compose.yml --profile observability up --build
```

| What | Where |
|---|---|
| Grafana, dashboard "TicketSage overview" | http://localhost:3000 (anonymous viewer; `admin` / `admin` to edit) |
| Prometheus | http://localhost:9090 (Status → Targets shows the three scrape targets) |

Ports can be changed with `GRAFANA_HOST_PORT` and `PROMETHEUS_HOST_PORT`.

## What is scraped

`prometheus.yml` scrapes every 5 seconds:

- `backend:8000/metrics`: the API (requests, latency, tickets created, events published, LLM calls/latency/tokens for synchronous AI calls)
- `ai-worker:9101` and `notification-worker:9102`: each worker's own metrics (`WORKER_METRICS_PORT`), including the AI worker's LLM calls and messages handled or failed

The metrics themselves are defined in [`backend/app/metrics.py`](../../backend/app/metrics.py).

## Dashboard

`grafana/dashboards/ticketsage-overview.json` is loaded at startup by `grafana/provisioning/`, together with the Prometheus data source. It refreshes every 5 seconds:

- Top row: tickets created, API requests per second, API p95 latency, AI triage p95 latency, worker failures (the totals count since each process started)
- Tickets created per minute by type; API requests per second by status; API p50/p95 latency
- LLM latency p95 and calls by task and outcome; events published; worker messages handled or failed; LLM tokens per minute

Edits made in the Grafana UI are kept in the `grafana-data` volume but not in the repo. To change the dashboard for everyone, export it (Share → Export → Save to file) and replace the JSON file.

SQS queue depth is not on the dashboard: it would need a CloudWatch or SQS exporter. Use `awslocal sqs get-queue-attributes` (LocalStack) or the SQS console for the resilience demo.

## Not on AWS

The AWS deploy (`infra/aws/deploy.sh`) does not enable the profile, so Prometheus and Grafana never run on the EC2 instance and expose nothing publicly.
