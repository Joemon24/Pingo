"""Own and remove one disposable PostgreSQL container; never use a supplied DB URL."""
import os
import secrets
import subprocess
import time
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest


def docker(*args, env=None):
    result = subprocess.run(["docker", *args], env=env, capture_output=True, text=True, timeout=60)
    if result.returncode:
        pytest.fail("Disposable PostgreSQL Docker command failed (output withheld to protect configuration)", pytrace=False)
    return result.stdout.strip()


@pytest.fixture(scope="session")
def postgres_server():
    if os.getenv("PINGO_POSTGRES_TESTS") != "1":
        pytest.skip("Set PINGO_POSTGRES_TESTS=1 to run disposable Docker PostgreSQL tests")
    name = "pingo-pgtest-" + uuid4().hex[:12]
    password = secrets.token_hex(24)
    try:
        # The value is passed through the child environment, never command arguments.
        docker("run", "--rm", "--pull=never", "-d", "--name", name,
               "--label", "pingo.test=postgres", "--memory", "256m",
               "--tmpfs", "/var/lib/postgresql/data:rw",
               "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_DB=pingo_test",
               "-p", "127.0.0.1::5432", "postgres:16-bookworm",
               env={**os.environ, "POSTGRES_PASSWORD": password})
        port = docker("port", name, "5432/tcp").rsplit(":", 1)[1]
        url = f"postgresql://postgres:{password}@127.0.0.1:{port}/pingo_test"
        for _ in range(60):
            try:
                with psycopg.connect(url, connect_timeout=1):
                    break
            except psycopg.Error:
                time.sleep(0.25)
        else:
            pytest.fail("Disposable PostgreSQL did not become ready", pytrace=False)
        yield url
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30)


@pytest.fixture
def database(postgres_server, monkeypatch):
    from app import db
    from scripts import migrate

    name = "case_" + uuid4().hex
    with psycopg.connect(postgres_server, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            url = postgres_server.rsplit("/", 1)[0] + "/" + name
            monkeypatch.setattr(db.settings, "database_url", url)
            migrate.main()
            yield db
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
