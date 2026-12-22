"""Deterministic MCP boundary audits (stdlib only, Python 3.10+).

Signals: FastMCP v4.2.10 (OpenAPI path/query override), FastMCP v3.4.15
(proxy Authorization bleed), MCP Inspector #3333 (tool annotations) and
#3332 (unpinned server-manifest packages). Every function returns an
auditable dict: ``ok``/``verdict`` plus ``findings`` (rule/severity/detail).
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote, unquote

__all__ = [
    "validate_openapi_path_and_query",
    "check_proxy_auth_bleed",
    "audit_tool_annotations",
    "audit_server_manifest",
]

_PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")
_PYPI_EXACT_RE = re.compile(
    r"\d+(?:\.\d+)*"
    r"(?:(?:a|b|rc|alpha|beta|pre|preview|post|dev)\d+)?"
    r"(?:\.post\d+)?(?:\+[A-Za-z0-9.]+)?"
)
_NPM_EXACT_RE = re.compile(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?")
_FORWARD_HEADER_KEYS = {
    "forward_headers", "forwarded_headers", "passthrough_headers",
    "pass_through_headers", "propagate_headers", "headers_to_forward",
    "forward_header",
}
_STRIP_HEADER_KEYS = {"strip_headers", "stripped_headers", "remove_headers"}
_FORWARD_AUTH_FLAGS = {
    "forward_authorization", "forward_auth", "propagate_authorization",
    "passthrough_auth", "pass_through_auth", "forward_caller_authorization",
}
_STRIP_AUTH_FLAGS = {"strip_authorization", "remove_authorization", "strip_auth"}
_AUTHENTICATED_FLAGS = {
    "authenticated", "auth_required", "authentication_required", "require_auth",
}
_MISSING = object()


def _finding(rule: str, severity: str, detail: str, **extra: Any) -> dict[str, Any]:
    return {"rule": rule, "severity": severity, "detail": detail, **extra}


def _result(findings: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    ok = not findings
    return {"ok": ok, "verdict": "ALLOW" if ok else "BLOCK", "findings": findings, **extra}


def _truthy(value: Any) -> bool:
    return value is True or (isinstance(value, str) and value.strip().lower() in {"true", "yes", "1"})


def _walk_dicts(node: Any):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk_dicts(value)
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from _walk_dicts(item)


def _header_names(value: Any) -> list[str]:
    names: list[str] = []
    if isinstance(value, dict):
        names.extend(str(k) for k in value.keys())
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            # Tolerate "Authorization: Bearer ..." entries.
            names.append(str(item).split(":", 1)[0])
    elif isinstance(value, str):
        names.extend(part.strip() for part in value.split(",") if part.strip())
    return names


def validate_openapi_path_and_query(
    path_template: str, params: dict, allowed_query_keys: set[str]
) -> dict[str, Any]:
    """Reject path values containing ``/`` (traversal/override) and any
    query key not declared in ``allowed_query_keys``.

    Keys matching ``{placeholder}`` segments of ``path_template`` are path
    parameters; every other key in ``params`` is treated as a query key.
    """
    findings: list[dict[str, Any]] = []
    params = params if isinstance(params, dict) else {}
    if not isinstance(params, dict):
        findings.append(_finding("INVALID_PARAMS", "CRITICAL", "params must be a dict."))
    template = path_template or ""
    placeholders = [m.split(":", 1)[0].split("=", 1)[0].strip() for m in _PLACEHOLDER_RE.findall(template)]
    placeholder_set = set(placeholders)
    allowed = set(allowed_query_keys or set())

    path_params: dict[str, Any] = {}
    for name in placeholders:
        if name not in params:
            findings.append(_finding(
                "MISSING_PATH_PARAM", "CRITICAL",
                f"Path parameter '{name}' is missing.", parameter=name))
            continue
        path_params[name] = params[name]
        raw = params[name]
        text = "" if raw is None else str(raw)
        decoded = unquote(text)
        if (
            not text.strip()
            or "/" in text or "\\" in text
            or "/" in decoded or "\\" in decoded
            or "?" in text or "#" in text
            or text.strip() in {".", ".."} or decoded.strip() in {".", ".."}
            or any(ord(c) < 32 for c in text)
        ):
            findings.append(_finding(
                "PATH_TRAVERSAL_OR_OVERRIDE", "CRITICAL",
                f"Path parameter '{name}' must be a single non-empty segment "
                "without '/', '\\\\', URL-encoded separators, '?' or '#'.",
                parameter=name))

    query_params: dict[str, Any] = {}
    for key, value in params.items():
        if key in placeholder_set:
            continue
        if not isinstance(key, str) or key not in allowed:
            findings.append(_finding(
                "UNDECLARED_QUERY_KEY", "HIGH",
                f"Query key '{key}' is not declared in allowed_query_keys and "
                "could override fixed HTTP client parameters.", parameter=str(key)))
        else:
            query_params[key] = value

    resolved_path = None
    if not findings:
        def _sub(match: re.Match[str]) -> str:
            name = match.group(1).split(":", 1)[0].split("=", 1)[0].strip()
            return quote(str(params[name]), safe="")

        resolved_path = _PLACEHOLDER_RE.sub(_sub, template)

    return _result(
        findings, resolved_path=resolved_path,
        path_params=path_params, query_params=query_params)


def check_proxy_auth_bleed(proxy_config: dict) -> dict[str, Any]:
    """Detect an authenticated MCP proxy forwarding the caller's
    ``Authorization`` header upstream without credential isolation.

    Header/key matching is case-insensitive (``authorization`` ==
    ``Authorization``). An authenticated proxy must explicitly strip the
    header (``strip_authorization: true`` or ``Authorization`` in
    ``strip_headers``).
    """
    findings: list[dict[str, Any]] = []
    config = proxy_config if isinstance(proxy_config, dict) else {}
    forwarded: set[str] = set()
    stripped: set[str] = set()
    forward_flag = False
    explicit_strip = False
    authenticated = False

    for node in _walk_dicts(config):
        for key, value in node.items():
            k = str(key).strip().lower()
            if k in _FORWARD_HEADER_KEYS:
                forwarded.update(h.strip().casefold() for h in _header_names(value))
            elif k in _STRIP_HEADER_KEYS:
                stripped.update(h.strip().casefold() for h in _header_names(value))
            if k in _FORWARD_AUTH_FLAGS and _truthy(value):
                forward_flag = True
            if k in _STRIP_AUTH_FLAGS and _truthy(value):
                explicit_strip = True
            if k in _AUTHENTICATED_FLAGS and _truthy(value):
                authenticated = True
            if k in {"auth", "authentication"} and value not in (None, False, "", {}):
                authenticated = True

    if "authorization" in stripped:
        explicit_strip = True

    if "authorization" in forwarded:
        findings.append(_finding(
            "AUTH_HEADER_FORWARDED", "CRITICAL",
            "Proxy forwards the caller's Authorization header upstream "
            "(case-insensitive match); credentials must be isolated per hop."))
    if forward_flag:
        findings.append(_finding(
            "AUTH_FORWARDING_ENABLED", "CRITICAL",
            "Proxy config enables Authorization forwarding to upstream services."))
    if authenticated and not explicit_strip and not findings:
        findings.append(_finding(
            "AUTH_ISOLATION_NOT_DECLARED", "HIGH",
            "Authenticated proxy does not explicitly declare Authorization "
            "stripping/isolation (strip_authorization or strip_headers)."))

    return _result(findings, forwarded_headers=sorted(forwarded), authenticated=authenticated)


def audit_tool_annotations(tools: list[dict]) -> dict[str, Any]:
    """Flag tools missing ``readOnlyHint`` and write tools (``readOnlyHint``
    is ``False`` or ``destructiveHint`` is ``True``) without an
    ``idempotency_key`` input field (MCP Inspector #3333)."""
    findings: list[dict[str, Any]] = []
    tool_list = tools if isinstance(tools, list) else []
    if not isinstance(tools, list):
        findings.append(_finding("INVALID_TOOLS", "HIGH", "tools must be a list of dicts."))

    for idx, tool in enumerate(tool_list):
        if not isinstance(tool, dict):
            findings.append(_finding(
                "INVALID_TOOL", "HIGH", f"Tool at index {idx} is not a dict.", tool_index=idx))
            continue
        name = str(tool.get("name") or tool.get("tool") or f"<unnamed-{idx}>")
        annotations = tool.get("annotations") if isinstance(tool.get("annotations"), dict) else {}

        def hint(key: str) -> Any:
            if key in annotations:
                return annotations[key]
            return tool.get(key, _MISSING)

        read_only = hint("readOnlyHint")
        if read_only is _MISSING:
            findings.append(_finding(
                "MISSING_READONLY_HINT", "HIGH",
                f"Tool '{name}' omits readOnlyHint annotation.", tool=name))
        elif not isinstance(read_only, bool):
            findings.append(_finding(
                "INVALID_READONLY_HINT", "HIGH",
                f"Tool '{name}' readOnlyHint must be a boolean.", tool=name))

        is_write = read_only is False or hint("destructiveHint") is True
        if is_write:
            schema = tool.get("inputSchema") or tool.get("input_schema") or {}
            props = schema.get("properties") if isinstance(schema, dict) else None
            props = props if isinstance(props, dict) else {}
            has_idempotency = (
                "idempotency_key" in props or "idempotencyKey" in props
                or "idempotency_key" in tool or "idempotencyKey" in tool
                or "idempotency_key" in annotations)
            if not has_idempotency:
                findings.append(_finding(
                    "MISSING_IDEMPOTENCY_KEY", "HIGH",
                    f"Write tool '{name}' does not declare an idempotency_key "
                    "input field; retries can double-apply the operation.", tool=name))

    return _result(findings, tools_checked=len(tool_list))


def _is_exact_version(registry: str, version: str) -> bool:
    if registry == "npm":
        return bool(_NPM_EXACT_RE.fullmatch(version))
    return bool(_PYPI_EXACT_RE.fullmatch(version))


def _embedded_spec(registry: str, identifier: str) -> str | None:
    """Return a version embedded in the identifier, e.g. npm ``pkg@1.0.0``
    / ``@scope/pkg@^1.0.0`` or PyPI ``pkg==1.0.0``; else ``None``."""
    if registry == "npm":
        at = identifier.rfind("@")
        return identifier[at + 1:] if at > 0 else None
    match = re.search(r"==\s*([^;\s]+)", identifier)
    return match.group(1) if match else None


def audit_server_manifest(server_json: dict) -> dict[str, Any]:
    """Verify ``pypi``/``npm`` packages declare exact pinned versions —
    no floating executables without a version (MCP Inspector #3332).

    Manifests with no ``packages`` list (remote-only servers) pass.
    """
    findings: list[dict[str, Any]] = []
    if not isinstance(server_json, dict):
        return _result([_finding("INVALID_MANIFEST", "HIGH", "server_json must be a dict.")],
                       packages_checked=0)
    packages = server_json.get("packages")
    if packages is None and isinstance(server_json.get("server"), dict):
        packages = server_json["server"].get("packages")
    if packages is None:
        packages = []
    if not isinstance(packages, list):
        return _result([_finding("INVALID_PACKAGES", "HIGH", "packages must be a list.")],
                       packages_checked=0)

    for idx, pkg in enumerate(packages):
        if not isinstance(pkg, dict):
            findings.append(_finding(
                "INVALID_PACKAGE", "HIGH", f"Package at index {idx} is not a dict.",
                package_index=idx))
            continue
        registry = str(pkg.get("registryType") or pkg.get("registry_type")
                       or pkg.get("registry") or "").strip().casefold()
        if registry and registry not in {"pypi", "npm"}:
            continue  # Only pypi/npm pins are in scope for this rule.
        identifier = str(pkg.get("identifier") or pkg.get("name") or "").strip()
        label = identifier or f"<package-{idx}>"
        if not identifier:
            findings.append(_finding(
                "MISSING_IDENTIFIER", "HIGH",
                f"Package at index {idx} has no identifier.", package_index=idx))
        if not registry:
            findings.append(_finding(
                "MISSING_REGISTRY_TYPE", "HIGH",
                f"Package '{label}' has no registryType (pypi/npm).", package=label))
            continue

        version = pkg.get("version")
        version_str = "" if version is None else str(version).strip()
        embedded = _embedded_spec(registry, identifier) if identifier else None
        effective = version_str or embedded or ""
        if not effective or effective.lower() in {"latest", "*", "x"}:
            findings.append(_finding(
                "UNPINNED_VERSION", "CRITICAL",
                f"Package '{label}' ({registry}) does not declare an exact "
                "pinned version; floating executables are not allowed.",
                package=label, registry=registry))
        elif not _is_exact_version(registry, effective):
            findings.append(_finding(
                "UNPINNED_VERSION", "CRITICAL",
                f"Package '{label}' ({registry}) version '{effective}' is not "
                "an exact pin (ranges/wildcards like ^, ~, >=, * are floating).",
                package=label, registry=registry))

        # Floating executable references inside runtime hints / arguments.
        haystacks: list[str] = []
        if pkg.get("runtimeHint"):
            haystacks.append(str(pkg["runtimeHint"]))
        for arg in pkg.get("packageArguments") or []:
            if isinstance(arg, dict) and arg.get("value") is not None:
                haystacks.append(str(arg["value"]))
            elif isinstance(arg, str):
                haystacks.append(arg)
        for haystack in haystacks:
            if identifier and re.search(re.escape(identifier) + r"@([^\s]+)", haystack):
                spec = re.search(re.escape(identifier) + r"@([^\s]+)", haystack).group(1)  # type: ignore[union-attr]
                if not _is_exact_version(registry, spec):
                    findings.append(_finding(
                        "FLOATING_EXECUTABLE", "CRITICAL",
                        f"Package '{label}' is invoked as '{identifier}@{spec}' "
                        "without an exact pinned version.",
                        package=label, registry=registry))
                    break
            elif re.search(r"@latest\b", haystack):
                findings.append(_finding(
                    "FLOATING_EXECUTABLE", "CRITICAL",
                    f"Package '{label}' runtime hint references '@latest'.",
                    package=label, registry=registry))
                break

    return _result(findings, packages_checked=len(packages))
