# Överlämning: WLM-uppsättningen (2026-12-12)

Startades i en tråd i Abadyl-projektet och flyttas till WLM-projektet. Inget i den här bundlen delas med Abadyl.

## Beslut från Michael
* WLM = Wandering Landscape Machine, med Andreas (Andi) Siess. Nuvarande maskin: Umbra Machine.
* Helt parallellt med Abadyl: egna mappar, repo, nyckel, rapportmappar, index och schemalagda uppgifter.
* Andi skriver inte i grafen nu; svenska. Bara `human:michael-johansson` granskar.
* Skrivandet = dokumentation av ett pågående forskningsprojekt, underlag för artiklar, bokkapitel och katalogtexter → lagren `dokumentation/` och `utflode/`.
* Material: `H:\wlm` på meguru (inklusive `H:\wlm\_google_drive`, nedladdad från Drive-mappen "WLM", id 1JdOAOSHVTi2bl4Qd6SrlpuhKu2sZbmB4). Spridda "Wlm"-mappar på Drive hoppas över; Michael flyttar in relevanta själv.
* Synology: rekommenderat envägs meguru → NAS ("endast uppladdning", ta inte bort på NAS). Inget flyttas i `H:\wlm`.
* Agenter rapporterar och föreslår, raderar eller flyttar aldrig original.

## Gjort
* Bundle-skelett, verktyg kopierade från abadyl-okf med `x-wlm-`, register dokumentation|maskin|plats|metod|lucka, `x-wlm-rost`.
* `utflode_in.py` (motsvarar Abadyls kapitel_in.py) versionerar texter i `utflode/versioner/`, luckor i `arbete/luckor/`.
* Webbapp i `.okf_verktyg/redigera/` inställd på port 8091 (inte startad).
* Inventering av `H:\wlm` körd via Remote Control på meguru → `H:\agents\wlm\rapporter\inventering_2026-12-12.md` och `fillista_2026-12-12.csv`.

## Kvar
1. Första grafinnehåll ur inventeringen (maskinversioner, platser, utställningar, dokument). Kandidater i Drive: talmanus Umbra Machine (två versioner, nov 2026), "Landscape wandering machine" (introtext), presentationen wlm_2026, "Book chapter the willful machine HKR", "Report from the Shadowlands" (utställningstexter 2026), Vita ladan, skopein_vr, EKSIG 2023, Article_01_wlm (2021/2023).
2. Webbvy på meguru: klon `H:\agents\wlm_okf_webb\wlm-okf`, `.env` med OKF_NYCKEL som Michael skriver själv, `docker compose up -d`, schemalagd uppgift `WLM-OKF-synk` (synka.ps1).
3. Agenter på yurakucho: `E:\agents\wlm\` (config, state, reports), klon `E:\agents\wlm-okf`, rapporter till `\\desiworld\mejiro\agents_reports_wlm\`, uppgifter förskjutna från Abadyls (t.ex. WLM-Watch 02:00, WLM-Luckagent 05:00). NAS-sökvägen för WLM är inte bekräftad (`luckagent_natt.ps1` antar `\\desiworld\mejiro\wlm`).
4. Notion-spegel senare, om Michael vill.
