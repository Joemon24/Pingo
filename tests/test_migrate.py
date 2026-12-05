import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from scripts import migrate


@pytest.fixture
def migration_database(monkeypatch):
    connect = MagicMock()
    conn = connect.return_value.__enter__.return_value
    conn.execute.return_value.fetchall.return_value = []
    monkeypatch.setattr(migrate.db, "connect", connect)
    return conn


def statements(conn):
    return [call.args[0] for call in conn.execute.call_args_list]


def test_migrations_apply_in_order_inside_one_locked_transaction(migration_database):
    conn = migration_database
    migrate.main()
    paths = sorted((Path(migrate.__file__).resolve().parents[1] / "supabase/migrations").glob("*.sql"))
    sql = statements(conn)
    assert "pg_advisory_xact_lock" in sql[0]
    inserts = [call.args[1] for call in conn.execute.call_args_list
               if call.args[0].startswith("INSERT INTO schema_migrations")]
    assert [row[0] for row in inserts] == [path.name for path in paths]
    assert [row[1] for row in inserts] == [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
    conn.transaction.assert_called_once_with()


def test_rerun_does_not_reapply_recorded_sql(migration_database):
    conn = migration_database
    paths = sorted((Path(migrate.__file__).resolve().parents[1] / "supabase/migrations").glob("*.sql"))
    conn.execute.return_value.fetchall.return_value = [
        {"name": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in paths
    ]
    migrate.main()
    assert len(statements(conn)) == 3  # Lock, history table, history read only.


def test_changed_applied_sql_aborts_transaction(migration_database):
    conn = migration_database
    path = sorted((Path(migrate.__file__).resolve().parents[1] / "supabase/migrations").glob("*.sql"))[0]
    conn.execute.return_value.fetchall.return_value = [{"name": path.name, "sha256": "different"}]
    with pytest.raises(RuntimeError, match="Previously applied migration changed"):
        migrate.main()
    assert conn.transaction.return_value.__exit__.call_args.args[0] is RuntimeError
    assert not any(sql.startswith("INSERT INTO") for sql in statements(conn))
