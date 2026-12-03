#!/usr/bin/env python3
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
FERN = ROOT / "fern"


def env(name, default=""):
    return os.environ.get(name, default).strip()


def slug(value):
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value or "cli"


def prefix_for(name):
    value = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_").upper()
    return value or "CLI"


def read_spec():
    path = Path(env("OPENAPI_PATH", "openapi.json"))
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        raise SystemExit("openapi.json not found. Put it in the template root or set OPENAPI_PATH.")
    try:
        return json.loads(path.read_text(encoding="utf-8")), path
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}")


def detect_auth(spec, prefix):
    schemes = spec.get("components", {}).get("securitySchemes", {}) or {}
    mode = env("AUTH_MODE", "auto").lower()

    if mode == "none":
        return {"type": "none"}

    if mode == "bearer":
        return {"type": "bearer", "name": "BearerAuth", "env": env("TOKEN_ENV", f"{prefix}_TOKEN")}

    if mode == "basic":
        return {
            "type": "basic",
            "name": "BasicAuth",
            "username_env": env("BASIC_USERNAME_ENV", f"{prefix}_USERNAME"),
            "password_env": env("BASIC_PASSWORD_ENV", f"{prefix}_PASSWORD"),
        }

    if mode == "api-key":
        header = env("API_KEY_HEADER")
        if not header:
            for scheme in schemes.values():
                if scheme.get("type") == "apiKey" and scheme.get("in") == "header":
                    header = scheme.get("name", "X-API-Key")
                    break
        return {
            "type": "api-key",
            "name": "ApiKeyAuth",
            "header": header or "X-API-Key",
            "env": env("API_KEY_ENV", f"{prefix}_API_KEY"),
        }

    if mode == "oauth":
        endpoint = env("OAUTH_TOKEN_ENDPOINT")
        if not endpoint:
            for scheme in schemes.values():
                if scheme.get("type") == "oauth2":
                    for flow in (scheme.get("flows") or {}).values():
                        token_url = flow.get("tokenUrl")
                        if token_url:
                            endpoint = "POST " + (urlparse(token_url).path or "/oauth/token")
                            break
                if endpoint:
                    break
        if not endpoint:
            raise SystemExit("AUTH_MODE=oauth needs OAUTH_TOKEN_ENDPOINT or an oauth2 tokenUrl in openapi.json.")
        return {
            "type": "oauth",
            "name": "OAuth",
            "endpoint": endpoint,
            "client_id_env": env("OAUTH_CLIENT_ID_ENV", f"{prefix}_CLIENT_ID"),
            "client_secret_env": env("OAUTH_CLIENT_SECRET_ENV", f"{prefix}_CLIENT_SECRET"),
        }

    if mode != "auto":
        raise SystemExit("AUTH_MODE must be auto, none, bearer, basic, api-key, or oauth.")

    for scheme in schemes.values():
        scheme_type = scheme.get("type")
        if scheme_type == "http" and str(scheme.get("scheme", "")).lower() == "bearer":
            return {"type": "bearer", "name": "BearerAuth", "env": env("TOKEN_ENV", f"{prefix}_TOKEN")}
        if scheme_type == "http" and str(scheme.get("scheme", "")).lower() == "basic":
            return {
                "type": "basic",
                "name": "BasicAuth",
                "username_env": env("BASIC_USERNAME_ENV", f"{prefix}_USERNAME"),
                "password_env": env("BASIC_PASSWORD_ENV", f"{prefix}_PASSWORD"),
            }
        if scheme_type == "apiKey" and scheme.get("in") == "header":
            return {
                "type": "api-key",
                "name": "ApiKeyAuth",
                "header": scheme.get("name", "X-API-Key"),
                "env": env("API_KEY_ENV", f"{prefix}_API_KEY"),
            }
        if scheme_type == "oauth2":
            for flow in (scheme.get("flows") or {}).values():
                token_url = flow.get("tokenUrl")
                if token_url:
                    return {
                        "type": "oauth",
                        "name": "OAuth",
                        "endpoint": "POST " + (urlparse(token_url).path or "/oauth/token"),
                        "client_id_env": env("OAUTH_CLIENT_ID_ENV", f"{prefix}_CLIENT_ID"),
                        "client_secret_env": env("OAUTH_CLIENT_SECRET_ENV", f"{prefix}_CLIENT_SECRET"),
                    }

    return {"type": "none"}


