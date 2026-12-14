# Översikt (dashboard) för WLM

Kopierad från mallen i `abadyl-okf/.okf_verktyg/oversikt`. `insamla.py`, `server.py`, `index.html` och `Dockerfile` är oförändrade; det WLM-specifika ligger i `projekt/wlm.json`, `docker-compose.yml` och `kor_insamling.ps1`. Uppdateras mallen: kopiera de fyra filerna igen.

En sida per projekt som visar **hur mycket material som finns** (bilder, texter, film, ljud, 3D, kod, paket, övrigt; per rotmapp och undermapp) och **vad agenterna har gjort** (senaste körning, i fas eller försenad, utdrag ur senaste rapport), plus luckor, förslag att granska och senaste händelser ur OKF-bundlens `log.md`.

Allt projektspecifikt ligger i `projekt/<namn>.json`. Koden innehåller inga projektnamn, så samma mapp kan kopieras till ett annat projekts repo (t.ex. WLM) med en egen konfiguration, egen port och egen datamapp. Projekt blandas aldrig: varje instans läser bara de sökvägar dess egen konfiguration pekar på.

## Delar

| Fil | Vad den gör |
|---|---|
| `insamla.py` | Läser materialmappar, agentrapporter, git-logg och bundle. Skriver **bara** `status.json`, `historik.jsonl` och `utdrag/` i utdatamappen. Raderar och flyttar aldrig något. Bara standardbiblioteket. |
| `server.py` | Läsande webbserver: serverar `index.html` och filerna i datamappen, inget annat (ingen mapplistning, ingen åtkomst till arkivet). |
| `index.html` | Själva sidan. Laddar om sig var 5:e minut. Ljust och mörkt läge följer datorn. |
| `docker-compose.yml`, `Dockerfile` | Kör servern i en container på meguru (compose-projekt `wlm-oversikt`), bara på lokala nätet. |
| `kor_insamling.ps1` | Kör insamlingen (full eller `-Snabb`) med systemets Python och loggar. |
| `projekt/wlm.json` | WLM-instansen. |
| `installera_oversikt.ps1` | Första insamling, container, schemalagda uppgifter och brandväggsregel på meguru. |

## Konfiguration (`projekt/<namn>.json`)

- `projekt`, `undertitel`: rubrik.
- `utdatamapp`: var status.json hamnar (samma mapp monteras i containern).
- `material`: lista av `{namn, sokvag, max_sekunder, hoppa_over}`. `hoppa_over` är mappnamn som inte räknas, var de än ligger (t.ex. `.SynologyWorkingDirectory`). Mappar som inte nås visas som "inte nåbar just nu".
- `rapportmapp`: där agenternas rapporter ligger.
- `okf.bundle`: lokal klon av OKF-repot (för luckor, förslag och logg). Kan utelämnas.
- `agenter`: `{namn, beskrivning, schema, var, rapport (filmönster), git (text i commit-meddelandet), forvantad_timmar}`. `forvantad_timmar: null` betyder "körs vid behov" (aldrig försenad).
- `lankar`: länkar längst ned.

## WLM på meguru (lokala nätet, http://192.168.1.81:8092/)

Insamlingen körs direkt i Windows på meguru (inte i containern), så att den når `H:\wlm` och `\\desiworld\mejiro\agents_reports_wlm` med din inloggning. Containern ser bara datamappen `H:\agents\oversikt\wlm\data`.

Inloggad på meguru, efter att synka.ps1 har hämtat den här mappen till `H:\agents\wlm_okf_webb\wlm-okf`:

    powershell -NoProfile -ExecutionPolicy Bypass -File H:\agents\wlm_okf_webb\wlm-okf\.okf_verktyg\oversikt\installera_oversikt.ps1

Skriptet kör första insamlingen, startar containern, skapar `Oversikt-WLM-Natt` (dagligen 05:45, full) och `Oversikt-WLM-Snabb` (var 15:e minut, bara agentdelen), och en brandväggsregel som släpper in port 8092 bara från lokala nätet (kräver administratör; annars skrivs kommandot ut).

Portar på meguru: 8090 Abadyl-grafen, 8091 WLM-grafen, 8092 WLM-översikten, 8093 Abadyl-översikten.
