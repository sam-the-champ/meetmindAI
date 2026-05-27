# MeetMind — AI Meeting Intelligence Platform

> Transform every meeting into organizational intelligence. Autonomous recording, real-time transcription, AI analysis, cross-meeting memory, and workflow automation — all in one platform.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        FRONTEND                             │
│   Next.js 14 · TypeScript · TailwindCSS · Zustand          │
│   Real-time WebSocket updates · Streaming AI Chat           │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP / WebSocket
┌──────────────────────▼──────────────────────────────────────┐
│                     NGINX (Reverse Proxy)                    │
│         Rate limiting · SSL termination · Routing           │
└──────┬───────────────────────────────────────┬──────────────┘
       │                                       │
┌──────▼──────────┐                 ┌──────────▼──────────────┐
│  FastAPI Backend│                 │   Celery Workers         │
│  REST API       │                 │   - AI Queue (GPT-4o)    │
│  WebSocket Hub  │                 │   - Transcription Queue  │
│  Auth (JWT)     │◄───Redis PubSub─│   - Automation Queue     │
│  Billing Stripe │                 │   - Notification Queue   │
└──────┬──────────┘                 └──────────┬──────────────┘
       │                                       │
┌──────▼───────────────────────────────────────▼──────────────┐
│                    DATA LAYER                                 │
│  PostgreSQL + pgvector · Redis Cache · Local/S3 Storage      │
└─────────────────────────────────────────────────────────────┘
       │
┌──────▼──────────────────────────────────────────────────────┐
│                 MEETING BOT (Playwright)                      │
│  Autonomous Chrome bot · Google Meet join · Audio capture    │
│  Live transcript relay · Participant tracking                │
└─────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14, TypeScript, TailwindCSS, Zustand, Recharts, Framer Motion |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2, Alembic |
| AI | OpenAI GPT-4o, faster-whisper, text-embedding-3-large, pgvector RAG |
| Automation | Playwright (browser bot), Celery, Redis |
| Database | PostgreSQL 16 + pgvector, Redis 7 |
| Integrations | Slack, Jira, Notion, GitHub, Stripe |
| Infrastructure | Docker Compose, Nginx, Prometheus, Grafana |

---

## Project Structure

```
meetmind/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI app entry
│   │   ├── core/
│   │   │   ├── config.py              # Settings (pydantic-settings)
│   │   │   ├── security.py            # JWT, password hashing
│   │   │   ├── redis_client.py        # Redis + pub/sub
│   │   │   └── websocket_manager.py   # WS connection manager
│   │   ├── db/
│   │   │   ├── database.py            # Async engine, sessions
│   │   │   └── models/__init__.py     # All SQLAlchemy models
│   │   ├── api/v1/endpoints/
│   │   │   ├── auth.py                # Register, login, Google OAuth
│   │   │   ├── meetings.py            # Meeting CRUD + bot launch
│   │   │   ├── ai.py                  # Chat, search, analytics, tasks
│   │   │   ├── org.py                 # Org, workspaces, billing, automations
│   │   │   └── websockets.py          # WS endpoints
│   │   ├── services/
│   │   │   ├── meeting/
│   │   │   │   ├── bot.py             # Playwright Google Meet bot
│   │   │   │   └── analytics_service.py
│   │   │   ├── ai/
│   │   │   │   ├── transcription.py   # faster-whisper + OpenAI Whisper
│   │   │   │   ├── intelligence.py    # GPT-4o meeting analysis + RAG chat
│   │   │   │   └── vector_search.py   # pgvector semantic search
│   │   │   ├── automation/
│   │   │   │   ├── runner.py          # Post-meeting automation engine
│   │   │   │   └── email_service.py   # Meeting summary emails
│   │   │   └── billing/
│   │   │       └── stripe_service.py  # Stripe subscriptions
│   │   ├── schemas/__init__.py        # All Pydantic schemas
│   │   └── workers/
│   │       └── tasks.py               # All Celery tasks
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── auth/
│       │   │   ├── login/page.tsx
│       │   │   ├── register/page.tsx
│       │   │   └── callback/page.tsx  # OAuth callback
│       │   └── dashboard/
│       │       ├── page.tsx           # Overview/home
│       │       ├── meetings/
│       │       │   ├── page.tsx       # Meetings list
│       │       │   ├── new/page.tsx   # Add meeting
│       │       │   └── [id]/page.tsx  # Meeting detail (transcript, AI, chat)
│       │       ├── chat/page.tsx      # Org-wide AI chat
│       │       ├── analytics/page.tsx # Charts & insights
│       │       ├── tasks/page.tsx     # Action items
│       │       ├── schedule/page.tsx  # Bot scheduling
│       │       ├── settings/page.tsx  # Settings & integrations
│       │       └── billing/page.tsx   # Plans & billing
│       ├── components/layout/
│       │   └── Sidebar.tsx
│       ├── lib/
│       │   ├── api.ts                 # Typed API client + stream chat
│       │   └── utils.ts               # Formatting helpers
│       ├── store/index.ts             # Zustand global state
│       └── hooks/useWebSocket.ts      # WS hooks
│
├── infrastructure/
│   ├── docker/
│   │   ├── postgres-init.sql          # pgvector + extensions
│   │   └── prometheus.yml
│   ├── nginx/nginx.conf
│   └── scripts/start.sh
│
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Quick Start

### 1. Clone & Configure

```bash
git clone <your-repo>
cd meetmind
cp .env.example .env
```

### 2. Fill in Required Secrets

Open `.env` and fill in **at minimum** these keys to run the core platform:

```bash
# ── REQUIRED ──────────────────────────────────────────────────
SECRET_KEY=           # openssl rand -hex 32
JWT_SECRET_KEY=       # openssl rand -hex 32
POSTGRES_PASSWORD=    # any strong password
REDIS_PASSWORD=       # any strong password

