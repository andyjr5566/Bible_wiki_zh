import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch, sleep } from './cdp-headless.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const APP_URL = pathToFileURL(resolve(ROOT, 'dist/index.html')).href;
const OUT_DIR = resolve(ROOT, 'tools/out/P5H');
const FRAMES_DIR = resolve(OUT_DIR, '_frames');
const OUT_JSON = resolve(OUT_DIR, 'p5h-audit.json');
const SKIP_SHOTS = process.argv.includes('--no-shots');

mkdirSync(OUT_DIR, { recursive: true });
if (!SKIP_SHOTS) {
  rmSync(FRAMES_DIR, { recursive: true, force: true });
  mkdirSync(FRAMES_DIR, { recursive: true });
}

const GEOM = JSON.parse(readFileSync(resolve(ROOT, 'src/data/geometry-v1.json'), 'utf8'));
const RELIEF_META = JSON.parse(readFileSync(resolve(ROOT, 'public/relief/relief-v1.json'), 'utf8'));

const VIEWPORTS = [
  { id: 'mobile-390x844', width: 390, height: 844, mobile: true, dpr: 1 },
  { id: 'desktop-1440x900', width: 1440, height: 900, mobile: false, dpr: 1 },
  { id: 'mobile-landscape-844x390', width: 844, height: 390, mobile: true, dpr: 1 },
];

const SCROLL_PROGRESS = [0, 0.25, 0.5, 0.75, 1];

// --- Geometry & bank helpers ---
function mercY(lat) {
  return Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 180 / 2));
}

function unproject(svgX, svgY) {
  const [minLon, minLat, maxLon, maxLat] = RELIEF_META.image_bbox;
  const lon = minLon + (svgX / RELIEF_META.width) * (maxLon - minLon);
  const yTop = mercY(maxLat);
  const yBot = mercY(minLat);
  const y = yTop - (svgY / RELIEF_META.height) * (yTop - yBot);
  const lat = ((2 * Math.atan(Math.exp(y)) - Math.PI / 2) * 180) / Math.PI;
  return [lon, lat];
}

function pipRing(pt, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0], yi = ring[i][1];
    const xj = ring[j][0], yj = ring[j][1];
    if ((yi > pt[1]) !== (yj > pt[1]) && pt[0] < ((xj - xi) * (pt[1] - yi)) / (yj - yi) + xi) {
      inside = !inside;
    }
  }
  return inside;
}

const WATER_POLYS = ['mediterranean', 'galilee', 'dead-sea']
  .map((id) => ({ id, ring: GEOM.natural[id]?.waterMask || [] }))
  .filter((w) => w.ring.length > 0);

function splitLakeEastWestLonLat(coords) {
  let northIdx = 0;
  let southIdx = 0;
  for (let i = 1; i < coords.length; i++) {
    if (coords[i][1] > coords[northIdx][1]) northIdx = i;
    if (coords[i][1] < coords[southIdx][1]) southIdx = i;
  }
  const trace = (from, to, step) => {
    const out = [];
    let idx = from;
    for (let guard = 0; guard <= coords.length; guard++) {
      out.push(coords[idx]);
      if (idx === to) break;
      idx = (idx + step + coords.length) % coords.length;
    }
    return out;
  };
  const arcA = trace(northIdx, southIdx, 1);
  const arcB = trace(northIdx, southIdx, -1);
  const avgLon = (arr) => arr.reduce((s, p) => s + p[0], 0) / Math.max(1, arr.length);
  return avgLon(arcA) < avgLon(arcB) ? { west: arcA, east: arcB } : { west: arcB, east: arcA };
}

const BANK_RINGS = (() => {
  const jCoords = GEOM.natural.jordan.geometry.coordinates;
  const galSplit = splitLakeEastWestLonLat(GEOM.natural.galilee.geometry.coordinates);
  const dsSplit = splitLakeEastWestLonLat(GEOM.natural['dead-sea'].geometry.coordinates);
  const [minLon, minLat, maxLon, maxLat] = RELIEF_META.image_bbox;
  const northStart = [35.78, maxLat];
  const northBridge = [northStart, [35.72, 34.10], [35.64, 33.42]];
  const southEndWest = [35.30, minLat];
  const southEndEast = [35.38, minLat];
  const eastAxis = [...northBridge, ...jCoords[0], ...galSplit.east, ...jCoords[1], ...jCoords[2], ...dsSplit.east, [35.46, 30.60], southEndEast];
  const westAxis = [...northBridge, ...jCoords[0], ...galSplit.west, ...jCoords[1], ...jCoords[2], ...dsSplit.west, [35.39, 30.60], southEndWest];
  return {
    eastRing: [...eastAxis, [maxLon, minLat], [maxLon, maxLat]],
    westRing: [...westAxis, [minLon, minLat], [minLon, maxLat]],
  };
})();

