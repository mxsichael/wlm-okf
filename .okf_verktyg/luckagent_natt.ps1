# Nattlig luckagent (arkivdelen) för WLM på yurakucho. Schemalagd uppgift "WLM-Luckagent", 05:00, bara när inloggad.
# Helt skild från Abadyl: egen klon, eget index, egna rapporter.
# Klon: E:\agents\wlm-okf (git-inloggning via Git Credential Manager; ingen nyckel i den här filen).
$ErrorActionPreference = "Continue"
$repo  = "E:\agents\wlm-okf"
$arkiv = "\\desiworld\mejiro\wlm"          # NAS-spegeln av H:\wlm på meguru (justera om sökvägen blir en annan)
$py    = "E:\agents\venv\Scripts\python.exe"
$rap   = "E:\agents\wlm\reports"
New-Item -ItemType Directory -Force $rap | Out-Null
$log   = "$rap\luckagent_$(Get-Date -f yyyy-MM-dd).log"
Set-Location $repo
git pull --rebase --autostash -q *>> $log
& $py -I -X utf8 "$repo\.okf_verktyg\luckagent_arkiv.py" --bundle $repo --arkiv $arkiv `
    --index "E:\agents\wlm\state\wlm_arkivtext.sqlite" --modell "gemma4:31b" --max 5 *>> $log
& $py -I -X utf8 "$repo\.okf_verktyg\efter.py" $repo "E:\agents\wlm\state\graf_luckagent.html" okf/ *>> $log
git add -A *>> $log
git -c user.name="yurakucho luckagent" -c user.email="luckagent@wlm.okf" commit -q -m "Luckagent (arkiv): underlag till öppna luckor" *>> $log
git push -q *>> $log
Copy-Item $log "\\desiworld\mejiro\agents_reports_wlm\" -ErrorAction SilentlyContinue
