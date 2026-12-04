"""Esquema de Planificación: sesiones, planes y su outbox.

Revision ID: 0002
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SENTENCIAS = [
    "CREATE SCHEMA IF NOT EXISTS planning",
    """
    CREATE TABLE planning.sesiones (
        id              TEXT PRIMARY KEY,
        viajero_id      TEXT NOT NULL,
        plan_id         TEXT NOT NULL UNIQUE,
        preferencias    JSONB NOT NULL,
        version         INTEGER NOT NULL,
        creado_en       TIMESTAMPTZ NOT NULL DEFAULT now(),
        actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE planning.planes (
        id              TEXT PRIMARY KEY,
        sesion_id       TEXT NOT NULL,
        viajero_id      TEXT NOT NULL,
        estado          TEXT NOT NULL,
        datos           JSONB NOT NULL,
        version         INTEGER NOT NULL,
        creado_en       TIMESTAMPTZ NOT NULL DEFAULT now(),
        actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX ix_planes_viajero ON planning.planes (viajero_id)",
    """
    CREATE TABLE planning.outbox (
        secuencia      BIGSERIAL PRIMARY KEY,
        id             UUID NOT NULL UNIQUE,
        tipo           TEXT NOT NULL,
        datos          JSONB NOT NULL,
        ocurrido_en    TIMESTAMPTZ NOT NULL,
        despachado_en  TIMESTAMPTZ
    )
    """,
    "CREATE INDEX ix_planning_outbox_pendientes ON planning.outbox (secuencia) WHERE despachado_en IS NULL",
]


def upgrade() -> None:
    for sentencia in SENTENCIAS:
        op.execute(sentencia)


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS planning CASCADE")
