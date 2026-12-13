# WLM-agenterna på yurakucho

Parallella med Abadyls agenter men helt skilda: egen klon (`E:\agents\wlm-okf`), egna index och tillstånd
(`E:\agents\wlm\state\`), egen config (`E:\agents\wlm\config\settings_wlm.json`), egna rapporter
(`E:\agents\wlm\reports\` och `\\desiworld\mejiro\agents_reports_wlm\`) och egna schemalagda uppgifter.
Det enda som delas är maskinen och Ollama. WLM har en egen Python-miljö, `E:\agents\wlm\venv`
(`pip install requests rapidfuzz python-docx pypdf pyyaml python-pptx`).

Agenterna läser arkivet och skriver bara rapporter. `wlm_gemensamt.skrivbar()` vägrar varje sökväg i arkivet.

| Uppgift | När | Skript | Rapporter |
|---|---|---|---|
| WLM-Watch | varje natt 02:00 | `wlm_watch.py` | `watch_<datum>.md`, `watch_<datum>_changes.csv` |
| WLM-Luckagent | varje natt 05:00 | `../luckagent_arkiv.py` + `../efter.py`, commit och push | `luckagent_<datum>.log` |
| WLM-Dupscan | söndagar 00:30 | `wlm_dupscan.py` | `duplicates_<tid>.csv`, `dupsummary_<tid>.md` |
| WLM-Kallinventering | lördagar 00:30 | `wlm_kallinventering.py` (Ollama, gemma4:31b) | `arkivkallor_<datum>.csv`, `.md` |

Abadyls tider (Watch ca 03:00, Luckagent 04:00) ligger mellan WLM:s, så GPU:n inte krockar.
Allt körs via `kor.ps1 -Agent <namn>`, som också kopierar rapporterna till NAS.

## Installera
Inloggad på yurakucho: `powershell -NoProfile -ExecutionPolicy Bypass -File installera_wlm.ps1`.
Skriptet skriver inte över något som finns och visar vad som saknas.

## Arkivet
`arkiv` i configen är `\\desiworld\wlm`, alltså Synology-spegeln av `H:\wlm` på meguru
(envägs, "endast uppladdning", ta inte bort på NAS). Den finns inte ännu (2026-12-12). Tills den finns avbryter agenterna
med ett meddelande i loggen och gör ingenting. Vill du hellre peka på en annan sökväg: ändra `arkiv` i configen.

## Molndelarna (körs av Claude i molnet, inte här)
* Luckagentens webbdel: `../luckagent_webb.md`
* Notion-spegeln (databasen *WLM OKF*): `../notion_synk.md`
