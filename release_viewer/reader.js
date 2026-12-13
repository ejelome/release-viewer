'use strict';
const el = id => document.getElementById(id);
const {project, releases, preview} = JSON.parse(el('catalog').textContent);
const select = document.querySelector('select');
const latest = releases.at(-1);
const home = new URL(location.href);
home.search = home.hash = '';
el('latest').textContent = project;
el('latest').href = home.href;
el('latest').title = 'Open the latest release';
for (const item of [...releases].reverse()) select.add(new Option(item.name, item.name));
let active, pending, expanded = false;

function locationFor(item, notes) {
  const url = new URL(home);
  url.hash = (notes && preview ? 'notes/' : '') + item.name;
  return url.href;
}

function stop() {
  pending?.abort();
  pending = null;
  el('notice').hidden = true;
  el('site').inert = false;
  el('site').setAttribute('aria-busy', 'false');
}

function panel() {
  const page = !!active && preview && !active.notes;
  el('toggle').hidden = !page;
  el('toggle').setAttribute('aria-expanded', String(expanded));
  el('site').hidden = !page;
  el('notes').hidden = !active || (page && !expanded);
}

function show(item, notes, push, frame) {
  const restore = el('notice').contains(document.activeElement);
  stop();
  active = {item, notes};
  for (const old of [...el('site').children]) if (old !== frame) old.remove();
  select.value = item.name;
  select.disabled = false;
  const i = releases.indexOf(item);
  el('prev').disabled = i === 0;
  el('next').disabled = item === latest;
  el('date').textContent = item.name + ' · ' + item.date;
  document.querySelector('h1').textContent = item.subject || item.name;
  document.title = item.name + ' · ' + project + ' · Release Viewer';
  renderReleaseNotes(document.querySelector('article'), item.notes);
  el('notes').scrollTop = 0;
  panel();
  const url = locationFor(item, notes);
  history[push && location.href !== url ? 'pushState' : 'replaceState']({}, '', url);
  if (restore || document.activeElement?.disabled) select.focus();
}

async function openRelease(name, push = true, notes = false) {
  stop();
  const item = releases.find(row => row.name === name);
  select.value = active?.item.name || '';
  if (item && (notes || !preview)) return show(item, true, push);
  const controller = pending = new AbortController();
  const {signal} = controller;
  const message = el('notice').querySelector('span');
  el('site').inert = true;
  el('site').setAttribute('aria-busy', 'true');
  el('notice').hidden = false;
  message.textContent = 'Opening ' + name + '…';
  el('cancel').hidden = !active;
  el('retry').hidden = el('read').hidden = true;
  el('retry').onclick = () => openRelease(name, push);
  el('read').onclick = () => openRelease(name, push, true);
  el('cancel').onclick = () => {
    stop();
    history.replaceState({}, '', locationFor(active.item, active.notes));
    select.focus();
  };
  function fail(text) {
    if (signal.aborted) return;
    controller.abort();
    el('site').setAttribute('aria-busy', 'false');
    message.textContent = text;
    el('read').hidden = !item;
    el('retry').hidden = false;
    select.disabled = false;
  }
  const timer = setTimeout(() => fail('The preview timed out.'), 20000);
  signal.addEventListener('abort', () => clearTimeout(timer));
  try {
    if (!item) throw Error('Release unavailable. Choose a numbered tag.');
    const res = await fetch('/site?tag=' + encodeURIComponent(name), {signal});
    const info = await res.json();
    if (signal.aborted) return;
    if (!res.ok) throw Error(info.error || 'Could not open this release.');
    const frame = document.createElement('iframe');
    frame.title = project + ' ' + name;
    frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-downloads');
    frame.hidden = true;
    frame.onload = () => {
      if (signal.aborted) return;
      frame.onload = null;
      frame.hidden = false;
      show(item, false, push, frame);
    };
    signal.addEventListener('abort', () => { if (frame.hidden) frame.remove(); });
    frame.src = 'http://127.0.0.1:' + info.port + '/';
    el('site').append(frame);
  } catch (error) {
    fail(error.message);
  }
}

function step(delta) {
  const item = active && releases[releases.indexOf(active.item) + delta];
  if (item) openRelease(item.name);
}

el('prev').onclick = () => step(-1);
el('next').onclick = () => step(1);
select.onchange = () => openRelease(select.value);
el('toggle').onclick = () => { expanded = !expanded; panel(); };
el('latest').onclick = event => {
  if (event.ctrlKey || event.shiftKey || event.metaKey || event.altKey) return;
  event.preventDefault();
  openRelease(latest.name);
};
document.addEventListener('keydown', event => {
  if (event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || event.target === select) return;
  if (event.key === 'Escape' && pending && active) el('cancel').click();
  else if (event.key === 'Escape' && expanded && !el('toggle').hidden) {
    el('toggle').click();
    el('toggle').focus();
  } else if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    event.preventDefault();
    step(event.key === 'ArrowLeft' ? -1 : 1);
  }
});
function visit() {
  const key = location.hash.slice(1);
  openRelease(key.replace(/^notes\//, '') || latest.name, false, key.startsWith('notes/'));
}
window.addEventListener('popstate', visit);
visit();
