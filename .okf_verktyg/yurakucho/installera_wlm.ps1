# Installerar WLM-agenterna på yurakucho. Kör en gång, inloggad som Michael, i en vanlig PowerShell:
#   powershell -NoProfile -ExecutionPolicy Bypass -File <sökväg>\installera_wlm.ps1
# (t.ex. från \\meguru\... eller efter att ha klonat repot). Kan köras om: inget som finns skrivs över.
#
# Skapar: E:\agents\wlm\{config,state,reports}, klonen E:\agents\wlm-okf (om den saknas),
#         E:\agents\wlm\config\settings_wlm.json (om den saknas) och de schemalagda uppgifterna nedan
#         (bara de som inte redan finns). Rör inga Abadyl-mappar, -index eller -uppgifter.
# Uppgifterna körs bara när du är inloggad (som Abadyls), förskjutna från Abadyls tider så att GPU:n inte krockar.
$ErrorActionPreference = "Stop"
$root = "E:\agents\wlm"; $repo = "E:\agents\wlm-okf"
foreach ($d in "$root\config", "$root\state", "$root\reports") { New-Item -ItemType Directory -Force $d | Out-Null }
if (-not (Test-Path "$repo\.git")) {
  git clone -b main https://github.com/mxsichael/wlm-okf.git $repo
  git -C $repo config --local core.autocrlf input
} else { "Klonen finns redan: $repo" }
$cfg = "$root\config\settings_wlm.json"
if (-not (Test-Path $cfg)) { Copy-Item "$repo\.okf_verktyg\yurakucho\settings_wlm.json" $cfg; "Skapade $cfg" } else { "Finns redan: $cfg (lämnas orörd)" }
$c = Get-Content $cfg -Raw -Encoding UTF8 | ConvertFrom-Json

"--- kontroller"
"python: " + (Test-Path $c.python)
"arkiv $($c.arkiv): " + (Test-Path $c.arkiv) + "   (saknas den: sätt upp Synology-spegeln av H:\wlm eller ändra 'arkiv' i $cfg)"
"NAS-rapporter $($c.rapporter_nas): " + (Test-Path $c.rapporter_nas)
try { $m = (Invoke-RestMethod "$($c.ollama)/api/tags").models.name; "ollama-modell $($c.modell): " + ($m -contains $c.modell) } catch { "ollama svarar inte på $($c.ollama)" }
& $c.python -I -c "import requests, rapidfuzz, docx, pypdf, yaml; print('python-paket: ok')"
& $c.python -I -c "import pptx" 2>$null; if ($LASTEXITCODE) { "python-pptx saknas (pptx-filer hoppas över tills: $($c.python) -m pip install python-pptx)" }

$kor = "$repo\.okf_verktyg\yurakucho\kor.ps1"
$uppg = @(
  @{ Namn = "WLM-Watch";           Agent = "watch";           Trigger = New-ScheduledTaskTrigger -Daily -At "02:00" },
  @{ Namn = "WLM-Luckagent";       Agent = "luckagent";       Trigger = New-ScheduledTaskTrigger -Daily -At "05:00" },
  @{ Namn = "WLM-Dupscan";         Agent = "dupscan";         Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At "00:30" },
  @{ Namn = "WLM-Kallinventering"; Agent = "kallinventering"; Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At "00:30" }
)
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 6)
"--- schemalagda uppgifter"
foreach ($u in $uppg) {
  if (Get-ScheduledTask -TaskName $u.Namn -ErrorAction SilentlyContinue) { "$($u.Namn): finns redan, lämnas orörd"; continue }
  $a = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$kor`" -Agent $($u.Agent)"
  Register-ScheduledTask -TaskName $u.Namn -Action $a -Trigger $u.Trigger -Principal $p -Settings $s `
    -Description "WLM-agent ($($u.Agent)): läser $($c.arkiv), skriver bara rapporter. Skild från Abadyl." | Out-Null
  "$($u.Namn): skapad"
}
"--- klart. Provkör gärna: powershell -NoProfile -ExecutionPolicy Bypass -File `"$kor`" -Agent watch"
