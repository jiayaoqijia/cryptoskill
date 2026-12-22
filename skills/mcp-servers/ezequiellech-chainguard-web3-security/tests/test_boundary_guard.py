from __future__ import annotations

import pytest

from chainguard_mcp.boundary_guard import (
    audit_server_manifest,
    audit_tool_annotations,
    check_proxy_auth_bleed,
    validate_openapi_path_and_query,
)


def _rules(result):
    return {f["rule"] for f in result["findings"]}


# --- 1. validate_openapi_path_and_query (FastMCP v4.2.10 signal) ---

def test_path_and_query_valid():
    res = validate_openapi_path_and_query(
        "/servers/{server_id}", {"server_id": "abc-123", "limit": 10}, {"limit"})
    assert res["ok"] is True and res["verdict"] == "ALLOW"
    assert res["resolved_path"] == "/servers/abc-123"
    assert res["query_params"] == {"limit": 10}


@pytest.mark.parametrize("evil", ["a/b", "a%2Fb", "a%2fb", "..", "../secret", "a\\b", ""])
def test_path_value_with_slash_or_traversal_rejected(evil):
    res = validate_openapi_path_and_query("/servers/{server_id}", {"server_id": evil}, set())
    assert res["ok"] is False and res["verdict"] == "BLOCK"
    assert "PATH_TRAVERSAL_OR_OVERRIDE" in _rules(res)
    assert res["resolved_path"] is None


def test_missing_path_param_rejected():
    res = validate_openapi_path_and_query("/servers/{server_id}/tools/{tool}", {"server_id": "x"}, set())
    assert res["ok"] is False
    assert "MISSING_PATH_PARAM" in _rules(res)


def test_extra_query_key_rejected():
    res = validate_openapi_path_and_query(
        "/servers/{server_id}",
        {"server_id": "x", "api_key": "override-fixed-param"},
        {"limit", "offset"})
    assert res["ok"] is False
    assert "UNDECLARED_QUERY_KEY" in _rules(res)


def test_declared_query_keys_only_pass():
    res = validate_openapi_path_and_query(
        "/repos/{owner}/{repo}",
        {"owner": "EzequielLech", "repo": "chainguard-mcp", "per_page": 30},
        {"per_page"})
    assert res["ok"] is True
    assert res["resolved_path"] == "/repos/EzequielLech/chainguard-mcp"
    assert res["path_params"] == {"owner": "EzequielLech", "repo": "chainguard-mcp"}


# --- 2. check_proxy_auth_bleed (FastMCP v3.4.15 signal) ---

def test_proxy_isolated_valid():
    res = check_proxy_auth_bleed({
        "authenticated": True, "strip_authorization": True,
        "forward_headers": ["X-Request-Id", "Content-Type"],
        "upstream": "https://example.invalid/mcp"})
    assert res["ok"] is True and res["findings"] == []


@pytest.mark.parametrize("header", ["Authorization", "authorization", "AUTHORIZATION", " Authorization "])
def test_proxy_auth_bleed_case_insensitive(header):
    res = check_proxy_auth_bleed({"forward_headers": [header]})
    assert res["ok"] is False
    assert "AUTH_HEADER_FORWARDED" in _rules(res)


def test_proxy_forward_authorization_flag_rejected():
    res = check_proxy_auth_bleed({"forward_authorization": True})
    assert res["ok"] is False
    assert "AUTH_FORWARDING_ENABLED" in _rules(res)


def test_proxy_nested_forward_rejected():
    res = check_proxy_auth_bleed({"proxy": {"upstream": {"forward_headers": ["authorization"]}}})
    assert res["ok"] is False
    assert "AUTH_HEADER_FORWARDED" in _rules(res)


def test_authenticated_proxy_without_isolation_rejected():
    res = check_proxy_auth_bleed({"authenticated": True, "upstream": "https://example.invalid/mcp"})
    assert res["ok"] is False
    assert "AUTH_ISOLATION_NOT_DECLARED" in _rules(res)


