<a name="embed-release-viewer"></a>

# Connect a custom preview

Release Viewer reads Git history and serves release controls separately from the project. For a [tagged static site](guide.md#choose-a-preview), run `release-viewer` directly.

Use this guide to test the viewer’s picker or connect a custom preview server. Keep the picker, catalog and revision comparison in Release Viewer. The application only needs to render its content.

## Add a picker

Create a temporary folder outside the project. Copy [picker.css](../release_viewer/picker.css) and [picker.js](../release_viewer/picker.js) into it. Save this example as `index.html` in the same folder and open it in a browser.

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Release preview</title>
<link rel="stylesheet" href="picker.css">
<style>
  body { margin: 0; background: #f8f8f2; color: #1a1a16; font: 1rem system-ui; }
  header { position: relative; display: flex; justify-content: center; padding: 4px; background: #272822; }
  h1 { margin: 1.5rem; }
</style>
<header>
  <nav id="releases" aria-label="Releases"></nav>
</header>
<main><h1 id="title" aria-live="polite"></h1></main>
<script src="picker.js"></script>
<script>
  const releases = [
    {name: 'v0.0.1', date: '2026-01-01', subject: 'Initial layout'},
    {name: 'v0.0.2', date: '2026-01-02', subject: 'Updated layout'}
  ];
  const picker = createReleasePicker(document.querySelector('#releases'), name => {
    location.hash = name;
  });

  function display() {
    const name = location.hash.slice(1) || releases.at(-1).name;
    const item = picker.update(releases, name);
    document.querySelector('#title').textContent = item?.subject || 'Release unavailable';
  }

  window.addEventListener('hashchange', display);
  display();
</script>
</html>
```

The page opens on “Updated layout”. Focus the current tag and press **←** to see “Initial layout”. Use the browser’s Back button to return to “Updated layout”.

Center the navigation in the viewer’s full-width header and give it a unique accessible name. Set the header’s position to `relative` or `sticky` so the list opens beneath it.

The picker handles **←** and **→** while it has focus and its list is collapsed. To extend the shortcuts to the whole viewer, pass its container as the third argument to `createReleasePicker`. This also enables the keys before the first Tab. Keep unrelated controls outside that container.

Supply a nonempty array ordered from earliest to latest. Each item needs a unique `name`, a `date` in `YYYY-MM-DD` format and a `subject`. In Python, `from release_viewer import viewer` gives access to `viewer.tags(root)`, which also supplies the commit ID.

Pass a fresh array when refreshing the catalog. For asynchronous content, keep the current selection until the requested revision is ready. Call `picker.focus()` when dismissing a loading or recovery control.

## Serve a live application

The [viewer server](../release_viewer/preview.py) supplies the page, scripts and JSON endpoints described below. Connect the viewer to a separate read-only port for each revision. The preview server controls file access and validates media. The application renders the page.

In the viewer page, load `picker.css`, [live.css](../release_viewer/live.css), `picker.js` and [live.js](../release_viewer/live.js) in that order. Choose one way to start the viewer.

- **Automatic** — Set `data-project="Release preview"` on the `live.js` script at the end of the body.
- **Manual** — Omit `data-project` to supply custom settings.

For manual startup, call `startReleaseViewer({project: 'Release preview'})` once when the document is ready.

The picker uses system fonts and its own stylesheet. Keep viewer styles outside the historical page.

The viewer server responds to both requests with JSON.

- `GET /releases.json` returns the ordered catalog with a `commit` for each entry.
- `GET /releases.json?tag=NAME` returns the selected entry with its `commit` and numeric loopback `port`.

Resolve only listed tags. For an unavailable revision, return an HTTP error status and a JSON object with an `error` string.

To offer **Release Notes**, load [notes.js](../release_viewer/notes.js) before `live.js` and include a plain-text `notes` string in the selected entry. The panel uses the visible tag’s date and subject from the catalog. A revision without notes hides the control and panel until notes are available again.

For [file history](guide.md#inspect-a-release), also load [details.css](../release_viewer/details.css) and [details.js](../release_viewer/details.js) before `live.js`. Include the tag object ID in `ref` or use the commit ID for a lightweight tag.

Serve `GET /files.json?commit=ID&base=BASE_ID` for commits already listed in the session. The base can be any earlier release. The first entry omits `base`. Require the `X-Release-Viewer: 1` header. Return a JSON object with a `paths` array and a `changes` object containing `Added`, `Modified` and `Removed` arrays. Each array contains repository-relative paths.

### Preserve a selection

To restore a view, pass these optional settings to `startReleaseViewer`.

- `home` replaces the latest release link with a link element named for its destination.
- `route(url, info, view)` sets the initial path and any supported selection on the URL.
- `readState(data)` returns a serializable selection object for a ready message.

The viewer checks the sending frame and origin. Return a falsy value from `readState` for unrelated messages.

Without `readState`, the frame’s load event marks the page ready. Check the content separately. A loaded page may still lack media. Test [switching and recovery](review.md#walkthrough) in a new tab to see which selections a shared link restores.
