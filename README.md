# <picture><source media="(prefers-color-scheme: dark)" srcset="release_viewer/phoenix-dark.svg"><img src="release_viewer/phoenix-light.svg" alt="" width="32" height="32"></picture> Release Viewer

Preview tagged sites, read release notes and compare files without switching Git branches.

[Install Release Viewer](#installation) · Version [`v0.0.2`](https://github.com/ejelome/release-viewer/tree/v0.0.2)

[<img src="docs/preview.png" width="600" style="max-width: 100%; height: auto" alt="Open the full-size view of both tags and the release notes for v0.0.1">](docs/preview.png)

The [notes reader](docs/guide.md#from-source) shows this repository’s first release. Choose **Next** to see what changed in `v0.0.2`.

## Contents

- [Stack](#stack)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Development](#development)
- [Status](#status)
- [Support](#support)
- [Contributing](#contributing)
- [Maintainer](#maintainer)
- [License](#license)

## Stack

- **Interface** — HTML, CSS and JavaScript
- **Local server** — Python
- **Release history** — Git

## Features

| Feature | Action |
| --- | --- |
| Preview | Switch tags |
| Search | Find a release |
| Export | Save notes as HTML |

## Requirements

- Git and [uv](https://docs.astral.sh/uv/getting-started/installation/) (includes `uvx`)
- A local project with tags such as `v1.2.3`

<a name="install"></a>

## Installation

To try Release Viewer once, run this command in a trusted Git project.\
Site previews run the selected tag’s JavaScript. For an unfamiliar project, add `--notes` to the command.

```sh
uvx git+https://github.com/ejelome/release-viewer@v0.0.2
```

The highest numbered tag opens in your browser. Press `Control-C` to stop the viewer.

For regular use, install the `release-viewer` command from any folder.

```sh
uv tool install git+https://github.com/ejelome/release-viewer@v0.0.2
```

Both commands fetch the same GitHub tag. If needed, uv downloads Python for you.\
If your shell can’t find the installed command or you already have a copy, [check your installation](docs/guide.md#check-an-existing-installation).

<a name="run"></a>

## Usage

Start the viewer from any folder in a trusted project. Your project needs no viewer files or configuration.

```sh
release-viewer
```

The viewer opens your browser from a local interactive terminal. If the browser stays closed, open the printed URL.

The highest numbered tag opens first. You see the tagged site, a [supported wiki](docs/guide.md#preview-a-wiki) or the release notes.

Choose a tag in the header to switch releases in the same tab. For notes alone, run `release-viewer --notes`.\
Press `Control-C` in the terminal to stop the viewer.

### No local numbered release tags

If `origin` has the [numbered tags](docs/guide.md#no-releases) your clone is missing, fetch them from the project folder.

```sh
git fetch origin --tags
```

Start the viewer again. The latest tag appears in the header.

## Development

Run the tests with Python 3.9 or later from the Release Viewer repository root. They use Git and the standard library.

```sh
python3 -B -m unittest discover -s tests
```

`OK` means the suite passed. Use the [browser check](docs/review.md#browser-check) and [walkthrough](docs/review.md#walkthrough) to test the interface.

## Status

You can [start at a tag](docs/guide.md#start-at-a-tag), filter by year and [compare files](docs/guide.md#inspect-a-release) across releases.

See the [changelog](CHANGELOG.md) for release notes.

## Support

Report problems in [GitHub Issues](https://github.com/ejelome/release-viewer/issues). Include your operating system, command, expected result and actual result.

## Contributing

Use the [documentation index](docs/README.md) to find the guide and checks for your change.

## Maintainer

[@ejelome](https://github.com/ejelome)

## License

Copyright &copy; 2026 [@ejelome](https://github.com/ejelome). All rights reserved.
