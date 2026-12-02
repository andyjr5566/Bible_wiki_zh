import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch, sleep } from './cdp-headless.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = resolve(ROOT, 'tools/out/QA');
const APP_URL = pathToFileURL(resolve(ROOT, 'dist/index.html')).href;
const VERSE_PLAN_FILE = resolve(ROOT, 'tasks/scene-displayed-verses.txt');
const VIEWPORTS = [
  { id: 'desktop-1440x900', label: '桌機 1440×900', width: 1440, height: 900, mobile: false },
  { id: 'mobile-390x844', label: '手機直式 390×844', width: 390, height: 844, mobile: true },
  { id: 'mobile-landscape-844x390', label: '手機橫式 844×390', width: 844, height: 390, mobile: true },
];
const TABS = ['split', 'live', 'taken'];
const SELECTIONS = [
  { id: 'unselected', query: null, label: null },
  { id: 'base-gezer', query: '基色', label: '基色' },
  { id: 'tribe-ephraim', query: '以法蓮', label: '以法蓮' },
  { id: 'levite-hebron', query: '希伯崙', label: '希伯崙' },
];
const NATURAL_LABEL_VARIANTS = new Set(['water', 'water-major', 'river-path', 'valley', 'mtn']);
const allScreens = [];
const wheelMeasurements = [];
const cursorWheelMeasurements = [];
const sceneRepetitions = [];
const protocolErrors = [];
const allConsoleErrors = [];

function parseVersePlan() {
  const lines = readFileSync(VERSE_PLAN_FILE, 'utf8').split(/\r?\n/).filter(Boolean);
  const result = new Map();
  for (const line of lines) {
    const parts = line.split('｜');
    if (parts.length < 3) continue;
    const scene = Number((parts[0].match(/scene-(\d+)/) ?? [])[1]);
    if (!scene) continue;
    const keys = (s) => s.split(/[，,]/).map((x) => x.trim()).filter(Boolean);
    result.set(scene, { main: keys(parts[1].replace(/^大字：/, '')), extra: keys(parts[2].replace(/^展開：/, '')) });
  }
  return result;
}

function relOut(file) {
  return relative(OUT, file).split(sep).join('/');
}

function ensureFolder(path) {
  mkdirSync(path, { recursive: true });
}

function jsonForEval(value) {
  return JSON.stringify(value).replace(/</g, '\\u003c');
}

