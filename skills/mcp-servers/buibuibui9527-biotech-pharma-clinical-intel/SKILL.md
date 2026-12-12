---
name: biotech-pharma-clinical-intel
description: Research chemical compounds (NIH PubChem SMILES/MW/XLogP), peer-reviewed biomedical papers (NIH PubMed), ClinicalTrials.gov active trials, and OpenFDA drug/device recalls via zero-key Remote MCP.
---

# Biotech, Pharma & Clinical Research Intelligence Skill

Equip healthcare researchers, pharma analysts, and biomedical AI agents with real-time official US government life-science databases (**NIH PubChem + NIH PubMed + ClinicalTrials.gov + OpenFDA + NPI Registry**) with zero API keys.

## Zero-Key Remote MCP Setup
```json
{
  "mcpServers": {
    "b2b-x402-gateway": {
      "command": "npx",
      "args": ["-y", "github:buibuibui9527/b2b-x402-mcp-gateway"]
    }
  }
}
```
Or Streamable HTTP endpoint: `https://b2b-x402-gateway.lushha21.workers.dev/mcp`

## Core Tools & Parameters
- `pubchem_compound_intel` (`compound`, e.g. `aspirin`, `metformin`): CID, molecular formula/weight, canonical SMILES, IUPAC name, XLogP, H-bond counts.
- `pubmed_biomedical_intel` (`query`, `maxItems`): Latest peer-reviewed biomedical papers, journals, authors, and PMID links.
- `clinical_trials` (`query`, `status`, `maxItems`): Live ClinicalTrials.gov Phase I–IV trials, sponsors, and recruiting status.
- `openfda_recalls` (`query`, `maxItems`): Official US FDA drug, food, and medical-device enforcement recalls.
- `npi_healthcare` (`query`, `state`): Official US healthcare provider NPI directory lookup.

## Live Sandboxes & Direct Shop
- **Live Browser Sandbox**: https://b2b-x402-gateway.lushha21.workers.dev/tools/pubchem-compound-intel
- **72-API Gateway & Direct Shop**: https://b2b-x402-gateway.lushha21.workers.dev/shop
- **48h Custom Endpoint ($49 on Contra)**: https://contra.com/s/UUbqrsEY-add-your-public-api-or-data-source-to-mcp-and-api-gateway-48h