def credential_envs(auth, prefix):
    if auth["type"] == "basic":
        return auth["username_env"], auth["password_env"]
    return (
        env("LOGIN_USER_ENV", f"{prefix}_USERNAME"),
        env("LOGIN_PASSWORD_ENV", f"{prefix}_PASSWORD"),
    )


def generator_auth(auth):
    if auth["type"] == "none":
        return None
    if auth["type"] == "bearer":
        return {
            "BearerAuth": {
                "scheme": "bearer",
                "token": {"name": "accessToken", "env": auth["env"]},
            }
        }
    if auth["type"] == "basic":
        return {
            "BasicAuth": {
                "scheme": "basic",
                "username": {"name": "username", "env": auth["username_env"]},
                "password": {"name": "password", "env": auth["password_env"]},
            }
        }
    if auth["type"] == "api-key":
        return {
            "ApiKeyAuth": {
                "header": auth["header"],
                "name": "apiKey",
                "env": auth["env"],
            }
        }
    return {
        "OAuth": {
            "scheme": "oauth",
            "type": "client-credentials",
            "client-id-env": auth["client_id_env"],
            "client-secret-env": auth["client_secret_env"],
            "get-token": {
                "endpoint": auth["endpoint"],
                "request-properties": {
                    "client-id": "$request.client_id",
                    "client-secret": "$request.client_secret",
                },
                "response-properties": {
                    "access-token": "$response.access_token",
                    "expires-in": "$response.expires_in",
                },
            },
        }
    }


def spec_scheme(auth):
    if auth["type"] == "api-key":
        return {"type": "apiKey", "in": "header", "name": auth["header"]}
    return {"type": "http", "scheme": "bearer"}


def build_overlay(spec, auth):
    actions = []

    actions.append({"target": "$.servers[?(@.url == '')]", "remove": True})

    paths = spec.get("paths", {}) or {}
    root_path = paths.get("/")
    if root_path and not (root_path.get("get") or {}).get("responses"):
        actions.append({"target": "$.paths['/']", "remove": True})

    login_path = env("LOGIN_PATH")
    login_command = env("LOGIN_COMMAND")
    if login_path and login_command:
        parts = login_command.split()
        group = parts[0]
        method = parts[1] if len(parts) > 1 else parts[0]
        actions.append(
            {
                "target": f"$.paths['{login_path}'].{env('LOGIN_METHOD', 'post').lower()}",
                "update": {
                    "x-fern-sdk-group-name": [group],
                    "x-fern-sdk-method-name": method,
                    "security": [],
                },
            }
        )

    if auth["type"] != "none":
        components = spec.get("components") or {}
        existing = components.get("securitySchemes") or {}
        if auth["name"] not in existing:
            update = {"securitySchemes": {auth["name"]: spec_scheme(auth)}}
            if components:
                actions.append({"target": "$.components", "update": update})
            else:
                actions.append({"target": "$", "update": {"components": update}})

    return {
        "overlay": "1.0.0",
        "info": {"title": "CLI customizations", "version": "1.0.0"},
        "actions": actions,
    }


def env_keys(auth, prefix):
    keys = [
        "CLI_NAME",
        "DISPLAY_NAME",
        "FERN_ORGANIZATION",
        "FERN_CLI_VERSION",
        "CLI_GENERATOR_VERSION",
        "OPENAPI_PATH",
        "AUTH_MODE",
        "TOKEN_ENV",
        "LOGIN_USER_ENV",
        "LOGIN_PASSWORD_ENV",
        "LOGIN_PATH",
        "LOGIN_METHOD",
        "LOGIN_COMMAND",
        "LOGIN_USER_FLAG",
        "LOGIN_PASSWORD_FLAG",
        "LOGIN_EXTRA_ARGS",
        "TOKEN_JSON_PATH",
    ]
    if auth["type"] == "bearer":
        keys.append(auth["env"])
        if env("LOGIN_PATH") or env("LOGIN_COMMAND"):
            keys.extend(credential_envs(auth, prefix))
    if auth["type"] == "basic":
        keys.extend([auth["username_env"], auth["password_env"]])
    if auth["type"] == "api-key":
        keys.append(auth["env"])
    if auth["type"] == "oauth":
        keys.extend([auth["client_id_env"], auth["client_secret_env"], "OAUTH_TOKEN_ENDPOINT"])
    return list(dict.fromkeys(keys))