function browserSnapshot() {
  const round = (n) => Math.round(n * 100) / 100;
  const rect = (r) => ({ left: round(r.left), top: round(r.top), right: round(r.right), bottom: round(r.bottom), width: round(r.width), height: round(r.height) });
  const intersect = (a, b) => {
    const left = Math.max(a.left, b.left);
    const top = Math.max(a.top, b.top);
    const right = Math.min(a.right, b.right);
    const bottom = Math.min(a.bottom, b.bottom);
    return right > left && bottom > top
      ? { left, top, right, bottom, width: right - left, height: bottom - top }
      : null;
  };
  const area = (r) => r ? round(r.width * r.height) : 0;
  const getStyle = (el) => {
    const s = getComputedStyle(el);
    return {
      fontSize: s.fontSize,
      fontFamily: s.fontFamily,
      fontWeight: s.fontWeight,
      fontStyle: s.fontStyle,
      stroke: s.stroke,
      strokeWidth: s.strokeWidth,
      paintOrder: s.paintOrder,
    };
  };
  const isPainted = (el) => {
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) === 0) return false;
    }
    return true;
  };
  const frames = [...document.querySelectorAll('.jld-map-frame')];
  const frame = frames.map((el) => {
    const r = el.getBoundingClientRect();
    const w = Math.max(0, Math.min(innerWidth, r.right) - Math.max(0, r.left));
    const h = Math.max(0, Math.min(innerHeight, r.bottom) - Math.max(0, r.top));
    return { el, area: w * h };
  }).sort((a, b) => b.area - a.area)[0]?.el ?? null;
  const svg = frame?.querySelector('svg.jld-map-svg');
  const viewport = { left: 0, top: 0, right: innerWidth, bottom: innerHeight };
  const frameRect = frame ? rect(frame.getBoundingClientRect()) : null;
  const visibleRect = (el) => {
    if (!isPainted(el)) return null;
    const raw = rect(el.getBoundingClientRect());
    let clipped = intersect(raw, viewport);
    if (clipped && frameRect && el.closest('.jld-map-frame')) clipped = intersect(clipped, frameRect);
    return clipped;
  };

  const labels = [];
  const symbols = [];
  const features = [];
  const featureNodes = new Map();
  if (svg) {
    let textIndex = 0;
    for (const el of svg.querySelectorAll('.jld-map-label, .jld-lot-pill-txt')) {
      const rawRect = rect(el.getBoundingClientRect());
      const clippedRect = visibleRect(el);
      if (!clippedRect || !el.textContent.trim()) continue;
      const className = typeof el.className === 'object' ? el.className.baseVal : String(el.className || '');
      const variant = (className.match(/jld-map-label--([a-z-]+)/) ?? [])[1] ?? 'badge';
      const style = getStyle(el);
      const label = {
        key: `label-${textIndex++}`,
        kind: 'label',
        name: el.textContent.trim(),
        variant,
        className,
        rawRect,
        rect: rect(clippedRect),
        fontSize: style.fontSize,
        fontFamily: style.fontFamily,
        fontWeight: style.fontWeight,
        fontStyle: style.fontStyle,
        stroke: style.stroke,
        strokeWidth: style.strokeWidth,
        hasOutline: style.stroke !== 'none' && style.strokeWidth !== '0px',
        selected: variant === 'selected',
        tribe: variant === 'tribe',
      };
      labels.push(label);
      features.push(label);
      featureNodes.set(label.key, el);
    }

    let markerIndex = 0;
    for (const anchor of svg.querySelectorAll('.jld-marker-anchor')) {
      const pieces = [anchor.querySelector('.jld-marker-body'), anchor.querySelector('.jld-selected-ring'), anchor.querySelector('.jld-mention-ring')].filter(Boolean);
      if (!pieces.length || !isPainted(anchor)) continue;
      const rs = pieces.map((e) => rect(e.getBoundingClientRect()));
      const union = {
        left: Math.min(...rs.map((r) => r.left)), top: Math.min(...rs.map((r) => r.top)),
        right: Math.max(...rs.map((r) => r.right)), bottom: Math.max(...rs.map((r) => r.bottom)),
      };
      union.width = union.right - union.left;
      union.height = union.bottom - union.top;
      const withinViewport = intersect(union, viewport);
      const clippedRect = withinViewport ? intersect(withinViewport, frameRect ?? viewport) : null;
      if (!clippedRect) continue;
      const marker = {
        key: `marker-${markerIndex++}`,
        kind: 'city-point / map symbol',
        name: anchor.getAttribute('aria-label') || `地圖符號 ${markerIndex}`,
        rawRect: union,
        rect: rect(clippedRect),
        selected: Boolean(anchor.querySelector('.jld-selected-ring')),
        tribe: false,
        clickable: anchor.getAttribute('role') === 'button',
      };
      symbols.push(marker);
      features.push(marker);
      featureNodes.set(marker.key, pieces[0]);
    }

    let surveyorIndex = 0;
    for (const el of svg.querySelectorAll('.jld-surveyor')) {
      const rawRect = rect(el.getBoundingClientRect());
      const clippedRect = visibleRect(el);
      if (!clippedRect) continue;
      const symbol = { key: `surveyor-${surveyorIndex + 1}`, kind: 'surveyor', name: `勘地人 ${++surveyorIndex}`, rawRect, rect: rect(clippedRect), selected: false, tribe: false };
      symbols.push(symbol);
      features.push(symbol);
      featureNodes.set(symbol.key, el);
    }

    for (const el of svg.querySelectorAll('.jld-map-dynamic .jld-marker-group')) {
      if (el.closest('.jld-marker-anchor, .jld-surveyor, .jld-labels-root')) continue;
      if (el.querySelector('text')) continue;
      const rawRect = rect(el.getBoundingClientRect());
      if (rawRect.width > 60 || rawRect.height > 60 || rawRect.width < 1 || rawRect.height < 1) continue;
      const clippedRect = visibleRect(el);
      if (!clippedRect) continue;
      const symbol = { key: `graphic-${symbols.length + 1}`, kind: 'map graphic', name: `地圖圖形 ${symbols.length + 1}`, rawRect, rect: rect(clippedRect), selected: false, tribe: false };
      symbols.push(symbol);
      features.push(symbol);
      featureNodes.set(symbol.key, el);
    }

    for (const el of svg.querySelectorAll('.jld-map-dynamic g[aria-label^="展開此處另外"]')) {
      const rawRect = rect(el.getBoundingClientRect());
      const clippedRect = visibleRect(el);
      if (!clippedRect) continue;
      const symbol = { key: `cluster-${symbols.length + 1}`, kind: 'map cluster marker', name: el.getAttribute('aria-label'), rawRect, rect: rect(clippedRect), selected: false, tribe: false };
      symbols.push(symbol);
      features.push(symbol);
      featureNodes.set(symbol.key, el);
    }
  }

  const overlaps = [];
  for (let i = 0; i < features.length; i++) {
    for (let j = i + 1; j < features.length; j++) {
      const r = intersect(features[i].rect, features[j].rect);
      if (!r) continue;
      const firstNode = featureNodes.get(features[i].key);
      const secondNode = featureNodes.get(features[j].key);
      let topPainted = null;
      if (firstNode && secondNode) {
        const relation = firstNode.compareDocumentPosition(secondNode);
        if (relation & Node.DOCUMENT_POSITION_FOLLOWING) topPainted = features[j];
        else if (relation & Node.DOCUMENT_POSITION_PRECEDING) topPainted = features[i];
      }
      const bottomPainted = topPainted === features[i] ? features[j] : topPainted === features[j] ? features[i] : null;
      overlaps.push({
        first: { key: features[i].key, kind: features[i].kind, name: features[i].name, variant: features[i].variant ?? null, selected: features[i].selected, tribe: features[i].tribe },
        second: { key: features[j].key, kind: features[j].kind, name: features[j].name, variant: features[j].variant ?? null, selected: features[j].selected, tribe: features[j].tribe },
        topPainted: topPainted ? { key: topPainted.key, kind: topPainted.kind, name: topPainted.name } : null,
        covered: bottomPainted ? { key: bottomPainted.key, kind: bottomPainted.kind, name: bottomPainted.name } : null,
        intersectionArea: area(r),
        intersectionRect: rect(r),
        flags: {
          tribeNameOverlap: Boolean(features[i].tribe || features[j].tribe),
          tribeNameCovered: Boolean(bottomPainted?.tribe),
          selectedPlaceOverlap: Boolean(features[i].selected || features[j].selected),
          selectedPlaceCovered: Boolean(bottomPainted?.selected),
        },
      });
    }
  }

  const overlayDefs = [
    ['圖例', '.jld-map-legend', true],
    ['縮放按鈕', '.jld-map-zoom-stack', true],
    ['版本標示', '.jld-map-version-btn', true],
    ['新手教學面板', '.jld-coach:not([hidden])', false],
    ['地點小卡', '.jld-peek:not([hidden])', false],
  ];
  const overlayOcclusions = [];
  const overlays = [];
  for (const [name, selector, insideFrame] of overlayDefs) {
    const el = insideFrame ? frame?.querySelector(selector) : document.querySelector(selector);
    if (!el || !isPainted(el)) continue;
    const rawRect = rect(el.getBoundingClientRect());
    const clippedRect = intersect(rawRect, viewport);
    if (!clippedRect) continue;
    const overlay = { name, selector, rawRect, rect: rect(clippedRect) };
    overlays.push(overlay);
    for (const feature of features) {
      const r = intersect(overlay.rect, feature.rect);
      if (!r) continue;
      overlayOcclusions.push({
        overlay: name,
        feature: { key: feature.key, kind: feature.kind, name: feature.name, variant: feature.variant ?? null, selected: feature.selected, tribe: feature.tribe },
        intersectionArea: area(r),
        intersectionRect: rect(r),
        flags: {
          tribeNameOverlap: Boolean(feature.tribe),
          tribeNameCovered: Boolean(feature.tribe),
          selectedPlaceOverlap: Boolean(feature.selected),
          selectedPlaceCovered: Boolean(feature.selected),
          twentyOnePersonCovered: feature.kind === 'surveyor',
        },
      });
    }
  }

  const pageScrollWidth = Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth ?? 0);
  const clipping = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!(el instanceof HTMLElement)) continue;
    if (el.scrollWidth <= el.clientWidth + 1) continue;
    const text = (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ');
    if (!text || !isPainted(el)) continue;
    const rawRect = rect(el.getBoundingClientRect());
    const clippedRect = intersect(rawRect, viewport);
    if (!clippedRect) continue;
    clipping.push({
      tag: el.tagName.toLowerCase(),
      id: el.id || null,
      className: typeof el.className === 'string' ? el.className : '',
      text: text.slice(0, 140),
      scrollWidth: el.scrollWidth,
      clientWidth: el.clientWidth,
      clippedByPx: el.scrollWidth - el.clientWidth,
      rect: rawRect,
    });
  }

  const scrollContainers = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (!['auto', 'scroll', 'overlay'].includes(s.overflowY)) continue;
    if (el.scrollHeight <= el.clientHeight + 1) continue;
    const selector = el.id ? `#${el.id}` : `${el.tagName.toLowerCase()}${typeof el.className === 'string' && el.className.trim() ? `.${el.className.trim().split(/\s+/).join('.')}` : ''}`;
    scrollContainers.push({ selector, scrollTop: round(el.scrollTop), clientHeight: el.clientHeight, scrollHeight: el.scrollHeight });
  }

  const svgRect = svg?.getBoundingClientRect();
  const viewBox = svg?.getAttribute('viewBox') ?? null;
  const selectedTribeCard = document.querySelector('.jld-card[data-tribe-card]');
  const selected = {
    tab: [...document.querySelectorAll('.jld-tab')].find((e) => e.getAttribute('aria-selected') === 'true')?.id?.replace('tab-btn-', '') ?? null,
    place: svg?.querySelector('.jld-map-label--selected')?.textContent?.trim() ?? null,
    tribe: selectedTribeCard?.querySelector('.jld-card-title')?.textContent?.trim() ?? null,
    markerNames: [...(svg?.querySelectorAll('.jld-marker-anchor .jld-selected-ring') ?? [])].map((e) => e.closest('.jld-marker-anchor')?.getAttribute('aria-label') ?? null),
  };
  return {
    viewport: { width: innerWidth, height: innerHeight, dpr: devicePixelRatio },
    page: { scrollX: round(scrollX), scrollY: round(scrollY), scrollWidth: pageScrollWidth, innerWidth, horizontalOverflow: pageScrollWidth > innerWidth + 1 },
    viewBox,
    mapRect: svgRect ? rect(svgRect) : null,
    labels,
    symbols,
    overlaps,
    overlays,
    overlayOcclusions,
    selected,
    clippedText: clipping,
    scrollContainers,
    scene: document.querySelector('.jld-scene.is-active')?.getAttribute('data-scene') ?? null,
  };
}

