FROM ghcr.io/astral-sh/uv:0.10.6-python3.14-trixie-slim AS build
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
COPY pyproject.toml uv.lock ./
RUN uv sync --locked

FROM python:3.14-slim-trixie
RUN useradd --uid 10001 --create-home app && mkdir -p /app/.cache && chown app /app/.cache
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY app app
COPY data data
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
EXPOSE 8064
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8064/healthz', timeout=4)"]
CMD ["python", "-m", "app", "--host", "0.0.0.0"]
