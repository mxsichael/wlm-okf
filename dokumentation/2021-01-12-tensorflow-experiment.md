---
type: Dokumentationspost
title: '2021-01-12: TensorFlow-experiment med bergsbilder'
description: 'Snabb prototyp: ett neuralt nät tränat på 22 handmärkta gråskalebilder (berg eller annat) sorterade 478 bilder.'
status: draft
generated:
  by: claude/opus-5.5
  at: '2026-12-12T11:00:00Z'
x-wlm-register: dokumentation
x-wlm-rost: gemensam
x-wlm-datum: '2021-01-12'
sources:
- id: notes
  resource: H:\wlm\_google_drive\WLM\Notes on WLM.docx
  title: Notes on WLM
---

8 bilder märktes "non-fitting" och 14 "fitting" för en bergsliknande struktur; nätet märkte sedan 478 bilder (träning 126 och 144 sekunder på en GTX980ti). Slutsats: "this could be a feasible way for integrating an artist's personal decision into an automated process", men det behövs omkring 200 märkta bilder per kategori.[^notes]

Hör till [iteration 1](../arkiv/maskiner/wlm-iteration-1.md).

[^notes]: Notes on WLM, "Experiments with TensorFlow (12-01-2021)".
