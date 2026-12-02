import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch, sleep } from './cdp-headless.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const APP_URL = pathToFileURL(resolve(ROOT, 'dist/index.html')).href;

const OUT_ARG = process.argv.find((a) => a.startsWith('--out='));
const OUT_JSON = resolve(ROOT, OUT_ARG ? OUT_ARG.slice(6) : 'tools/out/P5B/label-proximity-audit.json');
mkdirSync(dirname(OUT_JSON), { recursive: true });

const VIEWPORTS = [
  { id: 'desktop-1440x900', label: '桌機 1440×900', width: 1440, height: 900, mobile: false, dpr: 1 },
  { id: 'mobile-390x844', label: '手機直式 390×844', width: 390, height: 844, mobile: true, dpr: 1 },
  { id: 'mobile-landscape-844x390', label: '手機橫式 844×390', width: 844, height: 390, mobile: true, dpr: 1 },
];
const TABS = ['split', 'live', 'taken'];
const SELECTIONS = [
  { id: 'unselected', query: null, label: null },
  { id: 'base-gezer', query: '基色', label: '基色' },
  { id: 'tribe-ephraim', query: '以法蓮', label: '以法蓮' },
  { id: 'levite-hebron', query: '希伯崙', label: '希伯崙' },
];

async function waitReady(browser) {
  const deadline = Date.now() + 12000;
  while (Date.now() < deadline) {
    const ok = await browser
      .evaluate("document.readyState === 'complete' && !!document.querySelector('.jld-story') && !!document.querySelector('.jld-map-frame')")
      .catch(() => false);
    if (ok) {
      await browser.evaluate('Promise.race([document.fonts.ready.catch(()=>{}), new Promise(r=>setTimeout(r,1200))])').catch(() => {});
      await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))').catch(() => {});
      return;
    }
    await sleep(100);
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

