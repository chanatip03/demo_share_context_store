from datetime import datetime, timezone
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import ContextDocument, ContextRelation


def _serialize(doc: ContextDocument):
    return {
        "id": doc.id, "source": doc.source, "entity_type": doc.entity_type,
        "external_id": doc.external_id, "project_id": doc.project_id,
        "title": doc.title, "body": doc.body, "url": doc.url,
        "author": doc.author, "metadata": doc.metadata_json or {},
        "occurred_at": doc.occurred_at.isoformat() if doc.occurred_at else None,
    }


async def search_context(session: AsyncSession, query: str, project_id: str | None = None,
                         sources: list[str] | None = None, limit: int = 10):
    stmt = select(ContextDocument)
    if query.strip():
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(or_(ContextDocument.title.ilike(pattern), ContextDocument.body.ilike(pattern)))
    if project_id:
        stmt = stmt.where(ContextDocument.project_id == project_id)
    if sources:
        stmt = stmt.where(ContextDocument.source.in_(sources))
    stmt = stmt.order_by(ContextDocument.updated_at.desc()).limit(max(1, min(limit, 100)))
    result = await session.execute(stmt)
    return [_serialize(row) for row in result.scalars().all()]


async def get_context(session: AsyncSession, context_id: str):
    doc = await session.get(ContextDocument, context_id)
    return _serialize(doc) if doc else None


async def search_related_context(session: AsyncSession, context_id: str,
                                 relation_types: list[str] | None = None,
                                 depth: int = 2, limit: int = 30):
    if not await session.get(ContextDocument, context_id):
        return {"context_id": context_id, "items": []}
    depth = max(1, min(depth, 5))
    limit = max(1, min(limit, 100))
    visited = {context_id}
    frontier = {context_id}
    found = []
    for _ in range(depth):
        if not frontier or len(found) >= limit:
            break
        stmt = select(ContextRelation).where(
            or_(ContextRelation.source_context_id.in_(frontier),
                ContextRelation.target_context_id.in_(frontier))
        )
        if relation_types:
            stmt = stmt.where(ContextRelation.relation_type.in_(relation_types))
        result = await session.execute(stmt)
        next_frontier = set()
        for rel in result.scalars().all():
            if rel.source_context_id in frontier:
                candidate = rel.target_context_id
                direction = "outgoing"
                other = rel.source_context_id
            else:
                candidate = rel.source_context_id
                direction = "incoming"
                other = rel.target_context_id
            if candidate not in visited:
                visited.add(candidate)
                next_frontier.add(candidate)
                found.append({
                    "context_id": candidate,
                    "related_to": other,
                    "relation_type": rel.relation_type,
                    "direction": direction,
                    "depth": _ + 1,
                })
                if len(found) >= limit:
                    break
        frontier = next_frontier
    ids = [item["context_id"] for item in found]
    docs_result = await session.execute(select(ContextDocument).where(ContextDocument.id.in_(ids))) if ids else None
    docs = {d.id: _serialize(d) for d in docs_result.scalars().all()} if docs_result else {}
    return {"context_id": context_id, "items": [{**item, "context": docs.get(item["context_id"])} for item in found]}
