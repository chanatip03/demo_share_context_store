
import json
import logging

from pathlib import Path
from typing import Any
from collections import deque

from fastmcp import FastMCP


logger = logging.getLogger(__name__)

mcp = FastMCP("Context Store")


# ============================================================
# 1. STORAGE CONFIGURATION
# ============================================================

# Project root: parent directory of app/
BASE_DIR = Path(__file__).resolve().parent.parent

# JSONL storage directory
TEMP_DIR = BASE_DIR / "temp"

SOURCE_FILES = {
    "github": TEMP_DIR / "github.jsonl",
    "plane": TEMP_DIR / "plane.jsonl",
}

TEMP_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. JSONL READER
# ============================================================

def read_source_file(source: str) -> list[dict[str, Any]]:
    """Read webhook records from a JSONL source file."""

    file_path = SOURCE_FILES.get(source)

    if not file_path or not file_path.is_file():
        return []

    records = []

    try:
        with file_path.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                if not line.strip():
                    continue

                try:
                    record = json.loads(line)

                    if isinstance(record, dict):
                        records.append(record)

                except json.JSONDecodeError:
                    logger.warning(
                        "Invalid JSONL: %s line %s",
                        source,
                        line_number,
                    )

    except OSError:
        logger.exception("Unable to read source file: %s", file_path)

    return records


