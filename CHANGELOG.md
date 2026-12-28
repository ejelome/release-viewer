# Release Viewer Changelog

## [Unreleased]

## [0.0.2]

### Added

- Start at a local tag with `--tag` and filter releases by year.
- Search by title, date or exact version in longer lists.
- Inspect commit IDs, tracked paths and changes since an earlier tag.
- Compare files offline with `--include-files` exports.
- Review local and remote changes before refreshing the preview.
- Follow the latest local commit with `--head`.
- Preview tagged wikis, seek in media and retry missing LFS files.
- Embed the picker in a host with its own preview controls.
- Move the notes panel to uncover controls in the site preview.

### Changed

- Read release notes beside a searchable list of versions.
- Use the repository name or phoenix to reopen the latest release.
- Match the README logo and site preview tab icon to the theme.
- Read notes and inspect files together in the offline reader.
- Show this repository’s actual release notes in the README preview.

### Fixed

- Keep release navigation on the same row as the desktop heading.
- Float Notes & files over the site without resizing the preview.
- Keep release navigation on one line in previews and saved notes.
- Keep the search field focused when resizing the notes reader.
- Keep the focused release in view when returning to the list.
- Keep valid filters and clear hidden searches after refreshing tags.
- Read the chosen repository even when Git points to another one.
- Report missing tags before starting an explicit site preview.

## [0.0.1]

### Added

- Preview a trusted tagged site without switching branches.
- Choose a release and read its notes below the page.
- Follow a site when its folder changes between tags.
- Open notes when a tag has no site and return with Back.
- Save an offline notes reader outside the project.

[Unreleased]: https://github.com/ejelome/release-viewer/compare/v0.0.2...HEAD
[0.0.2]: https://github.com/ejelome/release-viewer/compare/v0.0.1...v0.0.2
[0.0.1]: https://github.com/ejelome/release-viewer/tree/v0.0.1
