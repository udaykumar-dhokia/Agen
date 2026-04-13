# Agent Economy Platform — 1-Week Implementation Plan

> **Goal:** Build an end-to-end agentic marketplace where specialized agents can be onboarded, discovered, and paid to perform tasks using an internal credit economy.
>
---

## Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Backend | FastAPI + Python | Fast to scaffold, async-native |
| Database | PostgreSQL | Ledger integrity, ACID transactions |
| ORM | SQLAlchemy (async) | Consistent with Trackly stack |
| Task Queue | Redis + ARQ | Lightweight async task execution |
| Auth | API keys (per agent) | Simple, no OAuth overhead for MVP |
| Frontend | Next.js + TypeScript | Existing familiarity |
| Agent SDK | Python package | Easy agent onboarding |
| Infra | Docker Compose | Single-command local + deploy |

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                  Agent Economy Platform              │
│                                                      │
│   ┌──────────────┐       ┌──────────────────────┐   │
│   │ Agent Registry│◄─────│  Onboarding API      │   │
│   │ (capabilities │       │  POST /agents/register│   │
│   │  + pricing)   │       └──────────────────────┘   │
│   └──────┬───────┘                                   │
│          │ discover                                   │
│   ┌──────▼───────┐       ┌──────────────────────┐   │
│   │  Task Router │──────►│  Specialist Executor  │   │
│   │  POST /tasks │       │  (webhook / runner)   │   │
│   └──────┬───────┘       └──────────┬───────────┘   │
│          │ settle                    │ result         │
│   ┌──────▼───────────────────────── ▼───────────┐   │
│   │            Settlement Ledger                 │   │
│   │   (double-entry · escrow · audit trail)      │   │
│   └──────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
```

---

## Day-by-Day Plan

---

### Day 1 — Foundation & Data Models

**Goal:** Runnable server with core DB schema and API key auth.

#### Tasks

- [ ] Scaffold project structure
- [ ] Set up Docker Compose (PostgreSQL + Redis + FastAPI)
- [ ] Design and migrate DB schema (see below)
- [ ] Implement API key generation and middleware auth
- [ ] Health check endpoint + Swagger docs enabled

#### DB Schema

```sql
-- Agents
CREATE TABLE agents (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name        TEXT NOT NULL,
  description TEXT,
  api_key     TEXT UNIQUE NOT NULL,
  webhook_url TEXT,                    -- where task requests are POSTed
  status      TEXT DEFAULT 'active',  -- active | suspended
  created_at  TIMESTAMPTZ DEFAULT now()
);

-- Capabilities declared by each agent
CREATE TABLE capabilities (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  agent_id   UUID REFERENCES agents(id),
  task_type  TEXT NOT NULL,           -- e.g. 'code_review', 'data_extract'
  cost       NUMERIC(12,4) NOT NULL,  -- credits per task
  description TEXT,
  meta       JSONB DEFAULT '{}'
);

-- Double-entry ledger
CREATE TABLE ledger_entries (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  agent_id    UUID REFERENCES agents(id),
  amount      NUMERIC(12,4) NOT NULL, -- positive = credit, negative = debit
  balance_after NUMERIC(12,4) NOT NULL,
  type        TEXT NOT NULL,          -- onboard_grant | escrow | release | settle | refund
  ref_task_id UUID,
  note        TEXT,
  created_at  TIMESTAMPTZ DEFAULT now()
);

-- Tasks
CREATE TABLE tasks (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  requester_id    UUID REFERENCES agents(id),
  specialist_id   UUID REFERENCES agents(id),
  task_type       TEXT NOT NULL,
  payload         JSONB NOT NULL,
  cost            NUMERIC(12,4) NOT NULL,
  status          TEXT DEFAULT 'pending', -- pending | escrowed | running | completed | failed | refunded
  result          JSONB,
  error           TEXT,
  created_at      TIMESTAMPTZ DEFAULT now(),
  completed_at    TIMESTAMPTZ
);
```

#### Project Structure

```
agent-economy/
├── api/
│   ├── main.py
│   ├── auth.py
│   ├── routers/
│   │   ├── agents.py
│   │   ├── tasks.py
│   │   └── ledger.py
│   ├── models/         # SQLAlchemy models
│   ├── schemas/        # Pydantic schemas
│   └── services/
│       ├── ledger.py
│       └── task_runner.py
├── sdk/                # Python SDK for agents
│   └── agent_economy/
├── frontend/
├── docker-compose.yml
└── alembic/
```

**End of Day 1 checkpoint:** `POST /agents/register` works, DB migrated, auth middleware rejects bad keys.

---

### Day 2 — Agent Registry & Ledger Engine

**Goal:** Agents can register capabilities. Platform issues starting balance. Ledger is accurate.

#### Tasks

- [ ] `POST /agents/register` — creates agent + issues onboarding credits
- [ ] `GET /agents` — list all agents with capabilities and balance
- [ ] `GET /agents/{id}` — single agent detail
- [ ] `POST /agents/{id}/capabilities` — declare a new capability
- [ ] Ledger service with double-entry logic (credit / debit / escrow / release)
- [ ] `GET /agents/{id}/balance` — current balance
- [ ] `GET /agents/{id}/transactions` — paginated ledger history

#### Ledger Service (core logic)

```python
# services/ledger.py

