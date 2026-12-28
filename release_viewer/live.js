'use strict';

// The host may translate a selection into an initial route and report when it is ready.
// Plain static sites only need the release catalog and an entry page on a separate port.
function startReleaseViewer({project, home, route, readState, permissions = '', notesPath}) {
  const withFiles = typeof createReleaseDetails === 'function';
  const panelLabel = withFiles ? 'Release details' : 'Release notes';
  const root = document.createElement('div');
  root.className = 'release-viewer';
  root.innerHTML = `
    <div><header class="release-bar">
      <h1 class="sr-only">Release Viewer</h1>
      <div class="identity">
        <a class="latest">
          <svg class="phoenix" viewBox="0 0 32 32" aria-hidden="true">
            <title>Read-only</title>
            <path fill="#ffc552" d="M8 9a8 8 0 0 1 16 0v2.5l-4 2V9a4 4 0 0 0-8 0v4.5l-4-2Z"/>
            <path fill="#e4e6e9" d="M0 6Q6 9 10 10Q14 11 16 14Q18 11 22 10Q26 9 32 6C31.378775 10.969797 27.284271 13.238154 23.072888 15.442243A3.15 2.7 -26.565051 0 0 18.452815 18.040379C17.5583 18.631649 16.726386 19.273614 16 20C15.273614 19.273614 14.4417 18.631649 13.547185 18.040379A3.15 2.7 26.565051 0 0 8.927112 15.442243C4.715729 13.238154 0.621225 10.969797 0 6Z"/>
            <g fill="#e4e6e9">
              <path d="M1 15 7.504304 18.252152A3.15 2.7 26.565051 0 0 12.095696 20.547848L13 21 10.5 24.5Q4 22 1 15Z"/>
              <path transform="translate(32 0) scale(-1 1)" d="M1 15 7.504304 18.252152A3.15 2.7 26.565051 0 0 12.095696 20.547848L13 21 10.5 24.5Q4 22 1 15Z"/>
            </g>
            <path fill="#ffc552" d="M12 24 16 22 20 24 16 31Z"/>
            <path fill="#ff4026" d="M0 12.75 11.05 16.9 9.95 19.1Z"/>
            <ellipse transform="translate(10.5 18) rotate(26.565051)" rx="2.45" ry="2" fill="#ff4026"/>
            <circle cx="10.5" cy="18" r="1" fill="#fffce8"/>
            <g transform="translate(32 0) scale(-1 1)">
              <path fill="#ff4026" d="M0 12.75 11.05 16.9 9.95 19.1Z"/>
              <ellipse transform="translate(10.5 18) rotate(26.565051)" rx="2.45" ry="2" fill="#ff4026"/>
              <circle cx="10.5" cy="18" r="1" fill="#fffce8"/>
            </g>
          </svg>
          <span class="brand project"></span>
        </a>
      </div>
      <nav id="releases" aria-label="Releases"></nav>
      <button type="button" class="bar-action notes-button" aria-label="${withFiles ? 'Notes &amp; files · Details' : 'Release Notes'}"
              aria-controls="release-notes" aria-expanded="false" hidden>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H5V3zM14 3v5h5M9 12h6M9 16h4"/></svg>
        <span class="full-label">${withFiles ? 'Notes &amp; files' : 'Release Notes'}</span>
        <span class="short-label">${withFiles ? 'Details' : 'Notes'}</span>
        <svg class="caret" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
      </button>
    </header></div>
    <div class="workspace">
      <aside id="release-notes" aria-labelledby="notes-title" hidden>
        <div class="notes-heading">
          <h2 id="notes-title"><span class="sr-only">${panelLabel} for </span><code></code></h2>
          <time></time>
          <button type="button" class="move-panel" aria-label="Move panel to the other side" title="Move panel to the other side">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4v16m16-8H8m5-5-5 5 5 5"/></svg>
          </button>
          <button type="button" class="collapse" aria-label="Collapse ${panelLabel.toLowerCase()}" title="Collapse ${panelLabel.toLowerCase()}">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg>
          </button>
        </div>
        <div class="notes-body" role="region" aria-label="Changes" tabindex="0">
          <h3></h3>
          <div class="note-text"></div>
        </div>
      </aside>
      <main id="stage" aria-label="Tagged Viewer" aria-busy="true">
        <div class="preview" role="region" aria-label="Site preview"></div>
        <div id="notice" hidden>
          <p id="message"></p>
          <button id="cancel" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M6 18 18 6"/></svg>Cancel</button>
          <a id="read-notes" hidden>Read notes</a>
          <button id="retry" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11a9 9 0 1 1 2.3 7M3 5v6h6"/></svg>Retry</button>
        </div>
      </main>
    </div>
    <span class="sr-only" role="status"></span>`;
  document.body.append(root);
  const find = selector => root.querySelector(selector);
  const latest = find('.latest');
  if (home) {
    // Keep the host's return link operable even when only the mark fits.
    const text = find('.brand');
    text.replaceChildren(...home.childNodes);
    if (!home.hasAttribute('aria-label')) home.setAttribute('aria-label', text.textContent.trim());
    home.classList.add('latest');
    home.append(find('.phoenix'), text);
    latest.replaceWith(home);
  } else {
    const url = new URL(location.href);
    url.searchParams.delete('version');
    latest.href = url.href;
    latest.title = project + ' · Refresh and open the latest local revision (read-only)';
    latest.setAttribute('aria-label', latest.title);
    find('.project').textContent = project;
    latest.onclick = event => {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      switchTo(null, true, undefined, {refresh:true});
    };
  }
  const stage = find('#stage'), notice = find('#notice'), message = find('#message');
  const preview = find('.preview'), readNotes = find('#read-notes');
  const retry = find('#retry'), cancel = find('#cancel'), announce = find('[role=status]');
  const picker = createReleasePicker(find('#releases'), name => switchTo(name, true), root);
  const context = document.createElement('div');
  context.className = 'context';
  context.textContent = project;
  find('.choices').prepend(context);
  const notesButton = find('.notes-button'), panel = find('#release-notes');
  const version = () => new URL(location.href).searchParams.get('version');
  let releases = [], ready, pending, task, timer, requested, requestedView, requestedChange, shouldPush;

  const header = find('header');
  const details = withFiles && createReleaseDetails(find('.notes-body .note-text'), project, true);
  const watch = typeof watchRelease === 'function' && watchRelease(header, picker,
    change => switchTo(change.name, false, ready.view, {change}), (...result) => {
      ready.check = result;
      if (details && ready.notesRendered) details.checked(...result);
    });

  let notesExpanded = false;
  function showNotes(expanded) {
    const available = typeof renderReleaseNotes === 'function' && typeof ready.notes === 'string';
    const visible = available && expanded;
    if (!available && (notesButton === document.activeElement || panel.contains(document.activeElement))) {
      picker.focus();
    } else if (!visible && panel.contains(document.activeElement)) {
      notesButton.focus();
    }
    notesExpanded = expanded;
    notesButton.hidden = !available;
    panel.hidden = !visible;
    notesButton.setAttribute('aria-expanded', String(visible));
    notesButton.title = (visible ? 'Collapse ' : 'Expand ') + panelLabel.toLowerCase();
    // Reset scrolling only after the new text is visible. A hidden panel ignores scrollTop.
    if (visible && !ready.notesRendered) {
      renderNotes();
      ready.notesRendered = true;
    }
  }
  notesButton.onclick = () => showNotes(panel.hidden);
  find('.move-panel').onclick = () => panel.classList.toggle('opposite');
  find('.collapse').onclick = () => showNotes(false);
  root.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !event.isComposing && !panel.hidden &&
        (panel.contains(event.target) || event.target === notesButton)) {
      event.preventDefault();
      showNotes(false);
    }
  });

  function renderNotes() {
    const {name, date, subject} = ready.item;
    find('#notes-title code').textContent = name;
    const time = find('.notes-heading time');
    time.dateTime = date || '';
    time.textContent = date ? new Date(date + 'T12:00:00').toLocaleDateString('en-GB', {dateStyle:'medium'}) : '';
    find('.notes-body h3').textContent = subject || name;
    renderReleaseNotes(find('.notes-body .note-text'), ready.notes, 'h4');
    if (details) {
      details.update(releases, ready.item);
      if (ready.check) details.checked(...ready.check);
    }
    find('.notes-body').scrollTop = 0;
  }

  function stop() {
    clearTimeout(timer);
    task?.abort();
    pending?.frame.remove();
    pending = null;
    stage.setAttribute('aria-busy', 'false');
  }

  function status(text, failed = false) {
    const focused = notice.contains(document.activeElement);
    announce.textContent = message.textContent = text;
    notice.hidden = false;
    retry.hidden = !failed;
    readNotes.hidden = !failed || !notesPath || !!requestedChange ||
      !releases.some(item => item.name === requested);
    if (!readNotes.hidden) readNotes.href = notesPath + '#' + encodeURIComponent(requested);
    cancel.hidden = !ready && failed;
    if (focused && document.activeElement !== cancel) {
      if (failed) retry.focus();
      else if (!cancel.hidden) cancel.focus();
      else if (releases.length) picker.focus();
    }
  }

  function fail(text) {
    stop();
    status(requested ? requested + ' · ' + text : text, true);
  }

  async function request(path, signal) {
    const response = await fetch(path, {signal, cache:'no-store'});
    const data = await response.json();
    if (!response.ok) throw Error(data.error);
    return data;
  }

  function remember(push) {
    const url = new URL(location.href);
    url.searchParams.set('version', ready.item.name);
    const state = {view:ready.view, home:home?.href};
    history[push && url.href !== location.href ? 'pushState' : 'replaceState'](state, '', url);
  }

  function reveal(push) {
    stop();
    const name = ready.item.name;
    picker.update(releases, name);
    if (notice.contains(document.activeElement)) picker.focus();
    notice.hidden = true;
    preview.inert = false;
    ready.frame.hidden = false;
    stage.classList.add('has-preview');
    document.title = name + ' · Release Viewer · ' + project;
    remember(push);
    announce.textContent = name + ' ready. Read-only.';
    if (watch) watch(ready.item);
  }

  function accept(frame, view) {
    if (frame !== pending?.frame) return;
    ready?.frame.remove();
    ready = pending;
    releases = ready.catalog;
    pending = null;
    ready.view = view;
    showNotes(notesExpanded);
    reveal(shouldPush);
  }

  async function switchTo(name, push, view = ready?.view, {refresh = false, change} = {}) {
    if (push && !refresh && pending?.item.name === name) return;
    stop();
    if (watch) watch();
    requested = name;
    requestedChange = change;
    requestedView = view;
    shouldPush = push;
    task = new AbortController();
    const {signal} = task;
    preview.inert = true;
    stage.setAttribute('aria-busy', 'true');
    status(name ? 'Opening ' + name + '…' : 'Reading local releases…');
    timer = setTimeout(() => fail('The preview took too long to open. Retry or choose another release.'),
                       change ? 90000 : 20000);
    try {
      let catalog = releases;
      if (change) {
        const replacement = await revision(name, signal, change.ref);
        if (signal.aborted) return;
        catalog = releases.map(row => row.name === name ? replacement : row);
      } else if (refresh || !releases.length) {
        catalog = await request('/releases.json', signal);
        if (signal.aborted) return;
        if (!catalog.length) throw Error('No numbered release tags found. Restore the tags and retry.');
      }
      requested = name || catalog.at(-1).name;
      const item = catalog.find(row => row.name === requested);
      // Keep the visible commit and its picker together until the replacement is ready.
      if (!ready) {
        releases = catalog;
        picker.update(releases);
      }
      if (!item) throw Error('That revision is unavailable. Choose another release.');
      status('Opening ' + item.name + '…');
      const info = watch && item.port ? item :
        await request('/releases.json?tag=' + encodeURIComponent(item.name), signal);
      if (signal.aborted) return;
      if (info.commit !== item.commit || (watch && info.ref !== item.ref)) {
        throw Error('This revision has changed. Retry to refresh the list.');
      }
      const notes = info.notes ?? item.notes;
      // Keep previously opened snapshots available for Back, including a declined update.
      if (watch) Object.assign(item, {port:info.port, notes});
      if (ready?.item.name === item.name && ready.item.commit === item.commit) {
        // A tag annotation can change independently of its commit. Keep the running site.
        if (releases !== catalog || ready.notes !== notes ||
            ready.item.subject !== item.subject || ready.item.date !== item.date) {
          ready.notesRendered = false;
          ready.check = null;
        }
        releases = catalog;
        ready.item = item;
        ready.notes = notes;
        showNotes(notesExpanded);
        reveal(push);
        return;
      }
      const target = new URL('http://127.0.0.1:' + info.port);
      route?.(target, info, view);
      const frame = document.createElement('iframe');
      frame.title = project + ' ' + item.name + ' · Read-only';
      frame.setAttribute('sandbox', ('allow-scripts allow-same-origin allow-downloads ' + permissions).trim());
      frame.hidden = true;
      frame.src = target.href;
      pending = {item, frame, origin:target.origin, notes, catalog};
      if (!readState) frame.addEventListener('load', () => accept(frame), {once:true});
      preview.append(frame);
    } catch (error) {
      if (!signal.aborted) fail(error.message || 'Could not open this release.');
    }
  }

  if (readState) window.addEventListener('message', event => {
    const source = pending || ready;
    if (!source || event.origin !== source.origin || event.source !== source.frame.contentWindow) return;
    const view = readState(event.data);
    if (!view) return;
    if (pending) accept(source.frame, view);
    else if (notice.hidden) {
      ready.view = view;
      remember(false);
    }
  });

  cancel.onclick = () => {
    if (ready) reveal(false);
    else if (home) {
      stop();
      location.assign(home.href);
    } else fail('Opening canceled.');
  };
  retry.onclick = () => switchTo(requested, shouldPush, requestedView, {refresh:true, change:requestedChange});
  window.addEventListener('popstate', () => switchTo(version(), false, history.state?.view));
  switchTo(version(), false, history.state?.view);
}

if (document.currentScript.dataset.project) {
  const {project, notesPath} = document.currentScript.dataset;
  startReleaseViewer({project, notesPath});
}
