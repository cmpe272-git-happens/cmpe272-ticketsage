# Laptop backup checklist

Use this from a clean clone on the laptop that will be available on presentation day. This is the local fallback for issue #108. It also works as a quick start for anyone running the project locally after the presentation.

## One-time setup

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml build
```

Keep `LLM_PROVIDER=fake` for an offline backup. It exercises the full event, notification and AI-worker paths without requiring an API key. A real provider can be enabled only if the key is available locally.

## Morning-of-demo startup

```bash
docker compose -f infra/docker-compose.yml up -d
docker compose -f infra/docker-compose.yml ps
docker compose -f infra/docker-compose.yml exec backend python seed.py --demo --reset
docker compose -f infra/docker-compose.yml exec backend python -m app.kb.ingest --prune
```

Expected services are up: `db`, `localstack`, `camunda` (Operaton), `backend`, `notification-worker`, `ai-worker`, `camunda-worker` and `frontend` (healthy where they have a health check). Verify:

```bash
curl http://localhost:8000/health
open http://localhost:5173
```

The health response should report an OK database. Sign in with the demo accounts documented in `README.md`; all use password `ticketsage`.

## Backup smoke test

1. Sign in as `priya.patel@ticketsage.local`.
2. Submit an incident titled `Backup monitor flickers`.
3. Sign in as `sam.rivera@ticketsage.local` and confirm the ticket appears in the queue.
4. Accept triage, assign the ticket, add a comment and resolve it.
5. Sign back in as Priya and confirm the notification bell shows the resolution.
6. Save the output of `docker compose -f infra/docker-compose.yml ps` and `/health` with the demo evidence.

If AWS fails, use this exact Compose stack and follow the same steps in [`docs/demo-script.md`](demo-script.md).
