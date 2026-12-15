# from fastmcp import FastMCP
# from app.database import SessionLocal
# from app.services.context_service import search_context as _search, search_related_context as _related, get_context as _get
#
# mcp = FastMCP("Context Store")
#
#
# @mcp.tool()
# async def search_context(query: str, project_id: str | None = None,
#                          sources: list[str] | None = None, limit: int = 10) -> dict:
#     """Search unified GitHub and Plane context documents by title/body."""
#     async with SessionLocal() as session:
#         items = await _search(session, query, project_id, sources, limit)
#         return {"count": len(items), "items": items}
#
#
# @mcp.tool()
# async def search_related_context(context_id: str, relation_types: list[str] | None = None,
#                                  depth: int = 2, limit: int = 30) -> dict:
#     """Traverse relations to find linked GitHub/Plane context documents."""
#     async with SessionLocal() as session:
#         return await _related(session, context_id, relation_types, depth, limit)
#
#
# @mcp.tool()
# async def get_context(context_id: str) -> dict:
#     """Get one full context document by its canonical context ID."""
#     async with SessionLocal() as session:
#         item = await _get(session, context_id)
#         return {"found": item is not None, "item": item}


import json
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("Context Store")

TEMP_DIR = Path("temp")

SOURCE_FILES = {
    "github": TEMP_DIR / "github.jsonl",
    "plane": TEMP_DIR / "plane.jsonl",
}


def read_source_file(source: str) -> list[dict[str, Any]]:
    """Read webhook records from a JSONL file."""

    file_path = SOURCE_FILES.get(source)

    if not file_path or not file_path.exists():
        return []

    records = []

    with file_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                # Skip malformed lines
                continue

    return records


def read_all_contexts(
    sources: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Read records from selected sources."""

    selected_sources = sources or list(SOURCE_FILES.keys())

    records = []

    for source in selected_sources:
        records.extend(read_source_file(source))

    return records


def flatten_text(value: Any) -> str:
    """Convert nested JSON data into searchable text."""

    if isinstance(value, dict):
        return " ".join(
            f"{key} {flatten_text(item)}"
            for key, item in value.items()
        )

    if isinstance(value, list):
        return " ".join(flatten_text(item) for item in value)

    return str(value) if value is not None else ""


def get_project_id(record: dict[str, Any]) -> str | None:
    """Extract project identifier from webhook payload."""

    payload = record.get("payload", {})

    if not isinstance(payload, dict):
        return None

    project = payload.get("project")

    if isinstance(project, dict):
        return str(project.get("id") or project.get("identifier") or "") or None

    return str(payload.get("project_id") or "") or None


def get_context_id(record: dict[str, Any]) -> str:
    """Use source and delivery ID as canonical context ID."""

    return f"{record.get('source')}:{record.get('delivery_id')}"


def get_relation_keys(record: dict[str, Any]) -> set[str]:
    """Extract identifiers that may connect webhook records."""

    payload = record.get("payload", {})
    keys = set()

    if not isinstance(payload, dict):
        return keys

    # GitHub repository
    repository = payload.get("repository")

    if isinstance(repository, dict):
        full_name = repository.get("full_name")
        if full_name:
            keys.add(f"repo:{full_name.lower()}")

    # Plane / GitHub project
    project = payload.get("project")

    if isinstance(project, dict):
        for field in ("id", "identifier", "name"):
            value = project.get(field)
            if value:
                keys.add(f"project:{str(value).lower()}")

    # GitHub issue / pull request
    issue = payload.get("issue") or payload.get("pull_request")

    if isinstance(issue, dict):
        number = issue.get("number")
        if number:
            keys.add(f"issue:{number}")

        html_url = issue.get("html_url")
        if html_url:
            keys.add(f"url:{html_url.lower()}")

    # Plane issue
    for field in ("id", "issue_id"):
        value = payload.get(field)
        if value:
            keys.add(f"issue:{str(value).lower()}")

    return keys


def serialize_record(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "context_id": get_context_id(record),
        "source": record.get("source"),
        "event": record.get("event"),
        "received_at": record.get("received_at"),
        "delivery_id": record.get("delivery_id"),
        "project_id": get_project_id(record),
        "payload": record.get("payload"),
    }


@mcp.tool()
async def search_context(
    query: str,
    project_id: str | None = None,
    sources: list[str] | None = None,
    limit: int = 10,
) -> dict:
    """Search GitHub and Plane webhook records from JSONL files."""

    records = read_all_contexts(sources)

    query = query.lower().strip()
    results = []

    for record in records:
        if project_id:
            record_project_id = get_project_id(record)

            if record_project_id != project_id:
                continue

        searchable_text = flatten_text(record).lower()

        if query and query not in searchable_text:
            continue

        results.append(serialize_record(record))

    results = results[-max(1, limit):]

    return {
        "count": len(results),
        "items": results,
    }


@mcp.tool()
async def search_related_context(
    context_id: str,
    relation_types: list[str] | None = None,
    depth: int = 2,
    limit: int = 30,
) -> dict:
    """Find records related by shared repository, project, or issue identifiers."""

    records = read_all_contexts()

    source_record = next(
        (
            record for record in records
            if get_context_id(record) == context_id
        ),
        None,
    )

    if source_record is None:
        return {
            "found": False,
            "context_id": context_id,
            "items": [],
        }

    source_keys = get_relation_keys(source_record)

    related = []

    for record in records:
        if get_context_id(record) == context_id:
            continue

        shared_keys = source_keys & get_relation_keys(record)

        if not shared_keys:
            continue

        related.append({
            **serialize_record(record),
            "matched_relations": sorted(shared_keys),
        })

    related = related[:max(1, limit)]

    return {
        "found": True,
        "context_id": context_id,
        "count": len(related),
        "items": related,
    }


@mcp.tool()
async def get_context(context_id: str) -> dict:
    """Get a full webhook record by its canonical context ID."""

    records = read_all_contexts()

    for record in records:
        if get_context_id(record) == context_id:
            return {
                "found": True,
                "item": serialize_record(record),
            }

    return {
        "found": False,
        "item": None,
    }
