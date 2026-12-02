# AGENTS.md

Template para gerar CLIs Fern a partir de `openapi.json`.

## Regras

- Sem `package.json`, sem `bin/`, sem `.gitignore.template`.
- Skills.sh é dependência externa. Primeira ação em máquina nova: `npx --yes skills add ./skills -a opencode -y`.
- Node >= 22.20 é necessário para `npx skills`.
- `openapi.json` fica na raiz. `OPENAPI_PATH` sobrescreve o caminho.
- Nunca colocar segredos em `fern/`, README, AGENTS.md ou skills. Segredos só em `.env`.
- `.env` é ignorado. `.env.example` é gerado por `scripts/prepare.py`.
- Env vars primeiro. Flags só para overrides pontuais.
- Não editar arquivos gerados: `Cargo.toml`, `Cargo.lock`, `cli/`, `src/`, `dist-workspace.toml`, `reference.md`, `README.md` após geração.
- `README.md` do template é substituído pelo README gerado. `AGENTS.md` e skills sobrevivem.
- Gerar sempre via `cli-stage/`; nunca apontar output direto para a raiz.

## Fluxo padrão

```bash
npx --yes skills add ./skills -a opencode -y
cp .env.example .env
cp openapi.example.json openapi.json
```

Editar `.env`, depois:

```bash
docker compose run --rm prepare
docker compose run --rm fern check
docker compose run --rm fern generate --group cli --local --force
docker compose --profile generate run --rm fern-install
docker compose --profile build run --rm cli-build
```

Smoke:

```bash
./target/release/$CLI_NAME --help
./target/release/$CLI_NAME --schema
./target/release/$CLI_NAME auth status
```

## Env vars principais

```dotenv
CLI_NAME=
DISPLAY_NAME=
FERN_ORGANIZATION=fern-cli-generator
FERN_CLI_VERSION=5.235.1
CLI_GENERATOR_VERSION=0.66.2
OPENAPI_PATH=openapi.json
AUTH_MODE=auto
```

`AUTH_MODE`: `auto`, `none`, `bearer`, `basic`, `api-key`, `oauth`.

`CLI_NAME` controla binary, crate e prefixo de env vars. Se vazio, vem de `info.title`.

## Autenticação

Auto-detect lê `components.securitySchemes`. Override com `AUTH_MODE`.

Bearer:

```dotenv
AUTH_MODE=bearer
EXAMPLE_API_TOKEN=
```

Basic:

```dotenv
AUTH_MODE=basic
EXAMPLE_API_USERNAME=
EXAMPLE_API_PASSWORD=
```

API key:

```dotenv
AUTH_MODE=api-key
API_KEY_HEADER=X-API-Key
EXAMPLE_API_API_KEY=
```

OAuth client credentials:

```dotenv
AUTH_MODE=oauth
OAUTH_TOKEN_ENDPOINT=POST /oauth/token
EXAMPLE_API_CLIENT_ID=
EXAMPLE_API_CLIENT_SECRET=
```

Login custom que retorna JWT Bearer:

```dotenv
AUTH_MODE=bearer
LOGIN_PATH=/login
LOGIN_METHOD=post
LOGIN_COMMAND=login token
LOGIN_USER_FLAG=--username
LOGIN_PASSWORD_FLAG=--password
TOKEN_JSON_PATH=access_token
EXAMPLE_API_USERNAME=
EXAMPLE_API_PASSWORD=
EXAMPLE_API_TOKEN=
```

Obter token e executar:

```bash
set -a; . ./.env; set +a

TOKEN=$(
  ./target/release/$CLI_NAME $LOGIN_COMMAND \
    $LOGIN_USER_FLAG "$EXAMPLE_API_USERNAME" \
    $LOGIN_PASSWORD_FLAG "$EXAMPLE_API_PASSWORD" \
    $LOGIN_EXTRA_ARGS --format json \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["'$TOKEN_JSON_PATH'"])'
)

export EXAMPLE_API_TOKEN="$TOKEN"
./target/release/$CLI_NAME <grupo> <comando> --format json
```

## Arquivos template-owned

- `AGENTS.md`
- `README.md` até a primeira geração
- `docker-compose.yml`
- `.env.example`
- `.gitignore`
- `fern/`
- `scripts/`
- `skills/`
- `skills-lock.json`
- `openapi.example.json`

## Arquivos gerados

- `Cargo.toml`
- `Cargo.lock`
- `cli/`
- `src/`
- `dist-workspace.toml`
- `reference.md`
- `README.md` após geração
- `target/`

## Ajustes no spec

Preferir overlay em `fern/cli-overlay.yaml` ou editar `openapi.json` antes de `prepare`.

Use:

- `x-fern-sdk-group-name`
- `x-fern-sdk-method-name`
- `x-fern-ignore`
- `x-fern-pagination`
- `security: []` em login
- remover `servers` com `url: ''`

Não criar grupo `auth`; é built-in.

## Troubleshooting

- `git rm -rf .` ou EBUSY: output foi direto na raiz; usar `cli-stage/`.
- `Cannot connect to Docker daemon`: socket não montado.
- `Container runtime 'docker' is not found`: montar `/usr/bin/docker`.
- `git init ENOENT`: serviço `fern` precisa de imagem com git (`node:22-bookworm`).
- `libssl.so.3 missing`: build/runtime precisam de `rust:1-bookworm`.
- `TMPDIR` dentro do workspace gera recursão; usar `/tmp/opencode/fern-cli-generator-tmp`.
- `docker compose run ... cli --help` com `--` quebra; chamar sem `--`.
- `operationId` ausente é aceito; Fern deriva nomes de tags/path.