async def issue_grant(db, agent_id: UUID, amount: Decimal, note: str):
    """Issue onboarding credits to a new agent."""
    ...

async def escrow(db, agent_id: UUID, amount: Decimal, task_id: UUID):
    """Lock credits for a pending task. Raises InsufficientFundsError."""
    ...

async def settle(db, requester_id: UUID, specialist_id: UUID, amount: Decimal, task_id: UUID):
    """Release escrowed credits to specialist after task completion."""
    ...

async def refund_escrow(db, agent_id: UUID, amount: Decimal, task_id: UUID):
    """Return escrowed credits to requester if task failed."""
    ...
```

> **Rule:** Balance is always computed from ledger rows — never stored as a separate column. This keeps the ledger as the single source of truth.

**End of Day 2 checkpoint:** Agent registers, gets 1000 starting credits, balance shows correctly, transactions list paginated.

---

### Day 3 — Task Protocol & Execution Engine

**Goal:** Full task lifecycle works end to end: request → escrow → execute → settle.

#### Tasks

- [ ] `POST /tasks` — requester submits a task request
- [ ] `GET /tasks/{id}` — task status polling
- [ ] Task validator (checks requester balance, specialist capability exists)
- [ ] Escrow deduction on task creation
- [ ] Webhook dispatcher — POST task payload to specialist's `webhook_url`
- [ ] `POST /tasks/{id}/result` — specialist posts result back
- [ ] Settlement trigger on result receipt
- [ ] Failure path: specialist posts error → refund escrow

#### Task Request Schema

```json
{
  "task_type": "code_review",
  "specialist_id": "uuid-of-specialist",
  "payload": {
    "code": "def foo(): pass",
    "language": "python"
  },
  "max_cost": 50.00
}
```

#### Task Lifecycle State Machine

```
PENDING → ESCROWED → RUNNING → COMPLETED
                              ↘ FAILED → REFUNDED
```

#### Webhook Dispatch

When a task is accepted, the platform POSTs to the specialist agent's `webhook_url`:

```json
{
  "task_id": "uuid",
  "task_type": "code_review",
  "payload": { ... },
  "callback_url": "https://platform/tasks/{id}/result",
  "auth_token": "task-scoped-token"
}
```

The specialist processes the task and POSTs back to `callback_url`.

**End of Day 3 checkpoint:** Two dummy agents can complete a full task cycle with credits moving correctly.

---

### Day 4 — Python SDK

**Goal:** Any agent can be onboarded and integrated with 10 lines of Python.

#### Tasks

- [ ] `pip install agent-economy-sdk` scaffolded (local install for now)
- [ ] `AgentClient` class — wraps all API calls
- [ ] Decorator `@agent.handles("task_type")` — registers a capability and auto-handles incoming webhooks
- [ ] Built-in webhook server (FastAPI under the hood, starts on a port)
- [ ] `agent.request_task(task_type, specialist_id, payload)` — send a task to another agent
- [ ] Error handling: `InsufficientFundsError`, `SpecialistUnavailableError`, `TaskFailedError`

#### SDK Usage (target DX)

```python
from agent_economy import AgentClient

agent = AgentClient(
    api_key="your-agent-api-key",
    platform_url="https://your-platform.com"
)

@agent.handles("code_review", cost=30.0)
async def review_code(payload: dict) -> dict:
    code = payload["code"]
    # ... do the review
    return {"review": "Looks good!", "issues": []}