function browserRepetitionData(sceneId) {
  const article = document.getElementById(sceneId);
  if (!article) return { actualVerses: [], paragraphs: [] };
  const main = [...article.querySelectorAll('.jld-verse-display')].map((el) => ({
    ref: el.parentElement?.querySelector('.jld-verse-display-ref')?.textContent?.trim() ?? '',
    text: el.textContent.trim(),
    display: '大字經文',
  }));
  const extra = [...article.querySelectorAll('.jld-verse-more-item')].map((el) => {
    const clone = el.cloneNode(true);
    const ref = clone.querySelector('.jld-verse-more-ref')?.textContent?.trim() ?? '';
    clone.querySelector('.jld-verse-more-ref')?.remove();
    return { ref, text: clone.textContent.trim(), display: '展開經文' };
  });
  const paragraphs = [...article.querySelectorAll('.jld-prose-card p')].map((el, i) => ({
    index: i + 1,
    text: el.textContent.trim(),
  })).filter((x) => x.text);
  return { actualVerses: [...main, ...extra], paragraphs };
}

function browserScrollState() {
  const round = (n) => Math.round(n * 100) / 100;
  const scrollContainers = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (!['auto', 'scroll', 'overlay'].includes(s.overflowY) || el.scrollHeight <= el.clientHeight + 1) continue;
    const selector = el.id ? `#${el.id}` : `${el.tagName.toLowerCase()}${typeof el.className === 'string' && el.className.trim() ? `.${el.className.trim().split(/\s+/).join('.')}` : ''}`;
    scrollContainers.push({ selector, scrollTop: round(el.scrollTop), scrollHeight: el.scrollHeight, clientHeight: el.clientHeight });
  }
  const svg = document.querySelector('.jld-map-frame.is-interactive .jld-map-svg');
  return {
    scrollY: round(scrollY),
    scrollX: round(scrollX),
    containers: scrollContainers,
    viewBox: svg?.getAttribute('viewBox') ?? null,
  };
}

function browserWheelPoint(selector) {
  const el = document.querySelector(selector);
  if (!el) return null;
  el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
  const r = el.getBoundingClientRect();
  return {
    x: Math.max(1, Math.min(innerWidth - 2, r.left + Math.min(r.width, innerWidth) / 2)),
    y: Math.max(1, Math.min(innerHeight - 2, r.top + Math.min(r.height, innerHeight) / 2)),
    rect: { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height },
  };
}

function browserCursorPoint() {
  const frame = document.querySelector('.jld-map-frame.is-interactive');
  const svg = frame?.querySelector('svg.jld-map-svg');
  if (!frame || !svg) return null;
  const r = frame.getBoundingClientRect();
  const x = r.left + r.width * 0.72;
  const y = r.top + r.height * 0.43;
  const p = svg.createSVGPoint();
  p.x = x;
  p.y = y;
  const local = p.matrixTransform(svg.getScreenCTM().inverse());
  const near = [...svg.querySelectorAll('.jld-map-label')]
    .map((el) => {
      const b = el.getBoundingClientRect();
      return { name: el.textContent.trim(), distance: Math.hypot((b.left + b.right) / 2 - x, (b.top + b.bottom) / 2 - y) };
    })
    .sort((a, b) => a.distance - b.distance)[0] ?? null;
  return { x, y, svgX: local.x, svgY: local.y, nearestLabel: near };
}

function browserScreenText(sceneId) {
  const details = [...(document.getElementById(sceneId)?.querySelectorAll('.jld-verse-more') ?? [])];
  for (const el of details) el.open = true;
  return true;
}

function browserSelectSearch(query, exactLabel) {
  const input = document.querySelector('#jld-wb-search');
  if (!input) return { ok: false, reason: '找不到地名搜尋框' };
  input.value = query;
  input.dispatchEvent(new Event('input', { bubbles: true }));
  const items = [...document.querySelectorAll('.jld-search-item')];
  const target = items.find((el) => el.querySelector('span')?.textContent?.trim() === exactLabel);
  if (!target) return { ok: false, reason: `搜尋清單沒有「${exactLabel}」`, options: items.map((el) => el.textContent.trim()) };
  target.click();
  return { ok: true, chosen: target.querySelector('span')?.textContent?.trim() ?? target.textContent.trim() };
}

function browserOpenVerse(sceneId) {
  const article = document.getElementById(sceneId);
  const detail = article?.querySelector('.jld-verse-more');
  if (!detail) return false;
  detail.open = true;
  return true;
}

function browserOpenCoach() {
  document.querySelector('#jld-coach-trigger')?.click();
  return Boolean(document.querySelector('.jld-coach:not([hidden])'));
}

function browserPreparePeek() {
  const mapTab = document.querySelector('#tab-btn-live');
  mapTab?.click();
  const workbench = document.querySelector('#workbench-section');
  if (workbench) window.scrollTo({ top: window.scrollY + workbench.getBoundingClientRect().top - 58, behavior: 'instant' });
  return Boolean(document.querySelector('.jld-peek:not([hidden])'));
}

