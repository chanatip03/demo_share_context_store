from fastmcp import FastMCP
from app.database import SessionLocal
from app.services.context_service import search_context as _search, search_related_context as _related, get_context as _get

mcp = FastMCP("Context Store")


@mcp.tool()
async def search_context(query: str, project_id: str | None = None,
                         sources: list[str] | None = None, limit: int = 10) -> dict:
    """Search unified GitHub and Plane context documents by title/body."""
    async with SessionLocal() as session:
        items = await _search(session, query, project_id, sources, limit)
        return {"count": len(items), "items": items}


@mcp.tool()
async def search_related_context(context_id: str, relation_types: list[str] | None = None,
                                 depth: int = 2, limit: int = 30) -> dict:
    """Traverse relations to find linked GitHub/Plane context documents."""
    async with SessionLocal() as session:
        return await _related(session, context_id, relation_types, depth, limit)


@mcp.tool()
async def get_context(context_id: str) -> dict:
    """Get one full context document by its canonical context ID."""
    async with SessionLocal() as session:
        item = await _get(session, context_id)
        return {"found": item is not None, "item": item}
