# Twiggy Genie

Order food by chatting. An AI agent searches, fills the cart and tracks orders, while the server
enforces diet and allergen rules. The same eight tools are offered to external AI clients over MCP.

**Live app:** https://twiggy-genie-crazy19.vercel.app
**MCP endpoint:** `https://twiggy-genie-wxw8.onrender.com/mcp` (bearer token)

The free backend may take a minute to wake, and the free LLM quota can run out.

## Features

- Search by diet, allergens, dish, cuisine, price, spice and delivery time
- Multi-turn chat with live tool steps, cart panel and order tracking
- Orders need a single-use confirmation; the app and elicitation-capable MCP clients ask a person
- Orders above ₹2,000 need a second approval

## Test login

On the live app: `demo@example.com` / `genie-demo-2026` (vegetarian, Bengaluru, peanut allergy).
It is a shared, throwaway account. You can also register your own.

## Feature status

| Feature | Status |
|---|---|
| Commerce API, auth, dataset import, delivery ETA | Done |
| MCP server with the eight required tools | Done |
| Multi-turn agent, confirmation and safety rules | Done |
| Web app: chat, tool steps, cart, approval, tracking | Done |
| Evaluation on 40 intents, deployment | Done (36/40) |
| Word-by-word reply streaming | Not done: tool steps stream, replies arrive whole |
| Allergen filter for restrictions only typed in chat | Not done |
| CI pipeline, frontend tests, preference memory, voice | Not done |

## AI usage log

I used Claude as a coding assistant throughout.

| Area | What Claude did | What I did |
|---|---|---|
| Design | Proposed architecture and safety design | Wrote the requirements, chose between options |
| Code, tests, docs | Wrote most of them, step by step | Ran them locally, reported errors, committed |
| Evaluation | Wrote the scorer and analysed failures | Ran the evaluations on my Gemini key |
| Deployment | Wrote the Docker and gateway setup and guide | Deployed to Neon, Render and Vercel |

Inside the product, Gemini chooses the tools; safety rules are ordinary code.

## Stack

Python, FastAPI, SQLAlchemy, PostgreSQL, Alembic, official MCP SDK, Gemini (any OpenAI-compatible
model), React, TypeScript, Vite, Tailwind, Docker.

```text
apps/genie-web      React app
services/           commerce-api, mcp-server, agent
scripts/            dataset importer
evals/              intent evaluator and reports
deploy/, infra/     hosted gateway, local PostgreSQL
docs/               API, deployment and decisions
```

## Run locally (Windows PowerShell)

Needs Python 3.11+, Node 24 and Docker Desktop. Put the dataset files in `data\raw`.

```powershell
Copy-Item .env.example .env   # set JWT_SECRET and LLM_API_KEY
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e "services/commerce-api[dev]" -e "services/mcp-server[dev]" -e "services/agent[dev]"
docker compose -f infra/docker-compose.yml up -d
alembic -c services/commerce-api/alembic.ini upgrade head
python -m scripts.import_dataset.seed_database
pytest
```

Then, each in its own terminal:

```powershell
uvicorn commerce_api.main:app --reload
python -m mcp_server.server
python -m genie_agent.server
cd apps/genie-web; npm ci; npm run dev
```

## Test token

`POST /api/eval/token` with
`{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}` returns `{"token":"..."}`.
It works only when `APP_ENV` is `development` or `evaluation`.

## Evaluation

40 sample intents, `gemini-3.5-flash-lite`: `python -m evals.run_evals --rpm 8`

| Run | Passed | Note |
|---|---|---|
| 1 | 39/40 | Weak checks: relevance was not tested |
| 1, rescored | 24/40 | Genie substituted food when nothing matched |
| 3 | 36/40 | After dish search and prompt fixes |

Run 3: no allergen, diet or budget violations; 2.55 tool calls and 12.87 s per intent; 448,480
input and 9,381 output tokens; cost $0 on the free tier. Reports are in `evals/reports`.

**One failure and its fix:** intent 16 searched another city, so nothing could be added to the
cart. The API now always searches the user's own city (not yet re-measured).

The missing-restaurant scoring rule was added after seeing its failure.

## Docs

[Architecture](ARCHITECTURE.md), [MCP](docs/api/mcp.md), [Agent API](docs/api/agent.md),
[Deployment](docs/deployment.md), [Decisions](docs/decisions)
