
from fastapi import FastAPI

from app.config import settings
from app.webhooks import router as webhook_router
from app.mcp_server import mcp


# สร้าง MCP ASGI application
mcp_app = mcp.http_app(
    path="/",
    transport="streamable-http",
)


# ใช้ Lifespan จาก FastMCP โดยตรง
app = FastAPI(
    title="Context Store MCP Server",
    version="1.0.0",
    lifespan=mcp_app.lifespan,
)


# Webhook endpoints
app.include_router(
    webhook_router,
    prefix="/webhooks",
)


# Health check
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": settings.app_name,
    }


# Mount MCP endpoint
app.mount("/mcp", mcp_app)
