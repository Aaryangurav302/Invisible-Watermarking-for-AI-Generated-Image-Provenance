# Push the important parts of the RBP project to GitHub.
# Usage:  .\push_to_github.ps1 -RepoUrl https://github.com/<you>/<repo>.git
#   (create an EMPTY repo on GitHub first - no README/license)
param(
    [Parameter(Mandatory = $true)][string]$RepoUrl,
    [string]$Branch = "main",
    [string]$Message = "Initial commit: watermarking methods, benchmark, results"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".git")) {
    git init -b $Branch
}

git add -A
Write-Host "`nFiles that will be committed:" -ForegroundColor Cyan
git diff --cached --name-only

$answer = Read-Host "`nProceed with commit and push? (y/n)"
if ($answer -ne "y") { Write-Host "Aborted."; exit 1 }

git commit -m $Message
if ($LASTEXITCODE -ne 0) { Write-Host "Commit failed - fix the error above, then rerun." -ForegroundColor Red; exit 1 }

$remotes = git remote
if ($remotes -contains "origin") {
    git remote set-url origin $RepoUrl
} else {
    git remote add origin $RepoUrl
}

git branch -M $Branch
git push -u origin $Branch
Write-Host "`nDone - pushed to $RepoUrl ($Branch)" -ForegroundColor Green