def main():
    spec, spec_path = read_spec()
    info = spec.get("info") or {}
    name = slug(env("CLI_NAME") or info.get("title") or "CLI")
    display = env("DISPLAY_NAME") or info.get("title") or name
    prefix = prefix_for(name)
    auth = detect_auth(spec, prefix)
    login_user_env, login_password_env = credential_envs(auth, prefix)
    openapi_ref = os.path.relpath(spec_path, FERN).replace(os.sep, "/")

    api = {"specs": [{"openapi": openapi_ref, "overlays": "cli-overlay.yaml"}]}
    if auth["type"] != "none":
        api["auth"] = auth["name"]

    generator = {
        "name": "fern-cli-generator",
        "version": env("CLI_GENERATOR_VERSION", "0.66.2"),
        "output": {"location": "local-file-system", "path": "../cli-stage"},
        "config": {"binaryName": name, "displayName": display, "customCommands": False},
    }

    generators = {
        "api": api,
        "default-group": "cli",
        "groups": {"cli": {"generators": [generator]}},
    }

    schemes = generator_auth(auth)
    if schemes:
        generators["auth-schemes"] = schemes

    overlay = build_overlay(spec, auth)

    fern_config = {
        "organization": env("FERN_ORGANIZATION", "fern-cli-generator"),
        "version": env("FERN_CLI_VERSION", "5.235.1"),
    }

    FERN.mkdir(parents=True, exist_ok=True)
    (FERN / "fern.config.json").write_text(json.dumps(fern_config, indent=2) + "\n", encoding="utf-8")
    (FERN / "generators.yml").write_text(json.dumps(generators, indent=2) + "\n", encoding="utf-8")
    (FERN / "cli-overlay.yaml").write_text(json.dumps(overlay, indent=2) + "\n", encoding="utf-8")

    values = {
        "CLI_NAME": name,
        "DISPLAY_NAME": display,
        "FERN_ORGANIZATION": fern_config["organization"],
        "FERN_CLI_VERSION": fern_config["version"],
        "CLI_GENERATOR_VERSION": generator["version"],
        "OPENAPI_PATH": env("OPENAPI_PATH", "openapi.json"),
        "AUTH_MODE": env("AUTH_MODE", "auto"),
        "TOKEN_ENV": auth.get("env", f"{prefix}_TOKEN"),
        "LOGIN_USER_ENV": login_user_env,
        "LOGIN_PASSWORD_ENV": login_password_env,
        "LOGIN_PATH": env("LOGIN_PATH"),
        "LOGIN_METHOD": env("LOGIN_METHOD", "post"),
        "LOGIN_COMMAND": env("LOGIN_COMMAND"),
        "LOGIN_USER_FLAG": env("LOGIN_USER_FLAG", "--username"),
        "LOGIN_PASSWORD_FLAG": env("LOGIN_PASSWORD_FLAG", "--password"),
        "LOGIN_EXTRA_ARGS": env("LOGIN_EXTRA_ARGS"),
        "TOKEN_JSON_PATH": env("TOKEN_JSON_PATH", "access_token"),
    }
    keys = env_keys(auth, prefix)
    for key in keys:
        values.setdefault(key, "")

    env_lines = [f"{key}={values.get(key, '')}" for key in keys]
    (ROOT / ".env.example").write_text("\n".join(env_lines) + "\n", encoding="utf-8")

    print(f"cli={name}")
    print(f"prefix={prefix}")
    print(f"auth={auth['type']}")
    print(f"spec={openapi_ref}")


if __name__ == "__main__":
    main()
