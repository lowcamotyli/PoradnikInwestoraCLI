param(
    [string]$Branch = "main"
)

$ErrorActionPreference = "Stop"

Write-Host "Fetching updates from upstream..." -ForegroundColor Cyan
git fetch upstream

Write-Host "Merging upstream/$Branch into current branch..." -ForegroundColor Cyan
git merge "upstream/$Branch"

Write-Host "Done." -ForegroundColor Green
