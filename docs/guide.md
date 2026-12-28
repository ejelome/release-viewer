# Use Release Viewer

Release Viewer reads one local Git repository at a time. You can preview a tag without checking it out.

## Choose a preview

A site preview runs the tagged JavaScript in your browser. For code you haven’t reviewed, use `--notes`.

Choose the command for your project.

- Detect the site in this clone with `release-viewer`.
- Open another clone with `release-viewer /path/to/project`.
- Preview the root with `release-viewer --preview .`.
- Choose a folder with `release-viewer --preview public`.
- Skip the site and its scripts with `release-viewer --notes`.
- Skip browser startup with `release-viewer --no-open`.
- Save notes to a new HTML file with `release-viewer --output FILE`.

Use `release-viewer --help` or `release-viewer -h` to see all options. Check the installed version with `release-viewer --version`.

In a local interactive terminal, the viewer opens your default browser once.
It skips this step with `--no-open`, redirected input or output, CI, SSH or a headless session.
If the browser stays closed, follow the URL in the terminal.

By default, the viewer looks for a committed `index.html` in the highest numbered tag. It checks the root, `public`, `dist`, `build` and `docs`.

- **One match** opens the site.
- **Several matches** require a folder name.
- **No match** opens a [supported wiki](#preview-a-wiki) or the release notes.

Use `--preview DIR` to select a folder relative to the repository root, even from a subfolder. Each revision runs on its own local port. Links that start with `/` resolve from the selected folder.

Preview only folders meant for web publication. The server skips hidden paths, symlinks and submodules. It never builds the project or starts a backend. Sites that depend on remote resources, form submissions or server routes may be incomplete. For a custom application, [connect a separate preview server](integration.md#serve-a-live-application).

You can seek in tagged audio and video. The site controls whether playback resumes when you return to a clip. Use the site’s download links for originals. For server-side conversion or resizing, run the project’s own server for that revision.

### Start at a tag

Run this command in the project folder. Replace `v1.2.3` with an exact local tag from `git tag --list`.

```sh
release-viewer --tag v1.2.3
```

The viewer detects the site in that tag and keeps the full list available.\
Automatic detection follows the site between folders as you switch. Use `--preview DIR` to keep one folder.

Combine `--tag` with `--notes` or `-o` to choose the opening notes. A link to another release takes precedence. With `--head`, the picker includes the current commit and opens the requested tag first.

### Preview a wiki

Run `release-viewer` from anywhere in the repository to open the wiki with its own controls. The viewer looks for `README.md`, `wiki/index.html` and `wiki/wiki.js` in the tag. The script must read `notes` and `assets` from `/catalog.json`.

The viewer creates the catalog in memory from the selected tag. It includes the README, Markdown under `docs/`, linked text files, WebVTT captions and media. Linking an image, audio file or video also includes media and captions in the same top-level folder. This lets a wiki load companion files such as masks. Linking a caption alone includes only that file.

## Switch releases

Use **Previous** and **Next** or select the current tag to open the list. With nine or more releases, search by tag, date or title.

Use **All years** to narrow a list that spans several years. The year follows each release’s displayed date.\
Search within the results. Reopening the site picker clears both filters. An exact search for `v0.0.1` excludes `v0.0.10`.

- **←** and **→** switch releases while the viewer or notes have focus. They stop at either end.
- **↑** and **↓** move through the open list. Press Enter to choose or Escape to dismiss.
- Select the **repository name or phoenix** to open the latest release.

The notes reader shows the list beside the notes on wide screens.\
On a phone, use the list icon (**All releases**) to return to your filtered results.\
Choose a release or use the close icon (**Return to notes**). Clear the search and choose **All years** to see every release.

On narrow screens the phoenix opens the latest release. Tap the tag between the arrows to see full names.\
The live viewer rereads local tags. An offline reader opens the latest release in the file.

The preview keeps its own keyboard controls. Use Back to revisit the previous release.

Use the viewer header to switch Git revisions. Historical pages keep their original controls. To revisit a revision, copy the browser address while the server is running. Site links use `?version=v0.0.2`. Notes links use `#v0.0.2`.

Press Control-C in the terminal to stop the server. A new session may use a different port.

## Inspect a release

Choose **Notes & files** to open a floating panel over the site. On a phone, use the document icon (**Details**).\
If the panel covers a control, use the arrow beside the minus button to move it to the other side.\
With `--notes`, the same views appear directly below the title.

Expand the short commit ID for the full ID, tag information and latest check. Use Left and Right on the tabs to switch views.

- **Release Notes** (**Notes** in a narrow panel) shows the tagged changelog entry or the tag message.
- **Tree** lists tracked paths. Select **Show dotfiles** to include hidden files and folders.
- **File Changes** (**Changes** in a narrow panel) groups added, modified and removed paths, including dotfiles.

In **File Changes**, use **Compare with** to choose an earlier tag. The viewer keeps that choice while it precedes the displayed release. Choose **Previous release** to follow the list again. The first snapshot lists every file as added. When included, `HEAD` follows the highest tag.

Only differences between the two snapshots appear. A file changed and then restored is absent. A mode change counts as a modification. A rename appears as a removal and an addition.

Filter either file view by part of a path. Use `/images/ | /audio/` to match either folder at the repository root. The viewer keeps the tab and filter as you switch releases. File lists cover the whole repository, even when you preview a subfolder. They show names only.

Scroll the panel and preview independently. To collapse the panel, use its minus button or press Escape inside it. Reopen it to resume reading. A new release starts at the top.

## Refresh a changed release

The viewer checks the displayed tag against local Git when you open it, return to the tab and once a minute while the tab is visible. The preview and notes stay in place until you choose a replacement.

To compare the displayed tag with a trusted remote instead, start the viewer with its name from `git remote`.

```sh
release-viewer --remote origin
```

When the tag changes, the viewer shows the current and proposed commit IDs. If only the annotation changes, it shows the tag object IDs.

- **Refresh** opens the revision shown in the notice. If the tag moves again, check the new IDs first.
- **Keep** dismisses that change in this tab. A different update brings the notice back.

The viewer downloads a missing revision into temporary storage only when you choose **Refresh**. Your clone stays unchanged. Reload the page to start from local Git again. Stopping the server clears the temporary files. Git LFS media must already be available locally.

### After an amend

Force-pushing a branch leaves its tags in place. To follow the current local commit even when the tag stays put, run this command in the clone where you amend.

```sh
release-viewer --head
```

The picker shows `HEAD` and its short commit ID alongside the numbered tags. After an amend, return to the tab and choose **Refresh** to see the new commit and its message. Draft files stay out of the preview. With both options, the viewer checks `HEAD` locally and numbered tags on the remote.

## Save notes offline

Choose a new file outside the checkout. Use `-o` as shorthand for `--output`.

```sh
release-viewer -o ~/releases.html
```

Open the file in a browser. It uses the releases saved at export time and never checks for updates. The command refuses to overwrite an existing file. Review the exported release text before sharing it.

Use `release-viewer --include-files -o ~/history.html` to [compare releases](#inspect-a-release) offline.\
The file includes all tracked paths, even hidden names, and numbers that identify matching files across releases.\
File contents and site previews stay out of the export.

## Find missing content

### No releases

Run `git tag --list 'v*'`. Use `vMAJOR.MINOR.PATCH` with an optional lowercase letter, as in `v1.2.3` or `v1.2.3a`. The viewer accepts annotated and lightweight tags that point to commits. It sorts numerically, so `v0.0.10` follows `v0.0.9`.

If `origin` has tags missing from your clone, [fetch the missing tags](../README.md#no-local-numbered-release-tags). Select the repository name in the live preview to reload the list. [Remote checks](#refresh-a-changed-release) compare the displayed tag only.

### Missing page or media

Check that the chosen folder contains `index.html` in the selected tag. A local build cannot fill a gap in an older release.

Choose **Read notes** to open that tag’s notes without running its scripts. Back returns to the previous site.\
Use **Cancel** to keep the current page or **Retry** to try again after restoring missing content.

For Git LFS media, install Git LFS and fetch the missing objects from a remote that has them. Replace `v0.0.2` with the tag named in the error.

```sh
git lfs fetch origin refs/tags/v0.0.2
```

Select **Retry**. The server checks object sizes before opening the site and verifies each file’s digest when serving it. The site handles errors in resources it requests after loading.

### Unexpected notes

The viewer reads the matching section of `CHANGELOG.md` at each tag’s commit.\
A heading such as `## [0.0.2] - 2026-12-14` starts the section.\
A title before the first `###` group can replace the tag subject in the list. The original subject remains searchable.

Notes support headings, bullets and plain text. Without a matching entry, the viewer uses the tag message. Lightweight tags use the commit’s date, subject and message.

## Installation options

Use [uvx for one run or uv for regular use](../README.md#installation). Both commands select the tag shown in the README. A uvx run can contact GitHub again. For offline use, install the command while connected, then run `release-viewer`.

### Check an existing installation

Run `uv tool list` to see which commands uv manages. If Release Viewer is listed but your shell cannot find it, run `uv tool update-shell` and open a new terminal.

Run `release-viewer --version`. Expect `release-viewer 0.0.2`.\
Open `release-viewer --notes` in a tagged project. The arrows and tag share one row with the phoenix.

If the picker appears on a second row, close the viewer. From any folder, refresh the uv installation.

```sh
uv tool install --reinstall git+https://github.com/ejelome/release-viewer@v0.0.2
```

Open the notes again and check the header. The version number can stay the same.

If you used pipx, confirm the installation with `pipx list`. To switch, close the viewer, run `pipx uninstall release-viewer` and follow the [uv installation steps](../README.md#installation). For other installations, remove the old command with the tool that installed it.

To change versions, replace the tag in the [install command](../README.md#installation) and add `--reinstall` after `uv tool install`. Check the version again.\
To remove Release Viewer, run `uv tool uninstall release-viewer`.

### Install a wheel

If you have a [verified wheel](#verify-a-download), open a terminal in its folder and run

```sh
uv tool install ./release_viewer-0.0.2-py3-none-any.whl
```

To replace an existing uv installation with that wheel, run

```sh
uv tool install --reinstall ./release_viewer-0.0.2-py3-none-any.whl
```

For a [dedicated environment](#dedicated-environment), repeat its pip install command with `--force-reinstall`. Check the version and help again.

### Dedicated environment

On macOS or Linux, open a terminal in the folder containing the [verified wheel](#verify-a-download).\
Choose an unused environment path. Check that `~/.local/bin` is on your `PATH`.

Install the viewer in its own environment and link the command.

```sh
python3 -m venv ~/.local/share/release-viewer/venv
~/.local/share/release-viewer/venv/bin/python -m pip install --no-index ./release_viewer-0.0.2-py3-none-any.whl
mkdir -p ~/.local/bin
ln -s ~/.local/share/release-viewer/venv/bin/release-viewer ~/.local/bin/release-viewer
release-viewer --version
```

The last command prints `release-viewer 0.0.2`. To update, repeat the pip command with a newer wheel.\
To uninstall, remove the link and the dedicated environment you created.

### From source

To reproduce the [README screenshot](../README.md), run this command from a Release Viewer clone with both tags.

```sh
python3 -B -m release_viewer --notes --tag v0.0.1
```

The reader opens the notes for `v0.0.1`. Choose **Next**, then **File Changes** to compare the two releases.

To preview a different project, replace the example path and run this command from the Release Viewer root.

```sh
python3 -m release_viewer /path/to/project
```

The terminal prints the preview URL. A local interactive session also opens the browser. To use the guide’s examples without installing, substitute `python3 -m release_viewer /path/to/project` for `release-viewer`. To install this checkout, run `uv tool install .` from the same directory.

### Verify a download

If you received both archives and `SHA256SUMS`, run this command in the folder containing all three files.

```sh
shasum -a 256 -c SHA256SUMS
```

Both archives should report `OK`. The original published 0.0.1 download and the tagged source differ.\
Use the [tagged installation](../README.md#installation) for the interface in this guide.