def test_proxy_strip_headers_isolation_valid():
    res = check_proxy_auth_bleed({
        "auth_required": True, "strip_headers": ["Authorization"],
        "forward_headers": ["X-Trace-Id"]})
    assert res["ok"] is True and res["findings"] == []


# --- 3. audit_tool_annotations (MCP Inspector #3333 signal) ---

def test_tool_annotations_valid():
    tools = [
        {"name": "lookup", "annotations": {"readOnlyHint": True},
         "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}}},
        {"name": "create_invoice", "annotations": {"readOnlyHint": False},
         "inputSchema": {"type": "object", "properties": {
             "amount": {"type": "number"}, "idempotency_key": {"type": "string"}}}},
    ]
    res = audit_tool_annotations(tools)
    assert res["ok"] is True and res["tools_checked"] == 2


def test_tool_without_readonly_hint_rejected():
    res = audit_tool_annotations([{"name": "mystery", "inputSchema": {"properties": {}}}])
    assert res["ok"] is False
    assert "MISSING_READONLY_HINT" in _rules(res)


def test_write_tool_without_idempotency_key_rejected():
    res = audit_tool_annotations([{
        "name": "delete_thing", "annotations": {"readOnlyHint": False},
        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}}}])
    assert res["ok"] is False
    assert "MISSING_IDEMPOTENCY_KEY" in _rules(res)
    assert "MISSING_READONLY_HINT" not in _rules(res)


def test_destructive_tool_without_idempotency_key_rejected():
    res = audit_tool_annotations([{
        "name": "purge", "annotations": {"readOnlyHint": True, "destructiveHint": True},
        "inputSchema": {"properties": {}}}])
    assert "MISSING_IDEMPOTENCY_KEY" in _rules(res)


def test_flat_readonly_hint_accepted():
    res = audit_tool_annotations([{"name": "flat", "readOnlyHint": True, "inputSchema": {"properties": {}}}])
    assert res["ok"] is True


# --- 4. audit_server_manifest (MCP Inspector #3332 signal) ---

def test_manifest_exact_pins_valid():
    res = audit_server_manifest({"packages": [
        {"registryType": "pypi", "identifier": "chainguard-mcp", "version": "1.5.0"},
        {"registryType": "npm", "identifier": "@scope/mcp-server", "version": "2.0.1"},
    ]})
    assert res["ok"] is True and res["packages_checked"] == 2


def test_manifest_remote_only_valid():
    res = audit_server_manifest({"name": "x", "remotes": [{"type": "streamable-http", "url": "https://example.invalid/mcp"}]})
    assert res["ok"] is True and res["packages_checked"] == 0


@pytest.mark.parametrize("registry", ["pypi", "npm"])
def test_package_without_version_rejected(registry):
    res = audit_server_manifest({"packages": [{"registryType": registry, "identifier": "some-package"}]})
    assert res["ok"] is False
    assert "UNPINNED_VERSION" in _rules(res)


@pytest.mark.parametrize("version", ["latest", "*", "^1.2.3", "~1.2.3", ">=1.0.0", "1.x"])
def test_package_floating_version_rejected(version):
    res = audit_server_manifest({"packages": [
        {"registryType": "npm", "identifier": "some-package", "version": version}]})
    assert res["ok"] is False
    assert "UNPINNED_VERSION" in _rules(res)


def test_pypi_range_version_rejected():
    res = audit_server_manifest({"packages": [
        {"registryType": "pypi", "identifier": "some-package", "version": ">=1.0,<2"}]})
    assert "UNPINNED_VERSION" in _rules(res)


def test_npm_embedded_latest_rejected():
    res = audit_server_manifest({"packages": [
        {"registryType": "npm", "identifier": "some-package@latest", "version": "latest"}]})
    assert "UNPINNED_VERSION" in _rules(res)


def test_floating_runtime_hint_rejected():
    res = audit_server_manifest({"packages": [{
        "registryType": "npm", "identifier": "some-package", "version": "1.2.3",
        "runtimeHint": "npx -y some-package@latest"}]})
    assert "FLOATING_EXECUTABLE" in _rules(res)
