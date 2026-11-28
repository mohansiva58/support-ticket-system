# Support Ticket System

Submit support tickets, browse/filter/search them, and view aggregated metrics.
When a ticket description is written, an LLM suggests a category and priority
that the user can accept or override.

**Stack:** Django + Django REST Framework + PostgreSQL, React (Vite), Docker Compose.

## Quick start

```bash
cp .env.example .env          # then put your key in ANTHROPIC_API_KEY
docker-compose up --build
```

(Or export the variable instead: `ANTHROPIC_API_KEY=sk-ant-... docker-compose up --build`.)

| Service  | URL                    |
|----------|------------------------|
| App      | http://localhost:3000  |
| API      | http://localhost:8000/api/tickets/ |

Startup order is handled for you: Postgres has a healthcheck, the backend waits
for it to be healthy, runs migrations automatically, then starts gunicorn; the
frontend (nginx) starts after the backend and proxies `/api/` to it.
No manual steps are needed. Without an API key everything works except the AI
suggestions (see *Failure handling*).

## LLM choice: Anthropic Claude (Haiku)

- **Why Claude Haiku:** classification of a short text into two small enums is
  a low-latency, low-cost task; a small, fast model is the right fit and keeps
  the "as you type" experience snappy. The model is configurable via `LLM_MODEL`.
- **Structured output via forced tool use:** the request defines a
  `classify_ticket` tool whose JSON schema restricts `category` and `priority`
  to the allowed enum values and forces the model to call it
  (`tool_choice`). This avoids parsing free text. The result is additionally
  re-validated server-side against the model's choices.
- **Prompt:** `backend/tickets/prompts.py`. It defines each category and
  priority with concrete criteria, tells the model to judge priority by
  business impact rather than tone, to default to the most likely category
  and a medium priority when ambiguous, and to treat the ticket text as
  untrusted data (basic prompt-injection resistance; the description is also
  wrapped in delimiters). Temperature is 0 for stable output.

### Failure handling

`POST /api/tickets/classify/` always answers `200`. If the key is missing, the
API is unreachable, times out (10 s, one retry), or the output is invalid, it
returns `{"suggested_category": null, "suggested_priority": null}`. The form
then shows "AI suggestions are unavailable" and leaves the dropdowns for manual
choice. Ticket creation never calls the LLM, so submitting always works. An
empty description returns `400`.

## API

| Method | Endpoint | Notes |
|--------|----------|-------|
| POST   | `/api/tickets/` | Create; `201`. Category/priority/status default to `general`/`medium`/`open`. |
| GET    | `/api/tickets/` | Newest first. `?category=`, `?priority=`, `?status=`, `?search=` (title + description, case-insensitive); all combinable. Invalid choice values return `400`. |
| PATCH  | `/api/tickets/<id>/` | Partial update (status, category, priority, ...). |
| GET    | `/api/tickets/stats/` | Aggregated stats, see below. |
| POST   | `/api/tickets/classify/` | `{"description": "..."}` → suggestions. |

## Design decisions

- **Constraints live in the database.** Besides `NOT NULL` and `max_length`
  (varchar(200)), choice fields have `CHECK` constraints (category, priority,
  status) and empty title/description are rejected by `CHECK` as well. Tests
  assert that the database itself rejects bad rows, bypassing the serializer.
- **Stats use one SQL query.** `/stats/` runs a single `aggregate()` with
  conditional `Count(..., filter=Q(...))` for every count, plus `Min(created_at)`.
  There are no Python loops over tickets, and a test asserts it is exactly one query.
  `avg_tickets_per_day` = total / days since the first ticket (minimum 1 day,
  so a brand-new system doesn't divide by ~0).
- **No pagination:** the spec asks for "all tickets"; for a larger system I would
  add pagination (DRF makes that a settings change).
- **Frontend state:** small components (`TicketForm`, `TicketList`,
  `TicketCard`, `FilterBar`, `StatsDashboard`) with local state; `App` owns the
  filters and a `refreshKey` that is bumped on any ticket change, so the list
  and stats refetch without a page reload. Requests use `AbortController` so
  stale responses never overwrite newer ones.
- **Suggestion UX:** classification runs on description blur and after a pause
  in typing (debounced 800 ms, only for ≥ 15 characters, never twice for the
  same text). A spinner shows while it runs. A field the user changed by hand
  is never overwritten by a later suggestion.
- **Auth/CORS:** out of scope for the assessment. The browser only talks to
  nginx (same origin), so no CORS setup is needed. `DJANGO_SECRET_KEY` and
  `DJANGO_DEBUG` are environment-configurable; the default key is for local use only.

## Local development (without Docker)

```bash
# backend (needs a PostgreSQL database matching backend/config/settings.py env vars)
cd backend && pip install -r requirements.txt
python manage.py migrate && python manage.py runserver
python manage.py test            # backend tests (run against PostgreSQL)

# frontend (proxies /api to localhost:8000)
cd frontend && npm install && npm run dev
```

## Project layout

```
backend/tickets/   models, serializers, filters, views, llm.py, prompts.py, tests.py
backend/config/    Django settings / urls
frontend/src/      App, components/, hooks/, api.js
docker-compose.yml
```
