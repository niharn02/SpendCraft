(async () => {
  // Only the desktop app (desktop.py) provides these settings.
  const probe = await fetch('/api/key').catch(() => null);
  if (!probe || !probe.ok) return;
  const grid = document.querySelector('[data-page="settings"] .fs-settings');
  if (!grid) return;
  const card = document.createElement('div');
  card.className = 'fs-card';
  card.style.cssText = 'order:0;grid-column:1/-1;padding:1.25rem';
  card.innerHTML = `<h2 class="fs-card-t">Chatbot API key</h2>
   <p style="margin:.25rem 0 .75rem">Clarry needs your own Groq key and an internet connection. Get a key at console.groq.com/keys. It is stored only on this computer.</p>
   <div style="display:flex;gap:.5rem;flex-wrap:wrap">
   <input id="k-in" type="password" placeholder="gsk_…" autocomplete="off" aria-label="Groq API key" style="flex:1;min-width:14rem;padding:.5rem .75rem;border:1px solid var(--border);border-radius:.5rem;background:var(--card);color:var(--foreground)">
   <button type="button" class="fs-btn fs-btn-p" id="k-save">Save key</button>
   <button type="button" class="fs-btn" id="k-del">Remove key</button></div>
   <p id="k-msg" role="status" style="margin-top:.5rem"></p>`;
  grid.prepend(card);
  const who = document.createElement('div');
  who.className = 'fs-card';
  who.style.cssText = card.style.cssText;
  who.innerHTML = `<h2 class="fs-card-t">Your name</h2>
   <div style="display:flex;gap:.5rem;flex-wrap:wrap;margin-top:.5rem">
   <input maxlength="40" aria-label="Your name" placeholder="Enter your name" style="flex:1;min-width:14rem;padding:.5rem .75rem;border:1px solid var(--border);border-radius:.5rem;background:var(--card);color:var(--foreground)">
   <button type="button" class="fs-btn fs-btn-p">Save name</button></div><p role="status" style="margin-top:.5rem"></p>`;
  grid.prepend(who);
  const input = who.querySelector('input'), note = who.querySelector('p');
  fetch('/api/profile').then(r => r.json()).then(d => { if (d.data.name !== 'User') input.value = d.data.name; });
  who.querySelector('button').onclick = async () => {
    const r = await fetch('/api/name', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name: input.value})});
    if (r.ok) location.reload(); else note.textContent = (await r.json()).message;
  };
  const $ = id => card.querySelector(id);
  const call = async (method, body) => {
    $('#k-msg').textContent = 'Checking…';
    try {
      const r = await fetch('/api/key', {method, headers: {'Content-Type': 'application/json'}, body});
      const d = await r.json();
      $('#k-msg').textContent = r.ok ? (d.saved ? `Key saved, ending in ${d.hint}.` : 'No key saved.') : d.message;
      if (r.ok) $('#k-in').value = '';
    } catch { $('#k-msg').textContent = 'Could not reach the app. Restart SpendCraft.'; }
  };
  $('#k-save').onclick = () => call('POST', JSON.stringify({key: $('#k-in').value}));
  $('#k-del').onclick = () => call('DELETE');
  call('GET');
})();
