# Release Viewer

Preview a site or read release notes from local Git tags without switching branches.

[Install Release Viewer](#installation) · Version [`v0.0.1`](https://github.com/ejelome/release-viewer/tree/v0.0.1)

[<img src="docs/preview.png" width="600" style="max-width: 100%; height: auto" alt="Open the full-size screenshot of the release notes for a tagged trail guide">](docs/preview.png)

Choose a tag to read its notes without changing your working files.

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
| Notes | Read changes |
| Export | Save notes as HTML |

## Requirements

- Git and [uv](https://docs.astral.sh/uv/getting-started/installation/) (includes `uvx`)
- A local project with tags such as `v1.2.3`

<a name="install"></a>

## Installation

To try Release Viewer once, run this command in a trusted Git project.\
Site previews run the selected tag’s JavaScript. For an unfamiliar project, add `--notes` to the command.

```sh
uvx git+https://github.com/ejelome/release-viewer@v0.0.1
```

The highest numbered tag opens in your browser. Press `Control-C` to stop the viewer.

For regular use, install the `release-viewer` command from any folder.

```sh
uv tool install git+https://github.com/ejelome/release-viewer@v0.0.1
```

Both commands fetch the same GitHub tag. If needed, uv downloads Python for you.\
Several builds report `0.0.1`. [Check your installation](docs/guide.md#check-an-existing-installation) before switching.

<a name="run"></a>

## Usage

Start the viewer from any folder in a trusted project. Your project needs no viewer files or configuration.

```sh
release-viewer
```

The viewer opens your browser from a local interactive terminal. If the browser stays closed, open the printed URL.

The highest numbered tag opens first. You see the tagged site or the release notes.\
Choose a tag in the header to switch releases. Choose **Notes** to read changes below a site.

For notes alone, run `release-viewer --notes`. Press `Control-C` in the terminal to stop the viewer.

### No local numbered release tags

If `origin` has the [numbered tags](docs/guide.md#choose-a-preview) your clone is missing, fetch them from the project folder.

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

The viewer uses a native tag list and a collapsible notes panel.\
Use the [guide](docs/guide.md) to choose a site folder or export notes.

See the [changelog](CHANGELOG.md) for release notes.

## Support

Report problems in [GitHub Issues](https://github.com/ejelome/release-viewer/issues). Include your operating system, command, expected result and actual result.

## Contributing

Use the [documentation index](docs/README.md) to find the guide and checks for your change.

## Maintainer

[@ejelome](https://github.com/ejelome)

## License

Copyright &copy; 2026 [@ejelome](https://github.com/ejelome). All rights reserved.