function classifyZoneLonLat(lon, lat) {
  const pt = [lon, lat];
  if (WATER_POLYS.some((w) => pipRing(pt, w.ring))) return 'water';
  if (lat >= 33.35) return 'outside';
  const inEast = pipRing(pt, BANK_RINGS.eastRing);
  const inWest = pipRing(pt, BANK_RINGS.westRing);
  if (inEast && !inWest) return 'east';
  if (inWest && !inEast) return 'west';
  return inEast ? 'east' : inWest ? 'west' : 'outside';
}

function segsIntersect(a1, a2, b1, b2) {
  const ccw = (p1, p2, p3) => (p3.y - p1.y) * (p2.x - p1.x) - (p2.y - p1.y) * (p3.x - p1.x);
  const d1 = ccw(a1, a2, b1);
  const d2 = ccw(a1, a2, b2);
  const d3 = ccw(b1, b2, a1);
  const d4 = ccw(b1, b2, a2);
  if (((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0))) {
    return true;
  }
  return false;
}

function segIntersectsBox(p1, p2, box, pad = 1) {
  const left = box.left - pad;
  const right = box.right + pad;
  const top = box.top - pad;
  const bottom = box.bottom + pad;
  if (Math.max(p1.x, p2.x) < left || Math.min(p1.x, p2.x) > right || Math.max(p1.y, p2.y) < top || Math.min(p1.y, p2.y) > bottom) {
    return false;
  }
  for (let i = 0; i <= 8; i++) {
    const t = i / 8;
    const x = p1.x + (p2.x - p1.x) * t;
    const y = p1.y + (p2.y - p1.y) * t;
    if (x >= left && x <= right && y >= top && y <= bottom) return true;
  }
  const c = [
    { x: left, y: top },
    { x: right, y: top },
    { x: right, y: bottom },
    { x: left, y: bottom },
  ];
  return (
    segsIntersect(p1, p2, c[0], c[1]) ||
    segsIntersect(p1, p2, c[1], c[2]) ||
    segsIntersect(p1, p2, c[2], c[3]) ||
    segsIntersect(p1, p2, c[3], c[0])
  );
}

async function waitReady(browser) {
  const deadline = Date.now() + 12000;
  while (Date.now() < deadline) {
    const ok = await browser
      .evaluate("document.readyState === 'complete' && !!document.querySelector('.jld-story') && !!document.querySelector('.jld-map-frame')")
      .catch(() => false);
    if (ok) {
      await browser.evaluate('Promise.race([document.fonts.ready.catch(()=>{}), new Promise(r=>setTimeout(r,1000))])').catch(() => {});
      await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))').catch(() => {});
      return;
    }
    await sleep(60);
  }
  throw new Error('等待網頁載入逾時');
}

async function clearOverlays(browser) {
  await browser.evaluate(`(() => {
    document.querySelector('.jld-coach:not([hidden]) .jld-coach-btn')?.click();
    document.querySelector('.jld-peek:not([hidden]) .jld-btn')?.click();
    if (!document.querySelector('.jld-drawer-backdrop')?.hidden) document.querySelector('.jld-drawer .jld-btn[aria-label="關閉目錄"]')?.click();
  })()`);
}

async function scrollToSceneProgress(browser, sceneNum, targetProgress) {
  await browser.evaluate(`(() => {
    const isMobilePortrait = window.innerWidth < 1024 && !(window.innerHeight <= 460 && window.innerWidth > window.innerHeight);
    const col = document.querySelector('.jld-story-map-col');
    const stickyBottom = col ? col.getBoundingClientRect().bottom : 320;
    const triggerY = isMobilePortrait ? (stickyBottom + 24) : Math.max(120, window.innerHeight * 0.58);
    const el = document.querySelector('#scene-' + String(${sceneNum}).padStart(2, '0'));
    if (!el) return;
    const r = el.getBoundingClientRect();
    const span = Math.max(120, r.height - 80);
    const pEff = Math.max(0.02, Math.min(0.98, ${targetProgress}));
    const desiredTop = triggerY - pEff * span;
    window.scrollTo({ top: Math.max(0, window.scrollY + (r.top - desiredTop)), behavior: 'instant' });
  })()`);
  await sleep(60);
  await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r))))');
  await sleep(30);
}

