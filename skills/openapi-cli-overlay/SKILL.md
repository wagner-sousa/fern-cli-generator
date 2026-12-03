---
name: openapi-cli-overlay
description: >-
  Adjust OpenAPI specs for clean Fern CLI commands using overlays and x-fern
  extensions: group/method names, login command security, empty servers, ignored
  operations, pagination, and env-based auth schemes. Use when CLI command names,
  auth, tags, or spec cleanup need adjustment in a Fern CLI generator template.
---

# openapi-cli-overlay

Use overlays or edit `openapi.json` before running `docker compose run --rm prepare`.

## Preferred order

1. Fix `openapi.json` directly when the source spec is wrong.
2. Use `fern/cli-overlay.yaml` for generator-specific behavior.
3. Regenerate with `prepare`, `fern check`, then `fern generate`.

## Command names

```yaml
- target: $.paths['/plants'].get
  update:
    x-fern-sdk-group-name:
      - plants
    x-fern-sdk-method-name: list
```

Produces: `cli plants list`.

If no extension exists, Fern derives names from `operationId` or tags/path. Missing `operationId` is not fatal.

For normalized command names, use the `cli-command-naming` skill. Prefer kebab-case names without `{}`: `pedido get-pedido-{numero}` → `pedido get-pedido-numero`. Do not change wire paths or flags to satisfy naming.

## Login command

```yaml
- target: $.paths['/login'].post
  update:
    x-fern-sdk-group-name:
      - login
    x-fern-sdk-method-name: token
    security: []
```

Do not use `auth` as group name; Fern already has a built-in `auth` command group.

For header-based custom login returning JWT, keep `security: []` on the login operation and use the Compose wrapper. Fern `get-token` config-only does not support this shape:

- `endpoint: login.token` → `Cannot resolve endpoint`.
- `endpoint: POST /login` with `type: api-key` → generator failure.
- OAuth client-credentials with `$request.username`/`$request.password` → invalid `client-id`/`client-secret` type; header credentials are not mapped.

Do not patch generated Rust to work around this.

## Cleanup

```yaml
- target: $.servers[?(@.url == '')]
  remove: true
- target: $.paths['/']
  remove: true
```

Use parentheses around JSONPath filters.

## Filtering

```yaml
- target: $.paths['/internal/debug']
  remove: true
- target: $.paths['/users'].get.parameters[?(@.name == 'trace')]
  update:
    x-fern-ignore: true
```

## Pagination

```yaml
- target: $.paths['/items'].get
  update:
    x-fern-pagination:
      cursor: $request.cursor
      next_cursor: $response.next
      results: $response.results
```

## Auth scheme

```yaml
- target: $.components
  update:
    securitySchemes:
      BearerAuth:
        type: http
        scheme: bearer
```

Credentials belong in env vars, not in the spec. In `generators.yml`, use `auth-schemes` with `env` names derived from `CLI_NAME`.

Never edit generated Rust to change auth behavior. Use the spec overlay, `scripts/prepare.py`, env vars, and the Compose wrapper.

## Checks

```bash
docker compose run --rm fern check --warnings
docker compose run --rm fern generate --group cli --local --preview --force
```

Inspect the preview before regenerating the root CLI.

## References

- https://buildwithfern.com/learn/api-definitions/openapi/authentication.md
- https://buildwithfern.com/learn/sdks/legacy/reference/generators-yml.md
- https://schema.buildwithfern.dev/generators-yml.json
