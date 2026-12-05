import hashlib
import io
from pathlib import Path
import re
import tarfile

import pytest
import yaml

from scripts import ci_tools, package_privacy

ROOT = Path(__file__).resolve().parents[1]
# BaseLoader keeps GitHub's `on` key as a string (rather than YAML 1.1 boolean).
WORKFLOW = yaml.load((ROOT / ".github/workflows/checks.yml").read_text(), Loader=yaml.BaseLoader)
CONFIG = {"repository": "Joemon24/Pingo", "owner_type": "User", "token": "test-fixture"}


def response(status, visibility=None):
    return lambda *_args, **_kwargs: (status, {"visibility": visibility})


def test_only_branch_restricted_publish_gets_package_write():
    assert WORKFLOW["permissions"] == {"contents": "read"}
    assert "pull_request_target" not in WORKFLOW["on"]
    assert WORKFLOW["jobs"]["publish"]["permissions"] == {"contents": "read", "packages": "write"}
    for name, job in WORKFLOW["jobs"].items():
        if name != "publish":
            assert "permissions" not in job
        for step in job["steps"]:
            if "uses" in step:
                assert re.search(r"@[0-9a-f]{40}$", step["uses"])
    assert " ".join(WORKFLOW["jobs"]["publish"]["if"].split()) == (
        "github.event_name == 'push' && github.repository == 'Joemon24/Pingo' && "
        "(github.ref == 'refs/heads/deployment' || github.ref == 'refs/heads/main')"
    )


def test_history_and_tests_gate_same_archive_through_scan_and_publish():
    jobs = WORKFLOW["jobs"]
    assert jobs["build"]["needs"] == ["test", "gitleaks"]
    assert jobs["scan"]["needs"] == "build"
    assert jobs["publish"]["needs"] == ["build", "scan"]
    for name in ("scan", "publish"):
        download = next(step for step in jobs[name]["steps"] if step.get("uses", "").startswith("actions/download-artifact@"))
        assert download["with"]["artifact-ids"] == "${{ needs.build.outputs.artifact-id }}"
    commands = "\n".join(step.get("run", "") for step in jobs["publish"]["steps"])
    assert not re.search(r"docker\s+(?:build|buildx)", commands)
    assert 'docker push "$target"' in commands
    assert ":latest" not in commands


def test_service_matches_disposable_fixture_contract():
    postgres = WORKFLOW["jobs"]["test"]["services"]["postgres"]
    assert postgres["env"]["POSTGRES_DB"] == "pingo_ci_test"
    assert postgres["ports"] == ["127.0.0.1:5432:5432"]
    assert "--label pingo.test=ci-postgres" in postgres["options"]
    assert "--tmpfs /var/lib/postgresql/data:rw" in postgres["options"]
    assert re.search(r"@sha256:[0-9a-f]{64}$", postgres["image"])


def test_image_inputs_pinned_and_full_report_precedes_gate():
    for line in (ROOT / "Dockerfile").read_text().splitlines():
        if line.startswith(("FROM ", "COPY --from=ghcr")):
            assert re.search(r"@sha256:[0-9a-f]{64}", line)
    scans = [step for step in WORKFLOW["jobs"]["scan"]["steps"] if 'trivy" image' in step.get("run", "")]
    assert len(scans) == 2
    assert "--ignore-unfixed" not in scans[0]["run"]
    assert "--severity HIGH,CRITICAL" in scans[1]["run"]
    assert "--exit-code 1" in scans[1]["run"]


def test_private_package_passes_both_checks():
    for stage in ("before", "after"):
        package_privacy.check_privacy(**CONFIG, stage=stage, request=response(200, "private"))


def test_public_or_internal_package_is_refused():
    for visibility in ("public", "internal"):
        with pytest.raises(ValueError, match="not private"):
            package_privacy.check_privacy(**CONFIG, stage="before", request=response(200, visibility))


def test_404_allowed_only_before_first_publish():
    package_privacy.check_privacy(**CONFIG, stage="before", request=response(404))
    with pytest.raises(ValueError, match="unavailable"):
        package_privacy.check_privacy(**CONFIG, stage="after", request=response(404))


def test_api_errors_and_missing_visibility_fail_closed():
    for status in (401, 403, 500):
        with pytest.raises(ValueError, match="unavailable"):
            package_privacy.check_privacy(**CONFIG, stage="before", request=response(status))
    with pytest.raises(ValueError, match="not private"):
        package_privacy.check_privacy(**CONFIG, stage="before", request=response(200))


def test_token_stays_in_header_and_redirects_are_refused():
    def request(url, headers, timeout):
        assert url == "https://api.github.com/users/joemon24/packages/container/pingo"
        assert headers["Authorization"] == "Bearer test-fixture"
        assert timeout == 15
        return 200, {"visibility": "private"}
    package_privacy.check_privacy(**CONFIG, stage="before", request=request)
    redirect = package_privacy.NoRedirect()
    assert redirect.redirect_request(None, None, 302, "redirect", {}, "https://elsewhere.invalid") is None


def scanner_fixture(monkeypatch, *, regular=True):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        info = tarfile.TarInfo("gitleaks")
        info.size = 4 if regular else 0
        if not regular:
            info.type = tarfile.SYMTYPE
            info.linkname = "../elsewhere"
        archive.addfile(info, io.BytesIO(b"test") if regular else None)
    payload = data.getvalue()
    tool = {"repo": "gitleaks/gitleaks", "version": "8.30.1",
            "archives": {"test": ("test.tar.gz", hashlib.sha256(payload).hexdigest())}}
    monkeypatch.setattr(ci_tools, "TOOLS", {"gitleaks": tool})
    monkeypatch.setattr(ci_tools, "platform_name", lambda: "test")
    monkeypatch.setattr(ci_tools, "urlopen", lambda *_args, **_kwargs: io.BytesIO(payload))
    return tool


def test_scanner_checksum_is_checked_before_writing(monkeypatch, tmp_path):
    tool = scanner_fixture(monkeypatch)
    tool["archives"]["test"] = ("test.tar.gz", "0" * 64)
    with pytest.raises(ValueError, match="checksum mismatch"):
        ci_tools.install("gitleaks", tmp_path)
    assert not list(tmp_path.iterdir())


def test_scanner_extracts_only_expected_binary(monkeypatch, tmp_path):
    scanner_fixture(monkeypatch)
    ci_tools.install("gitleaks", tmp_path)
    assert (tmp_path / "gitleaks").read_bytes() == b"test"
    assert (tmp_path / "gitleaks").stat().st_mode & 0o111
    assert len(list(tmp_path.iterdir())) == 1


def test_scanner_rejects_links(monkeypatch, tmp_path):
    scanner_fixture(monkeypatch, regular=False)
    with pytest.raises(ValueError, match="regular file"):
        ci_tools.install("gitleaks", tmp_path)


def test_no_extra_language_toolchain_in_workflow():
    content = (ROOT / ".github/workflows/checks.yml").read_text()
    assert not re.search(r"setup-bun|\bbun\b|\.ts\b", content)
