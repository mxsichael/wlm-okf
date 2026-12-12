# Synkar bundlen på meguru med GitHub (mxsichael/wlm-okf). Körs som schemalagd uppgift var 10:e minut.
# Använder Windows inloggning för git (Git Credential Manager); ingen nyckel eller token ligger i den här filen.
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repo
git pull --rebase --autostash -q 2>&1 | Out-String | ForEach-Object { if ($_.Trim()) { Add-Content "$repo\..\synk.log" "$(Get-Date -f s) pull: $_" } }
git push -q 2>&1 | Out-String | ForEach-Object { if ($_.Trim()) { Add-Content "$repo\..\synk.log" "$(Get-Date -f s) push: $_" } }
