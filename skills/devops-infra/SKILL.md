---
name: devops-infra
description: >-
  Build reproducible Docker multi-stage containers, production Docker Compose
  stacks, CI/CD pipelines, reverse proxy configs (Nginx/Caddy), Linux hardening,
  and zero-downtime deployment workflows with health checks and rollback safety.
triggers:
  - docker
  - dockerfile
  - compose
  - ci/cd
  - github actions
  - nginx
  - caddy
  - deploy
  - linux
  - infra
tools:
  - tools/project_scanner.py
  - memory:search_memory
priority: medium
---

# DevOps & Infrastructure Engineering

Treat infrastructure as reproducible, least-privilege, observable code. Every build must be deterministic and every deployment must have an explicit health gate and rollback path.

## 1. Container & Build Standards
- **Multi-Stage Builds**: Separate build-time toolchains from slim runtime images (`python:3.12-slim`, `node:22-alpine`, or distroless). Keep final images small and free of compilers/secrets. See [templates/Dockerfile.multi-stage](./templates/Dockerfile.multi-stage).
- **Non-Root User**: Always create and switch to an unprivileged `USER` in runtime containers.
- **Deterministic Dependencies & Caching**: Copy lockfiles (`package-lock.json`, `requirements.txt`, `uv.lock`) before application source to maximize layer caching; pin base image tags (avoid floating `:latest`).
- **Health Checks & Graceful Shutdown**: Define `HEALTHCHECK` and handle `SIGTERM` cleanly so in-flight HTTP requests drain before exit.

## 2. CI/CD & Zero-Downtime Deployment
- **Fast Fail Pipeline Order**: `lint & format` -> `typecheck` -> `unit tests` -> `security/secret scan` -> `build image` -> `integration/smoke check` -> `deploy`.
- **Zero-Downtime Rollout**: Wait for new container `/health/ready` to pass before shifting reverse-proxy traffic; retain the previous image tag for instant one-command rollback.
- **Reverse Proxy & TLS**: Terminate TLS (Caddy auto-HTTPS or Nginx + Certbot), enable HTTP/2 + gzip/brotli, set `X-Forwarded-For`/`X-Forwarded-Proto`, enforce `client_max_body_size` and upstream timeouts.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** run production containers as `root` or bake `.env` / API keys into Docker layers (`COPY . .` without a strict `.dockerignore`).
- **NEVER** expose internal database or Redis ports (`5432`, `6379`) on `0.0.0.0` in production Compose files—bind to internal Docker networks or `127.0.0.1`.
- **NEVER** deploy directly from unverified dirty working trees or skip health checks during rollout.

## 4. Memory Usage (`agent-brain`)
- Save proven Dockerfiles, Compose templates, Nginx/Caddy configs, and CI workflows in `workflow` or `architecture`.

## 5. Pre-Delivery Verification Checklist
- [ ] `.dockerignore` excludes `.git`, `.env`, `node_modules`, `.venv`, and local caches.
- [ ] Container runs as non-root with pinned base image and working `HEALTHCHECK`.
- [ ] Secrets injected at runtime via environment/secret mounts—zero secrets in image layers.
- [ ] CI pipeline and/or `docker compose config` validated cleanly.
