// Uvoz iz drugog browsera, Android: bookmarks iz HTML fajla (standardni izvoz svih browsera).
// Na Androidu Ice ne može čitati podatke drugih aplikacija, zato uvoz ide preko fajla.
// Tekst iz fajla se uvijek postavlja kao tekst (nikad kao HTML).
const bm = document.getElementById('bm');
const bmNote = document.getElementById('bmNote');
const lastBox = document.getElementById('last');

function showLast() {
  try {
    const last = JSON.parse(localStorage.getItem('ice-uvoz-last') || 'null');
    if (!last) return;
    lastBox.hidden = false;
    const b = document.createElement('b');
    b.textContent = `Zadnji uvoz · ${new Date(last.when).toLocaleString()}`;
    const d = document.createElement('div');
    d.textContent = last.text;
    lastBox.replaceChildren(b, d);
  } catch (e) {}
}

const source = document.getElementById('source');
const go = document.getElementById('go');
let pending;
function reset() {
  pending = null;
  go.hidden = true;
  bm.value = '';
  bmNote.textContent = '';
  bmNote.classList.remove('err');
  document.getElementById('guide').textContent = source.value === 'Firefox'
    ? 'Firefox na računaru → Oznake → Upravljaj oznakama → Uvoz i rezervne kopije → Izvezi oznake u HTML.'
    : 'U izvornom browseru na računaru otvori upravitelj oznaka i odaberi izvoz oznaka u HTML.';
}
source.addEventListener('change', reset);

function webUrl(url) {
  try {
    const u = new URL(url);
    if (['http:', 'https:'].includes(u.protocol) && !u.username && !u.password) return u.href;
  } catch {}
  return null;
}

function parse(html) {
  // Template sadržaj ostaje inertan. Ne umećemo nijedan uvezeni element u prikaz.
  const template = document.createElement('template');
  template.innerHTML = html;
  const rows = [];
  let skipped = 0;
  function walk(dl, path) {
    if (path.length > 64) throw new Error('Previše ugniježđenih mapa.');
    for (const dt of dl.children) {
      if (dt.tagName !== 'DT') continue;
      const a = dt.querySelector(':scope > a');
      const h3 = dt.querySelector(':scope > h3');
      if (a) {
        const url = webUrl(a.getAttribute('href'));
        if (url) rows.push({ url, title: a.textContent.trim() || url, path });
        else skipped++;
      } else if (h3) {
        const sub = dt.querySelector(':scope > dl') || dt.nextElementSibling;
        if (sub?.tagName === 'DL') walk(sub, [...path, h3.textContent.trim() || 'Mapa']);
      }
    }
  }
  const top = template.content.querySelector('dl');
  if (top) walk(top, []);
  if (!rows.length) throw new Error('Nema HTTP ili HTTPS oznaka. Odaberi HTML izvoz oznaka.');
  return { rows, skipped };
}

async function merge(parent, rows, stats) {
  const cache = new Map();
  async function index(node) {
    if (!cache.has(node.id)) {
      const folders = new Map(), urls = new Set();
      for (const child of node.children || []) {
        if (child.url) urls.add(webUrl(child.url));
        else if (!child.unmodifiable && !folders.has(child.title)) folders.set(child.title, child);
      }
      cache.set(node.id, { folders, urls });
    }
    return cache.get(node.id);
  }
  for (const { path, url, title } of rows) {
    let node = parent;
    for (const name of path) {
      const { folders } = await index(node);
      if (!folders.has(name)) {
        const folder = await chrome.bookmarks.create({ parentId: node.id, title: name });
        folders.set(name, folder);
      }
      node = folders.get(name);
    }
    const { urls } = await index(node);
    if (urls.has(url)) stats.duplicates++;
    else {
      await chrome.bookmarks.create({ parentId: node.id, title, url });
      urls.add(url);
      stats.links++;
    }
    stats.processed++;
    if (stats.processed % 50 === 0) bmNote.textContent = 'Obrađeno ' + stats.processed + ' / ' + rows.length;
  }
}

bm.addEventListener('change', async () => {
  const file = bm.files[0];
  if (!file) return;
  reset();
  bm.disabled = source.disabled = true;
  try {
    if (file.size > 32 * 1024 * 1024) throw new Error('Fajl je veći od 32 MiB.');
    const { rows, skipped } = parse(await file.text());
    const name = 'Uvezeno · ' + source.value;
    pending = rows.map(row => ({ ...row, path: [name, ...row.path] }));
    bmNote.textContent = file.name + ' · ' + rows.length + ' web oznaka → ' + name + '. Preskočenih adresa izvan podržanog formata je ' + skipped + '.';
    go.textContent = 'Uvezi oznake';
    go.hidden = false;
  } catch (e) {
    bmNote.classList.add('err');
    bmNote.textContent = e.message;
  } finally { bm.disabled = source.disabled = false; }
});

go.addEventListener('click', async () => {
  if (!pending || go.disabled) return;
  bm.disabled = source.disabled = go.disabled = true;
  bmNote.classList.remove('err');
  bmNote.textContent = 'Uvozim…';
  const stats = { links: 0, duplicates: 0, processed: 0 };
  try {
    const [root] = await chrome.bookmarks.getTree();
    const folders = root.children.filter(n => !n.unmodifiable && !n.url);
    const parent = folders.find(n => n.folderType === 'mobile') || folders.find(n => n.id === '3') || folders[0];
    if (!parent) throw new Error('Nema dostupne mape za upis.');
    await merge(parent, pending, stats);
    const text = source.value + ' · Dodano ' + stats.links + ' · Duplikati ' + stats.duplicates;
    reset();
    bmNote.textContent = 'Uvoz završen.';
    try { localStorage.setItem('ice-uvoz-last', JSON.stringify({ when: Date.now(), text })); } catch {}
    showLast();
    if (lastBox.hidden || !lastBox.textContent.includes(text)) bmNote.textContent = text;
  } catch (e) {
    bmNote.classList.add('err');
    bmNote.textContent = 'Uvoz zaustavljen. Dodano ' + stats.links + '. ' + e.message + ' Ponovi uvoz da nastaviš.';
    go.textContent = 'Nastavi uvoz';
  } finally { bm.disabled = source.disabled = go.disabled = false; }
});
reset();
showLast();