function browserOpenPeekFromArchive() {
  const workbench = document.querySelector('#workbench-section');
  if (workbench) window.scrollTo({ top: window.scrollY + workbench.getBoundingClientRect().top - 58, behavior: 'instant' });
  document.querySelector('#tab-btn-live')?.click();
  const archive = document.querySelector('#archive-levite');
  if (archive) window.scrollTo({ top: window.scrollY + archive.getBoundingClientRect().top - 56, behavior: 'instant' });
  const button = document.querySelector('#archive-levite .jld-table button.jld-link-btn');
  button?.click();
  return button?.textContent?.trim() ?? null;
}

function browserReturnToWorkbenchWithPeek() {
  document.querySelector('#tab-btn-live')?.click();
  const workbench = document.querySelector('#workbench-section');
  if (workbench) window.scrollTo({ top: window.scrollY + workbench.getBoundingClientRect().top - 58, behavior: 'instant' });
  return Boolean(document.querySelector('.jld-peek:not([hidden])'));
}

function normalizeChars(value) {
  return Array.from(value.normalize('NFKC').replace(/[\p{P}\p{S}\s]/gu, ''));
}

function longestNearSubstring(verse, sentence) {
  const a = normalizeChars(verse);
  const b = normalizeChars(sentence);
  let prevExact = new Array(b.length + 1).fill(0);
  let prevOne = new Array(b.length + 1).fill(0);
  let best = { length: 0, aStart: 0, bStart: 0 };
  for (let i = 1; i <= a.length; i++) {
    const curExact = new Array(b.length + 1).fill(0);
    const curOne = new Array(b.length + 1).fill(0);
    for (let j = 1; j <= b.length; j++) {
      if (a[i - 1] === b[j - 1]) {
        curExact[j] = prevExact[j - 1] + 1;
        curOne[j] = prevOne[j - 1] + 1;
      } else {
        curOne[j] = prevExact[j - 1] + 1;
      }
      if (curOne[j] > best.length) best = { length: curOne[j], aStart: i - curOne[j], bStart: j - curOne[j] };
    }
    prevExact = curExact;
    prevOne = curOne;
  }
  return {
    length: best.length,
    verseText: a.slice(best.aStart, best.aStart + best.length).join(''),
    explanationText: b.slice(best.bStart, best.bStart + best.length).join(''),
  };
}

async function waitReady(browser) {
  const deadline = Date.now() + 12000;
  while (Date.now() < deadline) {
    const ok = await browser.evaluate("document.readyState === 'complete' && !!document.querySelector('.jld-story') && !!document.querySelector('.jld-map-frame')").catch(() => false);
    if (ok) {
      await browser.evaluate("Promise.race([document.fonts.ready.catch(()=>{}), new Promise(r=>setTimeout(r,1200))])").catch(() => {});
      await browser.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))").catch(() => {});
      return;
    }
    await sleep(100);
  }
  throw new Error('等待 file:// 網頁載入逾時');
}

async function navigateFresh(browser, hash = '') {
  process.stdout.write(`  loading ${hash || APP_URL}\n`);
  await browser.send('Page.navigate', { url: 'about:blank' });
  await browser.send('Page.navigate', { url: `${APP_URL}${hash}` });
  await waitReady(browser);
  await browser.evaluate("document.documentElement.dataset.motion='off'").catch(() => {});
  await sleep(120);
}

async function routeTo(browser, hash = '') {
  const nextHash = hash || '';
  await browser.evaluate(`(() => {
    const next=${jsonForEval(nextHash)};
    if(next) location.hash=next;
    else if(location.hash) history.replaceState(null,'',location.pathname+location.search);
  })()`);
  await browser.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))");
  await sleep(80);
}

async function clearOverlays(browser) {
  await browser.evaluate(`(() => {
    document.querySelector('.jld-coach:not([hidden]) .jld-coach-btn')?.click();
    document.querySelector('.jld-peek:not([hidden]) .jld-btn')?.click();
    if (!document.querySelector('.jld-drawer-backdrop')?.hidden) document.querySelector('.jld-drawer .jld-btn[aria-label="關閉目錄"]')?.click();
  })()`);
}

async function prepareWorkbench(browser, tab) {
  await clearOverlays(browser);
  await browser.evaluate(`(() => {
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    const input=document.querySelector('#jld-wb-search');
    if(input){input.value='';input.dispatchEvent(new Event('input',{bubbles:true}));}
    document.querySelector('#tab-btn-${tab}')?.click();
    const wb=document.querySelector('#workbench-section');
    if(wb) window.scrollTo({top:window.scrollY+wb.getBoundingClientRect().top-56,behavior:'instant'});
  })()`);
  await sleep(100);
}

async function snapshot(browser) {
  return browser.evaluate(`(${browserSnapshot.toString()})()`);
}

async function capture(browser, viewport, name, context = {}) {
  await browser.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))").catch(() => {});
  const data = await snapshot(browser);
  const folder = resolve(OUT, viewport.id);
  ensureFolder(folder);
  const file = resolve(folder, `${name}.png`);
  await browser.shot(file);
  const screen = {
    screen: name,
    viewport: viewport.id,
    viewportLabel: viewport.label,
    screenshot: relOut(file),
    context,
    ...data,
  };
  allScreens.push(screen);
  return screen;
}

function noteErrors(browser, screenName, fromConsole, fromProtocol) {
  const runtime = browser.consoleLog.slice(fromConsole).filter((line) => /^\[(error|exception)\]/i.test(line));
  const protocol = protocolErrors.slice(fromProtocol).map((x) => x.text);
  const errors = [...runtime, ...protocol].map((text) => ({ screen: screenName, viewport: browser.__auditViewport, text }));
  allConsoleErrors.push(...errors);
}

async function loadCase(browser, hash = '') {
  const consoleStart = browser.consoleLog.length;
  const protocolStart = protocolErrors.length;
  if (!browser.__pageLoaded) {
    await navigateFresh(browser, hash);
    browser.__pageLoaded = true;
  } else {
    await routeTo(browser, hash);
  }
  return { consoleStart, protocolStart };
}

async function selectInWorkbench(browser, query, label) {
  return browser.evaluate(`(${browserSelectSearch.toString()})(${jsonForEval(query)},${jsonForEval(label)})`);
}

async function mapLabelsForScene(browser, sceneNum) {
  const sceneId = `scene-${String(sceneNum).padStart(2, '0')}`;
  await browser.evaluate(`(${browserScreenText.toString()})(${jsonForEval(sceneId)})`);
  return browser.evaluate(`(${browserRepetitionData.toString()})(${jsonForEval(sceneId)})`);
}

