# Kör en WLM-agent på yurakucho och kopierar rapporterna till NAS. Anropas av de schemalagda WLM-uppgifterna.
#   powershell -NoProfile -ExecutionPolicy Bypass -File E:\agents\wlm-okf\.okf_verktyg\yurakucho\kor.ps1 -Agent watch
# Agent: dupscan | watch | kallinventering | luckagent
# Helt skild från Abadyl: egen klon, egna index, egna rapporter. Ingen nyckel i den här filen.
param([Parameter(Mandatory)][ValidateSet('dupscan','watch','kallinventering','luckagent')][string]$Agent)
$ErrorActionPreference = "Continue"
$cfgPath = "E:\agents\wlm\config\settings_wlm.json"
$c = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
$repo = $c.bundle; $py = $c.python; $rap = $c.rapporter_lokalt
New-Item -ItemType Directory -Force $rap | Out-Null
$log = Join-Path $rap "$($Agent)_$(Get-Date -f yyyy-MM-dd).log"
"=== $(Get-Date -f s) $Agent" | Add-Content $log -Encoding UTF8
Set-Location $repo
git pull --rebase --autostash -q *>> $log
$dir = Join-Path $repo ".okf_verktyg\yurakucho"
$fore = Get-Date
switch ($Agent) {
  'dupscan'         { & $py -I -X utf8 "$dir\wlm_dupscan.py" --config $cfgPath *>> $log }
  'watch'           { & $py -I -X utf8 "$dir\wlm_watch.py" --config $cfgPath *>> $log }
  'kallinventering' { & $py -I -X utf8 "$dir\wlm_kallinventering.py" --config $cfgPath *>> $log }
  'luckagent'       {
    if (-not (Test-Path $c.arkiv)) { "Arkivet $($c.arkiv) nås inte; luckagenten körs inte." | Add-Content $log; break }
    & $py -I -X utf8 "$repo\.okf_verktyg\luckagent_arkiv.py" --bundle $repo --arkiv $c.arkiv `
        --index (Join-Path $c.tillstand "wlm_arkivtext.sqlite") --modell $c.modell --max $c.luckagent.max *>> $log
    & $py -I -X utf8 "$repo\.okf_verktyg\efter.py" $repo (Join-Path $c.tillstand "graf_luckagent.html") okf/ *>> $log
    git add -A *>> $log
    git -c user.name="yurakucho luckagent" -c user.email="luckagent@wlm.okf" commit -q -m "Luckagent (arkiv): underlag till öppna luckor" *>> $log
    git push -q *>> $log
  }
}
# kopiera nya rapporter (och loggen) till NAS-mappen för WLM, aldrig till Abadyls
if (Test-Path $c.rapporter_nas) {
  Get-ChildItem $rap -File | Where-Object { $_.LastWriteTime -ge $fore -or $_.FullName -eq $log } |
    Copy-Item -Destination $c.rapporter_nas -ErrorAction SilentlyContinue
} else { "NAS-mappen $($c.rapporter_nas) saknas; rapporterna ligger kvar i $rap." | Add-Content $log }
