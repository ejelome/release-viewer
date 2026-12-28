// Optional browser walkthrough. The viewer itself needs no Node dependencies.
const assert = require('node:assert/strict');
const {execFileSync, spawn} = require('node:child_process');
const {mkdtempSync, rmSync, writeFileSync} = require('node:fs');
const {devNull, tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const {createInterface} = require('node:readline');
const {test} = require('node:test');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const cwd = resolve(__dirname, '..');
// The fixture must never inherit a caller's index, work tree or Git hooks.
const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => !name.startsWith('GIT_')));
env.GIT_CONFIG_GLOBAL = devNull;
env.GIT_CONFIG_NOSYSTEM = '1';
const python = process.env.PYTHON || 'python3';
const args = ['-B', '-m', 'release_viewer', '--no-open', '--tag', 'v0.0.10'];

async function serve(t, root, ...options) {
  const proc = spawn(python, [...args, root, ...options], {cwd, env, stdio: ['ignore', 'pipe', 'inherit']});
  t.after(() => proc.kill('SIGINT'));
  const lines = createInterface({input: proc.stdout});
  for await (const line of lines) {
    if (line.startsWith('http://127.0.0.1:')) return line;
  }
  throw Error('The preview closed before printing a URL.');
}

async function checkHeader(page) {
  for (const width of [1280, 901, 900, 851, 850, 761, 760, 600, 599, 480, 479, 390, 350, 349, 320, 280]) {
    await page.setViewportSize({width, height: 640});
    if (width === 320) {
      await page.locator('.pick').evaluate(button => { button.style.letterSpacing = '.12em'; });
    }
    const bar = await page.locator('header').evaluate(header => {
      const controls = [...header.querySelectorAll('a, button, #mode')]
        .filter(el => el.getClientRects().length && !el.closest('.choices'));
      const boxes = controls.map(el => el.getBoundingClientRect());
      const tag = header.querySelector('.pick strong');
      const center = b => b.top + b.height / 2;
      return {
        count: boxes.length,
        row: boxes.every(b => Math.abs(center(b) - center(boxes[0])) < 1),
        fits: boxes.every((b, i) => b.left >= 0 && b.right <= innerWidth &&
          b.width >= 24 && (!i || b.left >= boxes[i - 1].right)),
        fullTag: tag.scrollWidth <= tag.clientWidth + 1 &&
          tag.offsetHeight <= Math.ceil(parseFloat(getComputedStyle(tag).lineHeight))
      };
    });
    const context = page.url() + ' at ' + width + 'px';
    assert.ok(bar.count >= 5 && bar.row, 'one header row in ' + context);
    assert.ok(bar.fits && bar.fullTag, 'distinct targets and complete version in ' + context);
  }
}

