// The pages work without this. It adds tooltips to charts, live events, and shortcuts.
const $ = (s, el = document) => el.querySelector(s), all = (s, el = document) => [...el.querySelectorAll(s)];
const integer = new Intl.NumberFormat('en');
const number = new Intl.NumberFormat('en', { maximumSignificantDigits: 6 });

// On a phone the menu is a strip. Show the part with this page.
{ const here = $('nav [aria-current]'), nav = $('nav'); if (here && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = here.offsetLeft - nav.clientWidth / 2 + here.offsetWidth / 2; }

// A chart says in data-chart what it shows: labels, values, and the values of the period before.
for (const el of all('[data-chart]')) {
  const d = JSON.parse(el.dataset.chart), n = d.labels.length;
  if (!n) continue;
  const cross = document.createElement('div'), tip = document.createElement('div');
  cross.className = 'cross'; tip.className = 'tip';
  const status = d.beforeLabels ? document.createElement('span') : null;
  const place = i => {
    const box = el.getBoundingClientRect(), x = n > 1 ? i / (n - 1) * box.width : box.width / 2;
    cross.style.left = x - 1 + 'px';
    tip.replaceChildren();
    const when = document.createElement('div'); when.textContent = d.labels[i];
    if (d.beforeLabels?.[i] != null) {
      const description = [];
      for (const [period, date, value] of [['Current', d.labels[i], d.values[i]], ['Previous', d.beforeLabels[i], d.before[i]]]) {
        const row = document.createElement('div'), count = document.createElement('b');
        count.textContent = integer.format(value) + ' ' + d.unit;
        row.append(period + ' · ' + date, document.createElement('br'), count);
        tip.append(row);
        description.push(period + ', ' + date + ', ' + count.textContent);
      }
      status.textContent = description.join('. ');
    } else if (d.lines) {
      tip.append(when);
      for (const [k, l] of d.lines.entries()) { const row = document.createElement('div'); row.className = 'c c' + k; row.append(document.createElement('i'), `${number.format(l.values[i])} ${l.name}`); tip.append(row, document.createElement('br')); }
      tip.lastChild.remove();
    } else {
      const value = document.createElement('b'); value.textContent = (d.money ? '$' : '') + number.format(d.values[i]) + (d.unit ? ' ' + d.unit : '');
      tip.append(value, when);
    }
    if (!d.beforeLabels && d.before?.[i] != null) { const b = document.createElement('div'); b.textContent = number.format(d.before[i]) + ' in the period before'; tip.append(b); }
    el.append(cross, tip);
    tip.style.top = '14px';
    tip.style.left = Math.min(Math.max(8, x + 14 + tip.offsetWidth > box.width ? x - 14 - tip.offsetWidth : x + 14), box.width - tip.offsetWidth - 8) + 'px';
  };
  const off = () => { cross.remove(); tip.remove(); if (status) status.textContent = ''; };
  let at = n - 1;
  el.tabIndex = 0;
  if (status) {
    status.className = 'chart-status';
    status.setAttribute('role', 'status');
    el.after(status);
    el.addEventListener('focus', () => place(at));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && tip.isConnected) off(); });
  }
  el.addEventListener('pointermove', e => { const box = el.getBoundingClientRect(); place(at = Math.max(0, Math.min(n - 1, Math.round((e.clientX - box.left) / box.width * (n - 1))))); });
  el.addEventListener('pointerleave', off);
  el.addEventListener('blur', off);
  el.addEventListener('keydown', e => { const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (step) { place(at = Math.max(0, Math.min(n - 1, at + step))); e.preventDefault(); } });
}

// Rows of a table that lead somewhere.
document.addEventListener('click', e => {
  const row = e.target.closest('tr[data-to]');
  if (!row || e.target.closest('a') || String(getSelection())) return;
  if (e.metaKey || e.ctrlKey) open(row.dataset.to); else location.href = row.dataset.to;
});

// New events drip in by themselves.
const live = $('[data-live]');
if (live) {
  const tick = async () => {
    if (!document.hidden) {
      try {
        const text = await (await fetch(live.dataset.live)).text(), next = document.createElement('tbody');
        next.innerHTML = text;
        const known = new Set(all('tr', live).map(r => r.dataset.id)), fresh = all('tr', next).filter(r => !known.has(r.dataset.id));
        if (fresh.length) { for (const r of fresh) r.className = 'fresh'; live.replaceChildren(...next.children); }
      } catch { /* The server is away. The next try may work. */ }
    }
    setTimeout(tick, 2000);
  };
  setTimeout(tick, 2000);
}

// Command-Enter asks the question. Tab writes spaces.
const sql = $('textarea[name=q]');
sql?.addEventListener('keydown', e => {
  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); sql.form.requestSubmit(); }
  if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); sql.setRangeText('  ', sql.selectionStart, sql.selectionEnd, 'end'); }
});

for (const b of all('[data-copy]')) b.addEventListener('click', async () => {
  await navigator.clipboard.writeText($(b.dataset.copy).innerText);
  const was = b.textContent; b.textContent = 'Copied'; setTimeout(() => { b.textContent = was; }, 1500);
});
