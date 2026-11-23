"""Цикл тренувань: користувачі за іменем, повторення й помилки алгоритму, вердикти судді,
рев'ю критика, відповіді користувача, плани.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-24
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def _analysis_fk():
    return sa.Column("analysis_id", sa.Uuid(), sa.ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False)


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("name_key", sa.String(100), nullable=True))
        batch.create_index("ix_users_name_key", ["name_key"], unique=True)

    with op.batch_alter_table("analyses") as batch:
        batch.add_column(sa.Column("user_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("plan_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("analyzer", sa.String(20), nullable=False, server_default="rules"))
        batch.create_foreign_key("fk_analyses_user_id", "users", ["user_id"], ["id"])
        batch.create_index("ix_analyses_user_id", ["user_id"])
        batch.create_index("ix_analyses_plan_id", ["plan_id"])

    op.create_table(
        "reps",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        _analysis_fk(),
        sa.Column("index", sa.Integer(), nullable=False),
        sa.Column("start_s", sa.Float(), nullable=False),
        sa.Column("bottom_s", sa.Float(), nullable=False),
        sa.Column("end_s", sa.Float(), nullable=False),
        sa.Column("metrics", JSON_TYPE, nullable=False),
    )
    op.create_index("ix_reps_analysis_id", "reps", ["analysis_id"])

    op.create_table(
        "detected_errors",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        _analysis_fk(),
        sa.Column("rep_index", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("limit", sa.Float(), nullable=False),
        sa.Column("excess", sa.Float(), nullable=True),
        sa.Column("time_s", sa.Float(), nullable=False),
        sa.Column("frame", sa.Integer(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
    )
    op.create_index("ix_detected_errors_analysis_id", "detected_errors", ["analysis_id"])

    op.create_table(
        "judge_verdicts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("error_id", sa.Integer(), sa.ForeignKey("detected_errors.id", ondelete="CASCADE"), nullable=False),
        _analysis_fk(),
        sa.Column("verdict", sa.String(12), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("model", sa.String(80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_judge_verdicts_error_id", "judge_verdicts", ["error_id"])
    op.create_index("ix_judge_verdicts_analysis_id", "judge_verdicts", ["analysis_id"])

    op.create_table(
        "feedback",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("analysis_id", sa.Uuid(), sa.ForeignKey("analyses.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("content", JSON_TYPE, nullable=True),
        sa.Column("source", sa.String(10), nullable=True),
        sa.Column("model", sa.String(80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "user_answers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        _analysis_fk(),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_answers_analysis_id", "user_answers", ["analysis_id"])

    op.create_table(
        "plans",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _analysis_fk(),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("content", JSON_TYPE, nullable=True),
        sa.Column("source", sa.String(10), nullable=True),
        sa.Column("model", sa.String(80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_plans_analysis_id", "plans", ["analysis_id"])
    op.create_index("ix_plans_user_id", "plans", ["user_id"])


def downgrade() -> None:
    for table in ("plans", "user_answers", "feedback", "judge_verdicts", "detected_errors", "reps"):
        op.drop_table(table)
    with op.batch_alter_table("analyses") as batch:
        batch.drop_index("ix_analyses_plan_id")
        batch.drop_index("ix_analyses_user_id")
        batch.drop_constraint("fk_analyses_user_id", type_="foreignkey")
        batch.drop_column("analyzer")
        batch.drop_column("plan_id")
        batch.drop_column("user_id")
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_name_key")
        batch.drop_column("name_key")
