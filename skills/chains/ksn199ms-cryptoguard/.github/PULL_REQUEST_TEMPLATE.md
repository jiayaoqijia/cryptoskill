## Summary

Describe the changes made and which modules, schemas, rules, or references are affected.

## Verification Checklist

- [ ] `python scripts/validate_skill.py --root .` passes
- [ ] `python -m unittest discover -s tests -v` passes
- [ ] No real secrets, keys, credentials, or proprietary rules included
- [ ] Standards citations include official URL, revision/publication date, and errata notes (if applicable)
- [ ] New or modified behavior includes positive and negative synthetic fixtures

## Security & Scope Notes

Confirm whether any changes affect authorization checks, secret redaction, or remediation approval gates.
