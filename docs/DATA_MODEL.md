# Data model

## `public`
- `workspaces`: optional tenant/workspace grouping.
- `projects`: canonical project records from GitHub or Plane. IDs are namespaced (`github-project:owner/repo`, `plane-project:ABC`).
- `context_documents`: unified searchable records. Canonical IDs look like `github:pull_request:owner/repo#42` or `plane:issue:<uuid>`.
- `context_relations`: directed semantic edges between context documents.
- `webhook_events`: raw webhook payloads and delivery deduplication keys.

## `github`
- `issues`, `pull_requests`, `commits`: source-specific normalized records.

## `plane`
- `issues`, `comments`, `cycles`: source-specific normalized records.

The source-specific tables preserve domain-shaped records; `public.context_documents` is the cross-source search index. Relations are stored independently so an issue can connect to a PR, commit, or comment without cross-schema foreign keys.