function browserMeasureLabels(viewportId, screenName, isMobile) {
  const round = (n) => Math.round(n * 100) / 100;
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
  if (!svg) return { error: 'no svg', labelsChecked: 0, overLimitNoLeader: [], areaTooFarNoLeader: [], landOnWater: [], missingAnchorAttrs: 0 };

  const textLayer = svg.querySelector('.jld-labels-layer');
  const layerCtm = textLayer?.getScreenCTM() ?? svg.getScreenCTM();
  if (!layerCtm) return { error: 'no ctm', labelsChecked: 0, overLimitNoLeader: [], areaTooFarNoLeader: [], landOnWater: [], missingAnchorAttrs: 0 };

  const waterPaths = [...svg.querySelectorAll('.jld-water-poly')].map((p, idx) => ({
    el: p,
    waterId: p.getAttribute('data-water-id') || ['mediterranean', 'galilee', 'dead-sea'][idx] || `water-${idx}`,
  }));
  const waterInvCtm = (waterPaths[0]?.el.getScreenCTM() ?? layerCtm).inverse();

  const leaderLines = [...svg.querySelectorAll('.jld-leaders-layer line')].map((line) => ({
    x1: Number(line.getAttribute('x1')),
    y1: Number(line.getAttribute('y1')),
    x2: Number(line.getAttribute('x2')),
    y2: Number(line.getAttribute('y2')),
  }));

  const markerAnchors = [...svg.querySelectorAll('.jld-marker-anchor')].map((a) => {
    const m = /translate\(([-\d.]+)[,\s]+([-\d.]+)\)/.exec(a.getAttribute('transform') || '');
    const body = a.querySelector('.jld-marker-body');
    const br = body?.getBoundingClientRect();
    return {
      ax: m ? Number(m[1]) : NaN,
      ay: m ? Number(m[2]) : NaN,
      rCss: br && br.width > 0 ? Math.max(br.width, br.height) / 2 : 0,
      aria: a.getAttribute('aria-label') || '',
    };
  });

  const maxGap = isMobile ? 8 : 10;
  let labelsChecked = 0;
  let missingAnchorAttrs = 0;
  const overLimitNoLeader = [];
  const areaTooFarNoLeader = [];
  const landOnWater = [];

  for (const anchorG of svg.querySelectorAll('.jld-labels-root .jld-labels-layer > g')) {
    const lblId = anchorG.getAttribute('data-lbl-id') || '';
    const txt = anchorG.querySelector('text.jld-map-label');
    if (!txt) continue;
    const style = getComputedStyle(anchorG);
    if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) continue;
    const r = txt.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;

    labelsChecked++;
    const hasAttr = anchorG.hasAttribute('data-anchor-x') && anchorG.hasAttribute('data-anchor-y');
    if (!hasAttr) missingAnchorAttrs++;

    const rawAx = anchorG.getAttribute('data-anchor-x');
    const rawAy = anchorG.getAttribute('data-anchor-y');
    let ax = rawAx !== null && rawAx !== '' ? Number(rawAx) : NaN;
    let ay = rawAy !== null && rawAy !== '' ? Number(rawAy) : NaN;
    if (!Number.isFinite(ax) || !Number.isFinite(ay)) {
      const m = /translate\(([-\d.]+)[,\s]+([-\d.]+)\)/.exec(anchorG.getAttribute('transform') || '');
      if (!m) continue;
      ax = Number(m[1]);
      ay = Number(m[2]);
    }

    const cls = txt.getAttribute('class') || '';
    const isWaterLabel =
      anchorG.getAttribute('data-land-water-role') === 'water' ||
      lblId.startsWith('nat-sea-') ||
      cls.includes('--water-major') && (txt.textContent === '大海' || txt.textContent === '基尼烈海' || txt.textContent === '鹽海');
    const isAreaLabel =
      anchorG.getAttribute('data-anchor-kind') === 'area' ||
      (!anchorG.hasAttribute('data-anchor-kind') &&
        (cls.includes('--tribe') || cls.includes('--unconq') || cls.includes('--region') || cls.includes('--valley') || cls.includes('--water')));

    // Project SVG anchor point to screen CSS px using textLayer's CTM (includes SVG viewBox!)
    const sp = svg.createSVGPoint();
    sp.x = ax;
    sp.y = ay;
    const scr = sp.matrixTransform(layerCtm);

    const dx = Math.max(0, r.left - scr.x, scr.x - r.right);
    const dy = Math.max(0, r.top - scr.y, scr.y - r.bottom);
    const edgeDistCss = round(Math.hypot(dx, dy));

    let symR = Number(anchorG.getAttribute('data-symbol-r'));
    if (!Number.isFinite(symR) || symR <= 0) {
      if (isAreaLabel) {
        symR = 0;
      } else {
        const matched = markerAnchors.find((m) => Number.isFinite(m.ax) && Math.hypot(m.ax - ax, m.ay - ay) < 2);
        symR = matched && matched.rCss > 0 ? round(matched.rCss) : cls.includes('--selected') ? 18 : cls.includes('--mtn') ? 8.5 : 9.5;
      }
    }

    const attrLeader = anchorG.getAttribute('data-has-leader');
    let hasLeader = attrLeader === '1';
    if (attrLeader === null) {
      const vb = svg.viewBox?.baseVal;
      const svgScale = vb && vb.width > 0 ? svg.getBoundingClientRect().width / vb.width : 1;
      const nearPx = (symR + 14) / Math.max(0.05, svgScale);
      hasLeader = leaderLines.some((ln) => Math.hypot(ln.x1 - ax, ln.y1 - ay) <= nearPx);
    }

    const limitCss = round(symR + maxGap);
    if (!isAreaLabel && !hasLeader && edgeDistCss > limitCss) {
      overLimitNoLeader.push({
        viewport: viewportId,
        screen: screenName,
        id: lblId,
        text: txt.textContent?.trim() || '',
        symR,
        limitCss,
        edgeDistCss,
      });
    } else if (isAreaLabel && !hasLeader && edgeDistCss > 48) {
      areaTooFarNoLeader.push({
        viewport: viewportId,
        screen: screenName,
        id: lblId,
        text: txt.textContent?.trim() || '',
        edgeDistCss,
      });
    }

    // Water overlap check for all non-sea/lake labels
    if (!isWaterLabel && waterPaths.length > 0) {
      const xs = [r.left + 2, (r.left + r.right) / 2, r.right - 2];
      const ys = [r.top + 2, (r.top + r.bottom) / 2, r.bottom - 2];
      let hitWater = null;
      outerWater: for (const px of xs) {
        for (const py of ys) {
          const p = svg.createSVGPoint();
          p.x = px;
          p.y = py;
          const svgPt = p.matrixTransform(waterInvCtm);
          for (const wp of waterPaths) {
            if (wp.el.isPointInFill(svgPt)) {
              hitWater = wp.waterId;
              break outerWater;
            }
          }
        }
      }
      const allowTribeMedCallout = cls.includes('--tribe') && hasLeader && hitWater === 'mediterranean';
      if (hitWater && !allowTribeMedCallout) {
        landOnWater.push({
          viewport: viewportId,
          screen: screenName,
          id: lblId,
          text: txt.textContent?.trim() || '',
          waterId: hitWater,
          cls,
          edgeDistCss,
        });
      }
    }
  }

  return { labelsChecked, missingAnchorAttrs, overLimitNoLeader, areaTooFarNoLeader, landOnWater };
}

