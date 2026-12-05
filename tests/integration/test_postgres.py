from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
import time

from fastapi.testclient import TestClient
import psycopg
import pytest

from scripts import migrate, seed_knowledge_base

pytestmark = pytest.mark.postgres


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
