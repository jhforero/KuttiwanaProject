"""Esquemas iniciales: Proveedores y Catálogo (escritura, outbox y modelo de lectura).

Un esquema por módulo, sin claves foráneas entre esquemas (ADR-0012).

Revision ID: 0001
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _sql(bloque: str) -> None:
    """asyncpg no acepta varias sentencias en una: se ejecutan una por una."""
    for sentencia in bloque.split(";"):
        if sentencia.strip():
            op.execute(sentencia)


def _outbox(esquema: str) -> str:
    return f"""
    CREATE TABLE {esquema}.outbox (
        secuencia      BIGSERIAL PRIMARY KEY,
        id             UUID NOT NULL UNIQUE,
        tipo           TEXT NOT NULL,
        datos          JSONB NOT NULL,
        ocurrido_en    TIMESTAMPTZ NOT NULL,
        despachado_en  TIMESTAMPTZ
    );
    CREATE INDEX ix_{esquema}_outbox_pendientes ON {esquema}.outbox (secuencia) WHERE despachado_en IS NULL;
    """


def _procesados(esquema: str) -> str:
    return f"""
    CREATE TABLE {esquema}.eventos_procesados (
        evento_id     UUID NOT NULL,
        consumidor    TEXT NOT NULL,
        procesado_en  TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY (evento_id, consumidor)
    );
    """


def upgrade() -> None:
    # ---------------------------------------------------------------- Proveedores
    _sql("CREATE SCHEMA IF NOT EXISTS providers")
    _sql(
        """
        CREATE TABLE providers.proveedores (
            id              TEXT PRIMARY KEY,
            rol             TEXT NOT NULL,
            nombre          TEXT NOT NULL,
            tipo_persona    TEXT NOT NULL,
            rnt             TEXT NOT NULL,
            estado          TEXT NOT NULL,
            documentos      JSONB NOT NULL,
            motivo          TEXT,
            version         INTEGER NOT NULL,
            creado_en       TIMESTAMPTZ NOT NULL DEFAULT now(),
            actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    _sql(_outbox("providers"))

    # ---------------------------------------------------------------- Catálogo: escritura
    _sql("CREATE SCHEMA IF NOT EXISTS catalog")
    _sql(
        """
        CREATE TABLE catalog.proveedores_habilitados (
            proveedor_id    TEXT PRIMARY KEY,
            nombre          TEXT NOT NULL,
            rnt             TEXT NOT NULL,
            habilitado      BOOLEAN NOT NULL,
            actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    _sql(
        """
        CREATE TABLE catalog.temporadas (
            id              TEXT PRIMARY KEY,
            nombre          TEXT NOT NULL,
            rangos          JSONB NOT NULL,
            es_por_defecto  BOOLEAN NOT NULL DEFAULT false
        )
        """
    )
    _sql(
        """
        CREATE TABLE catalog.servicios (
            id              TEXT PRIMARY KEY,
            proveedor_id    TEXT NOT NULL,
            categoria       TEXT NOT NULL,
            estado          TEXT NOT NULL,
            datos           JSONB NOT NULL,
            version         INTEGER NOT NULL,
            creado_en       TIMESTAMPTZ NOT NULL DEFAULT now(),
            actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_servicios_proveedor ON catalog.servicios (proveedor_id);
        """
    )
    _sql(
        """
        CREATE TABLE catalog.calendario (
            servicio_id  TEXT NOT NULL,
            fecha        DATE NOT NULL,
            hora         TEXT NOT NULL DEFAULT '',
            disponible   BOOLEAN,
            cupos        INTEGER,
            PRIMARY KEY (servicio_id, fecha, hora)
        )
        """
    )
    _sql(_outbox("catalog"))
    _sql(_procesados("catalog"))

    # ---------------------------------------------------------------- Catálogo: modelo de lectura (ADR-0017)
    _sql(
        """
        CREATE TABLE catalog.lectura_ficha_servicio (
            servicio_id     TEXT PRIMARY KEY,
            proveedor_id    TEXT NOT NULL,
            categoria       TEXT NOT NULL,
            zona            TEXT NOT NULL,
            capacidad       INTEGER NOT NULL,
            visible         BOOLEAN NOT NULL,
            ficha           JSONB NOT NULL,
            actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_ficha_busqueda ON catalog.lectura_ficha_servicio (categoria, visible, capacidad);
        CREATE INDEX ix_ficha_etiquetas ON catalog.lectura_ficha_servicio USING gin ((ficha -> 'etiquetas'));
        """
    )
    _sql(
        """
        CREATE TABLE catalog.lectura_disponibilidad (
            servicio_id  TEXT NOT NULL,
            fecha        DATE NOT NULL,
            hora         TEXT NOT NULL DEFAULT '',
            temporada    TEXT NOT NULL,
            disponible   BOOLEAN NOT NULL,
            cupos        INTEGER,
            PRIMARY KEY (servicio_id, fecha, hora)
        );
        CREATE INDEX ix_lectura_disp_fecha ON catalog.lectura_disponibilidad (fecha, servicio_id);
        """
    )


def downgrade() -> None:
    _sql("DROP SCHEMA IF EXISTS catalog CASCADE")
    _sql("DROP SCHEMA IF EXISTS providers CASCADE")
