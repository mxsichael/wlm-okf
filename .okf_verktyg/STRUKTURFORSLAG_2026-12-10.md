# WLM: förslag till parallell uppsättning (utkast 1, 2026-12-10)

Allt nedan är ett förslag. Inget är byggt. Abadyl rörs inte.

Grundregel: WLM får aldrig dela mapp, repo, databas, nyckel, rapportmapp, index eller schemalagd uppgift med Abadyl. Det enda som får vara gemensamt är maskinerna (meguru, yurakucho, NAS) och, om du vill, själva verktygskoden.

En sak skiljer WLM från Abadyl i grunden: Abadyl är ett arkiv som (mest) är avslutat, WLM är ett pågående samarbete med Andi. Det påverkar flera val nedan, så jag lyfter den skillnaden där den spelar roll.

---

## 1. Mappar på disken (meguru)

**1A. Spegla Abadyl exakt.**
`<disk>\wlm\` = råkopian, orörd. `<disk>\wlm\_WLM_bearbetat\` = ny struktur dit material flyttas när det bearbetas (som `_Abadyl_bearbetat`), med `_flyttlogg.txt` och `_LASMIG_oversikt.md`.
Fördel: samma arbetssätt som du redan känner. Nackdel: "flytta när det är bearbetat" passar ett avslutat arkiv; i ett pågående projekt kommer nytt material hela tiden in i råmappen och de två lagren glider isär.

**1B. Projektrot med tre lager.**
`<disk>\WLM\00_inkommande\` (det du och Andi lägger dit, även kopian nu), `01_bearbetat\`, `02_rapporter\` (agenternas rapporter, speglade från NAS).
Fördel: tydligt flöde för ett levande projekt. Nackdel: kopian måste döpas om/ligga under ny rot.

**1C. Flytta ingenting.**
Råmappen förblir orörd för alltid; "bearbetat" finns bara som index och grafbegrepp som pekar på filerna.
Fördel: inga flyttfel, Andis och din ordning bevaras. Nackdel: mappen blir inte mer överskådlig i Utforskaren.

## 2. Grafen (OKF-bundle)

**2A. Eget repo, kopierade verktyg.** `mxsichael/wlm-okf` (privat), samma uppbyggnad som abadyl-okf. Verktygen kopieras och prefixet `x-abadyl-` blir `x-wlm-`.
Snabbast att få igång. Nackdel: en rättning i verktygen måste göras två gånger.

**2B. Två innehållsrepon + ett gemensamt verktygsrepo.** `abadyl-okf` och `wlm-okf` innehåller bara bundles; verktygen flyttas till `okf-verktyg` och styrs av en liten konfigfil per projekt (prefix, namn, sökvägar). I dag har verktygen omkring 115 hårdkodade `x-abadyl`-ställen, så det är ett mellanstort omtag som också rör Abadyl.
Renast på sikt, och en tredje uppsättning blir billig.

**2C. Samma repo med en `wlm/`-gren eller mapp.** Tar jag med för fullständighetens skull; det bryter mot "inte blanda ihop".

Mitt förslag: 2A nu, men verktygen i WLM läser prefix och namn från en konfigfil från början, så 2B kan göras senare utan att röra WLM-innehållet.

**Begreppsregister: här behövs ditt tänkande.** Abadyl använder `dokumentation | fiktion | metod | lucka`. WLM är ett tvåpersonsverk och pågående, så andra register kan behövas, till exempel:
- `plats` (platsspecifikt: platsen som material, inte bara som utställningslokal)
- `process` / `samtal` (det som händer mellan dig och Andi, beslut, vägval)
- `teknik` (system, sensorer, ljud; som material, inte som neutral infrastruktur)
- `atmosfär` / `ljud`
- och en egen markering för vems röst ett påstående är: Michael, Andi, eller gemensamt.

Det sista hänger ihop med granskning: i Abadyl kan bara `human:michael-johansson` göra något granskat. I WLM bör väl `human:andreas-siess` kunna det också?

## 3. Webbvy och redigering (meguru)

Egen container `redigera-wlm-okf` på egen port (t.ex. `192.168.1.81:8091`), egen klon `H:\agents\wlm_okf_webb\wlm-okf`, egen nyckel i egen `.env` (som du skriver själv), egen synkuppgift `WLM-OKF-synk` var 10:e minut. Om Andi ska kunna redigera: en andra nyckel som loggar ändringar som `human:andreas-siess`.

## 4. Notion

**4A.** Egen databas "WLM OKF" med samma arbetsfält och egen schemalagd synk.
**4B.** Vänta tills grafen har innehåll; Notion-spegeln är mest värd när det finns luckor att fylla.
**4C.** Notion som Andis väg in (om han hellre arbetar där än i webbvyn), delad sida bara för WLM.

## 5. Agenter på yurakucho

Samma agenter, helt egna tillstånd:
- `E:\agents\wlm\` med `config\settings_wlm.json`, egna index (`state\wlm_watch_index.sqlite`, `state\wlm_arkivtext.sqlite`), egen klon `E:\agents\wlm-okf`.
- Rapporter till `\\desiworld\mejiro\agents_reports_wlm\` (inte i Abadyls rapportmapp).
- Egna schemalagda uppgifter, förskjutna så GPU:n inte krockar med Abadyl: t.ex. `WLM-Watch` 02:00, `WLM-Luckagent` 05:00.
- Agenterna får bara rapportera och föreslå, aldrig radera eller flytta original. `common.py`-spärren mot skrivning i arkivet gäller även WLM-mappen.

Ordning: dupscan → watch → källinventering → (när det finns text att skriva mot) luckagent.

## 6. Skrivandet

I Abadyl lever grafen i kapitelskrivandet. Vad är WLM:s skrivande? Kapitel i biografin, en ansökan, en utställningstext, en gemensam artikel med Andi? Det avgör om kapitel/versioner/luckor-lagret ska finnas från start eller vänta.

---

## Det jag behöver veta innan något byggs
1. Är kopieringen klar, och vilken disk och sökväg har `wlm` på meguru?
2. Finns ett original av WLM på NAS:en (Abadyls agenter läser via `\\desiworld\...`), eller är meguru-kopian den enda?
3. Ska Andi läsa eller skriva i grafen, och på vilket språk (svenska, engelska, tyska)?
4. Vad står WLM för, och vad är skrivandet i WLM (fråga 6)?

---

## Tillägg 2026-12-10 kväll: Michaels svar och vad de ändrar

**Svaren.** Kopieringen pågår. En kopia läggs även på Synology. Andi skriver inte i grafen nu, så svenska gäller. WLM = Wandering Landscape Machine. Skrivandet = dokumentation av ett pågående forskningsprojekt, underlag för artiklar, bokkapitel och utställningskataloger.

**Synology-spegeln: rekommendation envägs, meguru → NAS.**
I Synology Drive Client: synkuppgift av typen "endast uppladdning", och kryssa i att filer *inte* tas bort på NAS:en när de tas bort lokalt.
Skäl:
- meguru-kopian är arbetskopian; NAS:en blir backup och läskälla för agenterna på yurakucho (som i Abadyl, via UNC). Agenterna läser bara, så de behöver aldrig skriva tillbaka.
- Tvåvägs betyder att en flytt, omdöpning eller radering på ena sidan slår igenom på den andra. Med ett "flytta när det är bearbetat"-arbetssätt är det precis den risk vi vill undvika.
- Baksida: med envägs och "ta inte bort" blir en flytt på meguru en *ny* fil på NAS:en, medan den gamla ligger kvar. Dupscan kommer då att se flyttade filer som dubbletter. Det talar för mappalternativ **1B eller 1C** hellre än 1A, eller för att agenterna läser meguru-kopian direkt i stället för NAS:en.

**Vad svaren ändrar i förslaget.**
- *Granskning:* bara `human:michael-johansson` granskar, som i Abadyl. Andi finns som person i grafen (`arkiv/personer/andreas-siess.md`) men inte som granskare. Lätt att ändra senare.
- *Språk:* svenska i grafen, i webbvyn och i agentrapporterna.
- *Skrivlagret:* i Abadyl är det kapitel. I WLM blir det två lager:
  1. `dokumentation/` en löpande forskningsdokumentation (poster med datum: vad som byggdes, provades, ändrades, vad som hände i en utställning). Det är huvudtexten och den som luckorna knyts till.
  2. `utflode/` texter som hämtar ur dokumentationen: artikel, bokkapitel, katalogtext, talmanus. Varje sådan text versioneras som Abadyls kapitel (v1, v2 …) och pekar på de dokumentationsposter den bygger på.
  Då blir grafen en karta över hur forskningen blir text, inte bara över vad som finns.
- *Register (förslag till `x-wlm-register`):* `dokumentation` (vad som byggts och hänt), `maskin` (versioner, delar, kedjan ljus → skugga → kamera → MIDI → syntes), `plats` (Löderup, Bonn, Villach …), `metod` (prober, tolkning, svaga signaler), `lucka`. Fiktion-registret från Abadyl behövs troligen inte.
- *Maskinens versioner* är en egen typ: WLM är projektet, Umbra Machine är den nuvarande maskinen, och den "har hetat flera saker". Varje namn/version blir ett begrepp med `bygger_pa`-länk bakåt, och fysisk respektive 3D-version hålls isär.

**Material som redan finns utanför wlm-mappen** (hittat via Notion och Google Drive, inget är rört):
- Notion, "Studion / Ting": WLM-ting, t.ex. "3. Umbra Machine: playing with shadows" och källan Preiss, Cosmelli & Kaufman, *Creativity and the Wandering Mind*. Plus en äldre sida "WLM" i "michael planering / Projects" (2025).
- Google Drive: "Landscape wandering machine" (introtext, nov 2026), "Umbra Machine: talmanus 60 minuter" och "talmanus, numrerat efter bild" (nov 2026), presentationen "wlm_2026", mappen "wandering machine" (2021).
Talmanusen är redan ett utflöde i den mening som beskrivs ovan och kan bli de första versionerade texterna i grafen.