async function inspectFrame(browser, isStory) {
  return browser.evaluate(`(() => {
    const sel = ${isStory ? "'.jld-story-map-col .jld-map-frame'" : "'#workbench-section .jld-map-frame'"};
    const frame = document.querySelector(sel);
    const col = ${isStory ? "document.querySelector('.jld-story-map-col')" : "document.querySelector('#workbench-section .jld-workbench-map-col')"};
    const svg = frame?.querySelector('svg.jld-map-svg');
    if (!frame || !svg) return { error: 'missing frame/svg' };
    const fRect = frame.getBoundingClientRect();
    const colRect = col ? col.getBoundingClientRect() : fRect;
    const ctm = svg.getScreenCTM();
    const inv = ctm ? ctm.inverse() : null;
    const vb = svg.viewBox.baseVal;
    const toSvg = (x, y) => {
      if (!inv) return [NaN, NaN];
      const p = svg.createSVGPoint();
      p.x = x;
      p.y = y;
      const out = p.matrixTransform(inv);
      return [out.x, out.y];
    };
    const toCss = (sx, sy) => {
      if (!ctm) return { x: NaN, y: NaN };
      const p = svg.createSVGPoint();
      p.x = sx;
      p.y = sy;
      const out = p.matrixTransform(ctm);
      return { x: out.x, y: out.y };
    };

    const labels = [];
    for (const g of svg.querySelectorAll('.jld-labels-layer g[data-lbl-id]')) {
      const id = g.getAttribute('data-lbl-id') || '';
      const texts = [...g.querySelectorAll('text.jld-map-label')].filter((t) => {
        const op = parseFloat(getComputedStyle(t).opacity || '1');
        return op > 0.05 && t.textContent?.trim();
      });
      if (!texts.length) continue;
      const gOp = parseFloat(getComputedStyle(g).opacity || '1');
      if (gOp <= 0.05) continue;
      const rectEl = g.getBoundingClientRect();
      if (rectEl.width <= 0 || rectEl.height <= 0) continue;
      let minL = Infinity, minT = Infinity, maxR = -Infinity, maxB = -Infinity;
      let minFontPx = Infinity;
      let isTribe = false;
      let hasVertical = false;
      for (const t of texts) {
        const r = t.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) continue;
        minL = Math.min(minL, r.left);
        minT = Math.min(minT, r.top);
        maxR = Math.max(maxR, r.right);
        maxB = Math.max(maxB, r.bottom);
        const cs = getComputedStyle(t);
        const fs = parseFloat(cs.fontSize || '14');
        minFontPx = Math.min(minFontPx, fs);
        if (t.classList.contains('jld-map-label--tribe')) {
          isTribe = true;
          if (cs.writingMode && cs.writingMode.startsWith('vertical')) hasVertical = true;
        }
      }
      if (!Number.isFinite(minL)) continue;
      const textStr = texts.map((t) => t.textContent.trim()).join('');
      if (isTribe && textStr.length >= 2 && (maxB - minT) > (maxR - minL) * 1.45) {
        hasVertical = true;
      }
      const ax = parseFloat(g.getAttribute('data-anchor-x') || '');
      const ay = parseFloat(g.getAttribute('data-anchor-y') || '');
      const anchorSvg = Number.isFinite(ax) && Number.isFinite(ay) ? [ax, ay] : toSvg((minL + maxR) / 2, (minT + maxB) / 2);
      const centerSvg = toSvg((minL + maxR) / 2, (minT + maxB) / 2);
      const tlSvg = toSvg(minL, minT);
      const brSvg = toSvg(maxR, maxB);
      const isWater = texts.some((t) => t.classList.contains('jld-map-label--water') || t.classList.contains('jld-map-label--water-major'));
      const isRegion =
        id.startsWith('unconq-') ||
        id.startsWith('required-') ||
        id === 'hamath-dir' ||
        texts.some((t) => t.classList.contains('jld-map-label--region') || t.classList.contains('jld-map-label--unconq'));
      labels.push({
        id,
        text: textStr,
        fullText: (g.textContent || '').replace(/\s+/g, ''),
        isTribe,
        isWater,
        isRegion,
        hasVertical,
        minFontPx,
        boxCss: { left: minL, top: minT, right: maxR, bottom: maxB },
        boxSvg: { left: tlSvg[0], top: tlSvg[1], right: brSvg[0], bottom: brSvg[1] },
        anchorSvg,
        centerSvg,
      });
    }

    const leaders = [];
    for (const line of svg.querySelectorAll('.jld-leaders-layer line.jld-leader-line')) {
      const x1 = parseFloat(line.getAttribute('x1') || '');
      const y1 = parseFloat(line.getAttribute('y1') || '');
      const x2 = parseFloat(line.getAttribute('x2') || '');
      const y2 = parseFloat(line.getAttribute('y2') || '');
      if (!Number.isFinite(x1) || !Number.isFinite(x2)) continue;
      const c1 = toCss(x1, y1);
      const c2 = toCss(x2, y2);
      leaders.push({
        id: line.getAttribute('data-lbl-id') || '',
        svg1: [x1, y1],
        svg2: [x2, y2],
        css1: c1,
        css2: c2,
        lenCss: Math.hypot(c2.x - c1.x, c2.y - c1.y),
      });
    }

    const edgeDirs = [];
    for (const g of svg.querySelectorAll('.jld-edge-dir')) {
      const txt = g.querySelector('.jld-edge-dir-text');
      if (!txt) continue;
      const r = txt.getBoundingClientRect();
      const pr = g.querySelector('.jld-edge-dir-pill')?.getBoundingClientRect() || r;
      edgeDirs.push({
        id: g.getAttribute('data-edge-dir') || '',
        text: (txt.textContent || '').trim(),
        fontPx: parseFloat(getComputedStyle(txt).fontSize || '13'),
        boxCss: { left: pr.left, top: pr.top, right: pr.right, bottom: pr.bottom },
      });
    }

    const clusters = [];
    for (const cb of svg.querySelectorAll('.jld-cluster-badge')) {
      const t = (cb.textContent || '').trim();
      const m = /^\\+(\\d+)$/.exec(t);
      if (m) clusters.push({ text: t, count: Number(m[1]) });
    }

    const symbols = [];
    for (const m of svg.querySelectorAll('#layer-markers-story .jld-marker-body, #layer-markers-workbench .jld-marker-body')) {
      const r = m.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      symbols.push({ left: r.left, top: r.top, right: r.right, bottom: r.bottom });
    }
    const dotPlaceIds = [...svg.querySelectorAll('#layer-markers-story [data-place-id]')].map((n) => n.getAttribute('data-place-id') || '').filter(Boolean);

    const clipRect = {
      left: Math.max(0, Math.floor(colRect.left)),
      top: Math.max(0, Math.floor(colRect.top)),
      right: Math.min(window.innerWidth, Math.ceil(colRect.right)),
      bottom: Math.min(window.innerHeight, Math.ceil(colRect.bottom)),
    };

    return {
      activeScene: Number(document.querySelector('.jld-scene.is-active')?.getAttribute('data-scene') || 0),
      frameCss: { left: fRect.left, top: fRect.top, right: fRect.right, bottom: fRect.bottom },
      vb: { x: vb.x, y: vb.y, w: vb.width, h: vb.height },
      labels,
      leaders,
      edgeDirs,
      clusters,
      symbols,
      dotPlaceIds,
      clipRect,
    };
  })()`);
}

