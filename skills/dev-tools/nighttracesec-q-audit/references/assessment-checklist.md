# Assessment checklist

Use this checklist to prevent an algorithm-name scan from being mistaken for a readiness assessment.

## Inventory domains

- Application code and configuration: signatures, key exchange, TLS, certificates, SSH, VPN, secure boot, code signing, update channels, identity, secrets, backups, and cryptographic libraries.
- Build/release chain: CI runners, artifact signing, package registries, release provenance, signing keys, dependency and toolchain updates.
- Deployed services: managed TLS, KMS/HSM, identity providers, databases, message brokers, gateways, endpoints, and vendor-managed appliances.
- Data: confidentiality lifetime, volume, external exposure, integrity and authentication requirements, and retention/deletion policy.

## Evidence states

| State | Meaning |
|---|---|
| `confirmed` | The mechanism and active deployment are supported by direct evidence. |
| `partial` | Some profile/capability is evidenced, but a required boundary, parameter, or deployment state is not. |
| `planned` | A dated vendor or owner roadmap exists, but the capability is not shown as deployed. |
| `unknown` | Evidence is absent, ambiguous, inaccessible, or not independently reproducible. |
| `not_applicable` | The control does not apply to this scoped component; document why. |

Do not transform `unknown` into `confirmed` or `not applicable` just because no match was found.

## Risk and migration considerations

For each confirmed or plausible use, document: role; asset/data; lifetime; trust boundary; policy source; algorithm, parameters, mode, API, provider, library version and configuration; certificate/key lifecycle; protocol negotiation; client/server compatibility; performance and message-size effects; test coverage; rollback and incident path.

Prioritize based on organization-specific impact and applicable deadlines. Consider harvest-now-decrypt-later for long-lived confidential data, but do not use it to misclassify signatures (which do not provide confidentiality). Include owner, dependency, and migration sequencing. A project may need vendor replacement, a supported protocol upgrade, a key-management change, an application migration, or no action in the present scope.
