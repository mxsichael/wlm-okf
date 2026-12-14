# Sätter upp WLM-översikten på meguru (port 8092, bara lokala nätet). Kör inloggad som mxsichael:
#   powershell -NoProfile -ExecutionPolicy Bypass -File H:\agents\wlm_okf_webb\wlm-okf\.okf_verktyg\oversikt\installera_oversikt.ps1
# Skriver inte över befintliga schemalagda uppgifter eller brandväggsregler.
$ErrorActionPreference = "Stop"
$kod = $PSScriptRoot
New-Item -ItemType Directory -Force "H:\agents\oversikt\wlm\data" | Out-Null

"1. Första insamlingen (full, några minuter)"
& "$kod\kor_insamling.ps1" -Projekt wlm
if (-not (Test-Path "H:\agents\oversikt\wlm\data\status.json")) { "status.json skapades inte, se H:\agents\oversikt\wlm\insamling.log"; exit 1 }

"2. Startar containern (compose-projekt wlm-oversikt)"
Push-Location $kod; docker compose up -d --build; Pop-Location

"3. Schemalagda uppgifter"
$user = "$env:USERDOMAIN\$env:USERNAME"
$p = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$uppg = @(
  @{ Namn = "Oversikt-WLM-Natt";  Arg = "";       Trigger = New-ScheduledTaskTrigger -Daily -At "05:45" },
  @{ Namn = "Oversikt-WLM-Snabb"; Arg = " -Snabb"; Trigger = New-ScheduledTaskTrigger -Once -At "00:07" -RepetitionInterval (New-TimeSpan -Minutes 15) }
)
foreach ($u in $uppg) {
  if (Get-ScheduledTask -TaskName $u.Namn -ErrorAction SilentlyContinue) { "$($u.Namn): finns redan, lämnas orörd"; continue }
  $a = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$kod\kor_insamling.ps1`" -Projekt wlm$($u.Arg)"
  Register-ScheduledTask -TaskName $u.Namn -Action $a -Trigger $u.Trigger -Principal $p -Settings $s | Out-Null
  "$($u.Namn): skapad"
}

"4. Brandvägg: port 8092 bara från lokala nätet"
$regel = "WLM-oversikt 8092 (lokalt nät)"
if (Get-NetFirewallRule -DisplayName $regel -ErrorAction SilentlyContinue) { "$regel finns redan" }
else {
  try { New-NetFirewallRule -DisplayName $regel -Direction Inbound -Protocol TCP -LocalPort 8092 -RemoteAddress LocalSubnet -Action Allow -Profile Private | Out-Null; "$regel skapad" }
  catch { "Kunde inte skapa brandväggsregeln (kräver administratör). Kör som administratör: New-NetFirewallRule -DisplayName '$regel' -Direction Inbound -Protocol TCP -LocalPort 8092 -RemoteAddress LocalSubnet -Action Allow -Profile Private" }
}

"5. Kontroll"
Start-Sleep 3
try { (Invoke-WebRequest -UseBasicParsing "http://192.168.1.81:8092/halsa").Content } catch { "Svarar inte än: $_" }
"Klart: http://192.168.1.81:8092/"
