# Review Release Viewer

Check that readers can identify the visible release, compare it with an earlier one and return to the same place.

## Review the tests

For each affected test, identify the failure it catches. If an existing test with a tagged repository can catch the same failure, extend it and remove the duplicate.

One tagged site can cover several outcomes. A missing Git LFS object should block the preview. Restoring it should let playback start. A damaged object of the right size should fail when requested.

Try each failure in a disposable copy and confirm the correction passes. Use the [documentation checks](#documentation-checks) for presentation and wording.

## Browser check

The optional [browser test](../tests/browse.test.cjs) uses Node.js 20 or later, Playwright and Chromium. Run it from the repository root with `playwright` available to Node. For an installed copy of Chrome, set `CHROME_CHANNEL=chrome`.

```sh
node --test tests/*.test.cjs
```

The tests use disposable sites, including tags across two years and releases with different site folders. Check the starting tag, filters, comparisons and Back in the site preview, live notes and an offline file. A passing run leaves the site clean.

## Walkthrough

Run the [automated checks](../README.md#development). Test the affected task on desktop and a narrow phone.

### First view

Look for the project, current tag and next action. At 320 CSS pixels, try a long project name and tags such as `v2026.12.15` and `v2026.12.16`. The last digit must stay visible. In a compact site preview, open the tag list to read the full project name. In the reader, check it above the notes.

Try an empty catalog, one release and lists of eight and nine. Check both ends of each list. With nine releases, search for a title, an original tag subject and a term with no matches.

Ask a reader to find the same older release in the eight- and nine-item lists. Watch how they start and whether they find the search box. With dates across two years, filter by year and then by title. Check the count, empty result and reset on reopening the site picker.

### Navigation and focus

- Use **Previous**, **Next**, Left and Right in the live viewer and notes reader. Stop at each end.
- In the list, try Up, Down, Home, End, Enter, Escape and Tab.
- In the search field, check that Left and Right move the caret.
- Try modified arrows and keys inside the preview. The release should stay the same.

Check contrast, zoom, reflow, reduced motion and screen-reader announcements against WCAG 2.2 AA.

### Loading and recovery

Switch during loading. Try **Cancel**, failure and **Retry**. The status names the requested tag. The check mark, `aria-current` and notes stay on the visible release until the replacement is ready. None appears if the first preview fails.

Cancel preserves the view and notes scroll position without adding a history entry. Try an unavailable tag and follow the recovery prompt.

### History

Choose two tags with visibly different content. Wait for the requested page or heading and compare it with the selected tag and URL. Test Back, Forward, reload, a copied link in a new tab and the host’s return link. Check which selections survive.

## Visual checks

Keep Home, Previous, the current tag, Next and the rightmost action or status in one row.\
Resize the site, notes reader and offline file through 320, 480, 600, 760, 850 and 900 CSS pixels in both directions.\
Check the controls just above and below each width. Compare their vertical centers and check for overlap.\
Try extra letter spacing, a short window and a long tag. Keep the final digits distinguishable.

Leave disabled controls in place. Name any return link after its destination. Put dates, descriptions and search in the list. Use a monospace font for versions and the body font for descriptions. Align dates and wrap long list entries.

Reserve the accent for selection and focus. Pair color with a visible check. Label desktop icons and give phone controls accessible names. The viewer’s preferred target size is 44 × 44 CSS pixels. Keep the preview still during changes.

## Preview checks

### Startup

Start the [source build](guide.md#from-source) with a trusted site and a notes-only project in a local terminal. Each command opens the printed URL once. Switching tags stays in the same tab.

- Try `--no-open`, redirected input or output, SSH, CI and a headless session. Open the printed URL manually.
- Simulate a browser launch failure. The printed URL should still work.
- Export notes. Check that the file appears and the browser stays closed.
- Start without tags or options. Check for a missing tags message and no browser launch.
- Start in a subfolder with a different local build. Check the tagged site and a clean working tree.

### Release selection

Open the live and offline views with and without a version link. Check that the link overrides [the starting tag](guide.md#start-at-a-tag). Without either, the highest numbered tag opens by default. Switch rapidly and check that only the last requested release opens.

Try a tag with an older site folder. Switch to an earlier site in a different folder and verify its content. Then try a missing tag. The error should appear before the viewer opens a browser or writes an export.

From an older release, activate the repository name with Enter. Try the logo with the pointer. The latest release opens in the same tab. Back returns to the older release. Activating the link twice adds no extra history entry.

Start with a clone containing only a tagged `index.html`. Check that the viewer supplies the picker, notes, tree and changes without adding files to the clone. Open the page directly and verify that it still works independently.

In a site preview, the list starts closed, closes on entry to the preview and leaves the return link accessible. For historical pages with their own controls, check that only the viewer picker changes the Git revision.

### Floating notes

Change a selection and expand **Notes & files** (**Details** on a phone). Check the panel’s tag against the page. The preview should keep its size and position.

Tab through both areas and scroll each. Use the panel arrow to uncover a preview control and activate it. At 320 CSS pixels, check the subject and reach the last control with the notes open.

- Switch releases, then try Back and Forward. The panel should stay open.
- Collapse with the minus button or Escape in the panel. Focus should return to the trigger.
- Reopen on the same release. Check the reading position, preview selection and history.
- Switch while the panel is collapsed. Notes for the new release should start at the top.

### File history

Repeat these checks with a site and with `--notes`. Include both `v0.0.1` and `v0.0.10` in a searchable list. Type the shorter tag and press Enter. Check the selected tag, date, commit and URL.

- Compare **Tree** with `git ls-tree -r --name-only TAG`. Toggle dotfiles and check the count.
- In **File Changes**, choose an older tag and compare with `git diff --no-renames --name-status BASE TAG`.
- Check a file that changed and then reverted. It should disappear from the comparison.
- Step past the chosen base. Confirm that **Previous release** takes over.
- Check the first snapshot, identical trees, an empty filter result and a renamed file.
- Filter two folders with `/images/ | /audio/`. Switch tags, go Back and check both file views.
- Delay a file request and change the comparison. Fail the next request, then retry it.
- Export with and without `--include-files`. Check the HTML for a unique hidden path.

### Changed revisions

[Check a remote](guide.md#refresh-a-changed-release) in a disposable clone. Return to the tab after each change.

1. Change just the remote branch. The tag should stay in place without a prompt.
2. Move the displayed tag. Check both commit IDs. Choose **Keep** to preserve the page and notes.
3. Move the tag again. Cancel a slow refresh and check that the current view stays in place.
4. Try **Refresh** in the site and notes reader. The new preview and notes should agree.
5. Change only the annotation. Check the tag object IDs and refresh the notes without reloading the site.

Check that local refs and files stayed unchanged. Separately, amend with [`--head`](guide.md#after-an-amend) open. **Refresh** should open the amended commit. Numbered tags and an offline export should stay fixed.

### Wikis and media

Run the default command in a [supported wiki](guide.md#preview-a-wiki). The latest view opens directly. Switch versions in the same tab and compare each catalog with its tagged documents, links and companion files.

- Load linked M4A and FLAC audio and WebVTT captions.
- Link a caption alone. Other files in its folder should remain unavailable.
- Remove a media object in a disposable clone. Check the filename in the error and the visible release.
- Restore the object and choose **Retry**. The requested revision should open.

Play captioned videos from Git and Git LFS. Seek forward and back. Switch clips on a site that remembers playback. Check the captions and each clip’s saved position.

Check that a single byte range returns HTTP 206 with the requested bytes. Compare a full download with the tagged file. Load many files at once and compare the responses. Distinguish missing files from failed requests in the network log.

## Documentation checks

Try both [installation options](../README.md#installation) in a fresh clone with numbered tags. Run the uvx command before installing the tool. Confirm both routes open the same release and leave the clone clean. Follow [usage](../README.md#usage) again without reinstalling. Try the missing tags fix in a disposable clone.

Read the rendered README and guides at desktop and phone widths.

- Compare Contents with the headings in order. Check links and anchors in the checkout and source archive.
- Verify the latest tag, download and any CI badge against their destinations.
- Switch to dark mode and back. Check the README phoenix and the preview tab icon.
- Keep the silver wings and red beams visible on the dark toolbar in both themes.
- Check the preview before Contents. Keep its proportions and limit its width to 600 pixels.
- Open the full-size image with a keyboard and a tap. Compare it with the [source build](guide.md#from-source).
- Check every table cell, including headers, for wrapping or horizontal scrolling.
- Keep bullets to one line on desktop. Check each command’s starting folder and expected result.
- Check the copyright year, owner link and rights statement separately from third-party terms.

Compare the guide with `release-viewer --help` from the source build, including short options. Run the [picker example](integration.md#add-a-picker) as written.

For the README image, follow [From source](guide.md#from-source) at 1080 × 658 CSS pixels in light mode.\
Select `v0.0.1` so the pictured commit stays the same when you save the screenshot.\
Compare the displayed ID with `git rev-parse --short=8 'v0.0.1^{commit}'` and check both titles and dates against Git.\
Check the visible notes against the tagged changelog. Capture the viewport at native size.\
Choose **Next** and verify `v0.0.2` against `git rev-parse --short=8 'v0.0.2^{commit}'`.\
Update the caption if the repository, viewing mode or selection changes.

## Verify offline reading

Disconnect from the network and open an export. Check the release list, notes and file tabs.
Confirm that the viewer makes no font requests. Preview a site with its own fonts and colors.
The tagged page should look the same when opened separately.

At phone width, choose **All releases**, filter the list and open a match.
Return to the list and check the filters, focus and scroll position. Press Escape to return to the notes.

Resize while editing a search. The field, query and caret should stay in place.\
Refresh a live list after it shrinks from nine releases to eight. Check that the hidden search no longer filters results.

## References

- [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html), [Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) and [Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/) and [Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)
- [WAI-ARIA Disclosure Navigation Example](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/)
- [WAI-ARIA Disclosure Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/) and [Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)
- [ISO 9241-115 on Navigation Design](https://www.iso.org/standard/80773.html)
- [ISO 9241-110 on Interaction Principles](https://www.iso.org/standard/75258.html)
- [ISO 9241-210 on Human-Centred Design](https://www.iso.org/standard/77520.html)
- [Nielsen’s Usability Heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/)