function auditSnap(loc, vp, snap, isStory) {
  const issues = [];
  const isMobile = vp.width < 1024;
  const maxLeaderPx = isMobile ? 24 : 32;
  const f = snap.frameCss;
  const vb = snap.vb;
  const leaders = snap.leaders || [];

  if (leaders.length > 3) {
    issues.push({ type: 'overMaxLeadersPerScreen', loc, count: leaders.length });
  }

  for (const ldr of leaders) {
    if (ldr.lenCss > maxLeaderPx + 0.6) {
      issues.push({ type: 'overLimitLeader', loc, id: ldr.id, lenCss: +ldr.lenCss.toFixed(1), limit: maxLeaderPx });
    }
    const aZone = classifyZoneLonLat(...unproject(...ldr.svg1));
    for (let s = 1; s <= 6; s++) {
      const t = s / 6;
      const sx = ldr.svg1[0] + (ldr.svg2[0] - ldr.svg1[0]) * t;
      const sy = ldr.svg1[1] + (ldr.svg2[1] - ldr.svg1[1]) * t;
      const z = classifyZoneLonLat(...unproject(sx, sy));
      if (z === 'water' || ((aZone === 'east' || aZone === 'west') && (z === 'east' || z === 'west') && z !== aZone)) {
        issues.push({ type: 'leaderCrossBankOrWater', loc, id: ldr.id, aZone, sampleZone: z });
        break;
      }
    }
  }

  for (const lbl of snap.labels || []) {

    // 2. Clipped check
    const b = lbl.boxCss;
    if (b.left < f.left - 0.5 || b.right > f.right + 0.5 || b.top < f.top - 0.5 || b.bottom > f.bottom + 0.5) {
      issues.push({ type: 'clippedLabel', loc, id: lbl.id, text: lbl.text, box: b, frame: f });
    }

    // 3. Vertical tribe check
    if (lbl.hasVertical) {
      issues.push({ type: 'verticalTribeLabel', loc, id: lbl.id, text: lbl.text });
    }

    // 4. Font min check
    const reqMin = lbl.isTribe ? 15 : isMobile ? 14 : 13;
    if (lbl.minFontPx < reqMin - 0.1) {
      issues.push({ type: 'belowGoalMinFont', loc, id: lbl.id, text: lbl.text, fontPx: +lbl.minFontPx.toFixed(1), reqMin });
    }

    // 5. Wrong region: Egypt must NEVER be a map interior label
    if (lbl.id.includes('egypt') && !lbl.id.includes('brook') && !lbl.id.includes('shihor')) {
      issues.push({ type: 'wrongRegionLabel', loc, id: lbl.id, text: lbl.text, reason: 'Egypt inside map' });
    }
    // Check anchor in viewBox (only for scene interior point/city labels, not rivers/unconq/tribes whose centroid may sit near border)
    if (
      !lbl.isTribe &&
      !lbl.isWater &&
      !lbl.id.startsWith('nat-') &&
      !lbl.id.startsWith('unconq-')
    ) {
      const [ax, ay] = lbl.anchorSvg;
      if (Number.isFinite(ax) && (ax < vb.x - 10 || ax > vb.x + vb.w + 10 || ay < vb.y - 10 || ay > vb.y + vb.h + 10)) {
        issues.push({ type: 'wrongRegionLabel', loc, id: lbl.id, text: lbl.text, reason: 'anchor out of viewBox', anchorSvg: [ax, ay], vb });
      }
    }

    // 6. Cross-bank / water land label check
    if (!lbl.isWater && lbl.id !== 'nat-lbl-jordan' && !lbl.id.startsWith('nat-sea-')) {
      const [alon, alat] = unproject(...lbl.anchorSvg);
      const aZone = classifyZoneLonLat(alon, alat);
      const pts = [
        [lbl.boxSvg.left + 2, (lbl.boxSvg.top + lbl.boxSvg.bottom) / 2],
        [(lbl.boxSvg.left + lbl.boxSvg.right) / 2, (lbl.boxSvg.top + lbl.boxSvg.bottom) / 2],
        [lbl.boxSvg.right - 2, (lbl.boxSvg.top + lbl.boxSvg.bottom) / 2],
      ];
      for (const [px, py] of pts) {
        const z = classifyZoneLonLat(...unproject(px, py));
        if (z === 'water') {
          issues.push({ type: 'crossBankOrWaterLabel', loc, id: lbl.id, text: lbl.text, aZone, labelZone: z });
          break;
        }
        if ((aZone === 'east' || aZone === 'west') && (z === 'east' || z === 'west') && z !== aZone) {
          issues.push({ type: 'crossBankOrWaterLabel', loc, id: lbl.id, text: lbl.text, aZone, labelZone: z });
          break;
        }
      }
    }
  }

  // Edge dirs checks (clipped / min font)
  for (const ed of snap.edgeDirs || []) {
    const b = ed.boxCss;
    if (b.left < f.left - 0.5 || b.right > f.right + 0.5 || b.top < f.top - 0.5 || b.bottom > f.bottom + 0.5) {
      issues.push({ type: 'clippedLabel', loc, id: ed.id, text: ed.text, box: b, frame: f });
    }
    const reqMin = isMobile ? 14 : 13;
    if (ed.fontPx < reqMin - 0.1) {
      issues.push({ type: 'belowGoalMinFont', loc, id: ed.id, text: ed.text, fontPx: +ed.fontPx.toFixed(1), reqMin });
    }
  }

  // Leader crossings: leader vs leader, leader vs other labels, leader vs other symbols
  for (let i = 0; i < leaders.length; i++) {
    const L = leaders[i];
    for (let j = i + 1; j < leaders.length; j++) {
      if (segsIntersect(L.css1, L.css2, leaders[j].css1, leaders[j].css2)) {
        issues.push({ type: 'leaderCrossing', loc, kind: 'leader-leader', a: L.id, b: leaders[j].id });
      }
    }
    for (const lbl of snap.labels || []) {
      if (lbl.id === L.id) continue;
      if (segIntersectsBox(L.css1, L.css2, lbl.boxCss, 0.5)) {
        issues.push({ type: 'leaderCrossing', loc, kind: 'leader-label', leader: L.id, label: lbl.text });
      }
    }
    for (const sb of snap.symbols || []) {
      const anchorInside =
        L.css1.x >= sb.left - 3 && L.css1.x <= sb.right + 3 && L.css1.y >= sb.top - 3 && L.css1.y <= sb.bottom + 3;
      if (!anchorInside && segIntersectsBox(L.css1, L.css2, sb, 0)) {
        issues.push({ type: 'leaderCrossing', loc, kind: 'leader-symbol', leader: L.id });
      }
    }
  }

  // Clusters N > 3
  for (const cl of snap.clusters || []) {
    if (cl.count > 3) {
      issues.push({ type: 'badCluster', loc, text: cl.text, count: cl.count });
    }
  }

  // Requirement A: region/unconq labels must stay >= 1 font-height clear of ALL point symbols
  for (const lbl of snap.labels || []) {
    if (!lbl.isRegion) continue;
    const minGap = Math.max(12, Math.floor(lbl.minFontPx) - 0.5);
    const b = lbl.boxCss;
    for (const sb of snap.symbols || []) {
      const overlap =
        b.left < sb.right + minGap &&
        b.right > sb.left - minGap &&
        b.top < sb.bottom + minGap &&
        b.bottom > sb.top - minGap;
      if (overlap) {
        issues.push({ type: 'regionTooCloseToSymbol', loc, id: lbl.id, text: lbl.text });
        break;
      }
    }
  }

  // Requirement C: no duplicate non-tribe place name on the same frame
  const seenNonTribeNames = new Set();
  for (const lbl of snap.labels || []) {
    if (lbl.isTribe || lbl.text.startsWith('另一說')) continue;
    if (seenNonTribeNames.has(lbl.text)) {
      issues.push({ type: 'duplicatePlaceNameOnScreen', loc, id: lbl.id, text: lbl.text });
    } else {
      seenNonTribeNames.add(lbl.text);
    }
  }
  for (const ed of snap.edgeDirs || []) {
    const clean = ed.text.replace(/^[↖↑↗→↘↓↙←]\s*/, '').trim();
    if (!clean) continue;
    if (seenNonTribeNames.has(clean)) {
      issues.push({ type: 'duplicatePlaceNameOnScreen', loc, id: ed.id, text: clean });
    } else {
      seenNonTribeNames.add(clean);
    }
  }

  // Requirement B: S1 Stage 1 (p = 0, 0.25) must display all 5 Philistine cities (dots + names)
  if (isStory && snap.activeScene === 1 && (loc.endsWith('@0') || loc.endsWith('@0.25'))) {
    const req5 = [
      ['place-gaza', '迦薩'],
      ['place-ashkelon', '亞實基倫'],
      ['place-ashdod', '亞實突'],
      ['place-gath', '迦特'],
      ['place-ekron', '以革倫'],
    ];
    const dots = new Set(snap.dotPlaceIds || []);
    const lblTexts = new Set((snap.labels || []).map((l) => l.text));
    const missing = req5.filter(([pid, name]) => !dots.has(pid) || !lblTexts.has(name)).map(([, name]) => name);
    if (missing.length) {
      issues.push({ type: 's1PhilistineMissing', loc, missing });
    }
  }

  // Requirement: each scene's protagonists MUST have their label shown on screen
  if (isStory) {
    const lblTexts = new Set((snap.labels || []).flatMap((l) => [l.text, l.fullText].filter(Boolean)));
    const hasName = (name) => (snap.labels || []).some((l) => l.text.startsWith(name) || (l.fullText || '').startsWith(name));
    const expectedProtagonists = (() => {
      switch (snap.activeScene) {
        case 2: return ['流便', '迦得', '瑪拿西'];
        case 3: return ['希伯崙', '吉甲'];
        case 4: return ['猶大'];
        case 5: return ['以法蓮', '瑪拿西'];
        case 6:
        case 7:
        case 8:
        case 9: return ['示羅'];
        case 10: return ['便雅憫第一鬮'];
        case 11: return ['西緬第二鬮'];
        case 12: return ['西布倫第三鬮'];
        case 13: return ['以薩迦第四鬮'];
        case 14: return ['亞設第五鬮'];
        case 15: return ['拿弗他利第六鬮'];
        case 16: return ['但第七鬮', '利善'];
        case 18: return ['亭拿西拉', '示羅'];
        case 19:
        case 20: return ['基低斯', '示劍', '希伯崙', '比悉', '拉末', '哥蘭'];
        default: return [];
      }
    })();
    const missingProtagonists = expectedProtagonists.filter((name) => !lblTexts.has(name) && !hasName(name));
    if (missingProtagonists.length) {
      issues.push({ type: 'missingProtagonistLabel', loc, scene: snap.activeScene, missing: missingProtagonists });
    }
  }

  return issues;
}

