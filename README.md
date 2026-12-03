# fern-cli-generator

Template para gerar uma CLI Fern na raiz do projeto a partir de um `openapi.json`.

Atenção: `README.md` é substituído pelo README gerado na primeira geração. `AGENTS.md` é a fonte canônica; instruções e regras ficam também nas skills locais.

Regra absoluta: nunca editar código Rust gerado (`src/`, `cli/`, `Cargo.toml`, `Cargo.lock`, `dist-workspace.toml`, `target/`, `reference.md`). Customizações vão em `openapi.json`, `fern/cli-overlay.yaml`, `scripts/prepare.py`, `.env` ou `docker-compose.yml`.

## Requisitos

- Docker
- Docker Compose
- Node >= 22.20 para `npx skills`

## Início

```bash
npx --yes skills add ./skills -a opencode -y
cp .env.example .env
cp openapi.example.json openapi.json
```

Edite `.env`, depois gere:

```bash
docker compose run --rm prepare
docker compose run --rm fern check
docker compose run --rm fern generate --group cli --local --force
docker compose --profile generate run --rm fern-install
docker compose --profile build run --rm cli-build
```

O binário fica em:

```bash
./target/release/$CLI_NAME
```

## Configuração

Tudo é controlado por `.env`:

```dotenv
CLI_NAME=
DISPLAY_NAME=
FERN_ORGANIZATION=fern-cli-generator
FERN_CLI_VERSION=5.235.1
CLI_GENERATOR_VERSION=0.66.2
OPENAPI_PATH=openapi.json
AUTH_MODE=auto
TOKEN_ENV=
LOGIN_USER_ENV=
LOGIN_PASSWORD_ENV=
```

`AUTH_MODE` aceita:

- `auto`
- `none`
- `bearer`
- `basic`
- `api-key`
- `oauth`

## Autenticação

`auto` detecta `components.securitySchemes`. Use os modos explícitos para sobrescrever.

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

Login custom com JWT Bearer:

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
TOKEN_JSON_PATH=access_token
```

O serviço `cli` faz login automaticamente quando a env do token está vazia. As env vars `*_ENV` acima contêm nomes de variáveis, não valores.

## Uso

```bash
set -a; . ./.env; set +a

./target/release/$CLI_NAME --help
./target/release/$CLI_NAME --schema
./target/release/$CLI_NAME auth status
./target/release/$CLI_NAME <grupo> <comando> --format json
./target/release/$CLI_NAME <grupo> <comando> --dry-run --format json
```

Via Compose:

```bash
docker compose --profile run run --rm cli --help
docker compose --profile run run --rm cli <grupo> <comando> --format json
```

Não use `--` antes do comando no `docker compose run`.

## Estrutura

```text
fern-cli-generator/
  openapi.json
  fern/
  scripts/prepare.py
  skills/
  AGENTS.md
  README.md
  docker-compose.yml
  .env.example
  .gitignore
```

## Regeneração

Troque `openapi.json`, ajuste `.env` e rode novamente:

```bash
docker compose run --rm prepare
docker compose run --rm fern check
docker compose run --rm fern generate --group cli --local --force
docker compose --profile generate run --rm fern-install
docker compose --profile build run --rm cli-build
```

Ajustes de comandos, tags e auth devem ir em `openapi.json` ou `fern/cli-overlay.yaml`.

Normalização de nomes de comandos: use a skill `cli-command-naming`. Ela define nomes kebab-case sem `{}`, por exemplo `pedido get-pedido-{numero}` → `pedido get-pedido-numero`, sem alterar rota ou flags.

## Skills

```bash
npx --yes skills add ./skills -a opencode -y
npx skills list
```

Restaurar lock:

```bash
npx skills install -a opencode --frozen-lockfile
```