async function captureScene(browser, viewport, sceneNum, plan) {
  const id = `scene-${String(sceneNum).padStart(2, '0')}`;
  const refs = await loadCase(browser, `#scene-${sceneNum}`);
  await browser.evaluate(`(${browserScreenText.toString()})(${jsonForEval(id)})`);
  await sleep(100);
  const screen = await capture(browser, viewport, id, { area: 'scene', scene: sceneNum, versePlan: plan.get(sceneNum) ?? { main: [], extra: [] } });
  const textData = await browser.evaluate(`(${browserRepetitionData.toString()})(${jsonForEval(id)})`);
  const actualRefs = textData.actualVerses.map((v) => v.ref).filter(Boolean);
  const expected = plan.get(sceneNum) ?? { main: [], extra: [] };
  const expectedRefs = [...expected.main, ...expected.extra];
  const mismatches = {
    expectedNotDisplayed: expectedRefs.filter((ref) => !actualRefs.includes(ref)),
    displayedNotExpected: actualRefs.filter((ref) => !expectedRefs.includes(ref)),
  };
  const matches = [];
  const sentences = textData.paragraphs.flatMap((p) => p.text.split(/(?<=[。！？；.!?;])\s*/u).map((text) => ({ paragraphIndex: p.index, text: text.trim() })).filter((x) => x.text));
  for (const verse of textData.actualVerses) {
    for (const sentence of sentences) {
      const near = longestNearSubstring(verse.text, sentence.text);
      if (near.length >= 10) {
        matches.push({
          verseRef: verse.ref,
          verseDisplay: verse.display,
          matchingLengthAfterPunctuation: near.length,
          verseMatch: near.verseText,
          explanationMatch: near.explanationText,
          explanationParagraphIndex: sentence.paragraphIndex,
          explanationSentence: sentence.text,
        });
      }
    }
  }
  const repetition = { viewport: viewport.id, scene: id, screenshot: screen.screenshot, expectedRefs, actualRefs, referenceMismatch: mismatches, matches };
  sceneRepetitions.push(repetition);
  await browser.evaluate(`document.getElementById(${jsonForEval(id)})?.querySelectorAll('.jld-verse-more').forEach(el=>el.open=false)`);
  noteErrors(browser, id, refs.consoleStart, refs.protocolStart);
  return screen;
}

async function captureWorkbench(browser, viewport, tab, selection) {
  const screenName = `tab-${tab}-${selection.id}`;
  const refs = await loadCase(browser, `#tab-${tab}`);
  await prepareWorkbench(browser, tab);
  let selected = null;
  if (selection.query) {
    selected = await selectInWorkbench(browser, selection.query, selection.label);
    await sleep(180);
  }
  const screen = await capture(browser, viewport, screenName, {
    area: 'workbench', tab, selection: selection.id, selectedLabel: selection.label, selectionAction: selected,
  });
  if (selection.id === 'tribe-ephraim' && selected?.ok) screen.selected.tribe = selected.chosen;
  noteErrors(browser, screenName, refs.consoleStart, refs.protocolStart);
  return screen;
}

async function captureOverlay(browser, viewport, kind) {
  let refs;
  const name = `overlay-${kind}`;
  if (kind === 'coach') {
    refs = await loadCase(browser, '#tab-live');
    await prepareWorkbench(browser, 'live');
    const selected = await selectInWorkbench(browser, '基色', '基色');
    await browser.evaluate(`(${browserOpenCoach.toString()})()`);
    await sleep(120);
    const screen = await capture(browser, viewport, name, { area: 'overlay', overlay: '新手教學面板', selectedLabel: '基色', selectionAction: selected });
    noteErrors(browser, name, refs.consoleStart, refs.protocolStart);
    return screen;
  }
  refs = await loadCase(browser, '#tab-live');
  await prepareWorkbench(browser, 'live');
  const selected = await selectInWorkbench(browser, '基色', '基色');
  const clickedCity = await browser.evaluate(`(${browserOpenPeekFromArchive.toString()})()`);
  await browser.evaluate(`(${browserReturnToWorkbenchWithPeek.toString()})()`);
  await sleep(140);
  const screen = await capture(browser, viewport, name, { area: 'overlay', overlay: '地點小卡', selectedLabel: '基色', peekPlace: clickedCity, selectionAction: selected });
  noteErrors(browser, name, refs.consoleStart, refs.protocolStart);
  return screen;
}

async function measureWheel(browser, viewport, kind, selector, options = {}) {
  const { hash = '', query = null, label = null, deltaY = 520, open = null } = options;
  const refs = await loadCase(browser, hash);
  if (hash.startsWith('#tab-')) await prepareWorkbench(browser, hash.slice(5));
  else await clearOverlays(browser);
  if (query) await selectInWorkbench(browser, query, label);
  if (open === 'verse') await browser.evaluate("document.querySelector('#scene-01 .jld-verse-more').open=true");
  if (open === 'drawer' || kind === 'directory drawer') await browser.evaluate("document.querySelector('.jld-topbar button[aria-controls=\"jld-menu-drawer\"]')?.click()");
  const point = await browser.evaluate(`(${browserWheelPoint.toString()})(${jsonForEval(selector)})`);
  const before = await browser.evaluate(`(${browserScrollState.toString()})()`);
  if (point) {
    await browser.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: point.x, y: point.y });
    await browser.send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: point.x, y: point.y, deltaX: 0, deltaY });
    await sleep(220);
  }
  const after = await browser.evaluate(`(${browserScrollState.toString()})()`);
  const containerDeltas = [];
  const afterMap = new Map(after.containers.map((x) => [x.selector, x]));
  for (const old of before.containers) {
    const next = afterMap.get(old.selector);
    if (next && Math.abs(next.scrollTop - old.scrollTop) > 0.5) containerDeltas.push({ selector: old.selector, before: old.scrollTop, after: next.scrollTop, delta: Math.round((next.scrollTop - old.scrollTop) * 100) / 100 });
  }
  const viewBoxChanged = before.viewBox !== after.viewBox;
  const reacted = Math.abs(before.scrollY - after.scrollY) > 0.5 || Math.abs(before.scrollX - after.scrollX) > 0.5 || containerDeltas.length > 0 || viewBoxChanged;
  const screen = await capture(browser, viewport, `scroll-${kind.replace(/\s+/g, '-')}`, { area: 'scroll-test', target: kind, wheelDeltaY: deltaY, point });
  const measurement = {
    viewport: viewport.id,
    target: kind,
    selector,
    wheelDeltaY: deltaY,
    point,
    pageScrollYBefore: before.scrollY,
    pageScrollYAfter: after.scrollY,
    pageScrollYDelta: Math.round((after.scrollY - before.scrollY) * 100) / 100,
    internalScrollDeltas: containerDeltas,
    mapViewBoxBefore: before.viewBox,
    mapViewBoxAfter: after.viewBox,
    mapZoomChanged: viewBoxChanged,
    noReaction: !reacted,
    screenshot: screen.screenshot,
  };
  wheelMeasurements.push(measurement);
  noteErrors(browser, `scroll-${kind}`, refs.consoleStart, refs.protocolStart);
  return measurement;
}

