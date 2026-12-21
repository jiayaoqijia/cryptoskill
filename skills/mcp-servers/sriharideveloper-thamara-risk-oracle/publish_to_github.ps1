$ErrorActionPreference = "Stop"
Write-Host "Checking GitHub CLI auth..." -ForegroundColor Cyan
gh auth status 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Refreshing GitHub CLI auth (follow interactive prompt once)..." -ForegroundColor Yellow
    gh auth refresh -h github.com -s repo
    if ($LASTEXITCODE -ne 0) {
        gh auth login -h github.com -s repo
    }
}
Write-Host "Creating public repo sriharideveloper/thamara-mcp and pushing main..." -ForegroundColor Cyan
$env:GIT_HTTP_SSL_BACKEND = "openssl"
gh repo create sriharideveloper/thamara-mcp --public --description "Calibrated market crash-risk, CVaR & Mean-CVaR MCP server, SKILL.md & zero-dep SDKs" --source . --remote origin --push
Write-Host "Done! Verify at https://github.com/sriharideveloper/thamara-mcp" -ForegroundColor Green
