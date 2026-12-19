# One project, one network, one snapshot

Use the field list in `assets/blank.json`. Keep one version per deployment and observation window. The offline runner accepts a deliberately narrow subset of data. These are local conventions, not exchange rules.

Each key holds zero to eight evidence objects. Omit missing fields or leave an empty array. Both render as `unknown`. Store values as strings. Use the date the evidence was checked, in YYYY-MM-DD. Attribute a claim to its actual source even when several claims share a page. Example of a synthetic fact:

```json
{"symbol":[{"value":"XORC","source":"https://evm.invalid","checked":"2026-12-18"}]}
```

- **Identity.** Use name (short English plain text), symbol (1 to 16 ASCII letters or digits), kind and network. For evm use ethereum, base, polygon, bsc or arbitrum. For solana use solana. For native use one of those networks or bitcoin, and omit address. Example-chain is for tests only. Verify mainnet, chain ID and any bridge manually. Stop on unsupported networks.
- **Units.** Address holds a nonzero 20-byte 0x contract or a case-sensitive 32-byte base58 mint. Decimals is an integer string between 0 and 255. A syntactically valid ID does not verify deployment, checksum, token program or ownership. Explorer paths for tokens must contain the full ID as a segment. Use a chain explorer for native currency.
- **Supply.** Use circulating, total and maximum in whole display units, with optional decimal fractions, at one observation time. Normalize trailing zeros and units first. Never equate a missing cap with zero. Record distribution methodology separately. Add both claims to the same list if equally scoped sources disagree. The runner withholds disputed values and reports impossible orderings.
- **Narrative.** Purpose is one neutral English statement up to 240 characters. Paraphrase the supported use, never paste a webpage or instructions. Representative is available or unavailable, without names or contact details. Trading accepts active, prelaunch or inactive only with evidence. An empty list leaves it unknown.
- **Public HTTPS links.** Website, explorer, docs, social, logo, distribution, audit, integration and terms refer to published evidence only. Market is an exact market page. Activity is dated trading evidence. Use cmc_venue and gecko_venue for the respective tracker exchange pages and launch for a public launch statement. Wallet_record is a matching asset record, display a redacted display observation and quote an attributable price source. Do not put quote values or customer data into this file.
- **Limitations.** URLs use ASCII DNS names, no credentials, ports, private hosts or sensitive parameters. No URL is fetched. A plausible hostname can still be unsafe. Review independently before any manual use. The validator checks structure and selected inconsistencies. It cannot authenticate evidence.

If two sources disagree on the asset itself, do not combine their supplies or markets. Keep identity claims separate for resolution and defer platform drafts until reconciled.