function buildContactSheet(vpId, rowsMeta) {
  const py = `
import json, sys, os
from PIL import Image, ImageDraw, ImageFont

out_dir = sys.argv[1]
frames_dir = sys.argv[2]
vp_id = sys.argv[3]
rows = json.loads(sys.argv[4])

chunk_size = 6
chunks = [rows[i:i+chunk_size] for i in range(0, len(rows), chunk_size)]
font = None
for fp in [r"C:\\Windows\\Fonts\\msjh.ttc", r"C:\\Windows\\Fonts\\mingliu.ttc", r"C:\\Windows\\Fonts\\arial.ttf"]:
    if os.path.exists(fp):
        try:
            font = ImageFont.truetype(fp, 14)
            break
        except Exception:
            pass
if font is None:
    font = ImageFont.load_default()

for idx, chunk in enumerate(chunks, 1):
    sample_w, sample_h = 390, 360
    for row in chunk:
        for cell in row['cells']:
            cb = cell.get('crop')
            if cb:
                sample_w = max(10, cb['right'] - cb['left'])
                sample_h = max(10, cb['bottom'] - cb['top'])
                break
        else:
            continue
        break
    max_w = 270 if sample_w > 450 else 230
    scale = min(1.0, max_w / sample_w)
    tw = int(sample_w * scale)
    th = int(sample_h * scale)
    pad = 8
    header_h = 22
    cols = max(len(r['cells']) for r in chunk)
    sheet_w = pad + cols * (tw + pad)
    sheet_h = pad + len(chunk) * (header_h + th + pad)
    sheet = Image.new("RGB", (sheet_w, sheet_h), (242, 240, 235))
    draw = ImageDraw.Draw(sheet)
    for r_i, row in enumerate(chunk):
        y0 = pad + r_i * (header_h + th + pad)
        draw.text((pad, y0), row['label'], fill=(40, 35, 30), font=font)
        for c_i, cell in enumerate(row['cells']):
            x0 = pad + c_i * (tw + pad)
            p = os.path.join(frames_dir, cell['file'])
            if os.path.exists(p):
                im = Image.open(p).convert("RGB")
                cb = cell.get('crop')
                if cb:
                    im = im.crop((cb['left'], cb['top'], cb['right'], cb['bottom']))
                im = im.resize((tw, th), Image.Resampling.LANCZOS)
                sheet.paste(im, (x0, y0 + header_h))
            draw.rectangle([x0, y0 + header_h, x0 + tw, y0 + header_h + th], outline=(160, 152, 140), width=1)
    out_path = os.path.join(out_dir, f"after-{vp_id}-{idx}.png")
    sheet.save(out_path)
    print(out_path)
`;
  execFileSync('python', ['-c', py, OUT_DIR, FRAMES_DIR, vpId, JSON.stringify(rowsMeta)], { stdio: 'inherit' });
}

