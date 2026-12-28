'use strict';

// The host owns the URL and the contents of a release. This control only requests a tag.
function createReleasePicker(nav, choose, shortcutScope = nav, reader = null) {
  nav.classList.add('release-picker');
  nav.innerHTML = `
    <button type="button" class="step" aria-label="Previous Release"
            aria-keyshortcuts="ArrowLeft" title="Previous release (←)" disabled>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12H4m7-7-7 7 7 7"/></svg><span>Previous</span>
    </button>
    <button type="button" class="pick" aria-expanded="false" disabled>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 3h9l9 9-9 9-9-9z"/><circle cx="8" cy="8" r="1"/></svg>
      <strong>Releases</strong>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
    </button>
    <div class="choices" hidden>
      <div class="filters">
        <input type="search" aria-label="Search releases by tag, date or title" placeholder="Tag, date or title" autocomplete="off">
        <select aria-label="Release year"></select>
      </div>
      <p role="status" aria-atomic="true"></p>
      <ul></ul>
    </div>
    <button type="button" class="step" aria-label="Next Release"
            aria-keyshortcuts="ArrowRight" title="Next release (→)" disabled>
      <span>Next</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16m-7-7 7 7-7 7"/></svg>
    </button>`;
  const [previous, toggle, panel, next] = nav.children;
  const [filters, status, list] = panel.children;
  const [search, years] = filters.children;
  const label = toggle.querySelector('strong');
  panel.id = nav.id + '-choices';
  toggle.setAttribute('aria-controls', panel.id);
  let releases, current = -1;
  // The reader keeps the same list and filter controls mounted at both widths.
  const compact = window.matchMedia('(max-width: 850px), (max-height: 480px)');
  const docked = () => reader && !compact.matches;
  let lastRow, listScroll = 0;
  if (reader) {
    // Keep a single set of fields above the results, including on return from a phone detail.
    reader.list.append(panel);
    const field = document.createElement('label');
    field.className = 'search';
    field.innerHTML = '<span class="magnifier" aria-hidden="true"></span><span class="search-label">Search releases</span>';
    filters.prepend(field);
    field.append(search);
    reader.tools.append(filters);
    reader.back.setAttribute('aria-controls', panel.id);
    reader.back.onclick = () => panel.hidden ? open(true, true) : close(true);
    compact.onchange = layoutReader;
    layoutReader();
  }

  function inList(target) {
    return panel.contains(target) || filters.contains(target);
  }

  function layoutReader() {
    // Choose the phone view before hiding anything. Otherwise the browser
    // blurs the focused field and loses the reader's place in the results.
    const browsing = compact.matches && inList(document.activeElement);
    reader.root.classList.toggle('compact', compact.matches);
    if (browsing) {
      setListing(true);
      toggle.setAttribute('aria-expanded', 'true');
    } else close();
  }

  function filter() {
    const query = search.value.toLowerCase().trim();
    const exact = releases.find(item => [query, 'v' + query].includes(item.name.toLowerCase()));
    const terms = query.split(/\s+/);
    let year, found = 0;
    for (const row of list.children) {
      const {key, alternate} = row.dataset;
      const marker = row.querySelector('.year');
      const match = terms.every(term => key.includes(term));
      const matchesText = exact ? row.dataset.name === exact.name :
        match || terms.every(term => key.includes(term) || alternate.includes(term));
      row.hidden = !matchesText || (!!years.value && years.value !== marker.textContent);
      row.querySelector('small').hidden = match || row.hidden;
      if (row.hidden) continue;
      found++;
      marker.hidden = years.hidden || !!years.value || !marker.textContent || year === marker.textContent;
      year = marker.textContent;
    }
    if (reader) reader.count.textContent = found;
    status.hidden = !query && !years.value;
    status.textContent = found ? found + ' of ' + releases.length + ' releases' : 'No matching releases.';
    list.scrollTop = 0;
  }

  function setListing(visible) {
    reader.root.classList.toggle('listing', visible);
    reader.back.setAttribute('aria-expanded', String(visible));
    reader.back.title = visible ? 'Return to notes' : 'All releases';
    reader.back.setAttribute('aria-label', reader.back.title);
  }

  function close(restore = false) {
    if (reader) {
      if (reader.root.classList.contains('listing')) listScroll = window.scrollY;
      setListing(false);
    }
    panel.hidden = !docked();
    if (docked()) toggle.removeAttribute('aria-expanded');
    else toggle.setAttribute('aria-expanded', 'false');
    if (restore) toggle.focus();
  }

  function open(keyboard, returning = false) {
    if (!reader) {
      search.value = '';
      years.value = '';
      filter();
    } else if (!docked()) {
      setListing(true);
    }
    panel.hidden = false;
    if (!docked()) toggle.setAttribute('aria-expanded', 'true');
    const active = list.querySelector('li:not([hidden]) [aria-current]') ||
      list.querySelector('li:not([hidden]) button');
    const previous = returning && lastRow?.isConnected && !lastRow.parentElement.hidden && lastRow;
    const field = search.hidden ? (years.hidden ? active : years) : search;
    if (!reader) active?.scrollIntoView({block:'nearest'});
    if (reader && !docked()) window.scrollTo(0, previous ? listScroll : 0);
    if (keyboard || reader) (previous || field)?.focus();
  }

  function labelFor(item) {
    return item.name === 'HEAD' && item.commit ? 'HEAD · ' + item.commit.slice(0, 7) : item.name;
  }

  function rowFor(item) {
    const row = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="m5 12 4 4L19 6"/></svg>
      <strong></strong><time></time><span></span><small hidden></small>`;
    button.querySelector('strong').textContent = labelFor(item);
    const time = button.querySelector('time');
    time.dateTime = item.date;
    time.textContent = item.date ? new Date(item.date + 'T12:00:00').toLocaleDateString('en-GB',
      {day:'numeric', month:'short', year:'numeric'}) : '';
    button.querySelector('span').textContent = item.subject;
    button.querySelector('small').textContent = item.tagSubject || '';
    row.dataset.name = item.name;
    const month = item.date && new Date(item.date + 'T12:00:00').toLocaleDateString('en-GB', {month:'long'});
    row.dataset.key = [labelFor(item), item.subject, item.date, time.textContent, month].join(' ').toLowerCase();
    row.dataset.alternate = (item.tagSubject || '').toLowerCase();
    button.onclick = () => {
      lastRow = button;
      close(!docked());
      choose(item.name);
      if (reader && !docked()) reader.title.focus();
    };
    const year = document.createElement('div');
    year.className = 'year';
    year.textContent = item.date?.slice(0, 4) || '';
    row.append(year, button);
    return row;
  }

  function update(items, name) {
    if (!docked()) close(inList(document.activeElement));
    if (items !== releases) {
      releases = items;
      const dates = new Set(items.map(item => item.date?.slice(0, 4)).filter(Boolean));
      const year = years.value;
      years.replaceChildren(new Option('All years', ''));
      for (const year of [...dates].sort().reverse()) years.add(new Option(year, year));
      years.hidden = dates.size <= 1;
      if (!years.hidden && dates.has(year)) years.value = year;
      // Most recent first in the list. Previous and Next follow version order.
      list.replaceChildren(...items.slice().reverse().map(rowFor));
      search.hidden = items.length <= 8;
      if (search.hidden) search.value = '';
      filters.hidden = years.hidden && search.hidden;
      if (reader) {
        filter();
      }
      toggle.dataset.measure = items.reduce((longest, item) => {
        const text = labelFor(item);
        return text.length > longest.length ? text : longest;
      }, 'Releases');
    }
    current = items.findIndex(item => item.name === name);
    const item = items[current];
    toggle.disabled = !items.length;
    label.textContent = item ? labelFor(item) : 'Releases';
    label.classList.toggle('version', !!item && item.name !== 'HEAD');
    toggle.setAttribute('aria-label', item ? 'Choose Release, ' + label.textContent : 'Choose from Releases');
    toggle.title = item ? 'Choose Release · ' + label.textContent : 'Choose from Releases';
    list.querySelector('[aria-current]')?.removeAttribute('aria-current');
    if (item) list.children[items.length - 1 - current].querySelector('button').setAttribute('aria-current', 'page');
    if (docked() && !inList(document.activeElement)) {
      list.querySelector('[aria-current]')?.scrollIntoView({block:'nearest'});
    }
    const focused = document.activeElement;
    previous.disabled = current <= 0;
    next.disabled = current < 0 || current === items.length - 1;
    if ((focused === previous || focused === next) && focused.disabled) toggle.focus();
    return item;
  }

  previous.onclick = () => choose(releases[current - 1].name);
  next.onclick = () => choose(releases[current + 1].name);
  toggle.onclick = event => panel.hidden || docked() ? open(!event.detail) : close();
  search.oninput = filter;
  years.onchange = filter;
  document.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey ||
        event.metaKey || event.shiftKey) return;
    const {key, target} = event;
    // A standalone viewer also works before the first Tab. An embedded picker stays local.
    if (!shortcutScope.contains(target) && !(shortcutScope !== nav && target === document.body)) return;
    if (panel.hidden || (docked() && !inList(target))) {
      if (target === toggle && key === 'ArrowDown') {
        event.preventDefault();
        open(true);
      } else if (key === 'ArrowLeft' || key === 'ArrowRight') {
        const step = key === 'ArrowLeft' ? previous : next;
        if (step.disabled || event.repeat || !(target instanceof Element) || target.isContentEditable ||
            target.closest('input, textarea, select, audio, video, [role="slider"], [role="tab"]')) return;
        event.preventDefault();
        step.click();
      }
      return;
    }
    if (!nav.contains(target) && !inList(target) && !(reader && key === 'Escape')) return;
    if (key === 'Escape') {
      event.preventDefault();
      close(true);
      return;
    }
    if (target === years) return; // Let the native list handle its own keys.
    const rows = [...list.querySelectorAll('li:not([hidden]) button')];
    if (target === search && key === 'Enter') {
      event.preventDefault();
      rows[0]?.click();
      return;
    }
    if (target === search && (key === 'Home' || key === 'End')) return;
    const index = rows.indexOf(target);
    const destination = {
      ArrowDown: rows[Math.min(index + 1, rows.length - 1)],
      ArrowUp: index === 0 && !search.hidden ? search : rows[index < 0 ? rows.length - 1 : Math.max(0, index - 1)],
      Home: rows[0], End: rows[rows.length - 1]
    }[key];
    if (destination instanceof HTMLElement) {
      event.preventDefault();
      destination.focus();
    }
  });
  if (!reader) {
    document.addEventListener('pointerdown', event => {
      if (!nav.contains(event.target)) close();
    });
    document.addEventListener('focusin', event => {
      if (!panel.contains(event.target) && event.target !== toggle) close();
    });
    // Clicks in a preview do not bubble into this document.
    window.addEventListener('blur', () => close());
  }
  return {update, focus:() => toggle.focus()};
}