def read_all_contexts(
    sources: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Read records from selected sources."""

    selected_sources = (
        [source.lower() for source in sources]
        if sources is not None
        else list(SOURCE_FILES.keys())
    )

    records = []

    for source in selected_sources:
        if source not in SOURCE_FILES:
            continue

        records.extend(read_source_file(source))

    return records


# ============================================================
# 3. DATA EXTRACTION HELPERS
# ============================================================

def flatten_text(value: Any) -> str:
    """Convert nested JSON data into searchable text."""

    if isinstance(value, dict):
        return " ".join(
            f"{key} {flatten_text(item)}"
            for key, item in value.items()
        )

    if isinstance(value, list):
        return " ".join(
            flatten_text(item)
            for item in value
        )

    if value is None:
        return ""

    return str(value)


def find_nested_values(
    value: Any,
    field_names: set[str],
) -> list[Any]:
    """Find values of specific keys recursively."""

    results = []

    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in field_names and item is not None:
                results.append(item)

            results.extend(
                find_nested_values(item, field_names)
            )

    elif isinstance(value, list):
        for item in value:
            results.extend(
                find_nested_values(item, field_names)
            )

    return results


def get_project_id(
    record: dict[str, Any],
) -> str | None:
    """Extract project ID from GitHub or Plane payload."""

    payload = record.get("payload", {})

    if not isinstance(payload, dict):
        return None

    project_ids = find_nested_values(
        payload,
        {"project_id"},
    )

    if project_ids:
        return str(project_ids[0])

    projects = find_nested_values(
        payload,
        {"project"},
    )

    for project in projects:
        if isinstance(project, dict):
            value = (
                project.get("id")
                or project.get("identifier")
                or project.get("name")
            )

            if value:
                return str(value)

    return None


def get_context_id(record: dict[str, Any]) -> str:
    """Generate canonical context ID."""

    return (
        f"{record.get('source')}:"
        f"{record.get('delivery_id')}"
    )


def get_relation_keys(
    record: dict[str, Any],
) -> set[str]:
    """
    Extract identifiers for linking GitHub and Plane records.
    """

    payload = record.get("payload", {})
    keys = set()

    if not isinstance(payload, dict):
        return keys

    # --------------------------------
    # Repository
    # --------------------------------

    repositories = find_nested_values(
        payload,
        {"repository"},
    )

    for repository in repositories:
        if isinstance(repository, dict):
            full_name = repository.get("full_name")

            if full_name:
                keys.add(
                    f"repo:{str(full_name).lower()}"
                )

    # --------------------------------
    # Project
    # --------------------------------

    projects = find_nested_values(
        payload,
        {"project"},
    )

    for project in projects:
        if isinstance(project, dict):
            for field in ("id", "identifier", "name"):
                value = project.get(field)

                if value:
                    keys.add(
                        f"project:{str(value).lower()}"
                    )

    project_ids = find_nested_values(
        payload,
        {"project_id"},
    )

    for value in project_ids:
        keys.add(f"project:{str(value).lower()}")

    # --------------------------------
    # GitHub Issue / Pull Request
    # --------------------------------

    issues = []

    issues.extend(
        find_nested_values(payload, {"issue"})
    )

    issues.extend(
        find_nested_values(payload, {"pull_request"})
    )

    for issue in issues:
        if isinstance(issue, dict):
            number = issue.get("number")

            if number:
                keys.add(f"issue:{str(number).lower()}")

            html_url = issue.get("html_url")

            if html_url:
                keys.add(f"url:{html_url.lower()}")

    # --------------------------------
    # Plane Issue
    # --------------------------------

    issue_ids = find_nested_values(
        payload,
        {"issue_id"},
    )

    issue_identifiers = find_nested_values(
        payload,
        {"identifier"},
    )

    # Plane issue UUIDs
    for value in issue_ids:
        keys.add(f"issue:{str(value).lower()}")

    # Plane identifiers e.g. ACS-123
    for value in issue_identifiers:
        if isinstance(value, str):
            keys.add(
                f"issue_identifier:{value.lower()}"
            )

    # --------------------------------
    # URLs
    # --------------------------------

    urls = find_nested_values(
        payload,
        {"url", "html_url"},
    )

    for value in urls:
        if isinstance(value, str):
            keys.add(f"url:{value.lower()}")

    return keys


def serialize_record(
    record: dict[str, Any],
) -> dict[str, Any]:
    """Normalize webhook record for MCP response."""

    return {
        "context_id": get_context_id(record),
        "source": record.get("source"),
        "event": record.get("event"),
        "received_at": record.get("received_at"),
        "delivery_id": record.get("delivery_id"),
        "project_id": get_project_id(record),
        "payload": record.get("payload"),
    }


# ============================================================
# 4. SEARCH HELPERS
# ============================================================

def matches_query(
    record: dict[str, Any],
    query: str,
) -> bool:
    """Match all query terms against nested webhook data."""

    if not query.strip():
        return True

    searchable_text = flatten_text(record).lower()

    terms = query.lower().split()

    return all(
        term in searchable_text
        for term in terms
    )


def matches_project(
    record: dict[str, Any],
    project_id: str | None,
) -> bool:
    """Filter records by project ID."""

    if not project_id:
        return True

    record_project_id = get_project_id(record)

    return (
        record_project_id is not None
        and record_project_id.lower() == project_id.lower()
    )


# ============================================================
# 5. MCP TOOL: SEARCH CONTEXT
# ============================================================

@mcp.tool()
async def search_context(
    query: str,
    project_id: str | None = None,
    sources: list[str] | None = None,
    limit: int = 10,
) -> dict:
    """
    Search GitHub and Plane webhook records.

    Supports:
    - Full-text search across nested JSON payloads.
    - Filtering by source.
    - Filtering by project ID.
    """

    records = read_all_contexts(sources)

    results = []

    for record in records:

        if not matches_project(record, project_id):
            continue

        if not matches_query(record, query):
            continue

        results.append(
            serialize_record(record)
        )

    # Return the latest matching records
    results = results[-max(1, limit):]

    return {
        "count": len(results),
        "total_scanned": len(records),
        "items": results,
    }


# ============================================================
# 6. MCP TOOL: SEARCH RELATED CONTEXT
# ============================================================

@mcp.tool()
async def search_related_context(
    context_id: str,
    relation_types: list[str] | None = None,
    depth: int = 2,
    limit: int = 30,
) -> dict:
    """
    Find related GitHub and Plane records.

    Relations:
    - repository
    - project
    - issue
    - url

    Supports multi-level relation traversal.
    """

    records = read_all_contexts()

    source_record = next(
        (
            record
            for record in records
            if get_context_id(record) == context_id
        ),
        None,
    )

    if source_record is None:
        return {
            "found": False,
            "context_id": context_id,
            "count": 0,
            "items": [],
        }

    relation_aliases = {
        "repository": "repo",
        "repo": "repo",
        "project": "project",
        "issue": "issue",
        "url": "url",
    }

    allowed_prefixes = None

    if relation_types:
        allowed_prefixes = {
            relation_aliases[item.lower()]
            for item in relation_types
            if item.lower() in relation_aliases
        }

    def get_filtered_keys(record):
        keys = get_relation_keys(record)

        if allowed_prefixes is None:
            return keys

        return {
            key
            for key in keys
            if key.split(":", 1)[0] in allowed_prefixes
        }

    # Build relation index
    record_keys = {
        get_context_id(record): get_filtered_keys(record)
        for record in records
    }

    record_map = {
        get_context_id(record): record
        for record in records
    }

    # Breadth-first traversal
    visited = {context_id}
    queue = deque([(context_id, 0)])
    related = []

    while queue and len(related) < max(1, limit):

        current_id, current_depth = queue.popleft()

        if current_depth >= max(1, depth):
            continue

        current_keys = record_keys.get(
            current_id,
            set(),
        )

        if not current_keys:
            continue

        for candidate_id, candidate_keys in record_keys.items():

            if candidate_id in visited:
                continue

            shared_keys = current_keys & candidate_keys

            if not shared_keys:
                continue

            visited.add(candidate_id)

            related.append({
                **serialize_record(
                    record_map[candidate_id]
                ),
                "matched_relations": sorted(shared_keys),
                "relation_depth": current_depth + 1,
            })

            queue.append(
                (candidate_id, current_depth + 1)
            )

            if len(related) >= max(1, limit):
                break

    return {
        "found": True,
        "context_id": context_id,
        "count": len(related),
        "items": related,
    }


# ============================================================
# 7. MCP TOOL: GET CONTEXT
# ============================================================

@mcp.tool()
async def get_context(
    context_id: str,
) -> dict:
    """Get a full webhook record by canonical context ID."""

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


# ============================================================
# 8. MCP TOOL: INSPECT STORAGE
# ============================================================

@mcp.tool()
async def inspect_storage() -> dict:
    """
    Inspect JSONL files and record counts.

    Useful for debugging webhook ingestion.
    """

    result = {}

    for source, file_path in SOURCE_FILES.items():

        records = read_source_file(source)

        result[source] = {
            "path": str(file_path.resolve()),
            "exists": file_path.is_file(),
            "size_bytes": (
                file_path.stat().st_size
                if file_path.is_file()
                else 0
            ),
            "record_count": len(records),
        }

    return {
        "storage_directory": str(TEMP_DIR.resolve()),
        "directory_exists": TEMP_DIR.is_dir(),
        "sources": result,
    }
