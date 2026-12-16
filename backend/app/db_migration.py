"""Create the relational schema and upgrade V1 events without rewriting their JSON."""

from sqlalchemy import inspect, text

from .extensions import db


def ensure_schema_migrated() -> None:
    """Run before serving requests. Any error rolls back the PostgreSQL transaction."""
    with db.engine.begin() as conn:
        postgres = conn.dialect.name == "postgresql"
        if postgres:
            # Gunicorn workers can start together. Only one may change the schema.
            conn.execute(text("SET LOCAL lock_timeout = '15s'"))
            conn.execute(text("SELECT pg_advisory_xact_lock(2101, 1)"))

        db.metadata.create_all(bind=conn)
        if not postgres:  # SQLite tests start with an empty database.
            return

        inspector = inspect(conn)
        columns = {c["name"] for c in inspector.get_columns("threat_events")}
        keys = inspector.get_foreign_keys("threat_events")
        for column, parent in (("model_run_id", "model_runs"), ("source_log_id", "network_logs")):
            # Names come only from the fixed pairs above. Old rows remain NULL.
            if column not in columns:
                conn.execute(text(f"ALTER TABLE threat_events ADD COLUMN {column} INTEGER"))

            existing = [fk for fk in keys if fk["constrained_columns"] == [column]]
            if not existing:
                conn.execute(text(
                    f"ALTER TABLE threat_events ADD FOREIGN KEY ({column}) "
                    f"REFERENCES {parent}(id) ON DELETE SET NULL"
                ))
            elif len(existing) != 1 or (
                existing[0]["referred_table"] != parent
                or existing[0]["referred_columns"] != ["id"]
                or existing[0]["options"].get("ondelete") != "SET NULL"
            ):
                raise RuntimeError(f"Unexpected foreign key on threat_events.{column}")

            conn.execute(text(
                f"CREATE INDEX IF NOT EXISTS ix_threat_events_{column} "
                f"ON threat_events ({column})"
            ))
