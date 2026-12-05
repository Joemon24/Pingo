from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
import time

from fastapi.testclient import TestClient
import psycopg
from psycopg import sql
import pytest
from uuid import uuid4

from scripts import migrate, seed_knowledge_base

pytestmark = pytest.mark.postgres


def test_heartbeat_rls_preserves_runtime_owner_access_and_denies_non_owner(database, monkeypatch):
    """Match Compose's table-owner runtime pattern without relying on superuser bypass."""
    owner = "heartbeat_owner_" + uuid4().hex
    peer = "heartbeat_peer_" + uuid4().hex
    original_connect = database.connect
    with original_connect() as admin:
        original_owner = admin.execute("SELECT pg_get_userbyid(relowner) AS owner FROM pg_class "
                                       "WHERE oid='poller_state'::regclass").fetchone()["owner"]
        created = []
        try:
            for role in (owner, peer):
                admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(sql.Identifier(role)))
                created.append(role)
            admin.execute(sql.SQL("ALTER TABLE poller_state OWNER TO {}").format(sql.Identifier(owner)))
            admin.execute(sql.SQL("GRANT SELECT,INSERT,UPDATE ON poller_state TO {}").format(sql.Identifier(peer)))

            def runtime_connect():
                conn = original_connect()
                conn.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(owner)))
                return conn

            monkeypatch.setattr(database, "connect", runtime_connect)
            with database.connect() as runtime:
                flags = runtime.execute("SELECT current_user AS role,rolsuper,rolbypassrls FROM pg_roles "
                                        "WHERE rolname=current_user").fetchone()
                assert flags == {"role": owner, "rolsuper": False, "rolbypassrls": False}
                security = runtime.execute("SELECT relrowsecurity,relforcerowsecurity FROM pg_class "
                                           "WHERE oid='poller_state'::regclass").fetchone()
                assert security == {"relrowsecurity": True, "relforcerowsecurity": False}
            database.record_poll_success()  # INSERT through the actual application helper.
            with database.connect() as runtime:
                first = runtime.execute("SELECT last_success FROM poller_state WHERE id=1").fetchone()["last_success"]
            time.sleep(0.02)
            database.record_poll_success()  # ON CONFLICT UPDATE as the same runtime role.
            with database.connect() as runtime:
                assert runtime.execute("SELECT last_success FROM poller_state WHERE id=1").fetchone()["last_success"] > first
            with original_connect() as outsider:
                outsider.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(peer)))
                assert outsider.execute("SELECT * FROM poller_state").fetchall() == []
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    outsider.execute("INSERT INTO poller_state(id,last_success) VALUES(1,clock_timestamp()) "
                                     "ON CONFLICT(id) DO UPDATE SET last_success=excluded.last_success")
        finally:
            admin.execute(sql.SQL("ALTER TABLE poller_state OWNER TO {}").format(sql.Identifier(original_owner)))
            if peer in created:
                admin.execute(sql.SQL("REVOKE ALL ON poller_state FROM {}").format(sql.Identifier(peer)))
            for role in reversed(created):
                admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))


def test_poll_success_is_persisted_and_visible_across_connections(database, monkeypatch):
    from app import telemetry
    monkeypatch.setattr(type(database.settings), "validate_runtime", lambda self: None)
    seed_knowledge_base.main()
    assert database.observation_snapshot()[:2] == (1, 0.0)
    telemetry.poll_completed({"found": 0, "failed": 0}, time.perf_counter())
    first = database.observation_snapshot()[1]
    assert time.time() - 5 < first <= time.time()
    time.sleep(0.02)
    telemetry.poll_completed({"found": 0, "failed": 0}, time.perf_counter())
    second = database.observation_snapshot()[1]
    assert second > first
    telemetry.poll_completed({"found": 1, "failed": 1}, time.perf_counter())
    assert database.observation_snapshot()[1] == second


def test_all_migrations_are_recorded_and_rerun_is_noop(database):
    with database.connect() as conn:
        before = conn.execute("SELECT name,sha256,applied_at FROM schema_migrations ORDER BY name").fetchall()
    paths = sorted((Path(migrate.__file__).resolve().parents[1] / "supabase/migrations").glob("*.sql"))
    assert [row["name"] for row in before] == [path.name for path in paths]
    migrate.main()
    with database.connect() as conn:
        assert conn.execute("SELECT name,sha256,applied_at FROM schema_migrations ORDER BY name").fetchall() == before


