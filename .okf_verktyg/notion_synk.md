# Notion-synk (körs av en schemalagd Claude-körning i molnet)

Grafen i det här repot är källan. Notion-databasen **WLM OKF** är en spegel där Michael också kan arbeta
i sju arbetsfält som förs tillbaka hit. Allt annat i Notion är skrivskyddat i praktiken: ändras det där
skrivs det över vid nästa spegling.

- Databas: https://app.notion.com/p/4346038eec23816d9e6ade1154d905cb
- Datakälla: `collection://4346038e-ec23-81cc-b90c-000be7ce55c6`
- Tillstånd: `.okf_verktyg/notion_state.json` (sökväg -> Notion-sid-id + hash vid senaste spegling)
- Skript: `.okf_verktyg/notion_synk.py` (ut / in / spara)

## Regler
- Gör ingenting annat än stegen nedan. Ändra aldrig Michaels egna luckor, bud eller texter i utflode/ för hand.
- Inga nycklar eller lösenord skrivs någonstans.
- Commit som Claude, push till `main`. Vid push-konflikt: `git pull --rebase`, kör om från steg 1.
- Om inget har ändrats åt något håll: avsluta tyst, utan commit.

## 1. Från Notion till grafen
1. `git pull --rebase`
2. Hämta rader med ifyllda arbetsfält (Notion query-data-sources, mode rows, datakällan ovan): filter OR över
   Godkänn = true, Inte relevant = true, Bildval inte tom, Ny kommentar inte tom, Bud inte tom, Nya luckor inte tom.
   Egenskaper: Sökväg, Godkänn, Inte relevant, Bildval, Ny kommentar, Bud, Budets slag, Nya luckor.
3. Skriv dem till `/tmp/rader.json` som
   `[{"sokvag", "godkann", "inte_relevant", "bildval", "kommentar", "bud", "budslag", "nya_luckor", "page"}]`.
4. `python3 -I .okf_verktyg/notion_synk.py in --bundle . --in /tmp/rader.json > /tmp/svar.json`
5. För varje rad: töm arbetsfälten i Notion (Godkänn/Inte relevant = `__NO__`, övriga = null) och skriv
   svarets `meddelande` med datum i fältet **Synkmeddelande**.
6. Om filer ändrades: commit
   "Notion-synk: Michaels ändringar från Notion", push.

## 2. Från grafen till Notion
1. `python3 -I .okf_verktyg/notion_synk.py ut --bundle . > /tmp/ut.json`
2. **skapa**: skapa sidorna i datakällan (egenskaper som de står, `text` som innehåll), utan relationer först.
   Saknas ett val i en select (t.ex. ny Typ): lägg till det med update-data-source och försök igen.
3. **uppdatera**: sätt egenskaperna och ersätt innehållet (replace_content) på `page`.
4. Relationer, efter att alla nya sidor finns: för varje post i skapa + uppdatera sätt
   `Länkar` = sid-id:n för `lankar` (från `lankar`-kartan i ut.json plus nyss skapade sidor).
   För poster i skapa sätt dessutom `Pekas på av` = sid-id:n för `inlankar`.
5. **ta_bort**: flytta sidan till papperskorgen i Notion (aldrig permanent radering).
6. Skriv `[{"sokvag", "page", "hash"}]` (borttagna: `{"sokvag", "borttagen": true}`) till `/tmp/ids.json`,
   kör `python3 -I .okf_verktyg/notion_synk.py spara --bundle . --in /tmp/ids.json`,
   commit "Notion-synk: spegling uppdaterad", push.

## Konfliktregel
Godkänn, Inte relevant och Bildval gäller bara den version Michael såg. Har begreppet ändrats i grafen sedan
dess förs de inte in, och Synkmeddelande ber honom titta igen. Kommentarer, bud och nya luckor förs alltid in.