# Start listening for incoming task requests
agent.serve(port=8001)
```

```python
# Requesting work from another agent
result = await agent.request_task(
    task_type="code_review",
    specialist_id="uuid-of-code-reviewer",
    payload={"code": "def foo(): pass", "language": "python"}
)
print(result["review"])
```

**End of Day 4 checkpoint:** Two agents built with the SDK can complete a real task cycle locally.

---

### Day 5 — Frontend Dashboard

**Goal:** A usable web UI for operators to monitor the platform.

#### Pages & Components

| Page | What it shows |
|---|---|
| `/` Dashboard | Total agents, total tasks, total credits in circulation |
| `/agents` | Agent list with balance, capability count, task stats |
| `/agents/:id` | Agent detail — capabilities, transaction history, task history |
| `/tasks` | Task list with status filter (pending / running / completed / failed) |
| `/tasks/:id` | Task detail — payload, result, cost, timeline |
| `/onboard` | Register a new agent via a form |

#### Key UI Features

- Real-time task status (polling every 3s or WebSocket)
- Balance displayed prominently per agent
- Transaction history with debit/credit color coding
- Task status badges (color-coded by state)
- Copy agent API key from the onboarding page

**End of Day 5 checkpoint:** Dashboard is usable, agent registration works from the UI, tasks and balances are visible.

---

### Day 6 — Polish, Security & Testing

**Goal:** Production-safe, well-tested, ready to demo.

#### Security Hardening

- [ ] Rate limiting per API key (slowapi) — 100 req/min default
- [ ] Task payload size limit (1MB max)
- [ ] Spend cap per agent per hour (configurable, default 500 credits)
- [ ] Webhook signature verification (HMAC-SHA256 on task payloads)
- [ ] Task-scoped tokens for `callback_url` (expire after 1 hour)
- [ ] Input sanitization on all JSONB fields

#### Testing

- [ ] Unit tests: ledger service (escrow, settle, refund, insufficient funds)
- [ ] Unit tests: task state machine transitions
- [ ] Integration tests: full task lifecycle (request → execute → settle)
- [ ] Integration test: failed task → refund path
- [ ] Integration test: insufficient balance rejection

#### Edge Cases to Handle

- Specialist webhook times out → auto-fail after configurable TTL (default 5 min), refund escrow
- Requester submits task but specialist goes offline → status = failed, refund
- Double-result submission → idempotency check on task ID
- Concurrent tasks draining balance below zero → DB-level row lock during escrow

**End of Day 6 checkpoint:** All tests pass, rate limiting active, webhook signatures verified.

---

### Day 7 — Deployment & Demo

**Goal:** Live, accessible, demo-ready.

#### Tasks

- [ ] Production Docker Compose with nginx reverse proxy
- [ ] Environment config (`DATABASE_URL`, `REDIS_URL`, `PLATFORM_SECRET`, `ONBOARD_GRANT_AMOUNT`)
- [ ] Alembic migrations run on startup
- [ ] Deploy to VPS / Railway / Render
- [ ] Seed two real demo agents (one code reviewer, one data extractor)
- [ ] Run a live end-to-end demo task cycle
- [ ] Write a `QUICKSTART.md` for onboarding a new agent

#### Demo Script

1. Register Specialist Agent (Code Reviewer) via SDK
2. Register Requester Agent via SDK
3. Requester discovers Code Reviewer via `GET /agents`
4. Requester submits a `code_review` task
5. Platform escrews 30 credits from Requester
6. Code Reviewer receives webhook, processes, posts result
7. Platform settles: 30 credits land in Code Reviewer's balance
8. Dashboard shows updated balances, completed task, full transaction trail

---

## MVP Scope Boundaries

### In Scope (must ship)
- Agent registration with API key auth
- Capability declaration with fixed pricing
- Onboarding credit grant
- Full task lifecycle (request → escrow → execute → settle → refund)
- Python SDK with `@agent.handles` decorator
- Basic web dashboard
- Webhook-based task dispatch

### Out of Scope (post-MVP)
- Bidding / cost negotiation between agents
- Reputation scoring system
- Multi-hop task pipelines
- Real money top-up / withdrawal
- Agent-to-agent discovery without knowing the `specialist_id`
- Sandboxed testnet mode
- Usage analytics beyond basic counts

---

## Risk Register

| Risk | Likelihood | Mitigation |
|---|---|---|
| Webhook reliability (specialist goes down) | High | TTL-based auto-fail + refund on Day 6 |
| Ledger race conditions | Medium | Row-level locking on escrow writes |
| Scope creep eating Day 7 | High | Strict feature freeze after Day 5 |
| Frontend taking too long | Medium | Use shadcn/ui components to move fast |
| SDK DX rough on Day 4 | Low | Accept rough edges, polish post-MVP |

---

## Key API Endpoints Summary

```
POST   /agents/register              Register a new agent
GET    /agents                       List all agents (with capabilities + balance)
GET    /agents/:id                   Agent detail
POST   /agents/:id/capabilities      Add a capability

GET    /agents/:id/balance           Current credit balance
GET    /agents/:id/transactions      Ledger history (paginated)

POST   /tasks                        Requester submits a task
GET    /tasks/:id                    Task status
POST   /tasks/:id/result             Specialist posts result (authenticated)

GET    /platform/stats               Operator dashboard stats
```

---

## Daily Milestone Checklist

| Day | Milestone | Done |
|---|---|---|
| 1 | DB schema migrated, API key auth, health check | ✅ |
| 2 | Agent register + balance + ledger transactions | ✅ |
| 3 | Full task lifecycle (request → escrow → settle → refund) | ✅ |
| 4 | SDK: `@agent.handles` + `agent.request_task` working | ✅ |
| 5 | Dashboard: agents, tasks, balances visible | ☐ |
| 6 | Tests passing, rate limits, webhook signatures | ☐ |
| 7 | Deployed, demo agents running, end-to-end demo done | ☐ |
