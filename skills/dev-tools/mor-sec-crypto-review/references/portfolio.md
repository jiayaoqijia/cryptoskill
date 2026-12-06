# Portfolio mode (GitHub org / GitLab group)

Goal: rank many repos by PQC risk so the organisation knows where to start, then deep-dive the top few.

1. **List repos** (confirm the scope with the user first, since orgs can be large):
   - GitHub: `gh repo list <org> --limit 500 --no-archived --json name,url,primaryLanguage,pushedAt`
   - GitLab: `glab repo list -g <group> --per-page 100 --all` (add `--include-subgroups` if wanted), or the API `GET /groups/:id/projects?include_subgroups=true&archived=false`
   - Skip forks and archived repos unless asked; mention how many were skipped.
2. **Shallow-clone each** into a temp dir (`--depth 1`) and run the scan plus a no-triage render. Run them in parallel batches of ~8. Skip a repo that fails to clone and record it.
   ```bash
   python3 <skill-dir>/scripts/scan.py <clone> --out <out>/<repo>/scan.json
   echo '{"profile": {"regimes": [...], "data_shelf_life_years": N, "assumptions": ["portfolio pass, untriaged"]}}' > <out>/profile.json
   python3 <skill-dir>/scripts/emit.py render <out>/<repo>/scan.json --triage <out>/profile.json --out <out>/<repo>
   ```
   Use one shared profile for the whole org (asked once), so scores are comparable.
3. **Roll up:** `python3 <skill-dir>/scripts/emit.py portfolio <out>/* --out <out>/_portfolio` produces `portfolio.md`/`.html`, ranked worst-first.
4. **Add the cross-repo view in your summary** (not computed by the script; derive it from the per-repo `scan.json` files):
   - shared libraries and versions appearing in many repos (one upgrade fixes many);
   - shared base images;
   - edge/TLS-terminating repos (ingress, gateways, IaC), which give the highest leverage for hybrid KEX;
   - repos with committed keys (Critical everywhere).
5. **Offer a deep-dive** (full mode with triage) on the top 3–5 repos.

Untriaged scores are noisier (false positives aren't dismissed). Say so, and treat the ranking as a prioritisation aid, not a verdict.
