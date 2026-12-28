'use strict';

// The catalog is in version order, even when consecutive tags are on different branches.
function createReleaseDetails(article, project, live) {
  const section = document.createElement('div');
  section.className = 'release-details';
  section.innerHTML = `
    <details class="revision">
      <summary></summary>
      <dl></dl>
      <p></p>
    </details>
    <div role="tablist" aria-label="Release details">
      <button type="button" role="tab" id="notes-tab" aria-label="Release Notes"><span>Release </span>Notes</button>
      <button type="button" role="tab" id="tree-tab">Tree</button>
      <button type="button" role="tab" id="changes-tab" aria-label="File Changes"><span>File </span>Changes</button>
    </div>
    <div class="file-tools" hidden>
      <label class="comparison">Compare with <select></select></label>
      <input type="search" aria-label="Filter paths" placeholder="Filter paths" autocomplete="off"
             title="Separate alternatives with | and start a path with / to match from the root">
      <label><input type="checkbox"> Show dotfiles</label>
      <p role="status"></p>
      <button type="button" hidden>Retry</button>
    </div>
    <div id="release-tree"></div>
    <div id="release-changes"></div>`;
  article.before(section);
  const [revision, tablist, tools, tree, changes] = section.children;
  const [summary, fields, sync] = revision.children;
  const [comparison, filter, dots, count, retry] = tools.children;
  const base = comparison.querySelector('select');
  const tabs = [...tablist.children];
  const panels = [article, tree, changes];
  article.id = 'release-text';
  article.classList.add('note-text');
  article.removeAttribute('aria-label');
  section.insertBefore(article, tools);
  let current, earlier, previous, report, request, selected = 0;

  function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }

  function field(label, value) {
    fields.append(element('dt', label), element('dd', value));
  }

  function checked(change, error, checkedAt) {
    if (!current) return;
    if (error) {
      sync.textContent = error;
      return;
    }
    const source = change.source || 'local Git';
    const match = change.ref === current.ref;
    const time = checkedAt.toLocaleTimeString();
    sync.textContent = (match ? 'Matches ' : 'Differs from ') + source + ' · Checked ' + time;
    if (!match) sync.append(element('code', change.ref));
  }

  function render() {
    if (!report || !selected) return;
    const terms = filter.value.toLowerCase().split('|').map(s => s.trim()).filter(Boolean);
    const matches = path => {
      if (!terms.length) return true;
      const name = path.toLowerCase();
      return terms.some(term => term.startsWith('/') ? name.startsWith(term.slice(1)) : name.includes(term));
    };
    const total = (n, all, noun) => (n === all ? n : n + ' of ' + all) + ' ' + noun + (all === 1 ? '' : 's');
    if (selected === 1) {
      const paths = report.paths.filter(path => matches(path) &&
        (dots.firstChild.checked || !/(^|\/)\./.test(path)));
      count.textContent = total(paths.length, report.paths.length, 'tracked file');
      tree.replaceChildren(paths.length ? element('pre', formattedTree(project, paths)) :
        element('p', report.paths.length ? 'No paths match the current filters.' : 'No tracked files.'));
      return;
    }

    changes.replaceChildren();
    let shown = 0, all = 0;
    for (const [label, paths] of Object.entries(report.changes)) {
      all += paths.length;
      const visible = paths.filter(matches);
      shown += visible.length;
      if (terms.length && !visible.length) continue;
      const group = document.createElement('details');
      const name = element('summary', label);
      name.append(element('span', visible.length));
      group.append(name);
      if (visible.length) {
        group.open = !!terms.length || visible.length <= 16;
        const list = document.createElement('ul');
        for (const path of visible) list.append(element('li', displayPath(path)));
        group.append(list);
      } else group.append(element('p', 'No files in this group.'));
      changes.append(group);
    }
    count.textContent = (previous ? 'Since ' + previous.name : 'Initial snapshot') +
      ' · ' + total(shown, all, 'changed path');
    if (!shown) changes.replaceChildren(element('p', all ? 'No changed paths match this filter.' : 'No file changes.'));
  }

  // Offline inventories use opaque numbers. Comparing the two endpoints also
  // handles files changed and then restored between the selected releases.
  function offlineReport() {
    const before = previous?.files || {};
    const after = current.files;
    const paths = Object.keys(after).sort();
    const changes = {Added:[], Modified:[], Removed:[]};
    for (const path of paths) {
      if (!Object.hasOwn(before, path)) changes.Added.push(path);
      else if (before[path] !== after[path]) changes.Modified.push(path);
    }
    changes.Removed = Object.keys(before).filter(path => !Object.hasOwn(after, path)).sort();
    return {paths, changes};
  }

  async function load() {
    if (request) return;
    retry.hidden = true;
    if (!live) {
      report = offlineReport();
      render();
      return;
    }
    count.textContent = 'Reading files for ' + current.name + '…';
    request = new AbortController();
    const {signal} = request;
    try {
      const params = new URLSearchParams({commit:current.commit});
      if (previous) params.set('base', previous.commit);
      const response = await fetch('/files.json?' + params, {
        signal, cache:'no-store', headers:{'X-Release-Viewer':'1'}
      });
      const data = await response.json();
      if (signal.aborted) return;
      if (!response.ok) throw Error(data.error);
      report = data;
      render();
    } catch (error) {
      if (signal.aborted) return;
      count.textContent = error.message || 'Could not load the file list.';
      retry.hidden = false;
    } finally {
      if (!signal.aborted) request = null;
    }
  }

  function select(index) {
    selected = index;
    tabs.forEach((tab, i) => {
      tab.tabIndex = i === index ? 0 : -1;
      tab.setAttribute('aria-selected', String(i === index));
      panels[i].hidden = i !== index;
    });
    tools.hidden = index === 0;
    dots.hidden = index !== 1;
    comparison.hidden = index !== 2 || !earlier.length;
    if (index && !report) load();
    else render();
  }

  function activate(index) {
    select(index);
    // Keep the tabs and first file controls together in a short preview panel.
    const body = section.closest('.notes-body');
    if (index && body && tools.getBoundingClientRect().bottom > body.getBoundingClientRect().bottom) {
      body.scrollTop += tablist.getBoundingClientRect().top - body.getBoundingClientRect().top - 4;
    }
  }

  tabs.forEach((tab, i) => {
    const panel = panels[i];
    tab.setAttribute('aria-controls', panel.id);
    panel.setAttribute('aria-labelledby', tab.id);
    panel.setAttribute('role', 'tabpanel');
    panel.tabIndex = 0;
    tab.onclick = () => activate(i);
    tab.onkeydown = event => {
      if (event.altKey || event.shiftKey || event.ctrlKey || event.metaKey || event.isComposing) return;
      const next = {ArrowLeft:(i + 2) % 3, ArrowRight:(i + 1) % 3, Home:0, End:2}[event.key];
      if (!Number.isInteger(next)) return;
      event.preventDefault();
      tabs[next].focus();
      activate(next);
    };
  });
  retry.onclick = () => { filter.focus(); load(); };
  filter.oninput = dots.firstChild.onchange = render;

  function resetReport() {
    request?.abort();
    request = null;
    report = null;
    previous = earlier.find(item => item.name === base.value) || earlier.at(-1);
    tree.replaceChildren();
    changes.replaceChildren();
  }

  base.onchange = () => {
    resetReport();
    load();
  };

  function update(items, item) {
    current = item;
    const index = items.indexOf(item);
    earlier = items.slice(0, Math.max(0, index));
    const pinned = base.value;
    base.replaceChildren(new Option('Previous release', ''));
    for (let i = earlier.length - 1; i >= 0; i--) {
      const {name} = earlier[i];
      base.add(new Option(name, name, false, name === pinned));
    }
    resetReport();
    revision.hidden = !item;
    tablist.hidden = !item || (!live && !item.files);
    if (!item) {
      select(0);
      return;
    }
    summary.textContent = (index + 1) + ' of ' + items.length + ' · Commit ' + item.commit.slice(0, 8);
    fields.replaceChildren();
    field('Commit', item.commit);
    if (item.name !== 'HEAD') {
      if (item.ref !== item.commit) field('Tag object', item.ref);
      else field('Tag', 'Lightweight');
    }
    if (item.tagSubject) field('Original title', item.tagSubject);
    sync.textContent = !live ? 'Offline snapshot' :
      typeof watchRelease === 'function' ? 'Checking revision…' : 'Revision unchecked';
    select(tablist.hidden ? 0 : selected);
  }
  return {update, checked};
}

// Keep control characters in unusual Git paths from looking like extra rows.
function displayPath(name) {
  return /[\x00-\x1f\x7f\udc80-\udcff]/u.test(name) ? JSON.stringify(name) : name;
}

function formattedTree(project, paths) {
  const root = new Map();
  for (const path of paths) {
    let dir = root;
    const parts = path.split('/');
    const file = parts.pop();
    for (const name of parts) {
      if (!dir.has(name)) dir.set(name, new Map());
      dir = dir.get(name);
    }
    dir.set(file, null);
  }
  const lines = [displayPath(project) + '/'];
  function walk(dir, indent) {
    const entries = [...dir].sort(([a, x], [b, y]) =>
      Number(!x) - Number(!y) || a.localeCompare(b, 'en', {numeric:true}));
    entries.forEach(([name, sub], i) => {
      const last = i === entries.length - 1;
      lines.push(indent + (last ? '└─ ' : '├─ ') + displayPath(name) + (sub ? '/' : ''));
      if (sub) walk(sub, indent + (last ? '   ' : '│  '));
    });
  }
  walk(root, '');
  return lines.join('\n');
}
