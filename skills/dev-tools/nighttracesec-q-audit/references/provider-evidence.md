# Provider evidence protocol

Use primary provider documentation, release notes, product API references, security statements, or a written response from the provider. If the claim cannot be tied to a version and service boundary, record `unknown` or `planned`.

For every relevant provider, capture:

1. Provider, product/service/SKU, deployment region, and version or release channel.
2. PQC algorithm/profile, protocol layer, operation (signature or key establishment), and exact client/server side support.
3. State: generally available/deployed, preview/beta, roadmap, unsupported, or unknown.
4. Default versus opt-in behavior, configuration flags, compatibility and fallback rules.
5. Cryptographic module validation, if claimed: certificate identifier, module version, operating mode, and the boundary covered. Do not infer this from an algorithm name or cloud provider brand.
6. Interoperability evidence, migration dates, support lifecycle, known limits, and source URL.
7. Date checked and analyst. Re-check time-sensitive claims before a decision or publication.

Do not probe provider systems or change cloud settings during a repository assessment. Ask the owner before accessing private consoles. Do not report a contract, certification, or compliance conclusion from marketing text alone.