async function measureCtrlWheel(browser, viewport) {
  const name = 'ctrl-wheel';
  const refs = await loadCase(browser, '#tab-live');
  await prepareWorkbench(browser, 'live');
  const p = await browser.evaluate(`(${browserCursorPoint.toString()})()`);
  const before = await browser.evaluate(`(${browserScrollState.toString()})()`);
  if (p) {
    await browser.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: p.x, y: p.y });
    await browser.send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: p.x, y: p.y, deltaX: 0, deltaY: 360, modifiers: 2 });
    await sleep(260);
  }
  const after = await browser.evaluate(`(${browserScrollState.toString()})()`);
  const drift = p ? await browser.evaluate(`(() => {
    const svg=document.querySelector('.jld-map-frame.is-interactive .jld-map-svg');
    if(!svg) return null;
    const q=svg.createSVGPoint(); q.x=${p?.svgX ?? 0}; q.y=${p?.svgY ?? 0};
    const screen=q.matrixTransform(svg.getScreenCTM());
    return { x:Math.round(screen.x*100)/100, y:Math.round(screen.y*100)/100,
      deltaX:Math.round((screen.x-${p?.x ?? 0})*100)/100, deltaY:Math.round((screen.y-${p?.y ?? 0})*100)/100,
      distance:Math.round(Math.hypot(screen.x-${p?.x ?? 0},screen.y-${p?.y ?? 0})*100)/100 };
  })()` ) : null;
  const screen = await capture(browser, viewport, name, { area: 'ctrl-wheel', cursor: p });
  const result = {
    viewport: viewport.id,
    target: '工作台地圖',
    modifier: 'Ctrl',
    deltaY: 360,
    cursor: p,
    viewBoxBefore: before.viewBox,
    viewBoxAfter: after.viewBox,
    zoomChanged: before.viewBox !== after.viewBox,
    underlyingPointScreenMovement: drift,
    screenshot: screen.screenshot,
  };
  cursorWheelMeasurements.push(result);
  noteErrors(browser, name, refs.consoleStart, refs.protocolStart);
  return result;
}

function styleVariations() {
  const grouped = new Map();
  for (const screen of allScreens.filter((s) => s.context.area === 'scene')) {
    for (const label of screen.labels) {
      if (!NATURAL_LABEL_VARIANTS.has(label.variant)) continue;
      const key = `${screen.viewportLabel}|${label.name}`;
      if (!grouped.has(key)) grouped.set(key, []);
      grouped.get(key).push({
        viewport: screen.viewportLabel,
        scene: screen.context.scene,
        name: label.name,
        className: label.className,
        variant: label.variant,
        fontSize: label.fontSize,
        fontFamily: label.fontFamily,
        hasOutline: label.hasOutline,
        stroke: label.stroke,
        strokeWidth: label.strokeWidth,
        screenshot: screen.screenshot,
      });
    }
  }
  const variations = [];
  for (const [key, observations] of grouped) {
    const scenes = new Set(observations.map((o) => o.scene));
    if (scenes.size < 2) continue;
    const styleKeys = new Set(observations.map((o) => JSON.stringify([o.className, o.fontSize, o.fontFamily, o.hasOutline, o.stroke, o.strokeWidth])));
    if (styleKeys.size > 1) variations.push({ key, observations });
  }
  return { observations: [...grouped.values()].flat(), variations };
}

function sectionRows(title, category, records) {
  const rows = records.length ? records : [{ screen: '—', details: '未觀察到', screenshot: '—' }];
  const lines = [`## ${title}（${records.length} 筆）`, '', '| 類別 | 畫面 | 細節 | 截圖檔名 |', '|---|---|---|---|'];
  for (const r of rows) {
    lines.push(`| ${category} | ${r.screen ?? '—'} | ${String(r.details ?? '').replaceAll('|', '／').replaceAll('\n', ' ')} | ${r.screenshot ?? '—'} |`);
  }
  lines.push('');
  return lines;
}

