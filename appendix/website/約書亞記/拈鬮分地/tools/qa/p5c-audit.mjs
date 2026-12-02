import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch, sleep } from './cdp-headless.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const APP_URL = pathToFileURL(resolve(ROOT, 'dist/index.html')).href;
const OUT_ARG = process.argv.find((a) => a.startsWith('--out='));
const OUT_JSON = resolve(ROOT, OUT_ARG ? OUT_ARG.slice(6) : 'tools/out/P5C/p5c-audit.json');
mkdirSync(dirname(OUT_JSON), { recursive: true });

const GEOM = JSON.parse(readFileSync(resolve(ROOT, 'src/data/geometry-v1.json'), 'utf8'));
const RELIEF_META = JSON.parse(readFileSync(resolve(ROOT, 'public/relief/relief-v1.json'), 'utf8'));

const VIEWPORTS = [
  { id: 'desktop-1440x900', width: 1440, height: 900, mobile: false, dpr: 1 },
  { id: 'mobile-390x844', width: 390, height: 844, mobile: true, dpr: 1 },
  { id: 'mobile-landscape-844x390', width: 844, height: 390, mobile: true, dpr: 1 },
];

// --- Geometry helpers for Stage 1 & 2 verification ---
const UNALLOTTED_7 = ['allot-benjamin', 'allot-simeon', 'allot-zebulun', 'allot-issachar', 'allot-asher', 'allot-naphtali', 'allot-dan'];
const ALLOTTED_WEST_3 = ['allot-judah', 'allot-ephraim', 'allot-manasseh-west'];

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

function inMultiPoly(pt, mp) {
  for (const poly of mp || []) {
    if (poly.length && pipRing(pt, poly[0])) {
      let inHole = false;
      for (let h = 1; h < poly.length; h++) {
        if (pipRing(pt, poly[h])) { inHole = true; break; }
      }
      if (!inHole) return true;
    }
  }
  return false;
}

function buildWaterPolys() {
  return ['mediterranean', 'galilee', 'dead-sea']
    .map((id) => ({ id, ring: GEOM.natural[id]?.waterMask || [] }))
    .filter((w) => w.ring.length > 0);
}
const WATER_POLYS = buildWaterPolys();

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

function buildDividingBankPolys() {
  const jCoords = GEOM.natural.jordan.geometry.coordinates;
  const galSplit = splitLakeEastWestLonLat(GEOM.natural.galilee.geometry.coordinates);
  const dsSplit = splitLakeEastWestLonLat(GEOM.natural['dead-sea'].geometry.coordinates);
  const [minLon, minLat, maxLon, maxLat] = RELIEF_META.image_bbox;
  const northStart = [jCoords[0][0][0], maxLat];
  const southEast = [dsSplit.east[dsSplit.east.length - 1][0], minLat];
  const southWest = [dsSplit.west[dsSplit.west.length - 1][0], minLat];
  const eastAxis = [northStart, ...jCoords[0], ...galSplit.east, ...jCoords[1], ...jCoords[2], ...dsSplit.east, southEast];
  const westAxis = [northStart, ...jCoords[0], ...galSplit.west, ...jCoords[1], ...jCoords[2], ...dsSplit.west, southWest];
  return {
    eastRing: [...eastAxis, [maxLon, minLat], [maxLon, maxLat]],
    westRing: [...westAxis, [minLon, minLat], [minLon, maxLat]],
  };
}
const BANK_RINGS = buildDividingBankPolys();

