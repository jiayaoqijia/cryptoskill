# Security Policy

## Scope & Zero-Custody Architecture

`@marsedge/mcp-server` (`https://github.com/akgod/marsedge-mcp`) and the public MarsEdge Agent Gateway (`https://marsedge.vip/mcp` and `https://marsedge.vip/api/agent/v1/*`) are **strictly read-only market analytics interfaces**:

- **Zero exchange private keys or API secrets**: Public MCP and OpenAPI tools require no authentication, API keys, wallet seed phrases, or exchange trading credentials.
- **Non-custodial boundary**: Optional self-hosted bot diagnostics (`MARSEDGE_BOT_URL`) connect only to a user-operated local/private instance when explicitly configured by the operator.

## Supported Versions

| Version | Supported |
| ------- | --------- |
| `1.2.x` | Yes       |
| `< 1.2` | Upgrade to `>= 1.2.0` |

## Reporting a Vulnerability

Please report suspected security vulnerabilities privately rather than opening a public GitHub issue:

- **Email**: `support@marsedge.vip`
- **RFC 9116 Security Policy**: `https://marsedge.vip/.well-known/security.txt`

Include reproduction steps, affected endpoint or file path, and potential impact. We acknowledge reports within 48 hours and publish coordinated fixes promptly.
