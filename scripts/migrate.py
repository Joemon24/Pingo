"""Apply ordered SQL migrations once, recording their checksums in PostgreSQL."""
import hashlib
from pathlib import Path

from app import db


def main() -> None:
    paths = sorted((Path(__file__).resolve().parents[1] / "supabase/migrations").glob("*.sql"))
    if not paths:
        raise RuntimeError("No migration files found")
    with db.connect() as conn, conn.transaction():
        # Serialize concurrent migration runners for this application/database.
        conn.execute("SELECT pg_advisory_xact_lock(7064641)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(name text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        applied = {row["name"]: row["sha256"] for row in conn.execute(
            "SELECT name, sha256 FROM schema_migrations"
        ).fetchall()}
        for path in paths:
            sql = path.read_bytes()
            checksum = hashlib.sha256(sql).hexdigest()
            if path.name in applied:
                if applied[path.name] != checksum:
                    raise RuntimeError(f"Previously applied migration changed: {path.name}")
                continue
            conn.execute(sql.decode("utf-8"))
            conn.execute("INSERT INTO schema_migrations (name, sha256) VALUES (%s, %s)",
                         (path.name, checksum))
            print(f"Applied {path.name}")
    print("Migrations complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Driver exceptions may contain connection details. Do not print them.
        raise SystemExit(f"Migration failed ({type(exc).__name__}); check database configuration and migration history.") from None
