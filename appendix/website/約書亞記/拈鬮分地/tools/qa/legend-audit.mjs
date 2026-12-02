import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch } from './cdp-headless.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const out = resolve(root, 'tools/out/P5E');
const before = process.argv.find((arg) => arg.startsWith('--before='));
const url = pathToFileURL(before ? before.slice(9) : resolve(root, 'dist/index.html')).href;
const screenshots = process.argv.includes('--screenshots');
const viewports = [
  { id: 'desktop', width: 1440, height: 900, mobile: false },
  { id: 'phone', width: 390, height: 844, mobile: true },
  { id: 'landscape', width: 844, height: 390, mobile: true },
];

// Interpret geometry and CSS classes also present in the pre-change build.
function inspect(workbench, baseline) {
  const frame = document.querySelector(workbench ? '.jld-map-frame.is-interactive' : '.jld-map-frame:not(.is-interactive)');
  const svg = frame.querySelector('.jld-map-svg');
  const map = frame.getBoundingClientRect();
  const kinds = new Set();
  const unnamed = [];
  const unclassified = [];
  let points = 0;
  let opened = 0;
  const visible = (node) => {
    const r = node.getBoundingClientRect();
    if ((!r.width && !r.height) || r.right < map.left || r.left > map.right || r.bottom < map.top || r.top > map.bottom) return false;
    for (let el = node; el && el !== svg; el = el.parentElement) {
      if (el.style.display === 'none' || el.getAttribute('opacity') !== null && +el.getAttribute('opacity') <= 0 ||
        el.getAttribute('fill-opacity') === '0.00') return false;
    }
    return true;
  };
  const namedLabels = [...svg.querySelectorAll('.jld-map-label')].filter(visible);
  const hasNearbyName = (node) => {
    const r = node.getBoundingClientRect();
    return namedLabels.some((label) => {
      const b = label.getBoundingClientRect();
      const x = r.left + r.width / 2;
      const y = r.top + r.height / 2;
      return Math.hypot(Math.max(0, b.left - x, x - b.right), Math.max(0, b.top - y, y - b.bottom)) <= 19;
    });
  };
  const independent = [
    ['.jld-selected-ring', 'selected'],
    ['.jld-mention-ring', 'mentioned'],
    ['.jld-shiloh-glow', 'shiloh-glow'],
    ['.jld-surveyor', 'surveyor'],
    ['.jld-lot-pill-bg', 'lot'],
    ['.jld-boundary-gap-end', 'boundary-gap'],
    ['[fill*="url(#jld-hatch"]', 'unconquered-hatch'],
    ['[fill*="url(#jld-unconq-glow"]', 'unconquered-glow'],
    ['circle[fill*="url(#jld-halo-"]', 'settlement-halo'],
    ['.jld-mention-river-glow', 'river-mention'],
    ['.jld-river-line[stroke-dasharray]', 'valley'],
    ['.jld-river-line:not([stroke-dasharray]):not([stroke*="mention"]), .jld-water-silent', 'river'],
    ['.jld-water-poly', 'water'],
    ['[id^="layer-boundaries-"] path[stroke-dasharray="2 5"]', 'alternative-line'],
    ['[id^="layer-fills-halos-"] circle[stroke-dasharray="4 3"]', 'area-outline'],
  ];
  for (const [selector, kind] of independent) if ([...svg.querySelectorAll(selector)].some(visible)) kinds.add(kind);
  for (const line of svg.querySelectorAll('[data-tribe-boundary] > path:not(.jld-boundary-casing), .jld-seg-line')) {
    if (!visible(line)) continue;
    const dash = line.getAttribute('stroke-dasharray');
    kinds.add(dash === '2 6' ? 'boundary-gap' : dash === '3 4' ? 'kanah-side' : line.dataset.mapKind?.includes('boundary-estimate') ? 'boundary-estimate' : dash ? 'boundary-dashed' : 'boundary-solid');
  }
  if (frame.querySelector('.jld-edge-pill:not([hidden])')) kinds.add('edge');
  if (svg.querySelector('[id^="layer-interactive-"] .jld-ripple-ring')) kinds.add('linked');

  for (const node of svg.querySelectorAll('[data-map-kind]')) {
    if (visible(node)) node.dataset.mapKind.split(' ').forEach((kind) => kinds.add(kind));
  }
  const markerNodes = svg.querySelectorAll('[id^="layer-markers-"] > g, [id^="layer-surveyors-"] .jld-surveyor, .jld-surveyor');
  for (const node of markerNodes) {
    const body = node.querySelector('.jld-marker-body') ?? node;
    if (!visible(body)) continue;
    points++;
    let kind = '';
    if (node.matches('.jld-surveyor')) kind = 'surveyor';
    else if (/^\+\d+$/.test(node.querySelector('text')?.textContent ?? '')) kind = 'cluster';
    else if (!body.matches('.jld-marker-body')) kind = 'settlement-dot';
    else if (!node.matches('.jld-levite-marker')) {
      const children = [...body.children];
      const first = children[0];
      const last = children.at(-1);
      const dash = children.some((child) => child.getAttribute('stroke-dasharray') === '3 2.5');
      if (body.querySelector('[stroke*="jld-mtn-mark"]')) kind = 'mountain';
      else if (body.querySelector('line')) kind = 'shiloh';
      else if (children.length === 1 && dash) kind = 'alternative';
      else if (children.every((child) => child.tagName === 'circle') && !body.dataset.mapKind?.includes('refuge')) {
        kind = dash ? 'city-multi' : last?.getAttribute('fill')?.includes('jld-bg') ? 'city-area' : 'city-exact';
      } else if (baseline) {
        const color = (element) => element.getAttribute('stroke') ?? element.getAttribute('fill') ?? '';
        const action = (shape) => shape?.tagName === 'rect' ? '服苦'
          : shape?.tagName === 'circle' ? '同住'
          : shape?.getAttribute('d')?.split(' L').length === 3 ? '仍有存留' : '攻取';
        const shape = children.find((child) => /jld-(judges|unconq)/.test(color(child)));
        if (shape) kinds.add(`${color(shape).includes('judges') ? 'judges' : 'taken'}-${action(shape)}`);
        if (!shape && first?.tagName === 'path') kind = 'mountain';
      }
    }
    if (kind) kinds.add(kind);
    if (node.matches('.jld-levite-marker')) {
      const clanColors = { aaron: '亞倫子孫', kohath: '哥轄其餘的子孫', gershon: '革順', merari: '米拉利' };
      if (baseline) {
        const last = body.lastElementChild;
        const color = (last?.getAttribute('fill') ?? '') + (last?.getAttribute('stroke') ?? '');
        const clan = clanColors[color.match(/jld-clan-(\w+)/)?.[1]];
        if (clan) kinds.add(`clan-${clan}`);
      }
      if (body.querySelector('circle[r="12.5"], circle[r="13.5"]')) kinds.add('refuge');
    }
    if (!baseline && !(body.dataset.mapKind || node.dataset.mapKind)) unclassified.push(node.outerHTML.slice(0, 180));
    const name = node.dataset.pointName?.trim();
    const label = node.getAttribute('aria-label')?.trim();
    let described = Boolean(label && node.getAttribute('role') === 'button');
    if (!baseline && name && described && (node.matches('.is-static, .jld-surveyor') || !node.matches('.jld-marker-anchor'))) {
      node.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      const info = frame.querySelector('.jld-map-point-info:not([hidden])');
      described = info?.querySelector('strong')?.textContent === name && Boolean(info.querySelector('span')?.textContent.trim());
      if (described) opened++;
      frame.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    }
    if (!described && (!baseline || !hasNearbyName(node))) unnamed.push({ kind, name: name || null, transform: node.getAttribute('transform') });
  }

  const rows = [...frame.querySelectorAll('.jld-map-legend-body [data-legend-kind]')];
  const legend = Object.fromEntries(rows.map((node) => [node.dataset.legendKind, node.textContent.trim()]));
  if (baseline) {
    const text = frame.querySelector('.jld-map-legend-body').textContent;
    const copy = {
      'city-exact': '位置較確定', 'city-area': '大概在這一帶', 'city-multi': '可能有好幾說',
      shiloh: '示羅（會幕）', surveyor: '人停在哪裡只是示意', 'boundary-solid': '實線',
      'boundary-dashed': '虛線', 'boundary-gap': '斷開', 'settlement-halo': '光暈',
      'unconquered-hatch': '未得之地', refuge: '雙層圓環',
      'taken-同住': '當地人仍住', 'taken-服苦': '當地人做苦工',
      'taken-仍有存留': '還沒得到', 'taken-攻取': '打下來',
      'clan-亞倫子孫': '亞倫', 'clan-哥轄其餘的子孫': '哥轄', 'clan-革順': '革順', 'clan-米拉利': '米拉利',
    };
    for (const [kind, label] of Object.entries(copy)) if (text.includes(label)) legend[kind] = label;
  }
  return {
    kinds: [...kinds].sort(), legend, points, opened, unnamed, unclassified,
    missing: [...kinds].filter((kind) => !Object.hasOwn(legend, kind)).sort(),
    extra: Object.keys(legend).filter((kind) => !kinds.has(kind)).sort(),
    expanded: frame.querySelector('.jld-map-legend-toggle').getAttribute('aria-expanded') === 'true',
    activeScene: +document.querySelector('.jld-scene.is-active')?.dataset.scene,
  };
}

