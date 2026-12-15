
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.webhooks import router as webhook_router
from app.mcp_server import mcp


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start FastMCP session manager for Streamable HTTP
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Context Store MCP Server",
    version="1.0.0",
    lifespan=lifespan,
)

# GitHub and Plane Webhooks
app.include_router(webhook_router, prefix="/webhooks")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": settings.app_name,
    }


# Mount FastMCP Streamable HTTP
mcp_asgi = mcp.http_app(
    transport="streamable-http",
)

app.mount("/mcp", mcp_asgi)
