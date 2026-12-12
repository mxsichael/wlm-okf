---
type: Maskin
title: 'Iteration 1: den virtuella maskinen'
description: 'Första maskinen (2020–2022): en riggad 3D-modell med 48 objekt på tre ringar, sex rörliga ljus och en skiva; formade berg ur skuggor.'
status: draft
generated:
  by: claude/opus-5.5
  at: '2026-12-12T10:45:00Z'
x-wlm-register: maskin
x-wlm-version: '1'
x-wlm-utforande: virtuell
sources:
- id: seq1
  resource: H:\wlm\_google_drive\WLM\Iteration_01\Iteration sequence 1.docx
  title: Iteration sequence 1
- id: talmanus
  resource: H:\wlm\_google_drive\WLM\Iteration_01\EKSIG Conference 2023\Presentation\wlm_2026.pptx
  title: wlm_2026, presentation med talmanus i anteckningarna
- id: salen
  resource: H:\wlm\Ansökan_salen_stiftelsen.odt
  title: Ansökan till Salénstiftelsen
- id: khm
  resource: H:\wlm\_google_drive\WLM\KHM Examples with WLM.docx
  title: KHM Examples with WLM
- id: inv
  resource: H:\agents\wlm\rapporter\inventering_2026-12-12.md
  title: Inventering av H:\wlm, 2026-12-12
---

Den första maskinen byggdes som en riggad och animerad 3D-modell: 48 objekt på tre koncentriska ringar som roteras oberoende av varandra, sex rörliga ljuskällor och en skiva som fångar skuggorna.[^seq1][^talmanus]
Utgångspunkten var en målning av Caspar David Friedrich, *Riesengebirge*; maskinen itererade fram tredimensionella bergslandskap ur skuggbilderna, med enkla trianglar och rektanglar som skuggkastare.[^salen][^seq1]
I talmanuset heter den "Landscape Wandering Machine"; i ansökan till Salénstiftelsen "The Wandering Landscape Machine Iteration 1".[^talmanus][^salen]

Metoden för berget var rekursion: skuggbilden renderas, ljusheten läses som höjd och blir en förskjutning på en geometri, och sedan kastas nya skuggor på den. Se [Moulding a Mountain](../../dokumentation/2021-moulding-a-mountain.md) och [transformational stepping](../begrepp/transformational-stepping.md).[^talmanus][^khm]

Följs av [iteration 2](iteration-2-shadowscape-chronicles.md). Fysisk motsvarighet: [iteration 1, fysisk modell](iteration-1-fysisk-modell.md).
Material i H:\wlm: `shadowcatcher\` (scener, renderingar, `Render_Pictures\iteration_1`), `vlm_2_20210911\`, `_google_drive\WLM\Iteration_01\`.[^inv]

[^seq1]: Iteration sequence 1, avsnittet "Experiments".
[^talmanus]: wlm_2026, anteckningar till bild 7 och 15.
[^salen]: Ansökan till Salénstiftelsen, andra och tredje stycket.
[^khm]: KHM Examples with WLM, "Moulding a Mountain".
[^inv]: Inventering av H:\wlm, avsnitt 1 och 6.
