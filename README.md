# Context Store MCP Server

Python ASGI service that ingests GitHub Actions/webhooks and Plane webhooks into PostgreSQL, then exposes cross-source context search through MCP.

## Stack
- FastAPI + Uvicorn (ASGI)
- FastMCP (Streamable HTTP)
- SQLAlchemy 2.x async + asyncpg
- Alembic
- PostgreSQL schemas: `public`, `github`, `plane`

> This implementation uses SQLAlchemy rather than Prisma Client Python. Prisma's Python client is archived, so SQLAlchemy is the maintainable Python ORM choice. If Prisma is a hard requirement, use the TypeScript implementation instead.

## Quick start

1. Copy `.env.example` to `.env` and set secrets.
2. Start PostgreSQL and the service:

```bash
docker compose up --build
```

3. Health: `http://localhost:8000/health`
4. MCP endpoint: `http://localhost:8000/mcp`

On first boot, schemas/tables are created when `AUTO_CREATE_SCHEMA=true` (development convenience). For production, run migrations:

```bash
alembic upgrade head
```

## MCP tools

- `search_context(query, project_id?, sources?, limit?)`
- `search_related_context(context_id, relation_types?, depth?, limit?)`
- `get_context(context_id)`

## Webhooks

- `POST /webhooks/github`
  - Verify `X-Hub-Signature-256` using `GITHUB_WEBHOOK_SECRET`.
  - Handles `push`, `pull_request`, `issues`, `issue_comment`.
- `POST /webhooks/plane`
  - Verifies `X-Plane-Signature` when `PLANE_WEBHOOK_SECRET` is configured.
  - Accepts common Plane event payload shapes and stores normalized issue/comment data where fields are present.

Configure the webhook URLs in GitHub and Plane to point to the deployed service. GitHub Actions can also POST to `/webhooks/github`; the payload must be signed with the configured secret.

## Important production notes
- Set strong independent webhook secrets.
- Use HTTPS.
- Set `AUTO_CREATE_SCHEMA=false` and run Alembic migrations during deployment.
- Back up PostgreSQL.
- Restrict MCP access with a reverse proxy / network policy or add an MCP bearer-token layer before exposing it publicly. Webhook signatures do not authenticate MCP clients.
- Search is PostgreSQL `ILIKE`-based lexical search, not embeddings/vector search.
- Configure `PUBLIC_BASE_URL` and CORS only if a browser client needs access.