test('find a release by year and compare two snapshots across the new year', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'viewer-'));
  t.after(() => rmSync(dir, {recursive: true, force: true}));
  const root = join(dir, 'river-valley-trail-guide-and-walking-maps');
  const gitEnv = {...env};
  const git = (...params) => execFileSync('git', ['-C', root, '-c', 'user.name=Reader',
    '-c', 'user.email=reader@example.org', ...params], {env: gitEnv, encoding: 'utf8'});
  execFileSync('git', ['init', '-q', '--template=', root], {env});
  for (let i = 1; i <= 11; i++) {
    const date = i <= 8 ? '2026-12-31T23:59:00+0100' : '2027-01-01T00:01:00+0100';
    gitEnv.GIT_COMMITTER_DATE = gitEnv.GIT_AUTHOR_DATE = date;
    writeFileSync(join(root, 'index.html'), '<h1>Route ' + i + '</h1>');
    writeFileSync(join(root, 'map.txt'), i === 9 ? 'detour' : 'open');
    git('add', '.');
    git('commit', '-qm', 'Route ' + i);
    git('tag', 'v0.0.' + i);
  }
  git('tag', 'v2026.12.16');

  const output = join(dir, 'history.html');
  execFileSync(python, [...args, root, '--include-files', '-o', output], {cwd, env});
  const site = await serve(t, root);
  const notes = await serve(t, root, '--notes');
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL});
  t.after(() => browser.close());

  for (const viewport of [{width: 1280, height: 800}, {width: 320, height: 568}]) {
    const page = await browser.newPage({viewport});
    page.setDefaultTimeout(5000);
    const active = name => page.locator('.pick').getByText(name, {exact: true}).waitFor();
    const report = text => page.locator('.file-tools [role=status]').getByText(text).waitFor();
    for (const url of [site, notes, pathToFileURL(output).href]) {
      await page.goto(url);
      await active('v0.0.10');
      if (viewport.width === 1280) {
        await page.locator('#releases > .step').last().click();
        await active('v0.0.11');
        await page.locator('#releases > .step').last().click();
        await active('v2026.12.16');
        if (url === site) await page.locator('.notes-button').waitFor();
        await checkHeader(page);
        await page.setViewportSize(viewport);
        await page.goto(url);
        await active('v0.0.10');
      }
      assert.equal(await page.evaluate(() => document.fonts.size), 0);
      assert.match(await page.locator('.pick strong').evaluate(el => getComputedStyle(el).fontFamily), /monospace/);
      if (url === site) {
        await page.frameLocator('iframe:visible').getByText('Route 10').waitFor();
        const frame = page.locator('iframe:visible');
        const before = await frame.boundingBox();
        await page.click('.notes-button');
        assert.deepEqual(await frame.boundingBox(), before, 'opening notes must not resize or move the site');
        const panel = page.locator('#release-notes');
        const start = await panel.boundingBox();
        const move = panel.getByRole('button', {name: /Move panel/});
        await move.press('Enter');
        const end = await panel.boundingBox();
        assert.ok(end.x + end.width <= start.x || end.y + end.height <= start.y,
          'moving the panel uncovers the part of the site behind it');
        await move.press('Escape');
        assert.equal(await page.locator('.notes-button').evaluate(el => el === document.activeElement), true);
        await page.click('.notes-button');
      }
      await page.getByRole('tab', {name: 'File Changes'}).click();
      const changed = page.locator('#release-changes li');
      await changed.getByText('map.txt', {exact: true}).waitFor();
      await page.getByLabel('Compare with').selectOption('v0.0.8');
      await report('Since v0.0.8');
      assert.deepEqual(await changed.allTextContents(), ['index.html']);
      await page.getByRole('button', {name: 'Next Release'}).click();
      await active('v0.0.11');
      await report('Since v0.0.8');

      await page.click('.pick');
      const year = page.getByLabel('Release year');
      await year.selectOption('2026');
      const search = page.getByRole('searchbox', {name: /Search releases/});
      await search.fill('Route');
      if (url !== site) {
        if (viewport.width === 1280) {
          await search.press('ArrowLeft');
          for (const width of [320, 1280]) {
            await page.setViewportSize({width, height: 640});
            await page.waitForFunction(w => (document.querySelector('#back').offsetWidth > 0) === (w === 320), width);
            assert.deepEqual(await search.evaluate(el =>
              [document.activeElement === el, el.value, el.selectionStart]), [true, 'Route', 4]);
          }
          await page.setViewportSize(viewport);
        }
        assert.ok(await page.locator('.tools .search-label').isVisible());
        await page.emulateMedia({colorScheme: 'dark'});
        assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), 'rgb(26, 26, 22)');
        assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector('header')).backgroundColor),
          'rgb(39, 40, 34)');
        await search.press('ArrowDown');
        assert.ok(await page.locator('.choices li button:focus').isVisible());
        await page.keyboard.press('ArrowUp');
        assert.equal(await search.evaluate(el => document.activeElement === el), true);
        await page.emulateMedia({colorScheme: 'light'});
      }
      assert.equal(await page.locator('.choices li:visible').count(), 8);
      await search.fill('v0.0.10');
      await page.getByText('No matching releases.').waitFor();
      await year.selectOption('');
      await search.fill('v0.0.1');
      await search.press('Enter');
      await active('v0.0.1');
      await report('Initial snapshot');
      if (url !== site) {
        const mobile = viewport.width === 320;
        if (mobile) await page.locator('#back').click();
        assert.equal(await search.inputValue(), 'v0.0.1');
        const row = page.locator('.choices [aria-current]');
        await row.waitFor();
        if (mobile) {
          assert.equal(await row.evaluate(el => document.activeElement === el), true);
          await page.keyboard.press('Escape');
          assert.equal(await page.locator('.sheet').isVisible(), true);
        }
      }
      await page.goBack();
      await report('Since v0.0.10');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      if (url === notes && viewport.width === 1280) {
        // A refresh can drop below the search threshold while the year still applies.
        await year.selectOption('2026');
        await page.route('**/releases.json', async route => {
          const response = await route.fetch();
          await route.fulfill({json: (await response.json()).slice(-8)});
        }, {times: 1});
        await page.locator('.latest').click();
        await page.locator('.filters input').waitFor({state: 'hidden'});
        assert.equal(await year.inputValue(), '2026');
        assert.deepEqual(await page.locator('.choices li:visible strong').allTextContents(),
          ['v0.0.8', 'v0.0.7', 'v0.0.6', 'v0.0.5']);
      }
      if (url !== site && viewport.width === 320) {
        await page.locator('#back').click();
        await search.fill('');
        const oldest = page.locator('.choices li button').last();
        await oldest.click();
        await active('v0.0.1');
        await page.locator('#back').click();
        assert.ok(await oldest.evaluate(el => {
          const rect = el.getBoundingClientRect();
          return el === document.activeElement && rect.top >= 0 && rect.bottom <= innerHeight;
        }), 'the focused release stays on screen when returning to the list');
      }
    }
    await page.close();
  }
  assert.equal(git('status', '--porcelain', '--ignored'), '');
});
