'use strict';

// Checks only offer a revision. The host decides when a replacement is ready to show.
function watchRelease(header, picker, refresh, checked) {
  const bar = document.createElement('div');
  bar.className = 'release-update';
  bar.hidden = true;
  bar.innerHTML = `<span role="status" aria-atomic="true"></span>
    <div><button type="button" class="refresh">Refresh</button><button type="button">Keep</button></div>`;
  header.after(bar);
  const message = bar.firstChild;
  const [apply, keep] = bar.querySelectorAll('button');
  let current, task, timer, offered, dismissedError;
  const ignored = new Map();

  function hide() {
    if (bar.contains(document.activeElement)) picker.focus();
    bar.hidden = true;
    offered = null;
  }

  async function check() {
    if (!current || document.hidden || task) return;
    task = new AbortController();
    const {signal} = task;
    try {
      const change = await revision(current.name, signal);
      if (signal.aborted) return;
      checked?.(change, null, new Date());
      dismissedError = null;
      if (change.ref === current.ref || ignored.get(current.name) === change.ref) {
        hide();
        return;
      }
      if (offered?.ref === change.ref) return;
      const field = current.commit === change.commit ? 'ref' : 'commit';
      let length = 7;
      while (current[field].slice(0, length) === change[field].slice(0, length)) length++;
      const ids = document.createElement('code');
      ids.textContent = current[field].slice(0, length) + ' → ' + change[field].slice(0, length);
      const source = change.source ? ' on ' + change.source : ' locally';
      const what = field === 'ref' ? ' tag' : '';
      message.replaceChildren(current.name + what + ' changed' + source, ids);
      offered = change;
      apply.textContent = 'Refresh';
      keep.textContent = 'Keep';
      bar.hidden = false;
    } catch (error) {
      if (signal.aborted) return;
      checked?.(null, error.message || 'Could not check for updates.');
      if (dismissedError === error.message) return;
      message.textContent = error.message || 'Could not check for updates.';
      offered = null;
      apply.textContent = 'Retry';
      keep.textContent = 'Dismiss';
      bar.hidden = false;
    } finally {
      if (!signal.aborted) task = null;
    }
  }

  apply.onclick = () => {
    if (offered) refresh(offered);
    else check();
  };
  keep.onclick = () => {
    if (offered) ignored.set(current.name, offered.ref);
    else dismissedError = message.textContent;
    hide();
  };

  function onReturn() {
    clearTimeout(timer);
    timer = setTimeout(check, 150);
  }
  window.addEventListener('focus', onReturn);
  document.addEventListener('visibilitychange', onReturn);
  setInterval(check, 60000);

  return item => {
    task?.abort();
    task = null;
    clearTimeout(timer);
    hide();
    dismissedError = null;
    current = item;
    if (item) check();
  };
}

async function revision(name, signal, ref) {
  const params = new URLSearchParams({tag:name});
  if (location.pathname === '/notes/') params.set('notes', '1');
  if (ref) params.set('ref', ref);
  const response = await fetch('/updates.json?' + params, {
    signal, cache:'no-store', headers:{'X-Release-Viewer':'1'}
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error);
  if (result.name !== name || (ref && result.ref !== ref)) throw Error('The revision changed. Check again.');
  return result;
}
