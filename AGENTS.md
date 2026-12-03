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
- **NUNCA alterar código Rust gerado**: `src/`, `cli/`, `Cargo.toml`, `Cargo.lock`, `dist-workspace.toml`, `target/`, `reference.md`, `README.md` após geração.
- NUNCA usar `.fernignore` para preservar patch em arquivo gerado. NUNCA adicionar `LoginFlow` custom em `main.rs`.
- Customização só em fontes template-owned: `openapi.json`, `fern/cli-overlay.yaml`, `scripts/prepare.py`, `.env`, `docker-compose.yml`, `AGENTS.md`, `skills/`.
- Se uma exigência parecer precisar de código Rust, mude config/spec ou use wrapper fora do binário. Não patch o gerado.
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

Validação real via Compose:

```bash
docker compose --profile run run --rm cli auth status
docker compose --profile run run --rm cli <grupo> <comando> --format json
```

`--dry-run` valida localmente e não envia request.

## Lições da sessão

### Auth Bearer e login custom

- `BearerAuth` não é OAuth. `auth login` sem flag falha: `No login flow declared for scheme ...`.
- `auth login --with-token` só guarda token já obtido; não chama API.
- Login custom que retorna JWT Bearer não é suportado por `get-token` config-only no `fern-cli-generator` 0.66.2:
  - `endpoint: login.token` → `Cannot resolve endpoint`.
  - `endpoint: POST /login` → falha do gerador.
  - OAuth client-credentials rejeita mapear `$request.username`/`$request.password` para `client-id`/`client-secret`.
- Use wrapper do serviço `cli`: login → extrair `access_token` → exportar token env → executar comando.
- Wrapper deve passar `--username`/`--password` explicitamente. `.env` não preenche parâmetros do spec automaticamente.
- Não logar token. Evitar `--debug` no wrapper.

### Base URL

- CLI ignora `*_BASE_URL` quando vem de `.env` carregado pelo binário; é proteção de segurança.
- Via Compose, `env_file` injeta variáveis como ambiente real; `*_BASE_URL` funciona.
- Fora do Compose, usar `export <PREFIX>_BASE_URL=...` ou `--base-url ...`.
- Precedência: flag > env exportada/profile > spec.

### Output

- CLI não tem flag `--output`. Use redirect de stdout: `> arquivo.json`.
- `--format json`: JSON; `--format raw`: bytes exatos; `--format jsonl`: um JSON por linha; `--format http`: status/headers/body.
- `--debug` vai para stderr; não misturar com arquivo de output.
- `-q/--quiet` suprime stdout.

### Docker e geração

- Gerar sempre em `cli-stage/`; output direto na raiz causa EBUSY/limpeza agressiva.
- `fern` usa `node:22-bookworm`; build/runtime usam `rust:1-bookworm`.
- `TMPDIR` fora do workspace; docker socket e `/usr/bin/docker` montados.
- Containers root deixam arquivos root-owned; corrigir com container root antes de limpar/build.
- `docker compose run ... cli` sem `--` antes do comando.

## Env vars principais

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
EXAMPLE_API_USERNAME=
EXAMPLE_API_PASSWORD=
EXAMPLE_API_TOKEN=
```

`TOKEN_ENV`, `LOGIN_USER_ENV` e `LOGIN_PASSWORD_ENV` contêm **nomes** de variáveis, não valores.

O wrapper do serviço `cli` faz login quando a env do token está vazia e executa o comando pedido:

```bash
docker compose --profile run run --rm cli <grupo> <comando> --format json
```

Host direto, se necessário:

```bash
set -a; . ./.env; set +a

TOKEN=$(
  ./target/release/$CLI_NAME $LOGIN_COMMAND \
    $LOGIN_USER_FLAG "$(printenv "$LOGIN_USER_ENV")" \
    $LOGIN_PASSWORD_FLAG "$(printenv "$LOGIN_PASSWORD_ENV")" \
    $LOGIN_EXTRA_ARGS --format json \
  | python3 -c 'import json,os,sys; print(json.load(sys.stdin)[os.environ["TOKEN_JSON_PATH"]])'
)

export "$TOKEN_ENV=$TOKEN"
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

Normalização de nomes: usar skill `cli-command-naming`. Nomes de grupo/comando em kebab-case, sem `{}`; ex.: `pedido get-pedido-{numero}` → `pedido get-pedido-numero`. Wire path e flags não mudam.

Não criar grupo `auth`; é built-in.

## Troubleshooting

- `git rm -rf .` ou EBUSY: output foi direto na raiz; usar `cli-stage/`.
- `Cannot connect to Docker daemon`: socket não montado.
- `Container runtime 'docker' is not found`: montar `/usr/bin/docker`.
- `git init ENOENT`: serviço `fern` precisa de imagem com git (`node:22-bookworm`).
- `libssl.so.3 missing`: build/runtime precisam de `rust:1-bookworm`.
- `TMPDIR` dentro do workspace gera recursão; usar `/tmp/opencode/fern-cli-generator-tmp`.
- `docker compose run ... cli --help` com `--` quebra; chamar sem `--`.
- `auth login` sem `--with-token` falha para BearerAuth; use wrapper de login custom.
- `Cannot resolve endpoint: login.token`: não usar `get-token.endpoint` com nome de comando; use wrapper.
- OAuth client-credentials com `$request.username`/`$request.password`: inválido; credenciais em headers não são mapeadas.
- `*_BASE_URL` vindo de `.env` é ignorado pelo binário; exportar no shell ou usar Compose.
- `operationId` ausente é aceito; Fern deriva nomes de tags/path.

## Links consultados

- Schema `generators.yml`: https://schema.buildwithfern.dev/generators-yml.json
- CLI Generator — autenticação: https://buildwithfern.com/learn/cli-generator/get-started/authentication.md
- CLI Generator — configuração: https://buildwithfern.com/learn/cli-generator/get-started/configuration.md
- CLI Generator — custom commands: https://buildwithfern.com/learn/cli-generator/get-started/custom-commands.md
- Fern SDKs — `generators.yml` reference: https://buildwithfern.com/learn/sdks/legacy/reference/generators-yml.md
- Fern SDKs — `sdk-config.yml` reference: https://buildwithfern.com/learn/sdks/current/reference/sdk-config.md
- OpenAPI authentication: https://buildwithfern.com/learn/api-definitions/openapi/authentication.md
- Dynamic authentication: https://buildwithfern.com/learn/sdks/current/deep-dives/dynamic-authentication.md
- Global headers: https://buildwithfern.com/learn/sdks/legacy/deep-dives/global-headers.md
- Índice de docs Fern: https://buildwithfern.com/learn/llms.txt
- Índice de docs SDK atuais: https://buildwithfern.com/learn/sdks/current/llms.txt

Link inválido encontrado; não usar: https://buildwithfern.com/learn/sdks/generators/cli/configuration.md

Não registrar URLs `/learn/api/fern-docs/ask` com token temporário.
