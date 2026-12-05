# Update both digests deliberately; see docs/ci.md.
FROM python:3.13.18-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.12.7@sha256:95f2aa1fe59274951cfe9b0cbc7972e879ff1004bc8945d130a32eb0dbd85945 /uv /uvx /bin/
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

FROM python:3.13.18-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS runtime
WORKDIR /app
# Patch distro libraries and remove unused package installers (including bundled wheels).
# The application runs from its locked virtualenv; it does not install at runtime.
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip
COPY --from=dependencies /app/.venv ./.venv
COPY app ./app
COPY scripts ./scripts
COPY knowledge_base ./knowledge_base
COPY evals ./evals
COPY prompts ./prompts
COPY supabase/migrations ./supabase/migrations
RUN useradd --create-home pingo && chown -R pingo:pingo /app
USER pingo
EXPOSE 8000
# Render supplies PORT. Disable access logs to keep OAuth callback queries out of logs.
CMD ["sh", "-c", "exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
