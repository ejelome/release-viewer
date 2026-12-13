# Use Release Viewer

Run these commands from a trusted Git project. To use a different clone, run `release-viewer /path/to/project`.

## Choose a preview

- Run `release-viewer` to open the highest numbered tag.
- Run `release-viewer --preview public` to choose a folder relative to the project root.
- Run `release-viewer --preview .` for the root itself.
- Run `release-viewer --notes` to read notes without loading site scripts.
- Run `release-viewer --no-open` to print the address without launching a browser.
- Show options with `release-viewer --help` or `release-viewer -h`.
- Check the version with `release-viewer --version`.

Use tags such as `v1.2.3`. Both annotated and lightweight tags work. The viewer sorts the numbers in each tag.\
With automatic detection, each tag can serve `index.html` at the root or in `public`, `dist`, `build` or `docs`.

If the newest revision has no site, the viewer opens notes. If several folders qualify, use `--preview`.\
The server skips symlinks and hidden paths. It never runs a build or starts an application backend.

## Switch releases

Choose a release in the header or use **Previous** and **Next**. The project name opens the latest tag.\
The preview keeps its own keyboard controls. Use the arrow keys on the header buttons to step between tags.

Choose **Notes** to read the matching changelog section or tag message. Press Escape to close the panel.\
If a page fails, choose **Cancel** to keep the current page, **Retry** to try again or **Read notes** for that tag.

Back and Forward revisit earlier selections. A copied link works while the viewer runs.\
Press Control-C to stop the server. Restart to pick up newly fetched tags.

## Save notes offline

Run this command from the project directory. Choose a new file outside the repository.

```sh
release-viewer -o ../releases.html
```

Open the file in a browser. The reader contains a snapshot of the notes, without site pages or a file inventory.\
The long form is `release-viewer --output ../releases.html`. Existing files are protected.

## Install a local build

For a first run, [try uvx](../README.md#installation). It can contact GitHub each time. For offline use, install the command while connected.

If you already have a local wheel, run this command from its folder.

```sh
uv tool install ./release_viewer-0.0.1-py3-none-any.whl
```

Check that `release-viewer --version` prints `release-viewer 0.0.1`. Use a fresh environment for this build.\
The original release download has different contents under the same version. Use the [tagged source](../README.md#installation) to reproduce this interface.

## Check an existing installation

Run `uv tool list` to see which commands uv manages. If Release Viewer is listed but your shell cannot find it, run `uv tool update-shell` and open a new terminal.

Run `release-viewer --version` and `release-viewer --help` together. Several builds report `0.0.1`.

- The original GitHub release download supports refresh with `--head` and `--remote`.
- This build has a native tag list and a **Notes** button. Restart to pick up new tags.

Keep the original installation if you rely on refresh. Use a separate environment to try the tagged source.

To remove an installation managed by uv, run `uv tool uninstall release-viewer`.
