"""Fail closed before/after publishing; never print the token or API body."""
import argparse
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(url, headers, timeout):
    request = Request(url, headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            payload = response.read(1_048_577)
            if len(payload) > 1_048_576:
                raise ValueError("Package visibility response is too large")
            return response.status, json.loads(payload)
    except HTTPError as exc:
        return exc.code, {}
    except (URLError, TimeoutError, ValueError):
        raise ValueError("Package visibility check unavailable; publication is blocked.") from None


def check_privacy(repository, owner_type, token, stage, request=request_json):
    if stage not in {"before", "after"}:
        raise ValueError("Expected before or after")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or not token:
        raise ValueError("Missing package-check configuration")
    if owner_type not in {"User", "Organization"}:
        raise ValueError("Unsupported repository owner type")
    owner, name = repository.lower().split("/")
    scope = "orgs" if owner_type == "Organization" else "users"
    url = f"https://api.github.com/{scope}/{owner}/packages/container/{quote(name, safe='')}"
    status, data = request(url, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    }, timeout=15)
    if stage == "before" and status == 404:
        print("No accessible existing package; first publication uses GitHub private default.")
        return
    if not 200 <= status < 300:
        raise ValueError(f"Package visibility check unavailable ({status}); publication is blocked.")
    if not isinstance(data, dict) or data.get("visibility") != "private":
        raise ValueError("Package is not private; publication is blocked.")
    print(f"Package visibility {stage} publication: private.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("before", "after"))
    args = parser.parse_args()
    try:
        check_privacy(os.getenv("GITHUB_REPOSITORY", ""), os.getenv("REPOSITORY_OWNER_TYPE", ""),
                      os.getenv("GITHUB_TOKEN", ""), args.stage)
    except Exception:
        parser.exit(1, "Package visibility check failed; publication is blocked.\n")
