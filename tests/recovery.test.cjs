// Verify two historical site locations, a notes-only tag and an interrupted switch.
const assert = require('node:assert/strict');
const {execFileSync, spawn} = require('node:child_process');
const {mkdtempSync, mkdirSync, rmSync, writeFileSync} = require('node:fs');
const {tmpdir, devNull} = require('node:os');
const {join} = require('node:path');
const {createInterface} = require('node:readline');
const {test} = require('node:test');
const {chromium} = require('playwright');

test('keep the displayed revision until the requested page or notes open', async t => {
  const root = mkdtempSync(join(tmpdir(), 'release-site-'));
  t.after(() => rmSync(root, {recursive: true, force: true}));
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('GIT_')));
  Object.assign(env, {GIT_CONFIG_GLOBAL: devNull, GIT_CONFIG_NOSYSTEM: '1'});
  const git = (...args) => execFileSync('git', ['-C', root, '-c', 'user.name=Reader',
    '-c', 'user.email=reader@example.org', ...args], {env, encoding: 'utf8'});
  git('init', '-q', '--template=');
  for (const i of [1, 2, 3]) {
    writeFileSync(join(root, 'README.md'), 'Page ' + i);
    if (i === 2) mkdirSync(join(root, 'docs'));
    if (i === 3) git('rm', 'docs/index.html');
    if (i > 1) writeFileSync(join(root, i === 2 ? 'docs/index.html' : 'index.html'), '<h1>Page ' + i + '</h1>');
    git('add', '.');
    git('commit', '-qm', 'Revision ' + i);
    git('tag', '-a', 'v0.0.' + i, '-m', 'Revision ' + i, '-m', 'Notes ' + i);
  }
  const proc = spawn(process.env.PYTHON || 'python3', ['-B', '-m', 'release_viewer', root, '--no-open'],
    {cwd: join(__dirname, '..'), env, stdio: ['ignore', 'pipe', 'inherit']});
  t.after(() => proc.kill('SIGINT'));
  let url;
  for await (const line of createInterface({input: proc.stdout})) {
    if (line.startsWith('http:')) { url = line; break; }
  }
  assert.ok(url);
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL});
  t.after(() => browser.close());
  for (const width of [1280, 320]) {
    const page = await browser.newPage({viewport: {width, height: 640}});
    page.setDefaultTimeout(5000);
    const previous = () => page.getByRole('button', {name: /Previous/i}).click();
    const view = i => page.frameLocator('iframe:visible').getByText('Page ' + i).waitFor();
    await page.goto(url);
    await view(3);
    // A site without a background should retain the browser's white canvas.
    assert.equal(await page.locator('iframe:visible').evaluate(el =>
      getComputedStyle(el).backgroundColor), 'rgb(255, 255, 255)');
    // Loading and recovery actions must stay reachable over an open panel.
    await page.click('.notes-button');
    const first = page.url();
    let release;
    const delayed = new Promise(resolve => { release = resolve; });
    await page.route('**/*?tag=v0.0.2', async route => {
      await delayed;
      await route.continue().catch(() => {});
    }, {times: 1});
    await previous();
    await page.click('#cancel');
    release();
    assert.equal(page.url(), first);
    await view(3);
    assert.equal(await page.locator('#notes-title code').innerText(), 'v0.0.3');
    await previous();
    await view(2);
    const second = page.url();

    // The phoenix and project name share a link back to the latest tag.
    const latest = page.getByRole('link', {name: /latest local revision.*read-only/});
    await latest.locator('.phoenix').click();
    await view(3);
    assert.equal(page.url(), first);
    await page.goBack();
    await view(2);
    await latest.press('Enter');
    await view(3);
    await page.goBack();
    await view(2);
    assert.equal(page.url(), second);

    await previous();
    await page.click('#retry');
    await page.waitForSelector('#retry');
    assert.equal(page.url(), second);
    await view(2);
    assert.equal(await page.locator('#notes-title code').innerText(), 'v0.0.2');
    await page.getByText('Read notes', {exact: true}).click();
    await page.getByText('Notes 1', {exact: true}).waitFor();
    await page.reload();
    await page.getByText('Notes 1', {exact: true}).waitFor();
    await page.goBack();
    await view(2);
    await page.close();
  }
  assert.equal(git('status', '--porcelain', '--ignored'), '');
});