OPENAI_API_KEY=       # https://platform.openai.com/api-keys
GOOGLE_CLIENT_ID=     # https://console.cloud.google.com
GOOGLE_CLIENT_SECRET= # https://console.cloud.google.com

# ── OPTIONAL (features degrade gracefully without these) ──────
STRIPE_SECRET_KEY=    # https://dashboard.stripe.com
SLACK_BOT_TOKEN=      # https://api.slack.com/apps
JIRA_API_TOKEN=       # https://id.atlassian.com
NOTION_API_KEY=       # https://www.notion.so/my-integrations
GITHUB_TOKEN=         # https://github.com/settings/tokens
SMTP_PASSWORD=        # SendGrid / SMTP provider
```

Generate strong secrets:
```bash
openssl rand -hex 32   # Use for SECRET_KEY and JWT_SECRET_KEY
```

### 3. Google OAuth Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project → Enable **Google+ API** and **Google Identity**
3. Create OAuth 2.0 credentials (Web Application)
4. Add authorized redirect URI: `http://localhost:8000/api/v1/auth/google/callback`
5. Copy Client ID and Secret into `.env`

### 4. Start Everything

```bash
chmod +x infrastructure/scripts/start.sh
./infrastructure/scripts/start.sh
```

Or manually:
```bash
docker-compose up -d
```

### 5. Access the Platform

| Service | URL |
|---------|-----|
| **Frontend** | http://localhost:3000 |
| **API** | http://localhost:8000 |
| **API Docs** | http://localhost:8000/api/docs |
| **Celery Monitor** | http://localhost:5555 |
| **Grafana** | http://localhost:3001 (admin / your GRAFANA_PASSWORD) |
| **Prometheus** | http://localhost:9090 |

---

## Setting Up Integrations

### Slack
1. Create app at https://api.slack.com/apps
2. Add Bot Token Scopes: `chat:write`, `channels:read`
3. Install to workspace, copy **Bot User OAuth Token**
4. Set `SLACK_BOT_TOKEN` in `.env`

### Jira
1. Generate API token at https://id.atlassian.com/manage-profile/security/api-tokens
2. Set `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` in `.env`

### Notion
1. Create integration at https://www.notion.so/my-integrations
2. Set `NOTION_API_KEY` in `.env`
3. Share your databases with the integration

### GitHub
1. Create personal access token at https://github.com/settings/tokens
2. Grant `repo` scope
3. Set `GITHUB_TOKEN` in `.env`

### Stripe
1. Create account at https://dashboard.stripe.com
2. Copy **Secret Key** and **Publishable Key**
3. Create two products: Pro ($29/mo) and Enterprise (custom)
4. Copy price IDs into `STRIPE_PRO_PRICE_ID` and `STRIPE_ENTERPRISE_PRICE_ID`
5. Set up webhook endpoint: `https://yourdomain.com/api/v1/billing/webhook`
6. Copy webhook signing secret into `STRIPE_WEBHOOK_SECRET`

### Email (SendGrid)
1. Create account at https://sendgrid.com
2. Create API key with Mail Send permission
3. Set `SMTP_PASSWORD=<your-sendgrid-api-key>` in `.env`
4. Update `EMAIL_FROM` with your verified sender email

---

## Google Meet Bot Notes

The Playwright bot requires a **dedicated Google account** to join meetings:

1. Create a separate Google account for the bot (e.g. `meetmind-bot@gmail.com`)
2. In production, store authenticated browser state (cookies) in secure storage
3. The bot joins with camera/mic disabled and displays as "MeetMind Assistant"
4. Audio capture uses FFmpeg with PulseAudio virtual sink on Linux

