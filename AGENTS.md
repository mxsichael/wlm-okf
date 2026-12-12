# Till en LLM som läser den här bundlen

Det här är en OKF-bundle (Open Knowledge Format v0.3) om *Wandering Landscape Machine* (WLM), ett pågående forsknings- och konstprojekt
av Michael Johansson (Högskolan Kristianstad) och Andreas Siess. Projektets nuvarande maskin heter Umbra Machine.
Bundlen innehåller maskinens namn och versioner, platser, utställningar, personer, dokument, en löpande forskningsdokumentation och de texter
(artiklar, bokkapitel, katalogtexter, talmanus) som skrivs ur den, med versioner.

1. Börja i `index.md` och gå nedåt.
2. Fältet `x-wlm-register` säger vilken sorts kunskap ett begrepp är:
   * `dokumentation`: vad som finns och har hänt (dokument, utställningar, personer, dokumentationsposter).
   * `maskin`: maskinens namn, versioner och delar, fysiska och digitala. Håll isär versionerna; anta inte att ett namn betyder samma maskin.
   * `plats`: platser där maskinen byggts, visats eller som den arbetar med.
   * `metod`: tolkningar, påståenden i texterna, arbetsflöden.
   * `lucka`: en öppen fråga. Hitta inte på svar; säg att det är okänt.
3. Rapportera förtroendenivå (OKF §5.3) när du använder ett begrepp: overifierad, maskinbekräftad eller granskad av människa.
   Bara `human:michael-johansson` kan göra något granskat.
4. `x-wlm-pastaende` på påståenden skiljer `dokument` (belagt i arkivet), `minne` (Michaels uppgift) och `tolkning`.
5. `x-wlm-rost` säger vems röst ett påstående eller en text är: `michael`, `andreas` eller `gemensam`.
6. Skriv inte i bundlen utan att sätta `generated.by` till dig själv och `status: draft`.
7. Den här bundlen delar ingenting med Abadyl-bundlen. Blanda inte ihop dem.
