# AgencyFlow AI — System Architecture (Feature 0.3)

## 1. High-Level Architecture Overview

AgencyFlow AI uses a **modular, event-driven service architecture** where synchronous user requests are kept fast and reliable, while slow AI and external integration tasks are orchestrated asynchronously.

```mermaid
flowchart LR
    Visitor["Prospect / Browser"] -->|"HTTPS (Next.js UI)"| Frontend["Next.js Frontend<br/>(TypeScript, Tailwind, shadcn/ui)"]
    Staff["Agency Staff / Browser"] -->|"HTTPS + Auth"| Frontend

    Frontend -->|"REST API (JSON / JWT)"| Backend["FastAPI Backend<br/>(Pydantic, SQLAlchemy, Business Rules)"]
    Backend -->|"SQL / Transactions"| DB[("PostgreSQL<br/>(System of Record)")]

    Backend -->|"Authenticated Webhook<br/>(Async Event)"| N8N["n8n Automation Engine<br/>(Workflows, Retries, Schedules)"]
    N8N -->|"Structured Prompt"| Gemini["Google Gemini API<br/>(Extraction & Drafting)"]
    N8N -->|"Callback REST API<br/>(Service Auth)"| Backend
    N8N -->|"SMTP / Provider API"| Email["Email Provider"]
    N8N -->|"Calendar API"| Calendar["Calendar Provider"]
```

---

## 2. Component Responsibilities & Boundaries

| Component | Technology | Owns | Does NOT Own |
| :--- | :--- | :--- | :--- |
| **Frontend** | Next.js, TypeScript, Tailwind, shadcn/ui | Public marketing pages, enquiry form, CRM dashboard, approval UI, client/server form validation, loading/error states | Secrets, direct DB access, lead scoring logic, direct Gemini/Email calls |
| **Backend** | Python, FastAPI, Pydantic, SQLAlchemy | REST API, auth & RBAC, input validation, idempotency checks, deterministic lead scoring, approval state enforcement, DB transactions, sanitized error responses | Long-running workflow scheduling, raw prompt orchestration |
| **Database** | PostgreSQL + Alembic | Persistent entities (`leads`, `lead_analyses`, `approvals`, `clients`, etc.), foreign keys, unique constraints, audit logs | Business logic |
| **Automation** | n8n | Receiving webhook events, orchestrating multi-step flows, calling Gemini, sending emails/calendar invites, scheduled follow-ups, retries on transient failures | Authorizing sensitive actions without human approval, overriding backend rules |
| **AI** | Google Gemini API | Extracting structured JSON from messy enquiries, summarizing requirements, drafting emails/proposals | Calculating lead scores, inventing missing data, sending emails autonomously |

---

## 3. Core Communication Patterns

### A. Synchronous Request Path (Fast & Resilient)
1. **User submits enquiry** in Next.js → `POST /api/v1/leads`.
2. **FastAPI** validates payload with Pydantic, checks idempotency, and writes the lead to **PostgreSQL** with `status = "new"` and `analysis_status = "pending"`.
3. **FastAPI** dispatches a webhook event to **n8n** (with a short timeout) and immediately returns `201 Created` to the frontend.
4. **If n8n is unreachable:** The lead is already safely saved in PostgreSQL (`analysis_status = "pending_retry"`), and an error/metric is logged for retry. The user never loses their submission.

### B. Asynchronous AI & Approval Path (Safe & Auditable)
1. **n8n** receives the webhook, wraps the untrusted enquiry text in strict prompt delimiters, and calls **Gemini** for structured JSON extraction.
2. **n8n** sends the extracted JSON back to **FastAPI** (`POST /api/v1/internal/leads/{id}/analysis`) using a shared webhook/service secret.
3. **FastAPI** validates the AI JSON with Pydantic, computes the **deterministic lead score** in Python, updates PostgreSQL, and marks analysis complete.
4. **Human Approval Gate:** When Gemini drafts an email or proposal, it is saved as `pending_approval`. Only an authenticated staff user clicking Approve (`POST /api/v1/approvals/{id}/approve`) triggers n8n to send the email.

---

## 4. Security & Trust Boundaries

- **Public Zone:** Next.js public pages and `POST /api/v1/leads` (rate-limited, input-validated, XSS/SQLi-safe).
- **Authenticated App Zone:** Next.js dashboard → FastAPI endpoints protected by JWT/session auth + role checks.
- **Internal Automation Zone:** FastAPI ↔ n8n communication authenticated via `X-Webhook-Secret` / HMAC header, never exposed to browsers.
- **External Provider Zone:** Gemini, Email, and Calendar API keys live only in backend/n8n environment variables—never in `NEXT_PUBLIC_*` variables.

---

## 5. Failure Handling Strategy

| Failure Scenario | System Behavior |
| :--- | :--- |
| **Duplicate form/webhook submission** | Idempotency key / unique constraint returns existing record without duplicating data or emails. |
| **n8n down during lead intake** | Lead stays persisted in PostgreSQL (`pending_retry`); scheduled/manual recovery re-triggers intake. |
| **Gemini returns invalid JSON or 429** | n8n retries with exponential backoff; Pydantic rejects malformed output; lead falls back to `manual_review` instead of crashing. |
| **Email provider fails** | n8n logs failure, notifies internal team, updates `communication_logs` status to `failed`, and supports retry without re-approval. |
