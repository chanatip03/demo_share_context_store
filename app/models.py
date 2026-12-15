# from datetime import datetime, timezone
# from sqlalchemy import (
#     String, Text, DateTime, ForeignKey, UniqueConstraint, Index, Integer,
#     JSON, Boolean
# )
# from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
#
#
# def utcnow():
#     return datetime.now(timezone.utc)
#
#
# class Base(DeclarativeBase):
#     pass
#
#
# class Workspace(Base):
#     __tablename__ = "workspaces"
#     __table_args__ = {"schema": "public"}
#     id: Mapped[str] = mapped_column(String(100), primary_key=True)
#     name: Mapped[str] = mapped_column(String(255))
#     created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
#
#
# class Project(Base):
#     __tablename__ = "projects"
#     __table_args__ = (
#         UniqueConstraint("source", "external_id", name="uq_project_source_external"),
#         {"schema": "public"},
#     )
#     id: Mapped[str] = mapped_column(String(100), primary_key=True)
#     workspace_id: Mapped[str | None] = mapped_column(ForeignKey("public.workspaces.id"), nullable=True)
#     name: Mapped[str] = mapped_column(String(255))
#     source: Mapped[str] = mapped_column(String(30))
#     external_id: Mapped[str] = mapped_column(String(255))
#     repository: Mapped[str | None] = mapped_column(String(500), nullable=True)
#     created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
#
#
# class ContextDocument(Base):
#     __tablename__ = "context_documents"
#     __table_args__ = (
#         Index("ix_context_source_external", "source", "external_id", unique=True),
#         Index("ix_context_project", "project_id"),
#         {"schema": "public"},
#     )
#     id: Mapped[str] = mapped_column(String(255), primary_key=True)
#     project_id: Mapped[str | None] = mapped_column(ForeignKey("public.projects.id"), nullable=True)
#     source: Mapped[str] = mapped_column(String(30))
#     entity_type: Mapped[str] = mapped_column(String(50))
#     external_id: Mapped[str] = mapped_column(String(255))
#     title: Mapped[str] = mapped_column(String(500))
#     body: Mapped[str] = mapped_column(Text, default="")
#     url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
#     author: Mapped[str | None] = mapped_column(String(255), nullable=True)
#     metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
#     occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
#     updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
#
#
# class ContextRelation(Base):
#     __tablename__ = "context_relations"
#     __table_args__ = (
#         UniqueConstraint("source_context_id", "target_context_id", "relation_type", name="uq_context_relation"),
#         Index("ix_relation_source", "source_context_id"),
#         Index("ix_relation_target", "target_context_id"),
#         {"schema": "public"},
#     )
#     id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
#     source_context_id: Mapped[str] = mapped_column(ForeignKey("public.context_documents.id", ondelete="CASCADE"))
#     target_context_id: Mapped[str] = mapped_column(ForeignKey("public.context_documents.id", ondelete="CASCADE"))
#     relation_type: Mapped[str] = mapped_column(String(50))
#     created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
#
#
# class WebhookEvent(Base):
#     __tablename__ = "webhook_events"
#     __table_args__ = (
#         UniqueConstraint("source", "delivery_id", name="uq_webhook_delivery"),
#         {"schema": "public"},
#     )
#     id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
#     source: Mapped[str] = mapped_column(String(30))
#     delivery_id: Mapped[str] = mapped_column(String(255))
#     event_type: Mapped[str] = mapped_column(String(100))
#     payload: Mapped[dict] = mapped_column(JSON)
#     processed: Mapped[bool] = mapped_column(Boolean, default=False)
#     received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
#
#
# class GithubIssue(Base):
#     __tablename__ = "issues"
#     __table_args__ = (UniqueConstraint("repository", "number", name="uq_github_issue"), {"schema": "github"})
#     id: Mapped[int] = mapped_column(Integer, primary_key=True)
#     repository: Mapped[str] = mapped_column(String(255))
#     number: Mapped[int] = mapped_column(Integer)
#     title: Mapped[str] = mapped_column(String(500))
#     body: Mapped[str] = mapped_column(Text, default="")
#     state: Mapped[str] = mapped_column(String(30), default="open")
#     url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
#
#
# class GithubPullRequest(Base):
#     __tablename__ = "pull_requests"
#     __table_args__ = (UniqueConstraint("repository", "number", name="uq_github_pr"), {"schema": "github"})
#     id: Mapped[int] = mapped_column(Integer, primary_key=True)
#     repository: Mapped[str] = mapped_column(String(255))
#     number: Mapped[int] = mapped_column(Integer)
#     title: Mapped[str] = mapped_column(String(500))
#     body: Mapped[str] = mapped_column(Text, default="")
#     state: Mapped[str] = mapped_column(String(30), default="open")
#     url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
#     head_sha: Mapped[str | None] = mapped_column(String(100), nullable=True)
#     base_branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
#
#
# class GithubCommit(Base):
#     __tablename__ = "commits"
#     __table_args__ = (UniqueConstraint("repository", "sha", name="uq_github_commit"), {"schema": "github"})
#     id: Mapped[int] = mapped_column(Integer, primary_key=True)
#     repository: Mapped[str] = mapped_column(String(255))
#     sha: Mapped[str] = mapped_column(String(100))
#     message: Mapped[str] = mapped_column(Text)
#     author: Mapped[str | None] = mapped_column(String(255), nullable=True)
#     url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
#
#
# class PlaneIssue(Base):
#     __tablename__ = "issues"
#     __table_args__ = (UniqueConstraint("external_id", name="uq_plane_issue_external"), {"schema": "plane"})
#     id: Mapped[str] = mapped_column(String(100), primary_key=True)
#     external_id: Mapped[str] = mapped_column(String(100))
#     project_identifier: Mapped[str | None] = mapped_column(String(100), nullable=True)
#     name: Mapped[str] = mapped_column(String(500))
#     description: Mapped[str] = mapped_column(Text, default="")
#     state: Mapped[str | None] = mapped_column(String(100), nullable=True)
#     url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
#
#
# class PlaneComment(Base):
#     __tablename__ = "comments"
#     __table_args__ = (UniqueConstraint("external_id", name="uq_plane_comment_external"), {"schema": "plane"})
#     id: Mapped[str] = mapped_column(String(100), primary_key=True)
#     external_id: Mapped[str] = mapped_column(String(100))
#     issue_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
#     comment: Mapped[str] = mapped_column(Text)
#     actor: Mapped[str | None] = mapped_column(String(255), nullable=True)
#
#
# class PlaneCycle(Base):
#     __tablename__ = "cycles"
#     __table_args__ = (UniqueConstraint("external_id", name="uq_plane_cycle_external"), {"schema": "plane"})
#     id: Mapped[str] = mapped_column(String(100), primary_key=True)
#     external_id: Mapped[str] = mapped_column(String(100))
#     project_identifier: Mapped[str | None] = mapped_column(String(100), nullable=True)
#     name: Mapped[str] = mapped_column(String(255))
