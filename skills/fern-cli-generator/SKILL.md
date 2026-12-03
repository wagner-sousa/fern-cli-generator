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

## Non-negotiable

- Never edit generated Rust: `src/`, `cli/`, `Cargo.toml`, `Cargo.lock`, `dist-workspace.toml`, `target/`, generated `README.md`, `reference.md`.
- Never preserve Rust patches with `.fernignore`.
- Never add a custom `LoginFlow` to generated `main.rs`.
- Change behavior only through `openapi.json`, `fern/cli-overlay.yaml`, `scripts/prepare.py`, `.env`, `docker-compose.yml`, `AGENTS.md`, or skills.
- For behavior Fern cannot express, use the Compose wrapper outside the binary or change the source config. Do not patch generated code.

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
TOKEN_ENV=EXAMPLE_API_TOKEN
LOGIN_USER_ENV=EXAMPLE_API_USERNAME
LOGIN_PASSWORD_ENV=EXAMPLE_API_PASSWORD
LOGIN_PATH=/login
LOGIN_METHOD=post
LOGIN_COMMAND=login token
LOGIN_USER_FLAG=--username
LOGIN_PASSWORD_FLAG=--password
LOGIN_EXTRA_ARGS=
TOKEN_JSON_PATH=access_token
```

`*_ENV` values are variable names, not secrets. The Compose `cli` wrapper logs in when the token env is empty, parses `TOKEN_JSON_PATH`, exports the token env, then execs the requested command. It passes `--username`/`--password` explicitly because `.env` does not bind spec parameters automatically.

Plain `auth login` does not work for `BearerAuth`: no OAuth/login flow is declared. `auth login --with-token` only stores an already-obtained token.

Fern config-only token fetching is not a substitute for this login shape: `get-token.endpoint: login.token` cannot resolve, `POST /login` fails generation, and OAuth client-credentials rejects `username`/`password` as `client-id`/`client-secret`.

## Base URL

The generated CLI ignores `*_BASE_URL` from its own `.env` loader for security. Compose `env_file` injects it as a real process env, so `docker compose run cli ...` works. On the host, export `*_BASE_URL` or pass `--base-url`.

## Output

No `--output` flag exists. Redirect stdout: `... --format json > file.json`. Use `--format raw` for exact response bytes, `--format jsonl` for one JSON value per line, `--format http` for status/headers/body. `--debug` goes to stderr; do not use it with secrets.

`--dry-run` validates locally and sends nothing.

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
- Custom header-based JWT login requires the Compose wrapper; Fern `get-token` config-only does not support it.
- Containers run as root; after generation, chown the workspace via a root container before cleanup/build.
- `docker compose run --rm -T cli ... --format json > file.json` exports stdout cleanly.

## Validation

```bash
./target/release/$CLI_NAME --help
./target/release/$CLI_NAME --schema
./target/release/$CLI_NAME auth status
./target/release/$CLI_NAME <grupo> <comando> --dry-run --format json
docker compose --profile run run --rm cli auth status
docker compose --profile run run --rm cli <grupo> <comando> --format json
```

## References

- https://schema.buildwithfern.dev/generators-yml.json
- https://buildwithfern.com/learn/cli-generator/get-started/authentication.md
- https://buildwithfern.com/learn/cli-generator/get-started/configuration.md
- https://buildwithfern.com/learn/cli-generator/get-started/custom-commands.md
- https://buildwithfern.com/learn/sdks/legacy/reference/generators-yml.md
- https://buildwithfern.com/learn/sdks/current/reference/sdk-config.md
- https://buildwithfern.com/learn/api-definitions/openapi/authentication.md
- https://buildwithfern.com/learn/sdks/current/deep-dives/dynamic-authentication.md
- https://buildwithfern.com/learn/sdks/legacy/deep-dives/global-headers.md
- https://buildwithfern.com/learn/llms.txt
- https://buildwithfern.com/learn/sdks/current/llms.txt

Avoid `/learn/api/fern-docs/ask` URLs with temporary tokens.
