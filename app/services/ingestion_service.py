import hashlib
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import (
    WebhookEvent, ContextDocument, GithubIssue, GithubPullRequest, GithubCommit,
    PlaneIssue, PlaneComment, Project
)


def _now():
    return datetime.now(timezone.utc)


def _context_id(source: str, entity_type: str, external_id: str) -> str:
    return f"{source}:{entity_type}:{external_id}"[:255]


async def save_event(session: AsyncSession, source: str, delivery_id: str, event_type: str, payload: dict):
    existing = await session.scalar(select(WebhookEvent).where(
        WebhookEvent.source == source, WebhookEvent.delivery_id == delivery_id
    ))
    if existing:
        return False
    session.add(WebhookEvent(source=source, delivery_id=delivery_id, event_type=event_type, payload=payload))
    return True


async def upsert_context(session: AsyncSession, *, source: str, entity_type: str, external_id: str,
                         title: str, body: str = "", url: str | None = None,
                         author: str | None = None, project_id: str | None = None,
                         metadata: dict | None = None):
    doc_id = _context_id(source, entity_type, external_id)
    doc = await session.get(ContextDocument, doc_id)
    values = dict(source=source, entity_type=entity_type, external_id=external_id,
                  title=title[:500], body=body or "", url=url, author=author,
                  project_id=project_id, metadata_json=metadata or {}, updated_at=_now())
    if doc:
        for key, value in values.items():
            setattr(doc, key, value)
    else:
        session.add(ContextDocument(id=doc_id, **values))
    return doc_id


async def ingest_github(session: AsyncSession, event_type: str, payload: dict):
    repo = (payload.get("repository") or {}).get("full_name", "unknown/unknown")
    sender = (payload.get("sender") or {}).get("login")
    project_id = f"github-project:{repo}"
    project = await session.get(Project, project_id)
    if not project:
        session.add(Project(id=project_id, name=repo, source="github", external_id=repo, repository=repo))
    if event_type == "push":
        for commit in payload.get("commits", []):
            sha = commit.get("id")
            if not sha:
                continue
            existing = await session.scalar(select(GithubCommit).where(GithubCommit.repository == repo, GithubCommit.sha == sha))
            if not existing:
                session.add(GithubCommit(repository=repo, sha=sha, message=commit.get("message", ""),
                                          author=(commit.get("author") or {}).get("name"),
                                          url=commit.get("url")))
            await upsert_context(session, source="github", entity_type="commit", external_id=f"{repo}:{sha}",
                                 title=(commit.get("message") or sha).splitlines()[0][:500],
                                 body=commit.get("message", ""), url=commit.get("url"),
                                 author=(commit.get("author") or {}).get("name"), project_id=project_id,
                                 metadata={"repository": repo, "sha": sha})
    elif event_type in ("pull_request", "issues"):
        kind = "pull_request" if event_type == "pull_request" else "issue"
        obj = payload.get(kind) or {}
        number = obj.get("number")
        if number is None:
            return
        title, body = obj.get("title", ""), obj.get("body") or ""
        url = obj.get("html_url")
        state = obj.get("state", "open")
        if kind == "pull_request":
            existing = await session.scalar(select(GithubPullRequest).where(GithubPullRequest.repository == repo, GithubPullRequest.number == number))
            if existing:
                existing.title, existing.body, existing.state, existing.url = title, body, state, url
                existing.head_sha = ((obj.get("head") or {}).get("sha"))
                existing.base_branch = ((obj.get("base") or {}).get("ref"))
            else:
                session.add(GithubPullRequest(repository=repo, number=number, title=title, body=body,
                    state=state, url=url, head_sha=((obj.get("head") or {}).get("sha")),
                    base_branch=((obj.get("base") or {}).get("ref"))))
        else:
            existing = await session.scalar(select(GithubIssue).where(GithubIssue.repository == repo, GithubIssue.number == number))
            if existing:
                existing.title, existing.body, existing.state, existing.url = title, body, state, url
            else:
                session.add(GithubIssue(repository=repo, number=number, title=title, body=body, state=state, url=url))
        context_id = await upsert_context(session, source="github", entity_type=kind,
            external_id=f"{repo}#{number}", title=title, body=body, url=url, author=sender,
            project_id=project_id, metadata={"repository": repo, "number": number, "state": state})
        # Link an issue and PR when a PR body/title explicitly references an issue number.
        if kind == "pull_request":
            import re
            for issue_num in set(re.findall(r"(?i)(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#(\d+)", f"{title}\n{body}")):
                from app.models import ContextRelation
                target_id = _context_id("github", "issue", f"{repo}#{issue_num}")
                target = await session.get(ContextDocument, target_id)
                if target:
                    exists = await session.scalar(select(ContextRelation).where(
                        ContextRelation.source_context_id == context_id,
                        ContextRelation.target_context_id == target_id,
                        ContextRelation.relation_type == "closes"))
                    if not exists:
                        session.add(ContextRelation(source_context_id=context_id, target_context_id=target_id, relation_type="closes"))
    elif event_type == "issue_comment":
        issue = payload.get("issue") or {}
        number = issue.get("number")
        comment = payload.get("comment") or {}
        if number is not None and comment.get("id") is not None:
            await upsert_context(session, source="github", entity_type="comment",
                external_id=str(comment["id"]), title=f"Comment on {repo}#{number}",
                body=comment.get("body", ""), url=comment.get("html_url"),
                author=(comment.get("user") or {}).get("login"), project_id=project_id,
                metadata={"repository": repo, "issue_number": number})