def test_concurrent_claim_has_exactly_one_owner(database):
    barrier = Barrier(8)

    def claim():
        barrier.wait(timeout=5)
        return database.start_event("simultaneous-message", max_attempts=3)

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(claim) for _ in range(8)]
        results = [future.result(timeout=15) for future in futures]
    owners = [result for result in results if result is not None]
    assert len(owners) == 1
    assert owners[0]["attempts"] == 1
    assert database.get_event("simultaneous-message")["attempts"] == 1


def test_stale_lease_is_reclaimed_and_old_owner_cannot_finish(database):
    first = database.start_event("stale-message", 3)
    assert database.start_event("stale-message", 3) is None
    with database.connect() as conn:
        conn.execute("UPDATE events SET available_at=now()-interval '1 second' WHERE id=%s", (first["id"],))
    second = database.start_event("stale-message", 3)
    assert second == {"id": first["id"], "attempts": 2}
    assert database.finish_event(first["id"], 1, "skipped", {}) is False
    assert database.finish_event(second["id"], 2, "skipped", {}) is True


def test_exhausted_stale_lease_is_not_reclaimed(database):
    event = database.start_event("exhausted-message", 3)
    with database.connect() as conn:
        conn.execute("UPDATE events SET attempts=3,available_at=now()-interval '1 second' WHERE id=%s", (event["id"],))
    assert database.start_event("exhausted-message", 3) is None
    assert database.get_event("exhausted-message")["status"] == "failed"


def test_session_timeouts_cancel_queries_and_lock_waits(database):
    with database.connect() as holder, database.connect() as contender:
        assert holder.execute("SHOW statement_timeout").fetchone()["statement_timeout"] == "10s"
        assert holder.execute("SHOW lock_timeout").fetchone()["lock_timeout"] == "2s"
        with holder.transaction():
            holder.execute("LOCK TABLE events IN ACCESS EXCLUSIVE MODE")
            started = time.monotonic()
            with pytest.raises(psycopg.errors.LockNotAvailable):
                contender.execute("SELECT count(*) FROM events")
            assert 1 <= time.monotonic() - started < 8
        started = time.monotonic()
        with pytest.raises(psycopg.errors.QueryCanceled):
            contender.execute("SELECT pg_sleep(11)")
        assert 8 <= time.monotonic() - started < 15
        assert contender.execute("SELECT 1 AS ok").fetchone()["ok"] == 1


def test_seed_preserves_edits_unless_overwrite_requested(database):
    seed_knowledge_base.main()
    with database.connect() as conn:
        article = conn.execute("SELECT id,content FROM knowledge_base ORDER BY id LIMIT 1").fetchone()
        assert conn.execute("SELECT count(*) AS n FROM knowledge_base").fetchone()["n"] == 32
        conn.execute("UPDATE knowledge_base SET content='Maintained test article' WHERE id=%s", (article["id"],))
    seed_knowledge_base.main()
    with database.connect() as conn:
        assert conn.execute("SELECT content FROM knowledge_base WHERE id=%s", (article["id"],)).fetchone()["content"] == "Maintained test article"
    seed_knowledge_base.main(overwrite=True)
    with database.connect() as conn:
        assert conn.execute("SELECT content FROM knowledge_base WHERE id=%s", (article["id"],)).fetchone()["content"] == article["content"]


def test_readiness_uses_real_schema_and_seed_data(database, monkeypatch):
    from app import main

    seed_knowledge_base.main()
    for key in ("google_client_id", "google_client_secret", "google_refresh_token", "dashboard_password"):
        monkeypatch.setattr(main.settings, key, "test")
    with TestClient(main.app) as client:
        assert client.get("/ready").status_code == 200
        assert client.get("/").status_code == 401
        monkeypatch.setattr(main.settings, "dry_run", False)
        assert client.get("/ready").status_code == 503
        monkeypatch.setattr(main.settings, "dry_run", True)
        with database.connect() as conn:
            conn.execute("DELETE FROM knowledge_base")
        assert client.get("/ready").status_code == 503
        assert client.get("/live").status_code == 200