For **local development**, the bot will skip audio if FFmpeg/PulseAudio are unavailable — you can manually upload audio files via the API.

```bash
# Test bot launch manually
curl -X POST http://localhost:8000/api/v1/meetings \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"meeting_url": "https://meet.google.com/xxx-xxxx-xxx"}'
```

---

## Database Migrations

```bash
# Run inside the backend container
docker-compose exec backend bash

# Create a new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

---

## Development Workflow

```bash
# View logs
docker-compose logs -f backend
docker-compose logs -f worker_ai

# Restart a service
docker-compose restart backend

# Run backend tests
docker-compose exec backend pytest

# Shell into backend
docker-compose exec backend bash

# Shell into postgres
docker-compose exec postgres psql -U meetmind meetmind
```

---

## API Reference

Full interactive docs available at: http://localhost:8000/api/docs

### Key Endpoints

```
POST   /api/v1/auth/register          Create account + org
POST   /api/v1/auth/login             Email/password login
GET    /api/v1/auth/google            Google OAuth redirect
POST   /api/v1/auth/refresh           Refresh access token

POST   /api/v1/meetings               Create meeting + launch bot
GET    /api/v1/meetings               List meetings (paginated)
GET    /api/v1/meetings/{id}          Meeting detail
GET    /api/v1/meetings/{id}/transcript  Full transcript
GET    /api/v1/meetings/{id}/tasks    Action items
POST   /api/v1/meetings/{id}/reprocess  Re-run AI analysis
POST   /api/v1/meetings/schedule      Schedule future bot

POST   /api/v1/chat/send              AI chat (streaming SSE)
GET    /api/v1/chat/conversations     List conversations
POST   /api/v1/search                 Semantic search
GET    /api/v1/search/transcripts     Transcript search

GET    /api/v1/analytics/overview     Dashboard stats
GET    /api/v1/analytics/timeline     Meeting timeline chart
GET    /api/v1/analytics/recurring-issues  AI pattern detection
POST   /api/v1/reports/generate       AI-generated report

GET    /api/v1/tasks                  All action items
POST   /api/v1/tasks                  Create task
PATCH  /api/v1/tasks/{id}             Update task status

GET    /api/v1/org                    Organization info
GET    /api/v1/workspaces             List workspaces
POST   /api/v1/automations            Create automation rule
POST   /api/v1/billing/checkout       Start Stripe checkout
POST   /api/v1/billing/webhook        Stripe webhook handler

WS     /ws/meeting/{id}?token=...     Live meeting events
WS     /ws/org/{id}?token=...         Org-wide notifications
```

---

## Subscription Tiers

| Feature | Free | Pro ($29/mo) | Enterprise |
|---------|------|--------------|------------|
| Meeting minutes/month | 5h | 100h | Unlimited |
| Max meetings | 10 | 200 | Unlimited |
| AI transcription | ✅ | ✅ | ✅ |
| AI summaries | ✅ | ✅ | ✅ |
| AI Chat | ❌ | ✅ | ✅ |
| Cross-meeting search | ❌ | ✅ | ✅ |
| Automations | ❌ | ✅ | ✅ |
| Integrations | ❌ | ✅ | ✅ |
| Team members | 1 | 10 | Unlimited |
| Data retention | 30 days | 1 year | Unlimited |
| Support | Community | Priority | Dedicated |

---

## Production Deployment

### Environment
```bash
APP_ENV=production
DEBUG=false
ALLOWED_ORIGINS=https://yourdomain.com
```

### SSL
Place your SSL certificates in `infrastructure/nginx/ssl/` and update `nginx.conf` to enable HTTPS.

### Storage
For production, configure S3-compatible storage:
```bash
STORAGE_BACKEND=s3
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_S3_BUCKET=meetmind-audio
AWS_REGION=us-east-1
```

### Scaling
- **API**: Scale `backend` horizontally (stateless)
- **Workers**: Scale `worker_ai` and `worker_automation` independently
- **Database**: Use managed PostgreSQL (RDS, Supabase, Neon)
- **Redis**: Use managed Redis (ElastiCache, Upstash)
- **Bot**: Each bot runs in an isolated container — scale with K8s

---

## Monitoring

- **Grafana**: http://localhost:3001 — dashboards for API latency, queue depths, error rates
- **Prometheus**: http://localhost:9090 — raw metrics
- **Flower**: http://localhost:5555 — Celery task monitor
- **Sentry**: Set `SENTRY_DSN` in `.env` for error tracking

---

## License

MIT — build freely, ship fast.

---

Built with ❤️ by the MeetMind team. Questions? hello@meetmind.ai