async def ingest_plane(session: AsyncSession, event_type: str, payload: dict):
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    name = data.get("name") or data.get("title")
    issue_id = data.get("id") or data.get("issue_id")
    if "issue" in event_type.lower() and issue_id and name:
        project = data.get("project") or {}
        project_identifier = project.get("identifier") or data.get("project_identifier")
        url = data.get("url") or data.get("issue_url")
        description = data.get("description") or data.get("description_html") or ""
        state = data.get("state")
        state_name = state.get("name") if isinstance(state, dict) else state
        external_id = str(issue_id)
        existing = await session.get(PlaneIssue, external_id)
        if existing:
            existing.name, existing.description, existing.state, existing.url = name, description, state_name, url
        else:
            session.add(PlaneIssue(id=external_id, external_id=external_id, project_identifier=project_identifier,
                                   name=name, description=description, state=state_name, url=url))
        plane_project_id = f"plane-project:{project_identifier}" if project_identifier else None
        if project_identifier:
            plane_project = await session.get(Project, plane_project_id)
            if not plane_project:
                session.add(Project(id=plane_project_id, name=str(project_identifier), source="plane",
                                    external_id=str(project_identifier)))
        await upsert_context(session, source="plane", entity_type="issue", external_id=external_id,
            title=name, body=description, url=url, author=None, project_id=plane_project_id,
            metadata={"project_identifier": project_identifier, "state": state_name})
    elif "comment" in event_type.lower():
        comment_id = data.get("id")
        content = data.get("comment") or data.get("comment_html") or data.get("body")
        if comment_id and content:
            issue_ref = data.get("issue") or {}
            issue_ref_id = issue_ref.get("id") if isinstance(issue_ref, dict) else issue_ref
            actor = data.get("actor") or data.get("created_by") or {}
            actor_name = actor.get("name") if isinstance(actor, dict) else str(actor or "")
            existing = await session.get(PlaneComment, str(comment_id))
            if not existing:
                session.add(PlaneComment(id=str(comment_id), external_id=str(comment_id),
                    issue_id=str(issue_ref_id) if issue_ref_id else None, comment=content, actor=actor_name))
            await upsert_context(session, source="plane", entity_type="comment", external_id=str(comment_id),
                title="Plane issue comment", body=content, author=actor_name,
                metadata={"issue_id": str(issue_ref_id) if issue_ref_id else None})
