# syntax=docker/dockerfile:1

FROM node:24-trixie-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

FROM rust:1.100-slim-trixie AS rust

FROM ghcr.io/astral-sh/uv:0.11-python3.13-trixie-slim AS server
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
COPY --from=rust /usr/local/rustup /usr/local/rustup
COPY --from=rust /usr/local/cargo /usr/local/cargo
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo PATH=/usr/local/cargo/bin:$PATH
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
WORKDIR /app
COPY .cargo .cargo
COPY Cargo.toml Cargo.lock pyproject.toml uv.lock ./
COPY crates crates
COPY packages packages
# The caches make later builds compile only what changed.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/app/target \
    uv sync --frozen --no-dev --package splendor-server

FROM python:3.13-slim-trixie
RUN useradd --system --no-create-home splendor
# The server finds the models, the web app and its settings by their place in the repository.
WORKDIR /app
COPY --from=server /app/.venv .venv
COPY --from=server /app/packages packages
COPY models models
COPY --from=web /app/web/dist web/dist
# The library that runs the photo networks would otherwise report its use to Microsoft.
ENV ORT_DISABLE_TELEMETRY=1
ENV PATH=/app/.venv/bin:$PATH
USER splendor
EXPOSE 8000
CMD ["splendor", "--lan"]
