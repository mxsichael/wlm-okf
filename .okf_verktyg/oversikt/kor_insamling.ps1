# Kör insamlingen för WLM-översikten. Schemaläggs på meguru (bara när inloggad, så att NAS-sökvägarna nås):
#   Oversikt-WLM-Natt   dagligen 05:45   -> kor_insamling.ps1 -Projekt wlm
#   Oversikt-WLM-Snabb  var 15:e minut   -> kor_insamling.ps1 -Projekt wlm -Snabb
# Skriptet läser bara material, rapporter och bundle; det skriver bara i projektets utdatamapp.
# Bara standardbiblioteket behövs, så systemets Python används (ingen delad venv med Abadyl).
param([string]$Projekt = "wlm", [switch]$Snabb, [string]$Python = "python")
$kod = $PSScriptRoot
$logg = "H:\agents\oversikt\$Projekt\insamling.log"
New-Item -ItemType Directory -Force (Split-Path $logg) | Out-Null
$argument = @("-I", "-X", "utf8", "$kod\insamla.py", "--konfig", "$kod\projekt\$Projekt.json")
if ($Snabb) { $argument += "--snabb" }
"$(Get-Date -f s) start $(if ($Snabb) {'snabb'} else {'full'})" | Add-Content $logg
& $Python @argument 2>&1 | Add-Content $logg
