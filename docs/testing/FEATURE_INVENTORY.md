# TicketSage Feature Inventory

Inventory date: 2026-12-01

This inventory is based on the implemented routes, frontend pages, workers, models, existing tests, README, and deployment configuration. It records implemented functionality only.

| Feature ID | Feature | Component | Relevant Files/API | User Role | Test Required |
|---|---|---|---|---|---|
| F-001 | Login and current-user session | Frontend auth, FastAPI auth | `frontend/src/pages/LoginPage.tsx`; `backend/app/api/auth.py`; `POST /auth/login`; `GET /auth/me` | Employee, agent, admin | Yes |
| F-002 | Role-based navigation and route protection | Frontend route guards, backend dependencies | `frontend/src/AppRoutes.tsx`; `frontend/src/auth/`; `backend/app/auth/` | All roles | Yes |
| F-003 | Create incident or service request | Ticket form/API | `frontend/src/pages/NewTicketPage.tsx`; `POST /tickets` | Employee | Yes |
| F-004 | View own tickets | My tickets page/API | `frontend/src/pages/MyTicketsPage.tsx`; `GET /tickets` | Employee | Yes |
| F-005 | View ticket details | Ticket detail page/API | `frontend/src/pages/TicketDetailPage.tsx`; `GET /tickets/{id}` | All permitted roles | Yes |
| F-006 | Update ticket status, assignment, group, category, and priority | Ticket actions/API | `frontend/src/components/tickets/TicketActions.tsx`; `PATCH /tickets/{id}` | Agent, admin | Yes |
| F-007 | Ticket comments and internal notes | Comment thread/API | `frontend/src/components/tickets/CommentThread.tsx`; `GET/POST /tickets/{id}/comments` | Permitted employees, agents, admins | Yes |
| F-008 | Agent queue and support-group queues | Queue page/API | `frontend/src/pages/QueuePage.tsx`; `GET /tickets/queues/{group_id}` | Agent, admin | Yes |
| F-009 | Queue search, filtering, and sorting | Queue page | `frontend/src/pages/QueuePage.tsx`; client-side state | Agent, admin | Yes |
| F-010 | SLA status and due-soon/breach reporting | SLA library, worker, badges | `backend/app/services/sla.py`; `frontend/src/lib/sla.ts`; SLA monitor | Agent, admin | Yes |
| F-011 | AI triage suggestion | AI panel, AI worker/API | `frontend/src/components/tickets/AIPanel.tsx`; `GET /tickets/{id}/ai-suggestion` | Agent, admin | Yes |
| F-012 | Accept, override, and provide feedback on AI suggestions | AI actions/API | `POST /tickets/{id}/ai-suggestion/{accept,override,feedback}` | Agent, admin | Yes |
| F-013 | Prompt-injection filtering and PII/secret masking | AI guardrails | `backend/app/ai/injection.py`; `backend/app/pii.py` | Internal service | Yes |
| F-014 | Knowledge-base ingestion and semantic search | KB service/API | `backend/app/kb/`; `POST /kb/suggest`; `kb/` corpus | Employee, agent, admin | Yes |
| F-015 | Self-service answer before ticket submission | New-ticket self-service UI/API | `frontend/src/components/tickets/SelfServiceSuggestion.tsx`; `POST /kb/suggest` | Employee | Yes |
| F-016 | Similar and duplicate ticket detection | Similar-ticket API/UI | `backend/app/api/similar.py`; `frontend/src/components/tickets/SimilarTickets.tsx` | Agent, admin | Yes |
| F-017 | Approval workflow for service requests | Approval UI, BPMN, workflow API | `frontend/src/pages/ApprovalsPage.tsx`; `workflows/ticketsage-approval.bpmn`; ticket approval endpoints | Agent, admin | Yes |
| F-018 | Workflow status and escalation | Workflow service/API | `backend/app/workflows/`; `GET /tickets/{id}/workflow` | Agent, admin | Yes |
| F-019 | Notifications and read state | Notification bell/API/worker | `frontend/src/components/NotificationBell.tsx`; `/notifications`; notification worker | All roles | Yes |
| F-020 | Audit log and actor filtering | Audit page/API | `frontend/src/pages/AuditLogPage.tsx`; `/audit` | Admin | Yes |
| F-021 | Admin dashboard and ticket statistics | Dashboard/API | `frontend/src/pages/DashboardPage.tsx`; `/tickets/stats` | Admin | Yes |
| F-022 | Health, metrics, and request correlation | Operational endpoints/middleware | `/health`; `/metrics`; observability modules | Operator | Yes |
| F-023 | Event publication and asynchronous workers | SNS/SQS/local event services | `backend/app/events/`; `backend/app/workers/`; LocalStack config | Internal service | Yes |
| F-024 | PostgreSQL/pgvector persistence and migrations | Database models/migrations | `backend/app/models/`; `backend/migrations/`; `infra/postgres/` | Internal service | Yes |
| F-025 | Docker, AWS, Caddy, Prometheus, and Grafana deployment | Infrastructure | `infra/`; `frontend/Caddyfile`; CI workflow | Operator | Review only |

