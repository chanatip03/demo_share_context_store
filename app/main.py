from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from app.config import settings
from app.database import initialize_database, close_database
from app.webhooks import router as webhook_router
from app.mcp_server import mcp
from app.security import verify_mcp_access


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_schema:
        await initialize_database()
    # FastMCP's Streamable HTTP session manager must be running for MCP requests.
    async with mcp.session_manager.run():
        yield
    await close_database()


app = FastAPI(title="Context Store MCP Server", version="1.0.0", lifespan=lifespan)
app.include_router(webhook_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": settings.app_name}


# FastMCP exposes an ASGI application using Streamable HTTP transport.
# Protect the mounted MCP endpoint with the optional bearer token middleware below.
render_hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME")
allowed_hosts = ["localhost:*", "127.0.0.1:*"]
if render_hostname:
    allowed_hosts.append(f"{render_hostname}:*")
mcp_asgi = mcp.http_app(path="/", transport="streamable-http", allowed_hosts=allowed_hosts)


class MCPAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and settings.mcp_bearer_token:
            headers = dict(scope.get("headers", []))
            auth = headers.get(b"authorization", b"").decode()
            if auth != f"Bearer {settings.mcp_bearer_token}":
                body = b'{"detail":"Unauthorized"}'
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)


app.mount("/mcp", MCPAuthMiddleware(mcp_asgi))
