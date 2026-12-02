import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch } from './cdp-headless.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const out = resolve(root, process.argv.find(a => a.startsWith('--out='))?.slice(6) ?? 'tools/out/P5H');
mkdirSync(out, { recursive: true });
const url = pathToFileURL(resolve(root, 'dist/index.html')).href;
const places = JSON.parse(readFileSync(resolve(root, 'src/data/geometry-v1.json'), 'utf8')).places;
const scenePlaces = JSON.parse(readFileSync(resolve(root, 'spec/lists/scene-places.yaml'), 'utf8')).scenes;
const required = {
  1: ['place-shihor','place-lebo-hamath'], 2: ['place-medeba','place-mahanaim','place-arnon'],
  3: ['place-kadesh-barnea'], 4: ['place-edom','place-wilderness-of-zin','place-brook-of-egypt'],
  5: ['place-jericho','place-tappuah-ephraim'], 10: ['place-jericho','place-bethel','place-hinnom','place-jerusalem','place-en-rogel'],
  12: ['place-jokneam-stream'], 14: ['place-hosah','place-achzib-asher'], 19: ['place-jericho','place-jordan'],
};
const plan = new Map(readFileSync(resolve(root, 'tasks/scene-displayed-verses.txt'), 'utf8').split(/\r?\n/).flatMap(line => {
  const scene = +line.match(/scene-(\d+)/)?.[1];
  return scene ? [[scene, new Set(line.match(/書\d+:\d+/g))]] : [];
}));
const shots = new Set([1,2,4,6,8,9,10,11,13,16,17,19,20]);
const views = [
  { id: 'desktop', width: 1440, height: 900, mobile: false },
  { id: 'phone', width: 390, height: 844, mobile: true },
  { id: 'landscape', width: 844, height: 390, mobile: true },
];
const cases = [];
const adjacencies = [];
const adjacencyPairs = [
  ['allot-naphtali', 'allot-asher', 'x', 1],
  ['allot-zebulun', 'allot-issachar', 'x', -1],
  ['allot-ephraim', 'allot-manasseh-west', 'y', 1],
  ['allot-judah', 'allot-benjamin', 'y', 1],
];
function readMap(scene) {
  const map = document.querySelector(scene ? '.jld-story-map-col .jld-map-svg' : '#workbench-section .jld-map-svg');
  const frame = map.getBoundingClientRect();
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.left >= frame.left - .5 && r.right <= frame.right + .5 &&
      r.top >= frame.top - .5 && r.bottom <= frame.bottom + .5;
  };
  const links = scene ? [...document.querySelectorAll(`#scene-${String(scene).padStart(2,'0')} :is(.jld-verse-display,.jld-verse-more-item) [data-place-ref]`)]
    .map(link => link.dataset.placeRef) : [];
  const named = [];
  for (const label of map.querySelectorAll('[data-scripture-places]')) {
    const lblEl = label.querySelector('.jld-map-label, .jld-edge-dir-text');
    if (lblEl && visible(lblEl) && label.textContent.trim()) named.push(...label.dataset.scripturePlaces.split(' '));
  }
  const listNamed = scene
    ? [...document.querySelectorAll('.jld-scene-places [data-place-ref]')].map(btn => btn.dataset.placeRef).filter(Boolean)
    : [];
  const tribes = Object.fromEntries([...map.querySelectorAll('[data-lbl-id^="lbl-allot-"]')].flatMap(label => {
    const text = label.querySelector('.jld-map-label--tribe');
    if (!text || !visible(text)) return [];
    const d = text.getBoundingClientRect();
    return [[label.dataset.lblId.slice(4), { x: d.x + d.width / 2, y: d.y + d.height / 2 }]];
  }));
  return { links, named, listNamed, tribes, active: +document.querySelector('.jld-scene.is-active')?.dataset.scene };
}
for (const view of views) {
  const browser = await launch(view);
  try {
    await browser.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    await browser.send('Page.navigate', { url });
    await browser.evaluate("new Promise(resolve => { const poll = () => document.querySelector('.jld-map-svg') && document.readyState === 'complete' ? resolve() : setTimeout(poll, 30); poll(); })");
    await browser.evaluate('document.fonts.ready.then(() => true)');
    const settle = () => browser.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))))');
    for (let scene = 1; scene <= 21; scene++) {
      await browser.evaluate(`location.hash = 'scene-${scene}'`);
      await settle();
      const info = await browser.evaluate(`(${readMap})(${scene})`);
      if (info.active !== scene) throw new Error(`未進入第 ${scene} 幕`);
      const expected = [...new Set([
        ...scenePlaces[scene - 1].places.filter(p => plan.get(scene)?.has(p.firstRef)).map(p => p.placeId),
        ...info.links,
        ...(required[scene] ?? []),
      ])].filter(id => places[id]?.placed && places[id].lat !== null && places[id].lon !== null);
      const covered = new Set([...info.named, ...info.listNamed]);
      cases.push({ viewport: view.id, scene, expected, named: info.named, listNamed: info.listNamed, missing: expected.filter(id => !covered.has(id)) });
      if ([17, 21].includes(scene)) addAdjacencies(info, view.id, scene);
      if (scene === 17 && view.id !== 'desktop') {
        await browser.evaluate(`(() => {
          const el = document.getElementById('scene-17');
          if (!el) return;
          const r = el.getBoundingClientRect();
          const mapColH = document.querySelector('.jld-story-map-col')?.getBoundingClientRect().height || 300;
          window.scrollTo({ top: window.scrollY + r.top - (52 + mapColH) + r.height * 0.72, behavior: 'instant' });
        })()`);
        await new Promise(r => setTimeout(r, 380));
        await settle();
        const info2 = await browser.evaluate(`(${readMap})(17)`);
        addAdjacencies(info2, view.id, '17-stage2');
      }
    }
    await browser.evaluate("location.hash = 'tab-split'");
    await settle();
    addAdjacencies(await browser.evaluate(`(${readMap})(null)`), view.id, 'split');
    await browser.evaluate("location.hash = 'tab-taken'");
    await settle();
  } finally {
    await browser.close();
  }
}
function addAdjacencies(map, view, scene) {
  for (const [a, b, axis, sign] of adjacencyPairs) {
    const distance = (map.tribes[a]?.[axis] - map.tribes[b]?.[axis]) * sign;
    adjacencies.push({ view, scene, a, b, axis, distance: Number.isFinite(distance) ? distance : null, reversed: distance <= 0 });
  }
}
const totals = {
  screens: cases.length,
  expected: cases.reduce((sum, c) => sum + c.expected.length, 0),
  scriptureNamesMissing: cases.reduce((sum, c) => sum + c.missing.length, 0),
  adjacencyCompared: adjacencies.filter(a => a.distance !== null).length,
  adjacencyReversed: adjacencies.filter(a => a.reversed).length,
  adjacencyUnmeasuredPairs: adjacencyPairs.filter(([a, b]) => !adjacencies.some(check => check.a === a && check.b === b && check.distance !== null)).length,
};
writeFileSync(resolve(out, 'scene-scripture-audit.json'), JSON.stringify({ totals, cases, adjacencies }, null, 2) + '\n');
console.log(totals);
if (totals.scriptureNamesMissing || totals.adjacencyReversed || totals.adjacencyUnmeasuredPairs) process.exitCode = 1;
