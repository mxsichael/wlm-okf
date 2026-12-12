// Redigeringsläge för WLM-grafen. Laddas av grafen; gör ingenting om sidan inte serveras av app.py.
(async () => {
  let jag;
  try { const r = await fetch('api/jag', {cache: 'no-store'}); if (!r.ok) return; jag = await r.json(); } catch (e) { return; }
  const $ = (s, el = document) => el.querySelector(s);
  const E = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const post = async (vag, data) => {
    const r = await fetch('api/' + vag, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Wlm': '1'}, body: JSON.stringify(data)});
    const j = await r.json().catch(() => ({fel: 'oväntat svar'}));
    if (!r.ok) throw new Error(j.fel || r.status);
    return j;
  };
  const klar = (id) => { if (id) location.hash = encodeURIComponent(id); location.reload(); };
  const fil64 = f => new Promise((ok, fel) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = fel; r.readAsDataURL(f); });
  const titlar = () => DATA.nodes.filter(n => n.status !== 'deprecated').map(n => n.title + ' · ' + n.id).sort();
  const idUr = v => { const m = String(v).match(/ · (\/\S+\.md)$/); return m ? m[1] : (byId[v] ? v : null); };

  const st = document.createElement('style');
  st.textContent = `.red{border:1px solid var(--line);background:#fff;padding:12px 14px;margin:0 0 16px;font:13px system-ui,sans-serif}
  .red h4{margin:0 0 8px;font:600 12px system-ui,sans-serif;text-transform:uppercase;letter-spacing:.06em;color:var(--mute)}
  .red textarea,.red input[type=text],.red input[type=password],.red select{width:100%;font:13px system-ui,sans-serif;padding:6px;border:1px solid var(--line);margin:3px 0 8px}
  .red textarea{min-height:70px} .red .rad{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:4px 0}
  .red details{margin:6px 0} .red summary{cursor:pointer;color:var(--dok)} .red .fel{color:#a33} .red .ok{color:var(--met)}
  #lage{display:flex;gap:6px;align-items:center} #lage .on{background:var(--ink);color:#fff}
  .slapp{outline:3px dashed var(--fik);outline-offset:-6px}`;
  document.head.appendChild(st);
  const dl = document.createElement('datalist'); dl.id = 'alla'; dl.innerHTML = titlar().map(t => `<option value="${E(t)}">`).join(''); document.body.appendChild(dl);

  // ------- lägesväljare
  const bar = $('#approvals');
  const lage = document.createElement('span'); lage.id = 'lage';
  lage.innerHTML = `<button class="btn ${jag.redigera ? '' : 'on'}" id="l-las">Läsläge</button><button class="btn ${jag.redigera ? 'on' : ''}" id="l-red">Redigera</button>`;
  bar.prepend(lage);
  if (jag.redigera) { $('#export').style.display = 'none'; $('#acount').style.display = 'none'; }
  $('#l-las').onclick = async () => { if (jag.redigera) { await post('logga_ut', {}); location.reload(); } };
  $('#l-red').onclick = () => { if (!jag.redigera) loggaIn(); else allmant(); };

  function panel(html) { const P = $('#panel'); P.innerHTML = html; $('aside').scrollTop = 0; return P; }
  function loggaIn() {
    if (!jag.nyckel_satt) { panel('<div class="red"><h4>Redigera</h4><p>Redigeringsläget är inte påslaget på servern: nyckeln (OKF_NYCKEL) saknas i .env på meguru.</p></div>'); return; }
    const P = panel(`<div class="red"><h4>Logga in för att redigera</h4>
      <input type="password" id="nyc" placeholder="Nyckel" autocomplete="current-password"><div class="rad"><button class="btn ok" id="in">Logga in</button><span id="m"></span></div>
      <p class="hint">Nyckeln skickas bara till servern och sparas inte i webbläsaren. Inloggningen gäller i tolv timmar.</p></div>`);
    const go = async () => { try { await post('logga_in', {nyckel: $('#nyc', P).value}); location.reload(); } catch (e) { $('#m', P).innerHTML = `<span class="fel">${E(e.message)}</span>`; } };
    $('#in', P).onclick = go; $('#nyc', P).onkeydown = e => { if (e.key === 'Enter') go(); }; $('#nyc', P).focus();
  }

  // ------- formulärdelar
  const nyttForm = (koppla) => `<details><summary>Ny lucka, påstående eller anteckning${koppla ? ' kopplad hit' : ''}</summary>
      <select data-f="typ"><option>Anteckning</option><option>Lucka</option><option>Påstående</option><option>Begrepp</option></select>
      <select data-f="pastaende" title="Gäller påståenden"><option value="">(påstående: vilket slag?)</option><option value="dokument">dokument: belagt i arkivet</option><option value="minne">minne: min uppgift</option><option value="tolkning">tolkning</option></select>
      <input type="text" data-f="title" placeholder="Titel"><input type="text" data-f="description" placeholder="En mening om vad det är">
      <textarea data-f="text" placeholder="Text (markdown går bra)"></textarea>
      <input type="text" data-f="lank" list="alla" placeholder="Koppla också till … (valfritt)">
      <button class="btn ok" data-g="nytt">Spara</button></details>`;
  const bildForm = (koppla) => `<details><summary>Lägg till bild${koppla ? ' kopplad hit' : ''}</summary>
      <input type="file" accept="image/*" data-f="fil"><p class="hint">Eller dra en bild till panelen.</p>
      <input type="text" data-f="btitle" placeholder="Titel (annars filnamnet)"><textarea data-f="btext" placeholder="Vad bilden visar"></textarea>
      <input type="text" data-f="arkivsokvag" placeholder="Var originalet ligger (valfritt), t.ex. H:\\wlm\\…">
      <div class="rad"><label><input type="radio" name="synl" value="visas" checked> Visas</label><label><input type="radio" name="synl" value="referens"> Bara referens</label></div>
      <button class="btn ok" data-g="bild">Ladda upp</button></details>`;
  const meddela = (R, t, fel) => { const m = $('[data-m]', R); m.innerHTML = `<span class="${fel ? 'fel' : 'ok'}">${E(t)}</span>`; };

  function koppla(R, n) {
    const v = s => ($(`[data-f="${s}"]`, R) || {}).value || '';
    const kor = async (knapp, fn) => { knapp.disabled = true; try { const j = await fn(); meddela(R, 'Sparat.'); klar(j && j.id ? j.id : (n && n.id)); } catch (e) { meddela(R, e.message, 1); knapp.disabled = false; } };
    R.querySelectorAll('[data-g]').forEach(b => b.onclick = () => kor(b, async () => {
      const g = b.dataset.g;
      if (g === 'godkann') return post('godkann', {id: n.id, val: 'ok'});
      if (g === 'bortval') return post('godkann', {id: n.id, val: 'bort'});
      if (g === 'fyll') return post('fyll', {id: n.id, text: v('bud'), pastaende: v('budslag'), foljdluckor: v('foljd')});
      if (g === 'bildval') return post('godkann', {id: n.id, val: b.dataset.val, taggar: [...R.querySelectorAll('.btag:checked')].map(i => i.value)});
      if (g === 'kommentar') return post('kommentar', {id: n.id, text: v('kom')});
      if (g === 'andra') return post('andra', {id: n.id, title: v('title2'), description: v('desc2'), body: v('body2')});
      if (g === 'ersatt') { const m = idUr(v('med')); if (!m) throw new Error('välj ett begrepp i listan'); return post('ersatt', {id: n.id, med: m}); }
      if (g === 'nytt') { const l = [n && n.id, idUr(v('lank'))].filter(Boolean);
        if (!v('title').trim()) throw new Error('titel saknas');
        return post('nytt', {typ: v('typ'), pastaende: v('pastaende'), title: v('title'), description: v('description'), text: v('text'), lankar: l}); }
      if (g === 'bild') { const f = $('[data-f="fil"]', R).files[0] || R._slappt; if (!f) throw new Error('välj en bild');
        return post('bild', {data: await fil64(f), filnamn: f.name, title: v('btitle'), text: v('btext'), arkivsokvag: v('arkivsokvag'),
          synlighet: ($('input[name=synl]:checked', R) || {}).value, lankar: n ? [n.id] : []}); }
      if (g === 'paket') { const f = $('[data-f="zip"]', R).files[0]; if (!f) throw new Error('välj en zip');
        const data = await fil64(f);
        const pre = await post('paket', {data, filnamn: f.name, forhandsgranska: true});
        if (!confirmBox(R, pre)) { b.disabled = false; throw new Error('Granska listan ovan och tryck Spara igen för att föra in.'); }
        return post('paket', {data, filnamn: f.name}); }
    }));
    // dra och släpp bild
    const P = $('#panel');
    P.ondragover = e => { e.preventDefault(); P.classList.add('slapp'); };
    P.ondragleave = () => P.classList.remove('slapp');
    P.ondrop = e => { e.preventDefault(); P.classList.remove('slapp'); const f = [...e.dataTransfer.files].find(x => x.type.startsWith('image/')); if (!f) return;
      R._slappt = f; const d = $('details:has([data-g="bild"])', R); if (d) d.open = true; meddela(R, 'Bild vald: ' + f.name + '. Fyll i och tryck Ladda upp.'); };
  }
  let sagtJa = false;
  function confirmBox(R, pre) {
    if (sagtJa) return true;
    $('[data-pre]', R).innerHTML = `<p><b>Nya filer (${pre.nya.length}):</b><br>${pre.nya.map(E).join('<br>') || '–'}</p>
      <p><b>Skrivs över (${pre.andrade.length}):</b><br>${pre.andrade.map(E).join('<br>') || '–'}</p>
      <p><b>Hoppas över:</b> ${pre.hoppade.length} · loggrader: ${pre.loggrader}</p>`;
    sagtJa = true; return false;
  }

  // ------- panel för ett begrepp
  window.efterOppna = (n, P) => {
    if (!jag.redigera) return;
    P.querySelectorAll('#godbtn, .val, .tags').forEach(x => (x.closest('p') && x.id === 'godbtn' ? x.closest('p') : x).remove());
    P.querySelectorAll('.hint').forEach(x => { if (/^Nu: /.test(x.textContent)) x.remove(); });
    const R = document.createElement('div'); R.className = 'red';
    const bild = n.type === 'Bild';
    const alla = [...new Set([...(n.tf || []), ...(n.tg || []), ...DATA.nodes.filter(m => m.type === 'Verk' || m.type === 'Stadsdel').map(m => m.title)])];
    const tg = n.tg || n.tf || [];
    R.innerHTML = `<h4>Redigera · sparas direkt</h4>
      ${bild ? `<div>Synlighet nu: ${E(n.synl || 'förslag')}</div>
        <div class="rad">${[['visas','Visas'],['referens','Bara referens'],['bort','Inte relevant']].map(([v,l])=>`<button class="btn ${n.synl===v?'ok':''}" data-g="bildval" data-val="${v}">${n.synl===v?'✓ ':''}${l}</button>`).join('')}</div>
        <details><summary>Taggar som skrivs in i bildfilen (${tg.length})</summary>${alla.map(t => `<label style="display:block"><input type="checkbox" class="btag" value="${E(t)}" ${tg.includes(t) ? 'checked' : ''}> ${E(t)}</label>`).join('')}</details>`
      : `<div class="rad"><button class="btn ok" data-g="godkann">${n.tier === 'granskad av människa' ? 'Godkänn igen' : 'Godkänn: jag har läst och det stämmer'}</button>${n.status === 'draft' ? '<button class="btn" data-g="bortval">Inte relevant</button>' : ''}</div>`}
      ${n.type === 'Lucka' ? `<details ${n.ls !== 'fylld' ? 'open' : ''}><summary>${n.ls === 'fylld' ? 'Lägg ett nytt bud' : 'Fyll i luckan'}</summary>
        <textarea data-f="bud" placeholder="Ditt bud på svar"></textarea>
        <select data-f="budslag"><option value="minne">Det jag minns</option><option value="dokument">Belagt i arkivet</option><option value="tolkning">Min tolkning</option></select>
        <textarea data-f="foljd" style="min-height:50px" placeholder="Nya luckor som budet öppnar (en per rad, valfritt)"></textarea>
        <button class="btn ok" data-g="fyll">Spara bud</button></details>` : ''}
      <details><summary>Kommentera</summary><textarea data-f="kom" placeholder="Kommentaren läggs sist i begreppet med datum. Slutar den med ? blir den en lucka."></textarea><button class="btn ok" data-g="kommentar">Spara kommentar</button></details>
      <details><summary>Redigera titel och text</summary>
        <input type="text" data-f="title2" value="${E(n.title)}"><input type="text" data-f="desc2" value="${E(n.desc)}">
        <textarea data-f="body2" style="min-height:260px;font-family:ui-monospace,monospace">${E(n.body)}</textarea>
        <button class="btn ok" data-g="andra">Spara text</button></details>
      ${n.status !== 'deprecated' ? `<details><summary>Markera som ersatt av …</summary><input type="text" data-f="med" list="alla" placeholder="Börja skriv titeln"><button class="btn" data-g="ersatt">Ersätt</button></details>` : ''}
      ${nyttForm(true)}${bildForm(true)}
      <div data-m></div>`;
    P.prepend(R);
    koppla(R, n);
  };

  // ------- allmän redigeringspanel (utan valt begrepp)
  async function allmant() {
    let hist = [];
    try { hist = await (await fetch('api/historik', {cache: 'no-store'})).json(); } catch (e) {}
    const P = panel(`<div class="red"><h4>Redigeringsläge</h4>
      <p>Klicka på en nod för att godkänna, kommentera, redigera eller koppla en bild till den. Allt sparas som skrivet av dig, loggas och kan backas i git.</p>
      ${nyttForm(false)}${bildForm(false)}
      <details><summary>För in ett paket från en skrivtråd (zip)</summary><input type="file" accept=".zip" data-f="zip"><div data-pre></div><button class="btn ok" data-g="paket">Spara</button></details>
      <div class="rad"><a class="btn" href="api/zip">Ladda ner hela bundlen (zip)</a><a class="btn" href="okf/log.md" target="_blank">Logg</a></div>
      <div data-m></div></div>
      <div class="red"><h4>Senaste ändringar</h4>${hist.map(h => `<div>${E(h.at.slice(0, 16).replace('T', ' '))} · ${E(h.msg)}</div>`).join('') || '–'}</div>`);
    koppla($('.red', P), null);
  }
  if (jag.redigera && !location.hash) allmant();
})();