async function routeAndWait(browser, hash) {
  await browser.evaluate(`(() => {
    const next = ${JSON.stringify(hash)};
    if (next) location.hash = next;
    else if (location.hash) history.replaceState(null, '', location.pathname + location.search);
  })()`);
  await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
  await sleep(90);
}

const allOverLimitNoLeader = [];
const allAreaTooFarNoLeader = [];
const allLandOnWater = [];
let totalLabelsChecked = 0;
let totalMissingAnchorAttrs = 0;
let totalScreensChecked = 0;

for (const vp of VIEWPORTS) {
  const b = await launch(vp);
  try {
    await b.send('Page.navigate', { url: APP_URL });
    await waitReady(b);
    await b.evaluate("document.documentElement.dataset.motion = 'off'");
    await sleep(100);

    for (let s = 1; s <= 21; s++) {
      const id = `scene-${String(s).padStart(2, '0')}`;
      await routeAndWait(b, `#scene-${s}`);
      await b.evaluate(`document.querySelectorAll('#${id} .jld-verse-more').forEach(el => el.open = true)`);
      await sleep(90);
      const res = await b.evaluate(`(${browserMeasureLabels.toString()})(${JSON.stringify(vp.id)}, ${JSON.stringify(id)}, ${vp.mobile})`);
      await b.evaluate(`document.querySelectorAll('#${id} .jld-verse-more').forEach(el => el.open = false)`);
      totalScreensChecked++;
      totalLabelsChecked += res.labelsChecked || 0;
      totalMissingAnchorAttrs += res.missingAnchorAttrs || 0;
      allOverLimitNoLeader.push(...(res.overLimitNoLeader || []));
      allAreaTooFarNoLeader.push(...(res.areaTooFarNoLeader || []));
      allLandOnWater.push(...(res.landOnWater || []));
    }

    for (const tab of TABS) {
      for (const sel of SELECTIONS) {
        const screenName = `tab-${tab}-${sel.id}`;
        await routeAndWait(b, `#tab-${tab}`);
        await clearOverlays(b);
        await b.evaluate(`(() => {
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
          const input = document.querySelector('#jld-wb-search');
          if (input) { input.value = ''; input.dispatchEvent(new Event('input', { bubbles: true })); }
          document.querySelector('#tab-btn-${tab}')?.click();
          const wb = document.querySelector('#workbench-section');
          if (wb) window.scrollTo({ top: window.scrollY + wb.getBoundingClientRect().top - 56, behavior: 'instant' });
        })()`);
        await sleep(100);
        if (sel.query) {
          await b.evaluate(`(() => {
            const input = document.querySelector('#jld-wb-search');
            input.value = ${JSON.stringify(sel.query)};
            input.dispatchEvent(new Event('input', { bubbles: true }));
            const target = [...document.querySelectorAll('.jld-search-item')].find(el => el.querySelector('span')?.textContent?.trim() === ${JSON.stringify(sel.label)});
            target?.click();
          })()`);
          await sleep(160);
        }
        const res = await b.evaluate(`(${browserMeasureLabels.toString()})(${JSON.stringify(vp.id)}, ${JSON.stringify(screenName)}, ${vp.mobile})`);
        totalScreensChecked++;
        totalLabelsChecked += res.labelsChecked || 0;
        totalMissingAnchorAttrs += res.missingAnchorAttrs || 0;
        allOverLimitNoLeader.push(...(res.overLimitNoLeader || []));
        allAreaTooFarNoLeader.push(...(res.areaTooFarNoLeader || []));
        allLandOnWater.push(...(res.landOnWater || []));
      }
    }
  } finally {
    await b.close();
  }
}

const report = {
  totals: {
    screensChecked: totalScreensChecked,
    labelsChecked: totalLabelsChecked,
    missingAnchorAttrs: totalMissingAnchorAttrs,
    overLimitNoLeaderCount: allOverLimitNoLeader.length,
    areaTooFarNoLeaderCount: allAreaTooFarNoLeader.length,
    landOnWaterCount: allLandOnWater.length,
  },
  overLimitNoLeader: allOverLimitNoLeader,
  areaTooFarNoLeader: allAreaTooFarNoLeader,
  landOnWater: allLandOnWater,
};

writeFileSync(OUT_JSON, JSON.stringify(report, null, 2));
console.log(JSON.stringify(report.totals, null, 2));
if (allOverLimitNoLeader.length) {
  console.log('Sample overLimitNoLeader:', JSON.stringify(allOverLimitNoLeader.slice(0, 12), null, 2));
}
if (allLandOnWater.length) {
  console.log('Sample landOnWater:', JSON.stringify(allLandOnWater.slice(0, 12), null, 2));
}
