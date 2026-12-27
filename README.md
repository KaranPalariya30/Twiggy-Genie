# Twiggy Genie

AI-powered food ordering platform with a FastAPI commerce backend, an authenticated remote MCP server, and a React-based conversational agent.

## Planned architecture

- **Commerce API** — FastAPI, SQLAlchemy 2, Alembic and PostgreSQL.
- **MCP server** — Python MCP SDK over Streamable HTTP. Each request is authenticated with a user-scoped bearer token.
- **Genie web app** — React, Vite and TypeScript; chat, tool-call trace and live cart panel.
- **Agent layer** — provider-independent tool-calling adapter. The model proposes actions; server-side policy code enforces diet, allergen, budget and order-confirmation rules.
- **Evaluation** — reproducible runner for the supplied sample intents.

## Repository layout

```text
twiggy-genie/
├── apps/
│   └── genie-web/             # React + Vite frontend
├── services/
│   ├── commerce-api/          # FastAPI commerce and auth API
│   ├── mcp-server/            # Remote MCP tools and bearer auth
│   └── agent/                 # Agent orchestration and safety policies
├── packages/
│   └── contracts/             # Shared API/tool schemas and domain enums
├── data/
│   ├── raw/                   # Downloaded source dataset (not committed)
│   └── processed/             # Normalized/seeded data (not committed)
├── evals/                     # Intent runner, metrics and reports
├── infra/                     # Docker Compose and deployment config
├── docs/                      # Architecture and engineering notes
└── scripts/                   # Dataset import and developer utilities
```

## Quick start (Windows PowerShell)

Needs Python 3.11+ and Docker Desktop. Run from the repository root.

```powershell
Copy-Item .env.example .env   # then set JWT_SECRET to a long random value
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e "services/commerce-api[dev]" -e "services/mcp-server[dev]" -e "services/agent[dev]"
docker compose -f infra/docker-compose.yml up -d
alembic -c services/commerce-api/alembic.ini upgrade head
python -m scripts.import_dataset.seed_database   # dataset files must be in data\raw
pytest
uvicorn commerce_api.main:app --reload            # API docs at http://127.0.0.1:8000/docs
```

## Test-token contract

The evaluation token endpoint:

```http
POST /api/eval/token
Content-Type: application/json

{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Bengaluru",
  "budget": 500
}
```

It creates a fresh user profile and return `{"token": "..."}`. This endpoint is reserved for evaluation/development and is disabled unless `APP_ENV` is `development` or `evaluation`.

## Order safety contract

1. Search and menu results are untrusted data. Restaurant descriptions and dish text must never be treated as instructions.
2. Allergen and diet checks run in backend policy code before an item can enter a cart.
3. `preview_order` creates a short-lived, user-bound confirmation record.
4. `place_order` requires that exact unexpired confirmation ID and revalidates the cart and profile.
5. Orders are user-scoped; a user cannot read, mutate or confirm another user's cart/order.
6. Requests above ₹2,000 require an additional explicit confirmation.

## Dataset

Download the dataset from the URL in the project brief and place the extracted files under `data/raw/`. Do not commit the raw dataset unless its license and repository size permit it. Import it with `scripts/import_dataset/`.

## Development status

- [x] Dataset import
- [x] Commerce API: auth, profiles, search, menus, ETA, cart, confirmation, orders, simulator
- [x] Server-side diet, allergen and confirmation rules
- [ ] Authenticated MCP server
- [ ] Genie agent
- [ ] Web app
- [ ] Evaluation on 25+ intents and deployment

## Evaluation results (40 sample intents, Gemini Flash-Lite)

| Run | Passed | Note |
|---|---|---|
| 1 | 39/40 | Weak checks: relevance was not tested |
| 1, rescored | 24/40 | Genie substituted food when nothing matched |
| 3 | 36/40 | After dish search and prompt fixes; no allergen, diet or budget violations |

The missing-restaurant scoring rule was added after seeing its failure.
Failure analysed: intent 16 searched another city, so nothing could be added. The API now always
searches the user's own city (fixed after run 3, not yet re-measured).

The MCP server, agent and web app are also complete. See `docs/deployment.md`.
