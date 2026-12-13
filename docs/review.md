# Review Release Viewer

## Preview checks

Install the wheel in a clean environment. Run it from a tagged site and a notes-only clone.\
Check that the branch, refs, index and working files stay unchanged. Open the site independently afterward.

Try a site that moves from `docs` to the root, a missing page and a notes-only tag.\
Try absolute, relative and symlinked export paths inside the repository. All must fail without writing a file.

## Walkthrough

At 1280, 390 and 320 CSS pixels, inspect the first screen and verify the tag against the page.\
Try keyboard, pointer and touch. Check focus, contrast, reflow, Back, Forward, reload and a direct link.

Delay a switch, cancel it and retry. Check the visible page and selection. Open the missing tag’s notes.\
Compare the first and last tags. Reopen an exported file offline and check each selection.

## Browser check

With Node.js 20 or later, Playwright and Chromium available, run this from the repository root.

```sh
node --test tests/recovery.test.cjs
```

The test checks switching and recovery on desktop and phone. Set `CHROME_CHANNEL=chrome` for installed Chrome.

## Documentation checks

Run the README’s uvx command in a fresh clone. Install with uv and check that both commands open the same tag. Try a clone without tags and fetch them from a disposable origin.\
Check links, anchors, help options, version, notices and screenshot against the archive and installed command.

## References

Use [WCAG 2.2](https://www.w3.org/TR/WCAG22/) and the [keyboard guidance](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/).
