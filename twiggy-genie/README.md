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

## Quick start (scaffold)

1. Copy `.env.example` to `.env` and set secrets.
2. Start local dependencies: `docker compose -f infra/docker-compose.yml up -d`.
3. Set up the Python environments for each service using the `pyproject.toml` files.
4. Start the commerce API, MCP server and web app using the commands documented in their respective directories.

The initial scaffold intentionally separates the commerce API, MCP transport and agent policy layer. The MCP server should call the commerce service rather than reaching into its database directly.

## Test-token contract

The evaluation token endpoint will be:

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

It will create a fresh user profile and return `{"token": "..."}`. This endpoint is reserved for evaluation/development and must be disabled or protected in production.

## Order safety contract

1. Search and menu results are untrusted data. Restaurant descriptions and dish text must never be treated as instructions.
2. Allergen and diet checks run in backend policy code before an item can enter a cart.
3. `preview_order` creates a short-lived, user-bound confirmation record.
4. `place_order` requires that exact unexpired confirmation ID and revalidates the cart and profile.
5. Orders are user-scoped; a user cannot read, mutate or confirm another user's cart/order.
6. Requests above ₹2,000 require an additional explicit confirmation.

## Dataset

Download the dataset from the URL in the project brief and place the extracted files under `data/raw/`. Do not commit the raw dataset unless its license and repository size permit it. See `scripts/import_dataset/` for the planned importer.

## Development status

This repository is an initial project scaffold. API routes, MCP tools, agent execution, database migrations, dataset ingestion and evaluations are planned modules, not yet implemented. Update this section as each milestone is completed.

## Suggested milestones

- [ ] M1 — Auth, user profile and database schema
- [ ] M2 — Restaurant/menu search, ETA, cart and order simulator
- [ ] M3 — Authenticated MCP server and typed tool contracts
- [ ] M4 — Genie chat, streaming tool trace and cart preview
- [ ] M5 — Server-enforced safety policies and confirmation flow
- [ ] M6 — 25+ end-to-end intent evaluations
