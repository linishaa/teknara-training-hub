"""Initial schema and seed the three core Teknara programmes.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-10
"""
from datetime import datetime, timezone
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    from app.extensions import db
    import app.models  # noqa: F401

    db.metadata.create_all(bind=bind)

    now = datetime.now(timezone.utc)
    programmes_table = sa.table(
        "programmes",
        sa.column("slug", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("accent_color", sa.String),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )

    existing_count = bind.execute(sa.text("SELECT COUNT(*) FROM programmes")).scalar() or 0
    if existing_count == 0:
        op.bulk_insert(
            programmes_table,
            [
                {
                    "slug": "ai-ml-python",
                    "name": "AI & MACHINE LEARNING WITH PYTHON",
                    "description": (
                        "Applied machine learning, deep learning, neural architectures, and production AI "
                        "engineering with Python, Scikit-Learn, and modern LLM workflows."
                    ),
                    "accent_color": "#4f46e5",
                    "is_active": True,
                    "created_at": now,
                },
                {
                    "slug": "full-stack-python",
                    "name": "FULL STACK DEVELOPMENT WITH PYTHON",
                    "description": (
                        "End-to-end web engineering with Python, Flask, REST APIs, PostgreSQL, React, "
                        "TypeScript, authentication, and cloud deployment."
                    ),
                    "accent_color": "#0284c7",
                    "is_active": True,
                    "created_at": now,
                },
                {
                    "slug": "data-science",
                    "name": "DATA SCIENCE",
                    "description": (
                        "Statistical modelling, exploratory data analysis, SQL analytics, data visualization, "
                        "and business intelligence pipelines."
                    ),
                    "accent_color": "#059669",
                    "is_active": True,
                    "created_at": now,
                },
            ],
        )


def downgrade() -> None:
    bind = op.get_bind()
    from app.extensions import db
    import app.models  # noqa: F401

    db.metadata.drop_all(bind=bind)