const animationFrames = 'new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(resolve))))';
const string = JSON.stringify;
const desktopScenes = [1, 7, 11, 17, 19, 20];
const phoneScenes = [11, 20];
const cases = [];
const tribeCoverage = [];
const geometry = JSON.parse(readFileSync(resolve(root, 'src/data/geometry-v1.json'), 'utf8'));
const cityGroups = JSON.parse(readFileSync(resolve(root, 'spec/lists/cities.yaml'), 'utf8')).groups;
const tribeNames = {
  benjamin: '便雅憫', simeon: '西緬', zebulun: '西布倫', issachar: '以薩迦',
  asher: '亞設', naphtali: '拿弗他利', dan: '但', reuben: '流便', gad: '迦得',
  'manasseh-east': '瑪拿西', judah: '猶大', ephraim: '以法蓮', 'manasseh-west': '瑪拿西',
};
const identityChecks = [];
for (const viewport of viewports) {
  const browser = await launch(viewport);
  try {
    const evaluate = (code) => browser.evaluate(code);
    async function settle() {
      await evaluate(animationFrames);
    }
    async function click(selector) {
      const found = await evaluate(`(() => { const node = document.querySelector(${string(selector)}); node?.click(); return Boolean(node); })()`);
      if (!found) throw new Error(`找不到 ${selector}`);
      await settle();
    }
    async function record(id, workbench, shot = false) {
      const result = await evaluate(`(${inspect})(${workbench}, ${Boolean(before)})`);
      cases.push({ viewport: viewport.id, id, ...result });
      if (shot && screenshots && !before) {
        const toggle = `${workbench ? '#workbench-section ' : '.jld-story-map-col '}.jld-map-legend-toggle`;
        if (viewport.id === 'phone') await browser.shot(resolve(out, `phone-${id}-collapsed.png`));
        if (!result.expanded) await click(toggle);
        await browser.shot(resolve(out, `${viewport.id}-${id}-expanded.png`));
        if (!result.expanded) await click(toggle);
      }
    }
    async function checkPoint(selector, name, description) {
      const p = await evaluate(`(() => {
        const node = document.querySelector(${string(selector)});
        const r = (node?.querySelector('.jld-marker-body') ?? node)?.getBoundingClientRect();
        return r && { x: r.left + r.width / 2, y: r.top + r.height / 2 };
      })()`);
      if (!p) throw new Error(`畫面找不到${name}`);
      if (viewport.mobile) {
        await browser.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [p] });
        await browser.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      } else {
        await browser.send('Input.dispatchMouseEvent', { type: 'mousePressed', ...p, button: 'left', clickCount: 1 });
        await browser.send('Input.dispatchMouseEvent', { type: 'mouseReleased', ...p, button: 'left', clickCount: 1 });
      }
      await settle();
      const shown = await evaluate("document.querySelector('.jld-map-point-info:not([hidden])')?.textContent");
      if (!shown?.includes(name) || !shown.includes(description)) throw new Error(`${name} 點開後的說明不符：${shown}`);
      identityChecks.push({ viewport: viewport.id, name, shown });
      if (screenshots && viewport.id === 'desktop') await browser.shot(resolve(out, 'desktop-scene-11-rimmon.png'));
    }
    await browser.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    await browser.send('Page.navigate', { url });
    await evaluate("new Promise(resolve => { const wait = () => document.querySelector('.jld-map-svg') && document.readyState === 'complete' ? resolve() : setTimeout(wait, 30); wait(); })");
    await evaluate('document.fonts.ready.then(() => true)');
    async function route(hash) {
      await evaluate(`location.hash = ${string(hash)}`);
      await settle();
    }
    for (let scene = 1; scene <= 21; scene++) {
      await route(`scene-${scene}`);
      const id = `scene-${String(scene).padStart(2, '0')}`;
      await record(id, false, viewport.id === 'desktop' && desktopScenes.includes(scene) || viewport.id === 'phone' && phoneScenes.includes(scene));
      if (cases.at(-1).activeScene !== scene) throw new Error(`未進入第 ${scene} 幕（${cases.at(-1).activeScene}）`);
      if (!before && scene === 11 && viewport.id === 'desktop') {
        const settlementDot = await evaluate(`Boolean(document.querySelector('[data-point-id="place-rimmon-simeon"]'))`);
        await checkPoint(settlementDot ? '[data-point-id="place-rimmon-simeon"]' : '[data-place-id="place-rimmon-simeon"]',
          '利門', settlementDot ? '城邑分布中的地點' : '大概在這一帶');
      }
      if (!before && scene === 11 && viewport.id === 'phone') {
        await checkPoint('.jld-story-map-col [data-place-id="place-sharuhen"]', '沙魯險', '可能有好幾說');
      }
    }

    async function select(label) {
      const found = await evaluate(`(() => {
        const input = document.querySelector('#jld-wb-search');
        input.value = ${string(label)};
        input.dispatchEvent(new Event('input', { bubbles: true }));
        const node = [...document.querySelectorAll('.jld-search-item')]
          .find((item) => item.querySelector('span')?.textContent.trim() === ${string(label)});
        node?.click();
        return Boolean(node);
      })()`);
      if (!found) throw new Error(`搜尋不到 ${label}`);
      await settle();
    }
    async function checkTribe(tribe, story) {
      const id = 'allot-' + tribe;
      const expected = [...new Set([
        ...(geometry.tribes[id].cityIds ?? []),
        ...(geometry.tribes[id].placeIds ?? []).filter(pid => geometry.places[pid]?.category === '城'),
        ...cityGroups.filter(group => group.tribeId === id).flatMap(group => group.cities.filter(city => city.kind !== 'landmark').map(city => city.placeId)),
      ])].filter(pid => {
        const place = geometry.places[pid];
        return place?.placed && place.lon !== null && place.lat !== null && !place.labelOnly &&
          !Object.values(geometry.natural).some(nat => nat.placeIds.includes(pid));
      });
      const frame = story ? '.jld-story-map-col' : '#workbench-section';
      const positions = await evaluate(`(() => {
        const map = document.querySelector(${string(frame)}).querySelector('.jld-map-svg');
        const onMap = [...map.querySelectorAll('[data-tribe-city-ids][role=button]')].flatMap(node => node.dataset.tribeCityIds.split(' '));
        const inList = ${story
          ? `[...document.querySelectorAll('.jld-scene-places [data-place-ref]')].map(node => node.dataset.placeRef)`
          : `[...document.querySelectorAll('#workbench-section .jld-card [data-place-ref]')].map(node => node.dataset.placeRef)`};
        return [...onMap, ...inList.filter(Boolean)];
      })()`);
      const missing = expected.filter(pid => !positions.includes(pid));
      tribeCoverage.push({ viewport: viewport.id, tribe: id, story, expected: expected.length, found: expected.length - missing.length, missing });
    }
    if (!before) {
      await route('scene-17');
      for (const tribe of Object.keys(tribeNames).slice(0, 7)) {
        const selector = `[data-story-tribe="allot-${tribe}"]`;
        const y = await evaluate('scrollY');
        await click(selector);
        if (Math.abs(y - await evaluate('scrollY')) > 1) throw new Error('點支派後頁面捲動');
        await checkTribe(tribe, true);
        await record('focus-' + tribe, false);
        if (screenshots && (viewport.id === 'desktop' && ['dan','issachar','naphtali'].includes(tribe) || viewport.id === 'phone' && tribe === 'dan')) {
          await evaluate(`window.scrollBy(0, document.querySelector(${string(selector)}).getBoundingClientRect().top - (innerWidth < 1024 ? innerHeight * .76 : 440))`);
          await settle();
          await browser.shot(resolve(out, `5F-${viewport.id}-scene-17-${tribe}.png`));
        }
      }
      for (const tribe of Object.keys(tribeNames)) {
        await route('allot-' + tribe);
        await checkTribe(tribe, false);
        if (screenshots && viewport.id === 'desktop' && tribe === 'simeon') await browser.shot(resolve(out, '5F-desktop-workbench-simeon.png'));
      }
    }
    for (const tab of ['split', 'live', 'taken']) {
      await browser.send('Page.navigate', { url: 'about:blank' });
      await browser.send('Page.navigate', { url: `${url}#tab-${tab}` });
      await evaluate("new Promise(resolve => { const wait = () => document.querySelector('.jld-map-svg') && document.readyState === 'complete' ? resolve() : setTimeout(wait, 30); wait(); })");
      await route(`tab-${tab}`);
      await evaluate("document.querySelector('#workbench-section').scrollIntoView({ behavior: 'instant', block: 'start' })");
      await settle();
      await record(tab, true, viewport.id === 'desktop');
      if (tab === 'split') {
        for (let i = 0; i < 6; i++) {
          await click(`.jld-step-pill:nth-child(${i + 1})`);
          await record(`split-step-${i + 1}`, true);
        }
        await select('以法蓮');
        await record('split-tribe', true);
        await route('seg-kanah-02');
        await record('split-boundary', true);
        await select('底璧');
        await record('split-alternative', true);
        await evaluate(`[...document.querySelectorAll('.jld-card input')].find((node) => node.parentElement.textContent.includes('另一說'))?.click()`);
        await settle();
        await record('split-alternative-hidden', true);
        await select('利門');
        await record('split-area', true);
      } else if (tab === 'live') {
        const clans = await evaluate("[...document.querySelectorAll('[data-clan]')].map((node) => node.dataset.clan)");
        if (clans.length !== 4) throw new Error('利未人的四組篩選未載入');
        for (const [index, clan] of clans.entries()) {
          const selector = `[data-clan=${string(clan)}]`;
          await click(selector);
          await record(`live-clan-${index + 1}`, true);
          await click(selector);
        }
        for (const mask of [1, 3, 2, 6, 7, 5, 4, 0]) {
          for (let i = 0; i < 3; i++) {
            const selector = `.jld-check-row label:nth-child(${i + 1}) input`;
            const checked = await evaluate(`document.querySelector(${string(selector)}).checked`);
            if (checked === Boolean(mask & (1 << i))) await click(selector);
          }
          await record(`live-switches-${mask}`, true);
        }
        await select('希伯崙');
        await record('live-refuge-selected', true);
      } else {
        await click('#jld-judges1-toggle');
        await record('taken-judges', true);
        await click('#jld-judges1-toggle');
        await select('基色');
        await record('taken-selected', true);
        await click('#jld-judges1-toggle');
        await record('taken-judges-selected', true);
        await select('比色');
        await record('taken-judges-place', true);
      }
    }
  } finally {
    await browser.close();
  }
}

const totals = Object.fromEntries(['missing', 'extra', 'unnamed', 'unclassified']
  .map((key) => [key, cases.reduce((count, screen) => count + screen[key].length, 0)]));
totals.cases = cases.length;
totals.points = cases.reduce((count, screen) => count + screen.points, 0);
totals.opened = cases.reduce((count, screen) => count + screen.opened, 0);
writeFileSync(resolve(out, before ? 'legend-before.json' : 'legend-after.json'), JSON.stringify({ totals, identityChecks, tribeCoverage, cases }, null, 2));
console.log(totals);
totals.tribeCityMissing = tribeCoverage.reduce((total, tribe) => total + tribe.missing.length, 0);
if (totals.tribeCityMissing) console.log(tribeCoverage.filter(tribe => tribe.missing.length));
if (!before && (totals.tribeCityMissing || totals.missing || totals.extra || totals.unnamed || totals.unclassified)) process.exitCode = 1;
