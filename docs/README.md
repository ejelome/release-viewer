# Release Viewer documentation

Start with [installation](../README.md#installation) and [your first preview](../README.md#usage).

## Choose a guide

- [Use Release Viewer](guide.md) to open a tag, compare files, refresh a preview or save notes.
- [Connect a custom preview](integration.md) to serve an application on a separate port.
- [Review Release Viewer](review.md) to check behavior, accessibility and documentation.

## Verify a change

- Check commands and tags in [viewer.py](../release_viewer/viewer.py) and the server in [preview.py](../release_viewer/preview.py).
- Check the [picker](../release_viewer/picker.js) and [live preview](../release_viewer/live.js) with an unmodified project.
- Run the [viewer tests](../tests/test_viewer.py), [documentation tests](../tests/test_docs.py) and [browser check](../tests/browse.test.cjs).
- Test [exports](../tests/test_output.py) and [switching between site folders](../tests/recovery.test.cjs).

Update the guide for the task. Link to it from other pages. Keep dated changes in the [changelog](../CHANGELOG.md).