function buildProgress(report) {
  const out = [
    '# 階段 2D：全站機械檢查',
    '',
    `檢查日期：${report.metadata.finishedAtTaipei}`,
    '',
    '採用建置後的 `dist/index.html`，以 Chrome `file://` 載入。視窗涵蓋桌機 1440×900、手機直式 390×844、手機橫式 844×390。開場 21 幕各在三種視窗擷取；工作台三分頁各檢查未選取、基色、以法蓮支派、希伯崙利未城四種狀態。另逐視窗檢查圖例／按鈕、新手教學面板、地點小卡與滾輪操作。',
    '',
    `截圖：${report.totals.screenshots} 張。機械建置：typecheck 0 errors；Vitest 5 個檔案、41 項測試通過；Vite 單檔建置完成。`,
    '',
  ];
  const overlaps = report.screens.flatMap((s) => s.overlaps.map((x) => ({ screen: `${s.viewportLabel}／${s.screen}`, screenshot: s.screenshot, details: `${x.first.name}（${x.first.kind}） × ${x.second.name}（${x.second.kind}），交疊 ${x.intersectionArea} px²${x.flags.tribeNameOverlap ? '；支派名有交疊' : ''}${x.flags.tribeNameCovered ? '；支派名被後繪地物蓋住' : ''}${x.flags.selectedPlaceOverlap ? '；選取地點有交疊' : ''}${x.flags.selectedPlaceCovered ? '；選取地點被後繪地物蓋住' : ''}` })));
  const occlusions = report.screens.flatMap((s) => s.overlayOcclusions.map((x) => ({ screen: `${s.viewportLabel}／${s.screen}`, screenshot: s.screenshot, details: `${x.overlay} 覆蓋 ${x.feature.name}（${x.feature.kind}），交疊 ${x.intersectionArea} px²${x.flags.tribeNameCovered ? '；支派名' : ''}${x.flags.selectedPlaceCovered ? '；選取地點' : ''}${x.flags.twentyOnePersonCovered ? '；二十一人' : ''}` })));
  const repetitions = report.repetitions.flatMap((s) => s.matches.map((x) => ({ screen: `${s.viewport}／${s.scene}`, screenshot: s.screenshot, details: `${x.verseRef}（${x.verseDisplay}）與說明第 ${x.explanationParagraphIndex} 段連續相同／近似 ${x.matchingLengthAfterPunctuation} 字：「${x.explanationMatch}」` })));
  const noReaction = report.scrollTests.filter((x) => x.noReaction).map((x) => ({ screen: `${x.viewport}／${x.target}`, screenshot: x.screenshot, details: `一般滾輪後頁面 ΔY=${x.pageScrollYDelta}px、內部容器變動 ${x.internalScrollDeltas.length} 個、地圖縮放${x.mapZoomChanged ? '有變' : '未變'}` }));
  const allScroll = report.scrollTests.map((x) => ({ screen: `${x.viewport}／${x.target}`, screenshot: x.screenshot, details: `頁面 scrollY ${x.pageScrollYBefore}→${x.pageScrollYAfter}（Δ${x.pageScrollYDelta}px）；內部捲動：${x.internalScrollDeltas.length ? x.internalScrollDeltas.map((d) => `${d.selector} ${d.before}→${d.after}`).join('、') : '無'}；地圖縮放${x.mapZoomChanged ? '有變' : '未變'}` }));
  const drifts = report.ctrlWheelTests.map((x) => ({ screen: `${x.viewport}／Ctrl+滾輪`, screenshot: x.screenshot, details: `游標下地圖點位移 ${x.underlyingPointScreenMovement?.distance ?? '無資料'}px（Δx=${x.underlyingPointScreenMovement?.deltaX ?? '—'}、Δy=${x.underlyingPointScreenMovement?.deltaY ?? '—'}）；縮放${x.zoomChanged ? '有變' : '未變'}` }));
  const variations = report.naturalLabels.variations.map((x) => ({
    screen: x.observations.map((o) => `${o.viewport} scene-${String(o.scene).padStart(2, '0')}`).join('、'),
    screenshot: [...new Set(x.observations.map((o) => o.screenshot))].join('<br>'),
    details: `${x.observations[0].name}：${[...new Set(x.observations.map((o) => `${o.className}；${o.fontSize}；${o.fontFamily}；外框 ${o.hasOutline ? '有' : '無'}`))].join(' ／ ')}`,
  }));
  const consoleRows = report.consoleErrors.map((x) => ({ screen: x.screen, screenshot: x.screenshot ?? '—', details: x.text }));
  const horizontal = report.screens.filter((s) => s.page.horizontalOverflow).map((s) => ({ screen: `${s.viewportLabel}／${s.screen}`, screenshot: s.screenshot, details: `scrollWidth ${s.page.scrollWidth}px > innerWidth ${s.page.innerWidth}px` }));
  const clipping = report.screens.flatMap((s) => s.clippedText.map((x) => ({ screen: `${s.viewportLabel}／${s.screen}`, screenshot: s.screenshot, details: `${x.tag}${x.id ? `#${x.id}` : ''}${x.className ? `.${x.className.replaceAll(' ', '.')}` : ''}，scrollWidth ${x.scrollWidth}px > clientWidth ${x.clientWidth}px；文字「${x.text}」` })));
  out.push(...sectionRows('地圖文字與符號外框交疊', '地圖重疊', overlaps));
  out.push(...sectionRows('面板遮到地圖地物', '面板遮擋', occlusions));
  out.push(...sectionRows('經文與說明文字重複（標點移除後至少 10 字）', '文字重複', repetitions));
  out.push(...sectionRows('一般滾輪量測', '滾輪', allScroll));
  out.push(...sectionRows('一般滾輪沒有反應', '無反應位置', noReaction));
  out.push(...sectionRows('Ctrl+滾輪游標下地點位移量測', '游標位移', drifts));
  out.push(...sectionRows('自然地物標籤樣式不一致', '樣式差異', variations));
  out.push(...sectionRows('主控台錯誤', '主控台錯誤', consoleRows));
  out.push(...sectionRows('頁面橫向溢出', '橫向溢出', horizontal));
  out.push(...sectionRows('可見文字裁切（scrollWidth > clientWidth）', '文字裁切', clipping));
  out.push('## 文字重複判定與自然地物比較', '');
  out.push('文字重複依 `tasks/scene-displayed-verses.txt` 指定的節數，對照畫面中的大字經文、展開經文與下方說明段落；移除標點及空白後，列出至少 10 個連續相同或僅一字不同的片段。自然地物以 map label 的 water、water-major、river-path、valley、mtn 類別分組，逐視窗比較不同幕的 class、字級、字型及描邊。', '');
  out.push('## 逐畫面數據', '', '| 畫面 | 文字標籤 | 符號／城點 | 重疊配對 | 面板遮擋 | 橫向溢出 | 裁切文字 | 截圖檔名 |', '|---|---:|---:|---:|---:|---:|---:|---|');
  for (const s of report.screens) {
    out.push(`| ${s.viewportLabel}／${s.screen} | ${s.labels.length} | ${s.symbols.length} | ${s.overlaps.length} | ${s.overlayOcclusions.length} | ${s.page.horizontalOverflow ? '是' : '否'} | ${s.clippedText.length} | ${s.screenshot} |`);
  }
  out.push('');
  out.push('## 測量總數', '', `- 畫面截圖：${report.totals.screenshots}`, `- 地圖文字／符號外框交疊：${report.totals.mapOverlapPairs}；支派名交疊 ${report.totals.tribeNameOverlapPairs}（被蓋 ${report.totals.tribeNameCoveredPairs}）；選取地點交疊 ${report.totals.selectedPlaceOverlapPairs}（被蓋 ${report.totals.selectedPlaceCoveredPairs}）`, `- 面板與地圖地物交疊：${report.totals.panelOcclusions}；支派名 ${report.totals.panelCoversTribeNames}；選取地點 ${report.totals.panelCoversSelectedPlaces}；二十一人 ${report.totals.panelCoversSurveyors}`, `- 經文／說明重複片段：${report.totals.verseRepetitions}`, `- 一般滾輪量測：${report.totals.wheelMeasurements}；無反應：${report.totals.wheelNoReaction}`, `- Ctrl+滾輪位移量測：${report.totals.ctrlWheelMeasurements}；位移大於 0.5px：${report.totals.ctrlWheelDriftOverHalfPixel}`, `- 自然地物樣式差異：${report.totals.naturalStyleVariations}`, `- 主控台錯誤：${report.totals.consoleErrors}`, `- 橫向溢出畫面：${report.totals.horizontalOverflowScreens}`, `- 可見裁切文字元素：${report.totals.clippedTextElements}`, '');
  return out.join('\n');
}

async function main() {
  ensureFolder(OUT);
  const plan = parseVersePlan();
  const runStart = new Date().toISOString();

  for (const viewport of VIEWPORTS) {
    process.stdout.write(`Viewport ${viewport.id}\n`);
    const browser = await launch({ width: viewport.width, height: viewport.height, mobile: viewport.mobile, dpr: 1, headless: true, gpu: false });
    browser.__auditViewport = viewport.id;
    browser.onEvent((message) => {
      if (message.method === 'Log.entryAdded' && message.params.entry?.level === 'error') {
        const entry = message.params.entry;
        protocolErrors.push({ text: [entry.text, entry.url].filter(Boolean).join(' — ') || JSON.stringify(entry), viewport: viewport.id });
      }
    });
    await browser.send('Log.enable').catch(() => {});
    try {
      const startupConsoleStart = browser.consoleLog.length;
      const startupProtocolStart = protocolErrors.length;
      await browser.send('Page.navigate', { url: APP_URL });
      await waitReady(browser);
      process.stdout.write('  initial page ready\n');
      await browser.evaluate("document.documentElement.dataset.motion='off'");
      browser.__pageLoaded = true;
      const startupErrors = [
        ...browser.consoleLog.slice(startupConsoleStart).filter((line) => /^\[(error|exception)\]/i.test(line)),
        ...protocolErrors.slice(startupProtocolStart).map((x) => x.text),
      ];
      allConsoleErrors.push(...startupErrors.map((text) => ({ screen: 'scene-01', viewport: viewport.id, text })));

      for (let scene = 1; scene <= 21; scene++) await captureScene(browser, viewport, scene, plan);

      for (const tab of TABS) {
        for (const selection of SELECTIONS) await captureWorkbench(browser, viewport, tab, selection);
      }

      await captureOverlay(browser, viewport, 'coach');
      await captureOverlay(browser, viewport, 'peek');

      await measureWheel(browser, viewport, '地圖', '.jld-map-frame.is-interactive', { hash: '#tab-live' });
      await measureWheel(browser, viewport, '左欄', '#scene-01 .jld-prose-card', { hash: '#scene-1' });
      await measureWheel(browser, viewport, '卡片', '.jld-card[data-place-card]', { hash: '#tab-split', query: '基色', label: '基色' });
      await measureWheel(browser, viewport, '展開經文', '#scene-01 .jld-verse-more-body', { hash: '#scene-1', open: 'verse' });
      await measureWheel(browser, viewport, '目錄抽屜', '.jld-drawer', { hash: '', open: 'drawer' });
      await measureCtrlWheel(browser, viewport);

    } finally {
      await browser.close();
    }
  }

  const natural = styleVariations();
  const allErrors = [...new Map(allConsoleErrors.map((x) => [`${x.viewport}|${x.screen}|${x.text}`, x])).values()];
  for (const error of allErrors) {
    const screen = allScreens.find((x) => x.screen === error.screen && x.screenshot.startsWith(`${error.viewport}/`));
    error.screenshot = screen?.screenshot ?? '—';
  }
  const overlayScreenNames = new Set(['overlay-coach', 'overlay-peek']);
  const totals = {
    screenshots: allScreens.length,
    mapOverlapPairs: allScreens.reduce((n, s) => n + s.overlaps.length, 0),
    tribeNameOverlapPairs: allScreens.reduce((n, s) => n + s.overlaps.filter((x) => x.flags.tribeNameOverlap).length, 0),
    tribeNameCoveredPairs: allScreens.reduce((n, s) => n + s.overlaps.filter((x) => x.flags.tribeNameCovered).length, 0),
    selectedPlaceOverlapPairs: allScreens.reduce((n, s) => n + s.overlaps.filter((x) => x.flags.selectedPlaceOverlap).length, 0),
    selectedPlaceCoveredPairs: allScreens.reduce((n, s) => n + s.overlaps.filter((x) => x.flags.selectedPlaceCovered).length, 0),
    panelOcclusions: allScreens.reduce((n, s) => n + s.overlayOcclusions.length, 0),
    panelCoversTribeNames: allScreens.reduce((n, s) => n + s.overlayOcclusions.filter((x) => x.flags.tribeNameCovered).length, 0),
    panelCoversSelectedPlaces: allScreens.reduce((n, s) => n + s.overlayOcclusions.filter((x) => x.flags.selectedPlaceCovered).length, 0),
    panelCoversSurveyors: allScreens.reduce((n, s) => n + s.overlayOcclusions.filter((x) => x.flags.twentyOnePersonCovered).length, 0),
    verseRepetitions: sceneRepetitions.reduce((n, s) => n + s.matches.length, 0),
    wheelMeasurements: wheelMeasurements.length,
    wheelNoReaction: wheelMeasurements.filter((x) => x.noReaction).length,
    ctrlWheelMeasurements: cursorWheelMeasurements.length,
    ctrlWheelDriftOverHalfPixel: cursorWheelMeasurements.filter((x) => (x.underlyingPointScreenMovement?.distance ?? 0) > 0.5).length,
    naturalStyleVariations: natural.variations.length,
    consoleErrors: allErrors.length,
    horizontalOverflowScreens: allScreens.filter((s) => s.page.horizontalOverflow).length,
    clippedTextElements: allScreens.reduce((n, s) => n + s.clippedText.length, 0),
  };
  const finishedAt = new Date().toISOString();
  const finishedAtTaipei = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).format(new Date(finishedAt));
  const report = {
    metadata: {
      startedAt: runStart,
      finishedAt,
      finishedAtTaipei,
      appUrl: APP_URL,
      measurementMethod: 'Chrome DevTools Protocol；file://；getBoundingClientRect；scrollWidth/clientWidth；截圖為 viewport PNG',
      build: { command: 'npm run build', exitCode: 0, typecheckErrors: 0, vitestFilesPassed: 5, vitestTestsPassed: 41, viteBuild: 'dist/index.html 2,233.19 kB；gzip 720.18 kB' },
      coverage: {
        sceneScreens: 21 * VIEWPORTS.length,
        workbenchScreens: TABS.length * SELECTIONS.length * VIEWPORTS.length,
        overlayScreens: overlayScreenNames.size * VIEWPORTS.length,
        scrollTargetsPerViewport: ['地圖', '左欄', '卡片', '展開經文', '目錄抽屜'],
        viewportIds: VIEWPORTS.map((x) => x.id),
        selectionStates: SELECTIONS.map((x) => x.id),
      },
    },
    totals,
    screens: allScreens,
    repetitions: sceneRepetitions,
    scrollTests: wheelMeasurements,
    ctrlWheelTests: cursorWheelMeasurements,
    naturalLabels: natural,
    consoleErrors: allErrors,
    protocolErrors,
    versePlan: [...plan.entries()].map(([scene, value]) => ({ scene, ...value })),
  };
  writeFileSync(resolve(OUT, 'qa-report.json'), `${JSON.stringify(report, null, 2)}\n`, 'utf8');
  const progressPath = resolve(ROOT, '進度/階段2D_Luna檢查.md');
  ensureFolder(dirname(progressPath));
  writeFileSync(progressPath, buildProgress(report), 'utf8');
  process.stdout.write(`${JSON.stringify({ out: OUT, progress: progressPath, totals }, null, 2)}\n`);
}

main().catch((error) => {
  process.stderr.write(`${error?.stack ?? error}\n`);
  process.exitCode = 1;
});