async function run() {
  const summary = {
    framesChecked: 0,
    overLimitLeaders: 0,
    overMaxLeadersPerScreen: 0,
    leaderCrossings: 0,
    crossBankOrWaterLabels: 0,
    wrongRegionLabels: 0,
    badClusters: 0,
    clippedLabels: 0,
    verticalTribeLabels: 0,
    belowGoalMinFont: 0,
    regionTooCloseToSymbol: 0,
    duplicatePlaceNameOnScreen: 0,
    s1PhilistineMissing: 0,
    missingProtagonistLabels: 0,
  };
  const allIssues = [];

  for (const vp of VIEWPORTS) {
    const browser = await launch({ width: vp.width, height: vp.height, mobile: vp.mobile, dpr: vp.dpr });
    const rowsMeta = [];
    try {
      await browser.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
      await browser.send('Page.navigate', { url: APP_URL });
      await waitReady(browser);
      await clearOverlays(browser);

      for (let s = 1; s <= 21; s++) {
        const rowCells = [];
        for (const p of SCROLL_PROGRESS) {
          await scrollToSceneProgress(browser, s, p);
          const snap = await inspectFrame(browser, true);
          summary.framesChecked++;
          const loc = `${vp.id}:scene-${s}@${p}`;
          const issues = auditSnap(loc, vp, snap, true);
          for (const iss of issues) {
            allIssues.push(iss);
            if (iss.type === 'overLimitLeader') summary.overLimitLeaders++;
            else if (iss.type === 'overMaxLeadersPerScreen') summary.overMaxLeadersPerScreen++;
            else if (iss.type === 'leaderCrossing') summary.leaderCrossings++;
            else if (iss.type === 'crossBankOrWaterLabel' || iss.type === 'leaderCrossBankOrWater') summary.crossBankOrWaterLabels++;
            else if (iss.type === 'wrongRegionLabel') summary.wrongRegionLabels++;
            else if (iss.type === 'badCluster') summary.badClusters++;
            else if (iss.type === 'clippedLabel') summary.clippedLabels++;
            else if (iss.type === 'verticalTribeLabel') summary.verticalTribeLabels++;
            else if (iss.type === 'belowGoalMinFont') summary.belowGoalMinFont++;
            else if (iss.type === 'regionTooCloseToSymbol') summary.regionTooCloseToSymbol++;
            else if (iss.type === 'duplicatePlaceNameOnScreen') summary.duplicatePlaceNameOnScreen++;
            else if (iss.type === 's1PhilistineMissing') summary.s1PhilistineMissing++;
            else if (iss.type === 'missingProtagonistLabel') summary.missingProtagonistLabels++;
          }
          if (!SKIP_SHOTS && snap.clipRect) {
            const fname = `${vp.id}-s${String(s).padStart(2, '0')}-p${Math.round(p * 100)}.png`;
            const res = await browser.send('Page.captureScreenshot', { format: 'png' });
            writeFileSync(resolve(FRAMES_DIR, fname), Buffer.from(res.data, 'base64'));
            rowCells.push({ p, file: fname, crop: snap.clipRect });
          }
        }
        if (!SKIP_SHOTS) {
          rowsMeta.push({ label: `S${s} (${SCROLL_PROGRESS.join(' / ')})`, cells: rowCells });
        }
      }

      // Workbench 3 tabs
      await browser.evaluate(`location.hash = 'tab-split'`);
      await sleep(100);
      await clearOverlays(browser);
      await browser.evaluate(`(() => {
        const wb = document.querySelector('#workbench-section');
        if (wb) window.scrollTo({ top: window.scrollY + wb.getBoundingClientRect().top - 52, behavior: 'instant' });
      })()`);
      await sleep(80);
      const wbCells = [];
      for (const tab of ['split', 'live', 'taken']) {
        await browser.evaluate(`document.querySelector('#tab-btn-${tab}')?.click()`);
        await sleep(90);
        await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
        const snap = await inspectFrame(browser, false);
        summary.framesChecked++;
        const loc = `${vp.id}:wb-${tab}`;
        const issues = auditSnap(loc, vp, snap, false);
        for (const iss of issues) {
          allIssues.push(iss);
          if (iss.type === 'overLimitLeader') summary.overLimitLeaders++;
          else if (iss.type === 'overMaxLeadersPerScreen') summary.overMaxLeadersPerScreen++;
          else if (iss.type === 'leaderCrossing') summary.leaderCrossings++;
          else if (iss.type === 'crossBankOrWaterLabel' || iss.type === 'leaderCrossBankOrWater') summary.crossBankOrWaterLabels++;
          else if (iss.type === 'wrongRegionLabel') summary.wrongRegionLabels++;
          else if (iss.type === 'badCluster') summary.badClusters++;
          else if (iss.type === 'clippedLabel') summary.clippedLabels++;
          else if (iss.type === 'verticalTribeLabel') summary.verticalTribeLabels++;
          else if (iss.type === 'belowGoalMinFont') summary.belowGoalMinFont++;
          else if (iss.type === 'regionTooCloseToSymbol') summary.regionTooCloseToSymbol++;
          else if (iss.type === 'duplicatePlaceNameOnScreen') summary.duplicatePlaceNameOnScreen++;
          else if (iss.type === 's1PhilistineMissing') summary.s1PhilistineMissing++;
          else if (iss.type === 'missingProtagonistLabel') summary.missingProtagonistLabels++;
        }
        if (!SKIP_SHOTS && snap.clipRect) {
          const fname = `${vp.id}-wb-${tab}.png`;
          const res = await browser.send('Page.captureScreenshot', { format: 'png' });
          writeFileSync(resolve(FRAMES_DIR, fname), Buffer.from(res.data, 'base64'));
          wbCells.push({ p: tab, file: fname, crop: snap.clipRect });
        }
      }
      if (!SKIP_SHOTS) {
        rowsMeta.push({ label: 'Workbench tabs: split / live / taken', cells: wbCells });
        buildContactSheet(vp.id, rowsMeta);
      }
    } finally {
      await browser.close();
    }
  }

  if (!SKIP_SHOTS) rmSync(FRAMES_DIR, { recursive: true, force: true });
  writeFileSync(OUT_JSON, JSON.stringify({ summary, issues: allIssues }, null, 2), 'utf8');
  console.log('P5H Audit Summary:', JSON.stringify(summary, null, 2));
  const failTotal =
    summary.overLimitLeaders +
    summary.overMaxLeadersPerScreen +
    summary.leaderCrossings +
    summary.crossBankOrWaterLabels +
    summary.wrongRegionLabels +
    summary.badClusters +
    summary.clippedLabels +
    summary.verticalTribeLabels +
    summary.belowGoalMinFont +
    summary.regionTooCloseToSymbol +
    summary.duplicatePlaceNameOnScreen +
    summary.s1PhilistineMissing +
    summary.missingProtagonistLabels;
  if (failTotal > 0) process.exitCode = 1;
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
