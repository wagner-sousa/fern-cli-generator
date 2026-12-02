---
name: fern-cli-generator
description: >-
  Use the fern-cli-generator template to generate a Fern CLI in the project
  root from openapi.json, configure env-based auth, run prepare/check/generate/install/build,
  and troubleshoot Docker local generation. Triggers include fern-cli-generator,
  generate CLI from openapi.json, Docker Fern CLI template, or regenerate this template.
---

# fern-cli-generator

Template-owned instructions for generating a Fern CLI from `openapi.json`.

## First setup

```bash
npx --yes skills add ./skills -a opencode -y
cp .env.example .env
cp openapi.example.json openapi.json
```

Node >= 22.20 is required by the skills CLI. No `package.json` and no `bin/` scripts exist in this template.

## Generation

```bash
docker compose run --rm prepare
docker compose run --rm fern check
docker compose run --rm fern generate --group cli --local --force
docker compose --profile generate run --rm fern-install
docker compose --profile build run --rm cli-build
```

`prepare.py` derives `CLI_NAME` from `CLI_NAME` or `info.title`, writes `fern/fern.config.json`, `fern/generators.yml`, `fern/cli-overlay.yaml`, and refreshes `.env.example`.

## Auth contract

`AUTH_MODE=auto` detects bearer, basic, apiKey, and oauth2 security schemes. Explicit values override detection: `none`, `bearer`, `basic`, `api-key`, `oauth`.

Never put secrets in configs. Use env vars only.

Custom JWT login:

```dotenv
AUTH_MODE=bearer
LOGIN_PATH=/login
LOGIN_METHOD=post
LOGIN_COMMAND=login token
LOGIN_USER_FLAG=--username
LOGIN_PASSWORD_FLAG=--password
TOKEN_JSON_PATH=access_token
```

Then call `login token`, extract `TOKEN_JSON_PATH`, and export the bearer token env var before API commands.

## Output ownership

Generated: `Cargo.toml`, `Cargo.lock`, `cli/`, `src/`, `dist-workspace.toml`, `reference.md`, `README.md` after generation, `target/`.

Template-owned: `AGENTS.md`, `docker-compose.yml`, `.env.example`, `.gitignore`, `fern/`, `scripts/`, `skills/`, `skills-lock.json`, `openapi.example.json`.

`fern-install` copies `cli-stage/` to root, excludes `.git` and `.gitignore`, preserves root configs, and removes staging.

## Hard-won constraints

- Never set generator output to root directly; root is a mounted directory and Fern fails with EBUSY.
- Generate into `cli-stage/` and install with `fern-install`.
- Keep official `fernapi/fern-cli-generator`; a custom generator image with `git` cleans its output.
- `fern` service uses `node:22-bookworm` because Fern runs `git init` in the CLI container.
- `cli-build` and `cli` use `rust:1-bookworm`; slim images miss OpenSSL libraries.
- `TMPDIR` must be outside the workspace to avoid recursive copies.
- Docker CLI must be visible at `/usr/bin/docker` inside the Fern container.
- `docker compose run ... cli --help` must not include an extra `--`.

## Validation

```bash
./target/release/$CLI_NAME --help
./target/release/$CLI_NAME --schema
./target/release/$CLI_NAME auth status
./target/release/$CLI_NAME <grupo> <comando> --dry-run --format json
```
