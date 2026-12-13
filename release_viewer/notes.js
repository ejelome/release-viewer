'use strict';

// Keep repository text literal in both the offline reader and the preview panel.
function renderReleaseNotes(article, text, heading = 'h2') {
  article.replaceChildren();
  let item;
  for (const line of text.split('\n')) {
    if (item && /^\s+\S/.test(line)) {
      item.append(' ');
      appendText(item, line.trim());
      continue;
    }
    item = null;
    if (!line.trim()) continue;
    const bullet = /^[-*] /.test(line);
    const node = document.createElement(bullet ? 'li' : /^### +/.test(line) ? heading : 'p');
    appendText(node, line.replace(/^(?:[-*] |### +)/, ''));
    if (bullet && article.lastElementChild?.localName !== 'ul') article.append(document.createElement('ul'));
    (bullet ? article.lastElementChild : article).append(node);
    if (bullet) item = node;
  }
  if (!article.childElementCount) article.textContent = 'No release notes for this revision.';

  function appendText(node, text) {
    for (const [i, part] of text.split(/`([^`]+)`/).entries()) {
      if (i % 2) {
        const code = document.createElement('code');
        code.textContent = part;
        node.append(code);
      } else node.append(part);
    }
  }
}
