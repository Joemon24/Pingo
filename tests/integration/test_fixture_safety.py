import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("fixture_safety", Path(__file__).with_name("conftest.py"))
guards = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guards)


@pytest.mark.parametrize("url", [
    "postgresql://localhost/production", "postgresql://127.0.0.1/production",
    "postgresql://db.example.invalid/pingo_test", "postgresql://127.0.0.1/case_unknown",
    "postgresql://127.0.0.1/pingo_test?host=production.example.invalid",
    "postgresql://127.0.0.1/pingo_test?dbname=production",
])
def test_fixture_refuses_non_test_database(url):
    with pytest.raises(ValueError, match="Refusing"):
        guards.guard_test_database(url)


def test_service_id_must_be_a_real_docker_id(monkeypatch):
    def forbidden(*_args):
        pytest.fail("Docker must not be called for an invalid identifier")
    monkeypatch.setattr(guards, "docker", forbidden)
    with pytest.raises(ValueError, match="container ID"):
        guards.service_database_url("production")


@pytest.mark.parametrize("label,tmpfs,running,port", [
    ("other", '{"/var/lib/postgresql/data":"rw"}', "true", "127.0.0.1:5432"),
    ("ci-postgres", "{}", "true", "127.0.0.1:5432"),
    ("ci-postgres", '{"/var/lib/postgresql/data":"rw"}', "false", "127.0.0.1:5432"),
    ("ci-postgres", '{"/var/lib/postgresql/data":"rw"}', "true", "0.0.0.0:5432"),
    ("ci-postgres", '{"/var/lib/postgresql/data":"rw"}', "true", "127.0.0.1:99999"),
])
def test_service_requires_disposable_storage_and_loopback(monkeypatch, label, tmpfs, running, port):
    values = iter([label, tmpfs, running, port])
    monkeypatch.setattr(guards, "docker", lambda *_args: next(values))
    with pytest.raises(ValueError):
        guards.service_database_url("a" * 64)


def test_service_url_is_fixed_to_test_database(monkeypatch):
    values = iter(["ci-postgres", '{"/var/lib/postgresql/data":"rw"}', "true", "127.0.0.1:15432"])
    monkeypatch.setattr(guards, "docker", lambda *_args: next(values))
    url = guards.service_database_url("a" * 64)
    assert url == "postgresql://postgres@127.0.0.1:15432/pingo_ci_test"
    guards.guard_test_database(url)
