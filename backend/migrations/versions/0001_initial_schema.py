"""Initial schema and seed the three core Teknara programmes.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-10
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create all tables via SQLAlchemy metadata
    bind = op.get_bind()
    from app.extensions import db
    import app.models  # noqa: F401

    db.metadata.create_all(bind=bind)

    programmes_table = sa.table(
        "programmes",
        sa.column("slug", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("accent_color", sa.String),
        sa.column("is_active", sa.Boolean),
    )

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
            },
        ],
    )


def downgrade() -> None:
    bind = op.get_bind()
    from app.extensions import db
    import app.models  # noqa: F401

    db.metadata.drop_all(bind=bind)
