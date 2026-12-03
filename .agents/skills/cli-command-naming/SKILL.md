---
name: cli-command-naming
description: >-
  Normalize Fern CLI route-derived group and command names into stable kebab-case
  names without braces or path-placeholder syntax. Use whenever generated commands
  look like `pedido get-pedido-{numero}`, when the user asks to clean command names,
  normalize route names, avoid braces in generated commands, rename x-fern-sdk
  group/method names, or resolve command-name collisions. Applies to OpenAPI overlay
  work in the fern-cli-generator template. Never patch generated Rust code.
---

# cli-command-naming

Normalize **CLI command names derived from API routes**. The HTTP route stays unchanged; only Fern command identity changes.

## Rule

CLI group and method names must be:

- lowercase and ASCII
- kebab-case
- free of `{}`, `_`, spaces, dots, slashes and other punctuation
- stable across regeneration
- explicit in the overlay when Fern derives an ugly name

Example:

```text
generated: pedido get-pedido-{numero}
normalized: pedido get-pedido-numero
```

The API route remains `/pedido/{numero}`. The CLI flag remains `--numero`.

## Algorithm

1. Start from the HTTP verb and route segments.
2. Remove braces around path params: `{numero}` → `numero`.
3. Convert `camelCase` and `PascalCase` to kebab-case.
4. Lowercase ASCII.
5. Replace every non-alphanumeric run with a single `-`.
6. Collapse repeated `-`, then trim leading/trailing `-`.
7. Keep the resource name in the method when it prevents ambiguity: `get-pedido-numero`.
8. If two operations normalize to the same name, add the next stable path segment or the HTTP verb. Do not add random numbers.

## Overlay pattern

```yaml
- target: $.paths['/pedido/{numero}'].get
  update:
    x-fern-sdk-group-name:
      - pedido
    x-fern-sdk-method-name: get-pedido-numero
```

Use `x-fern-sdk-group-name` as a list. Use `x-fern-sdk-method-name` as a string.

## Examples

| Route | Generated | Normalized |
|---|---|---|
| `GET /pedido/{numero}` | `pedido get-pedido-{numero}` | `pedido get-pedido-numero` |
| `GET /aplicacao/{codigo}` | `aplicacao get-aplicacao-{codigo}` | `aplicacao get-aplicacao-codigo` |
| `GET /pedido/{numero}/movimentacoes` | `pedido get-pedido-{numero}-movimentacoes` | `pedido get-pedido-numero-movimentacoes` |
| `getAplicacaoByCodigo` | `getAplicacaoByCodigo` | `get-aplicacao-by-codigo` |

## Workflow

1. Inspect generated names with `--schema` or `--help`.
2. Add or correct overlay actions in `fern/cli-overlay.yaml`.
3. Run:

```bash
docker compose run --rm fern check --warnings
docker compose run --rm fern generate --group cli --local --preview --force
```

4. Inspect preview before installing.
5. Regenerate, install, build and re-check `--schema`.

## Boundaries

- Do not edit generated Rust.
- Do not rename request flags or wire parameter names to satisfy command naming.
- Do not remove path params from the spec; only normalize the CLI method name.
- Do not create an `auth` group; Fern owns it.
