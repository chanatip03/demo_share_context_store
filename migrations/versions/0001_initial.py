"""Create initial Context Store schemas and tables."""
from alembic import op
from app.models import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute('CREATE SCHEMA IF NOT EXISTS "github"')
    op.execute('CREATE SCHEMA IF NOT EXISTS "plane"')
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade():
    op.execute('DROP SCHEMA IF EXISTS "github" CASCADE')
    op.execute('DROP SCHEMA IF EXISTS "plane" CASCADE')
    op.execute('DROP TABLE IF EXISTS public.context_relations CASCADE')
    op.execute('DROP TABLE IF EXISTS public.context_documents CASCADE')
    op.execute('DROP TABLE IF EXISTS public.webhook_events CASCADE')
    op.execute('DROP TABLE IF EXISTS public.projects CASCADE')
    op.execute('DROP TABLE IF EXISTS public.workspaces CASCADE')
