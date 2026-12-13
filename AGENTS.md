# Working on Release Viewer

Use these rules only in this checkout when project guidance is selected.

## Do

Keep the viewer local, read-only and focused on one repository. Keep all viewing, export and caching logic outside the project. Check a fresh clone without the viewer.

## Don’t

Never write viewer files or caches into a project under review.\
Preserve its branch, working files and historical pages.

## Check

Before planning, review the [preview checks](docs/review.md#preview-checks) and outstanding corrections.\
Run `python3 -B -m unittest discover -s tests` from the project root.

### Review and verification

For packaging changes, install the built wheel in a clean environment.\
Run it outside the checkout against a tagged site and a notes-only clone. Confirm both working trees stay clean.

For UI changes, consult the [accessibility references](docs/review.md#references).\
Run the [live walkthrough](docs/review.md#walkthrough) at desktop and phone widths after each revision.\
Check the native tag list, keyboard focus, browser history and recovery from a missing page.
Test the Notes button and confirm Escape returns focus to it.

## Documentation and GitHub About

Keep the README focused on the first run, expected result and one download path.\
List each guide once in [the documentation index](docs/README.md) and `MANIFEST.in`.\
Run the [documentation checks](docs/review.md#documentation-checks) as a new reader.\
At publication, check that the About sentence explains what people can do with the viewer on its own.

## Commit messages and changelog

Review the selected changes. Compare the last matching commit and changelog entry.\
Use a scoped subject with no final period, such as `docs(viewer): make the first run easier to find`.\
Omit version bookkeeping.

Leave a blank line after the subject and between groups.\
Use applicable categories in order — Added, Changed, Deprecated, Removed, Fixed, Security.\
Put bullets directly below headings such as `Added:`. End each bullet with a period.\
The 72-character limit includes the marker and space.

At publication, compare user-facing bullets verbatim under matching headings such as `### Added`.\
Keep implementation details in the commit and leave published entries intact.

- Link the first entry to its tag and later entries to comparisons with the preceding tag.
- Link the empty `[Unreleased]` section above the newest entry to the latest tag through `HEAD`.

## Releases

Compare the approved versions on `main` with the changelog and annotated tags. Keep published tags and assets fixed.\
Match the README download, examples, `release_viewer/viewer.py`, package metadata, changelog, tag and artifacts. Use a verified publication date or the version alone in each heading.

Give the annotated tag a one-sentence title of at most 64 characters and a short paragraph describing the benefit. End with file, insertion, deletion and commit counts for the change.\
Check the first three with `git diff --shortstat HEAD^ HEAD` and the last with `git rev-list --count HEAD^..HEAD`.

When publication is requested, build from the tagged tree.\
Use the product name and package version for the GitHub title, such as `Release Viewer 0.0.1`.\
Use the tag annotation for the notes. Attach the wheel, source distribution and `SHA256SUMS`.\
Verify the release, including the installed command and any difference between the tag and default branch.