function classifyCoord(lon, lat) {
  const pt = [lon, lat];
  const waterHit = WATER_POLYS.find((w) => pipRing(pt, w.ring))?.id || null;
  const onEastBank = pipRing(pt, BANK_RINGS.eastRing) && !waterHit;
  const inUnallotted7 = UNALLOTTED_7.filter((tid) => inMultiPoly(pt, GEOM.tribes[tid]?.halo?.mask));
  const isUpperGalileeFree = lat > 33.15 && !onEastBank && !waterHit && lon >= 35.15 && lon <= 35.62;
  const shiloh = [GEOM.places['place-shiloh'].lon, GEOM.places['place-shiloh'].lat];
  const distToShilohDeg = Math.hypot(lon - shiloh[0], lat - shiloh[1]);
  const inAllottedWest3 = ALLOTTED_WEST_3.filter((tid) => {
    const mp = GEOM.tribes[tid]?.kind === 'polygon' ? GEOM.fills[tid]?.coordinates : GEOM.tribes[tid]?.halo?.mask;
    return inMultiPoly(pt, mp);
  });
  return { waterHit, onEastBank, inUnallotted7, isUpperGalileeFree, distToShilohDeg, inAllottedWest3 };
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
    await sleep(80);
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
    const triggerY = isMobilePortrait ? (col ? col.getBoundingClientRect().bottom + 24 : 320) : Math.max(120, window.innerHeight * 0.58);
    const el = document.querySelector('#scene-' + String(${sceneNum}).padStart(2, '0'));
    if (!el) return;
    const r = el.getBoundingClientRect();
    const span = Math.max(120, r.height - 80);
    const desiredTop = triggerY - ${targetProgress} * span;
    window.scrollTo({ top: Math.max(0, window.scrollY + (r.top - desiredTop)), behavior: 'instant' });
  })()`);
  await sleep(90);
  await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
  await sleep(40);
}

async function scrollToSceneBottomFooter(browser, sceneNum) {
  // Position #scene-20 bottom footer directly below map frame on mobile portrait (matching user-2 screenshot)
  await browser.evaluate(`(() => {
    const frame = document.querySelector('.jld-story-map-col .jld-map-frame');
    const el = document.querySelector('#scene-' + String(${sceneNum}).padStart(2, '0'));
    const foot = el?.querySelector('.jld-scene-foot') || el;
    if (!frame || !foot) return;
    const fRect = frame.getBoundingClientRect();
    const tRect = foot.getBoundingClientRect();
    const targetTop = fRect.bottom + 8;
    window.scrollTo({ top: Math.max(0, window.scrollY + (tRect.top - targetTop)), behavior: 'instant' });
  })()`);
  await sleep(90);
  await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
  await sleep(40);
}

async function inspectSvgFrame(browser) {
  return browser.evaluate(`(() => {
    const frames = [...document.querySelectorAll('.jld-map-frame')];
    const frame = frames
      .map((el) => {
        const r = el.getBoundingClientRect();
        const w = Math.max(0, Math.min(innerWidth, r.right) - Math.max(0, r.left));
        const h = Math.max(0, Math.min(innerHeight, r.bottom) - Math.max(0, r.top));
        return { el, area: w * h };
      })
      .sort((a, b) => b.area - a.area)[0]?.el ?? null;
    const svg = frame?.querySelector('svg.jld-map-svg');
    if (!svg) return { error: 'no svg' };
    const ctm = svg.getScreenCTM();
    const scaleCssPerSvg = ctm ? ctm.a : 0.2;

    // 1. Surveyors SVG coords
    const surveyors = [...svg.querySelectorAll('.jld-surveyor')].map((g, idx) => {
      const m = /translate\\(([-\\d.]+)[,\\s]+([-\\d.]+)\\)/.exec(g.getAttribute('transform') || '');
      return { idx, px: m ? Number(m[1]) : NaN, py: m ? Number(m[2]) : NaN, opacity: Number(g.getAttribute('opacity') ?? 1) };
    });

    // 2. Straight artificial edges in clipPaths and #layer-fills-halos-* > path (excluding outer relief bbox)
    const parsePathStraightEdges = (dStr, scale) => {
      const hits = [];
      const cmds = [...(dStr || '').matchAll(/[ML]\\s*([-\\d.]+)[,\\s]+([-\\d.]+)/g)];
      for (let i = 1; i < cmds.length; i++) {
        const x1 = Number(cmds[i - 1][1]), y1 = Number(cmds[i - 1][2]);
        const x2 = Number(cmds[i][1]), y2 = Number(cmds[i][2]);
        // Skip outer relief frame edges
        const onFrame = (x1 <= 15 && x2 <= 15) || (x1 >= 2608 && x2 >= 2608) || (y1 <= 15 && y2 <= 15) || (y1 >= 4296 && y2 >= 4296);
        if (onFrame) continue;
        const dxCss = Math.abs(x2 - x1) * scale;
        const dyCss = Math.abs(y2 - y1) * scale;
        if ((dxCss <= 2 && dyCss > 80) || (dyCss <= 2 && dxCss > 80)) {
          hits.push({ x1, y1, x2, y2, dxCss: +dxCss.toFixed(1), dyCss: +dyCss.toFixed(1) });
        }
      }
      return hits;
    };

    const clipEdges = [];
    for (const cp of svg.querySelectorAll('defs clipPath[id*="bank-clip"] path')) {
      const cpId = cp.parentElement?.id || '';
      const dStr = cp.getAttribute('d') || '';
      const straights = parsePathStraightEdges(dStr, scaleCssPerSvg);
      if (straights.length) clipEdges.push({ clipId: cpId, straights });
    }

    const fillEdges = [];
    for (const p of svg.querySelectorAll('[id^="layer-fills-halos-"] path')) {
      const straights = parsePathStraightEdges(p.getAttribute('d') || '', scaleCssPerSvg);
      if (straights.length) fillEdges.push({ id: p.getAttribute('data-tribe-fill') || '', straights });
    }

    // Check bank clip geometric sanity via SVG coordinates of Shiloh vs Heshbon
    const parseRing = (dStr) => [...(dStr || '').matchAll(/[ML]\\s*([-\\d.]+)[,\\s]+([-\\d.]+)/g)].map(m => [Number(m[1]), Number(m[2])]);
    const pipSvg = (pt, ring) => {
      let inside = false;
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const xi = ring[i][0], yi = ring[i][1], xj = ring[j][0], yj = ring[j][1];
        if (((yi > pt[1]) !== (yj > pt[1])) && (pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi)) inside = !inside;
      }
      return inside;
    };
    const westClipPath = svg.querySelector('defs clipPath[id*="bank-clip"][id$="-west"] path')?.getAttribute('d') || '';
    const eastClipPath = svg.querySelector('defs clipPath[id*="bank-clip"][id$="-east"] path')?.getAttribute('d') || '';
    const westRingSvg = parseRing(westClipPath);
    const eastRingSvg = parseRing(eastClipPath);
    // Shiloh ~ (35.29, 32.06), Heshbon ~ (35.80, 31.80) in SVG px (~1230, ~2176 and ~1600, ~2400 -> test via unprojected centers in node instead, return rings)

    // 3. Boundaries brightness & luminance in current theme
    const isDark = document.documentElement.dataset.theme === 'dark';
    const relLum = (cssColor) => {
      const m = /rgb\\(\\s*(\\d+),\\s*(\\d+),\\s*(\\d+)/.exec(cssColor || '');
      if (!m) return null;
      const [r, g, b] = [Number(m[1]), Number(m[2]), Number(m[3])].map((c) => {
        const s = c / 255;
        return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const tribeBoundaries = [];
    for (const g of svg.querySelectorAll('[data-tribe-boundary]')) {
      const tid = g.getAttribute('data-tribe-boundary');
      const gOp = Number(getComputedStyle(g).opacity ?? g.getAttribute('opacity') ?? 1);
      const paths = [...g.querySelectorAll('path')];
      const mainPaths = paths.filter((p) => !p.classList.contains('jld-boundary-casing'));
      const hasCasing = paths.some((p) => p.classList.contains('jld-boundary-casing'));
      let maxEffOp = 0;
      let maxLum = 0;
      for (const p of mainPaths) {
        const cs = getComputedStyle(p);
        const sOp = Number(cs.strokeOpacity ?? p.getAttribute('stroke-opacity') ?? 1) * gOp;
        maxEffOp = Math.max(maxEffOp, sOp);
        const lum = relLum(cs.stroke);
        if (lum !== null) maxLum = Math.max(maxLum, lum);
      }
      if (mainPaths.length > 0) {
        tribeBoundaries.push({ tid, pathCount: mainPaths.length, hasCasing, maxEffOp: +maxEffOp.toFixed(2), maxLum: +maxLum.toFixed(3) });
      }
    }

    const activeScene = Number(document.querySelector('.jld-scene.is-active')?.getAttribute('data-scene') || 0);
    const leviteCount = svg.querySelectorAll('#layer-markers-story .jld-levite-marker, #layer-markers-story .jld-marker-anchor').length;
    const gapEndCount = svg.querySelectorAll('.jld-boundary-gap-end').length;
    const legendText = frame.querySelector('.jld-map-legend-body')?.textContent || frame.querySelector('.jld-map-legend')?.textContent || '';

    const invSvgCtm = ctm ? ctm.inverse() : null;
    const tribeLabels = [];
    if (invSvgCtm) {
      for (const g of svg.querySelectorAll('.jld-labels-layer g[data-lbl-id^="lbl-allot-"]')) {
        const lid = g.getAttribute('data-lbl-id') || '';
        const txtEl = g.querySelector('.jld-map-label--tribe') || g;
        const r = g.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) continue;
        const pt = svg.createSVGPoint();
        pt.x = r.left + r.width / 2;
        pt.y = r.top + r.height / 2;
        const svgPt = pt.matrixTransform(invSvgCtm);
        const rawAx = Number(g.getAttribute('data-anchor-x'));
        const rawAy = Number(g.getAttribute('data-anchor-y'));
        tribeLabels.push({
          tid: lid.replace(/^lbl-/, ''),
          text: (txtEl.textContent || '').trim(),
          hasLeader: g.getAttribute('data-has-leader') === '1',
          anchorSvgX: Number.isFinite(rawAx) ? rawAx : svgPt.x,
          anchorSvgY: Number.isFinite(rawAy) ? rawAy : svgPt.y,
          svgX: svgPt.x,
          svgY: svgPt.y,
        });
      }
    }

    const mapTexts = [];
    for (const tEl of svg.querySelectorAll('.jld-labels-root text, text.jld-map-label')) {
      const gHost = tEl.closest('[data-lbl-id]') || tEl;
      const gCs = getComputedStyle(gHost);
      const tCs = getComputedStyle(tEl);
      if (gCs.display === 'none' || gCs.visibility === 'hidden' || Number(gCs.opacity) === 0) continue;
      if (tCs.display === 'none' || tCs.visibility === 'hidden' || Number(tCs.opacity) === 0) continue;
      const tr = tEl.getBoundingClientRect();
      if (tr.width <= 0 || tr.height <= 0) continue;
      const tCtm = tEl.getScreenCTM();
      const ptScale = tCtm ? Math.hypot(tCtm.a, tCtm.b) : 1;
      const rawFs = parseFloat(tCs.fontSize) || 0;
      const fontPx = +(rawFs * ptScale).toFixed(2);
      const cls = tEl.getAttribute('class') || '';
      mapTexts.push({
        cls,
        text: (tEl.textContent || '').trim(),
        isTribe: cls.includes('jld-map-label--tribe'),
        fontPx,
      });
    }

    return {
      activeScene,
      isDark,
      scaleCssPerSvg: +scaleCssPerSvg.toFixed(4),
      surveyors,
      clipEdges,
      fillEdges,
      westRingSvg: westRingSvg.slice(0, 6), // sample check + full test below
      westClipValid: westRingSvg.length > 10 && eastRingSvg.length > 10 ? { westLen: westRingSvg.length, eastLen: eastRingSvg.length, westSamplePt: pipSvg([1200, 2200], westRingSvg), eastSamplePt: pipSvg([1600, 2400], eastRingSvg), westInEast: pipSvg([1600, 2400], westRingSvg), eastInWest: pipSvg([1200, 2200], eastRingSvg) } : null,
      tribeBoundaries,
      tribeLabels,
      mapTexts,
      leviteCount,
      gapEndCount,
      legendHasDisconnect: legendText.includes('斷開：中間的地方還找不到'),
    };
  })()`);
}

async function routeAndWait(b, hash = '') {
  await b.evaluate(`(() => {
    const next = ${JSON.stringify(hash)};
    if (next) location.hash = next;
    else if (location.hash) history.replaceState(null, '', location.pathname + location.search);
  })()`);
  await b.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
  await sleep(90);
}

const EAST_BANK_TRIBES = new Set(['allot-reuben', 'allot-gad', 'allot-manasseh-east']);
const LOT_7_TRIBES = ['allot-benjamin', 'allot-simeon', 'allot-zebulun', 'allot-issachar', 'allot-asher', 'allot-naphtali', 'allot-dan'];

function isTribeLabelCenterInsideOwn(tid, lon, lat) {
  const pt = [lon, lat];
  const waterHit = WATER_POLYS.find((w) => pipRing(pt, w.ring))?.id || null;
  if (waterHit) return { ok: false, reason: 'water:' + waterHit };
  const onEast = pipRing(pt, BANK_RINGS.eastRing);
  const expectEast = EAST_BANK_TRIBES.has(tid);
  if (expectEast && !onEast) return { ok: false, reason: 'crossedWestOfJordan' };
  if (!expectEast && onEast) return { ok: false, reason: 'crossedEastOfJordan' };
  const t = GEOM.tribes[tid];
  const ownPoly = t?.kind === 'polygon' ? GEOM.fills[tid]?.coordinates : t?.halo?.mask;
  if (inMultiPoly(pt, ownPoly)) return { ok: true };
  if (tid === 'allot-simeon' && inMultiPoly(pt, GEOM.fills['allot-judah']?.coordinates)) {
    return { ok: true };
  }
  return { ok: false, reason: 'outsideOwnTerritory' };
}

function isTribeCalloutAllowedOnSnap(tid, lon, lat) {
  const pt = [lon, lat];
  const waterHit = WATER_POLYS.find((w) => pipRing(pt, w.ring))?.id || null;
  const onEast = pipRing(pt, BANK_RINGS.eastRing);
  const expectEast = EAST_BANK_TRIBES.has(tid);
  if (expectEast && !onEast) return { ok: false, reason: 'calloutCrossedWestOfJordan' };
  if (!expectEast && onEast) return { ok: false, reason: 'calloutCrossedEastOfJordan' };
  if (waterHit) {
    if (!expectEast && waterHit === 'mediterranean') return { ok: true };
    return { ok: false, reason: 'calloutWater:' + waterHit };
  }
  return { ok: true };
}

async function runAudit() {
  const results = {
    generatedAt: new Date().toISOString(),
    viewports: {},
    summary: {
      surveyorEastBank: 0,
      surveyorOnWater: 0,
      surveyorGatherOutOfRange: 0,
      surveyorSpreadOutOfUnallotted: 0,
      straightArtificialClipOrFillEdges: 0,
      invertedBankClip: 0,
      lowContrastOrHiddenBorders: 0,
      scene20BottomMissingCities: 0,
      missingOpenEndpointMarkers: 0,
      missingDisconnectLegend: 0,
      tribeLabelOutsideOwnTerritory: 0,
      scene17MissingLotTribes: 0,
      belowGoalMinFontSizeCount: 0,
    },
  };

  for (const vp of VIEWPORTS) {
    const browser = await launch(vp);
    try {
      await browser.send('Page.navigate', { url: APP_URL });
      await waitReady(browser);
      await browser.evaluate("document.documentElement.dataset.motion = 'on'");
      await clearOverlays(browser);

      const vpOut = { surveyors: [], straightEdges: [], clipChecks: [], borders: [], scene20Bottom: null };

      // Theme test helper
      const setTheme = async (theme) => {
        await browser.evaluate(`document.documentElement.dataset.theme = ${JSON.stringify(theme)}; window.dispatchEvent(new Event('resize'));`);
        await sleep(80);
        await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
      };

      // --- Part A: Surveyors (Scenes 6, 7, 8, 9) in dark theme ---
      await setTheme('dark');
      const framesToTest = [
        { s: 6, p: 0.45, phase: 'pre' },
        { s: 7, p: 0.05, phase: 'gather' },
        { s: 7, p: 0.28, phase: 'travel' },
        { s: 7, p: 0.50, phase: 'travel' },
        { s: 7, p: 0.72, phase: 'travel' },
        { s: 7, p: 0.88, phase: 'spread' },
        { s: 8, p: 0.45, phase: 'stop' },
        { s: 9, p: 0.06, phase: 'spread' },
        { s: 9, p: 0.38, phase: 'travel' },
        { s: 9, p: 0.64, phase: 'travel' },
        { s: 9, p: 0.89, phase: 'gather' },
      ];
      for (const f of framesToTest) {
        await scrollToSceneProgress(browser, f.s, f.p);
        const snap = await inspectSvgFrame(browser);
        let eastCount = 0, waterCount = 0, gatherOut = 0, spreadOut = 0;
        const badDetails = [];
        for (const sv of snap.surveyors || []) {
          if (!Number.isFinite(sv.px) || !Number.isFinite(sv.py)) continue;
          const [lon, lat] = unproject(sv.px, sv.py);
          const cls = classifyCoord(lon, lat);
          if (cls.onEastBank) { eastCount++; badDetails.push({ idx: sv.idx, reason: 'eastBank', lon: +lon.toFixed(3), lat: +lat.toFixed(3) }); }
          if (cls.waterHit) { waterCount++; badDetails.push({ idx: sv.idx, reason: 'water:' + cls.waterHit, lon: +lon.toFixed(3), lat: +lat.toFixed(3) }); }
          if (f.phase === 'gather') {
            if (cls.distToShilohDeg > 0.48 || cls.onEastBank || cls.waterHit || cls.inAllottedWest3.includes('allot-judah')) {
              gatherOut++;
              badDetails.push({ idx: sv.idx, reason: 'gatherOut', dist: +cls.distToShilohDeg.toFixed(3), lon: +lon.toFixed(3), lat: +lat.toFixed(3) });
            }
          }
          if (f.phase === 'spread' || f.phase === 'stop') {
            const validSpread = (cls.inUnallotted7.length > 0 || cls.isUpperGalileeFree) && !cls.onEastBank && !cls.waterHit && cls.inAllottedWest3.length === 0;
            if (!validSpread) {
              spreadOut++;
              badDetails.push({ idx: sv.idx, reason: 'spreadOut:' + cls.inAllottedWest3.join(','), lon: +lon.toFixed(3), lat: +lat.toFixed(3) });
            }
          }
        }
        results.summary.surveyorEastBank += eastCount;
        results.summary.surveyorOnWater += waterCount;
        results.summary.surveyorGatherOutOfRange += gatherOut;
        results.summary.surveyorSpreadOutOfUnallotted += spreadOut;
        vpOut.surveyors.push({ ...f, activeScene: snap.activeScene, count: (snap.surveyors || []).length, eastCount, waterCount, gatherOut, spreadOut, badDetails });

        if (snap.clipEdges?.length || snap.fillEdges?.length) {
          vpOut.straightEdges.push({ loc: `scene-${f.s}-p${f.p}`, clipEdges: snap.clipEdges, fillEdges: snap.fillEdges });
          results.summary.straightArtificialClipOrFillEdges += (snap.clipEdges?.length || 0) + (snap.fillEdges?.length || 0);
        }
        if (snap.westClipValid && (!snap.westClipValid.westSamplePt || !snap.westClipValid.eastSamplePt || snap.westClipValid.westInEast || snap.westClipValid.eastInWest)) {
          vpOut.clipChecks.push({ loc: `scene-${f.s}`, westClipValid: snap.westClipValid });
          results.summary.invertedBankClip++;
        }
      }

      // --- Part B: Scenes 17, 18, 19, 20 (start + bottom), 21 in Dark & Light ---
      for (const theme of ['dark', 'light']) {
        await setTheme(theme);
        for (const s of [17, 18, 19, 20, 21]) {
          await scrollToSceneProgress(browser, s, 0.25);
          const snap = await inspectSvgFrame(browser);
          const weak = (snap.tribeBoundaries || []).filter((tb) => {
            if (tb.maxEffOp < 0.55) return true;
            if (theme === 'dark' && !tb.hasCasing && tb.maxLum < 0.12) return true;
            return false;
          });
          if (weak.length) results.summary.lowContrastOrHiddenBorders += weak.length;
          if (snap.gapEndCount === 0) results.summary.missingOpenEndpointMarkers++;
          if (!snap.legendHasDisconnect) results.summary.missingDisconnectLegend++;
          if (snap.clipEdges?.length || snap.fillEdges?.length) {
            vpOut.straightEdges.push({ loc: `${theme}-scene-${s}`, clipEdges: snap.clipEdges, fillEdges: snap.fillEdges });
            results.summary.straightArtificialClipOrFillEdges += (snap.clipEdges?.length || 0) + (snap.fillEdges?.length || 0);
          }
          vpOut.borders.push({
            theme,
            loc: `scene-${s}`,
            activeScene: snap.activeScene,
            tribesDrawn: (snap.tribeBoundaries || []).length,
            weakCount: weak.length,
            weakSample: weak.slice(0, 4),
            gapEndCount: snap.gapEndCount,
            legendHasDisconnect: snap.legendHasDisconnect,
            leviteCount: snap.leviteCount,
          });
        }

        // Scene 20 bottom scroll check
        if (vp.id === 'mobile-390x844') {
          await scrollToSceneBottomFooter(browser, 20);
          const snapBottom = await inspectSvgFrame(browser);
          const failed = snapBottom.activeScene !== 20 || snapBottom.leviteCount < 1;
          if (failed) results.summary.scene20BottomMissingCities++;
          vpOut.scene20Bottom = { theme, activeScene: snapBottom.activeScene, leviteCount: snapBottom.leviteCount, failed };
        }
      }

      // --- Part C: Workbench 3 tabs unselected in Dark & Light ---
      await routeAndWait(browser, '#tab-split');
      await clearOverlays(browser);
      await browser.evaluate(`(() => {
        const wb = document.querySelector('#workbench-section');
        if (wb) window.scrollTo({ top: window.scrollY + wb.getBoundingClientRect().top - 56, behavior: 'instant' });
      })()`);
      await sleep(120);
      for (const theme of ['dark', 'light']) {
        await setTheme(theme);
        for (const tab of ['split', 'live', 'taken']) {
          await browser.evaluate(`(() => {
            document.querySelector('#tab-btn-${tab}')?.click();
          })()`);
          await sleep(120);
          await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
          const snap = await inspectSvgFrame(browser);
          const weak = (snap.tribeBoundaries || []).filter((tb) => {
            if (tb.maxEffOp < 0.5) return true;
            if (theme === 'dark' && !tb.hasCasing && tb.maxLum < 0.12) return true;
            return false;
          });
          if (weak.length) results.summary.lowContrastOrHiddenBorders += weak.length;
          if (snap.gapEndCount === 0) results.summary.missingOpenEndpointMarkers++;
          if (snap.clipEdges?.length || snap.fillEdges?.length) {
            vpOut.straightEdges.push({ loc: `${theme}-wb-${tab}`, clipEdges: snap.clipEdges, fillEdges: snap.fillEdges });
            results.summary.straightArtificialClipOrFillEdges += (snap.clipEdges?.length || 0) + (snap.fillEdges?.length || 0);
          }
          vpOut.borders.push({
            theme,
            loc: `wb-${tab}`,
            tribesDrawn: (snap.tribeBoundaries || []).length,
            weakCount: weak.length,
            weakSample: weak.slice(0, 4),
            gapEndCount: snap.gapEndCount,
            legendHasDisconnect: snap.legendHasDisconnect,
          });
        }
      }

      // --- Part D: All 21 Scenes & Workbench 3 Tabs Tribe Label Containment + Scene 17 7 Lots + GOAL §5 Font Sizes ---
      await setTheme('dark');
      vpOut.tribeLabels = [];
      vpOut.smallFonts = [];
      const isMobileMin = vp.width < 1024;
      const checkTribeLabelsOnSnap = (loc, snap, requireAll7 = false) => {
        const badLabels = [];
        const present = new Set();
        for (const tl of snap.tribeLabels || []) {
          present.add(tl.tid);
          const [lon, lat] = unproject(tl.svgX, tl.svgY);
          if (tl.hasLeader) {
            const [aLon, aLat] = unproject(tl.anchorSvgX, tl.anchorSvgY);
            const anchorChk = isTribeLabelCenterInsideOwn(tl.tid, aLon, aLat);
            const calloutChk = isTribeCalloutAllowedOnSnap(tl.tid, lon, lat);
            if (!anchorChk.ok) {
              badLabels.push({ tid: tl.tid, text: tl.text, reason: 'anchor:' + anchorChk.reason, lon: +aLon.toFixed(3), lat: +aLat.toFixed(3) });
              results.summary.tribeLabelOutsideOwnTerritory++;
            } else if (!calloutChk.ok) {
              badLabels.push({ tid: tl.tid, text: tl.text, reason: calloutChk.reason, lon: +lon.toFixed(3), lat: +lat.toFixed(3) });
              results.summary.tribeLabelOutsideOwnTerritory++;
            }
          } else {
            const chk = isTribeLabelCenterInsideOwn(tl.tid, lon, lat);
            if (!chk.ok) {
              badLabels.push({ tid: tl.tid, text: tl.text, reason: chk.reason, lon: +lon.toFixed(3), lat: +lat.toFixed(3) });
              results.summary.tribeLabelOutsideOwnTerritory++;
            }
          }
        }
        const smallTexts = [];
        for (const mt of snap.mapTexts || []) {
          const reqMin = mt.isTribe ? 15 : isMobileMin ? 14 : 13;
          if (mt.fontPx < reqMin - 0.1) {
            smallTexts.push({ ...mt, reqMin });
            results.summary.belowGoalMinFontSizeCount++;
          }
        }
        if (smallTexts.length) vpOut.smallFonts.push({ loc, smallTexts });
        const missing7 = requireAll7 ? LOT_7_TRIBES.filter((id) => !present.has(id)) : [];
        if (missing7.length) results.summary.scene17MissingLotTribes += missing7.length;
        if (badLabels.length || missing7.length) {
          vpOut.tribeLabels.push({ loc, badLabels, missing7 });
        }
      };

      for (let s = 1; s <= 21; s++) {
        if (s === 17 && vp.width < 1024) {
          // 手機版第 17 幕採兩段揭示七鬮（先南後北），合起來各捲動位置出現全部七鬮即通過
          const presentUnion = new Set();
          for (const [idx, prog] of [0.22, 0.50, 0.78].entries()) {
            await scrollToSceneProgress(browser, s, prog);
            await sleep(450);
            const snap = await inspectSvgFrame(browser);
            checkTribeLabelsOnSnap(`scene-17-s${idx + 1}`, snap, false);
            for (const t of snap.tribeLabels || []) presentUnion.add(t.tid);
          }
          const missing7 = LOT_7_TRIBES.filter((id) => !presentUnion.has(id));
          if (missing7.length) {
            results.summary.scene17MissingLotTribes += missing7.length;
            vpOut.tribeLabels.push({ loc: 'scene-17-union', badLabels: [], missing7 });
          }
          continue;
        }
        await scrollToSceneProgress(browser, s, 0.30);
        await sleep(380);
        const snap = await inspectSvgFrame(browser);
        checkTribeLabelsOnSnap(`scene-${s}`, snap, s === 17);
      }

      await routeAndWait(browser, '#tab-split');
      await clearOverlays(browser);
      await browser.evaluate(`(() => {
        const wb = document.querySelector('#workbench-section');
        if (wb) window.scrollTo({ top: window.scrollY + wb.getBoundingClientRect().top - 56, behavior: 'instant' });
      })()`);
      await sleep(120);
      for (const tab of ['split', 'live', 'taken']) {
        await browser.evaluate(`document.querySelector('#tab-btn-${tab}')?.click()`);
        await sleep(120);
        await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
        const snap = await inspectSvgFrame(browser);
        checkTribeLabelsOnSnap(`wb-${tab}`, snap, false);
      }

      results.viewports[vp.id] = vpOut;
    } finally {
      await browser.close();
    }
  }

  writeFileSync(OUT_JSON, JSON.stringify(results, null, 2), 'utf8');
  console.log('P5C Audit Summary:', JSON.stringify(results.summary, null, 2));
}

runAudit().catch((e) => {
  console.error(e);
  process.exit(1);
});
