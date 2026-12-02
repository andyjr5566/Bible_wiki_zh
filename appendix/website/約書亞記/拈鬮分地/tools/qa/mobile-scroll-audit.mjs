import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch, sleep } from './cdp-headless.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const APP_URL = pathToFileURL(resolve(ROOT, 'dist/index.html')).href;
const OUT_JSON = resolve(ROOT, 'tools/out/P5A/mobile-scroll-audit.json');

mkdirSync(dirname(OUT_JSON), { recursive: true });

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

async function scrollToSceneProgress(browser, sceneNum, targetProgress) {
  await browser.evaluate(`(() => {
    const isMobilePortrait = window.innerWidth < 1024 && !(window.innerHeight <= 460 && window.innerWidth > window.innerHeight);
    const frame = document.querySelector('.jld-story-map-col .jld-map-frame');
    const triggerY = isMobilePortrait ? (frame ? frame.getBoundingClientRect().bottom + 84 : 380) : Math.max(120, window.innerHeight * 0.58);
    const el = document.querySelector('#scene-' + String(${sceneNum}).padStart(2, '0'));
    if (!el) return;
    const r = el.getBoundingClientRect();
    const span = Math.max(120, r.height - 80);
    const desiredTop = triggerY - ${targetProgress} * span;
    const delta = r.top - desiredTop;
    window.scrollTo({ top: Math.max(0, window.scrollY + delta), behavior: 'instant' });
  })()`);
  await sleep(90);
  await browser.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');
  await sleep(60);
}

async function measureSurveyorsAndLabels(browser, tag) {
  return browser.evaluate(`(() => {
    const frame = document.querySelector('.jld-story-map-col .jld-map-frame');
    const svg = frame?.querySelector('svg.jld-map-svg');
    if (!svg) return { tag: ${JSON.stringify(tag)}, error: 'no svg' };
    const activeScene = Number(document.querySelector('.jld-scene.is-active')?.getAttribute('data-scene') || 0);
    const survEls = [...svg.querySelectorAll('.jld-surveyor')];
    let minL = Infinity, minT = Infinity, maxR = -Infinity, maxB = -Infinity;
    const survBoxes = [];
    for (const g of survEls) {
      const r = g.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      minL = Math.min(minL, r.left);
      minT = Math.min(minT, r.top);
      maxR = Math.max(maxR, r.right);
      maxB = Math.max(maxB, r.bottom);
      survBoxes.push({ left: r.left, top: r.top, right: r.right, bottom: r.bottom });
    }
    const lblBoxes = [...svg.querySelectorAll('.jld-map-label')].map((el) => {
      const r = el.getBoundingClientRect();
      return { text: el.textContent?.trim(), cls: el.getAttribute('class') || '', left: r.left, top: r.top, right: r.right, bottom: r.bottom };
    }).filter((b) => b.right > b.left && b.bottom > b.top);
    let labelOverlapCount = 0;
    const overlappingLabels = [];
    for (const s of survBoxes) {
      for (const l of lblBoxes) {
        if (s.right > l.left + 1 && s.left < l.right - 1 && s.bottom > l.top + 1 && s.top < l.bottom - 1) {
          labelOverlapCount++;
          if (overlappingLabels.length < 10) overlappingLabels.push(l.text);
        }
      }
    }
    const w = survBoxes.length ? +(maxR - minL).toFixed(1) : 0;
    const h = survBoxes.length ? +(maxB - minT).toFixed(1) : 0;
    return {
      tag: ${JSON.stringify(tag)},
      activeScene,
      surveyorCount: survBoxes.length,
      clusterWidth: w,
      clusterHeight: h,
      clusterDiameter: +(Math.hypot(w, h)).toFixed(1),
      singleMedianH: survBoxes.length ? +([...survBoxes].map((b) => b.bottom - b.top).sort((a, b) => a - b)[Math.floor(survBoxes.length / 2)]).toFixed(1) : 0,
      labelOverlapCount,
      overlappingLabels,
    };
  })()`);
}

async function runViewportSurveyorAudit(vp) {
  const b = await launch(vp);
  try {
    await b.send('Page.navigate', { url: APP_URL });
    await waitReady(b);
    await clearOverlays(b);

    // Pause mid-scroll without clamping motion off
    await scrollToSceneProgress(b, 7, 0.06);
    await sleep(320); // allow initial camera animateTo to settle if any
    const s7Gather = await measureSurveyorsAndLabels(b, `${vp.label}:s7-gather`);

    await scrollToSceneProgress(b, 7, 0.88);
    const s7Spread = await measureSurveyorsAndLabels(b, `${vp.label}:s7-spread`);

    await scrollToSceneProgress(b, 8, 0.5);
    await sleep(220);
    const s8Static = await measureSurveyorsAndLabels(b, `${vp.label}:s8-books`);

    await scrollToSceneProgress(b, 9, 0.94);
    await sleep(220);
    const s9Gather = await measureSurveyorsAndLabels(b, `${vp.label}:s9-return`);

    // Check symbol pixel sizes across key scenes and workbench
    const symbolAudit = await b.evaluate(`(() => {
      const checkAnchorRadii = (svg, sel) => {
        const res = [];
        for (const a of svg.querySelectorAll(sel)) {
          const body = a.querySelector('.jld-marker-body');
          if (!body) continue;
          const r = body.getBoundingClientRect();
          if (r.width > 0 && r.height > 0) res.push(+Math.max(r.width, r.height).toFixed(1));
        }
        return res.length ? { count: res.length, minPx: Math.min(...res), maxPx: Math.max(...res) } : { count: 0, minPx: 0, maxPx: 0 };
      };
      const storySvg = document.querySelector('.jld-story-map-col svg.jld-map-svg');
      return {
        storyStaticAnchors: storySvg ? checkAnchorRadii(storySvg, '.jld-marker-anchor') : null,
      };
    })()`);

    return { viewport: vp.label, s7Gather, s7Spread, s8Static, s9Gather, symbolAudit };
  } finally {
    await b.close();
  }
}

async function runMobileScrollAndTouchAudit() {
  const b = await launch({ width: 390, height: 844, mobile: true, dpr: 3 });
  try {
    await b.send('Page.navigate', { url: APP_URL });
    await waitReady(b);
    await clearOverlays(b);

    // Install LongTask PerformanceObserver + DOM rebuild MutationObserver inside page
    await b.evaluate(`(() => {
      window.__p5aAudit = {
        longTasks: [],
        svgRebuilds: [],
        frames: [],
      };
      try {
        const po = new PerformanceObserver((list) => {
          for (const e of list.getEntries()) {
            window.__p5aAudit.longTasks.push({ start: e.startTime, duration: e.duration });
          }
        });
        po.observe({ type: 'longtask', buffered: true });
      } catch {}
      const dyn = document.querySelector('.jld-story-map-col .jld-map-dynamic');
      if (dyn) {
        const mo = new MutationObserver((muts) => {
          const scene = Number(document.querySelector('.jld-scene.is-active')?.getAttribute('data-scene') || 0);
          let hasReplace = false;
          for (const m of muts) {
            if (m.type === 'childList' && (m.addedNodes.length > 0 || m.removedNodes.length > 0)) {
              for (const n of m.addedNodes) {
                if (n instanceof Element && (n.id?.startsWith('layer-hydro') || n.classList?.contains('jld-labels-root'))) {
                  hasReplace = true;
                  break;
                }
              }
            }
            if (hasReplace) break;
          }
          if (hasReplace) window.__p5aAudit.svgRebuilds.push({ t: performance.now(), scene });
        });
        mo.observe(dyn, { childList: true });
      }
    })()`);

    // Measure slow scroll from Scene 1 top to Scene 21 bottom
    const totalScrollRange = await b.evaluate(`(() => {
      const s1 = document.querySelector('#scene-01');
      const s21 = document.querySelector('#scene-21');
      if (!s1 || !s21) return { startY: 0, endY: 6000 };
      return {
        startY: Math.max(0, window.scrollY + s1.getBoundingClientRect().top - 420),
        endY: window.scrollY + s21.getBoundingClientRect().bottom - 500,
      };
    })()`);

    // Reset longTasks buffer right before starting the slow Scene 1..21 scroll
    await b.evaluate(`(() => { window.__p5aAudit.longTasks = []; window.__p5aAudit.svgRebuilds = []; })()`);

    const numSteps = 180;
    const frameLog = [];
    for (let i = 0; i <= numSteps; i++) {
      const y = totalScrollRange.startY + ((totalScrollRange.endY - totalScrollRange.startY) * i) / numSteps;
      const sample = await b.evaluate(`new Promise((resolve) => {
        const t0 = performance.now();
        window.scrollTo({ top: ${y.toFixed(1)}, behavior: 'instant' });
        requestAnimationFrame(() => {
          const tWorkDone = performance.now();
          requestAnimationFrame(() => {
            const t1 = performance.now();
            const scene = Number(document.querySelector('.jld-scene.is-active')?.getAttribute('data-scene') || 0);
            const labels = [...document.querySelectorAll('.jld-story-map-col svg.jld-map-svg .jld-map-label')]
              .filter((el) => getComputedStyle(el).display !== 'none' && (!el.parentElement?.parentElement || getComputedStyle(el.parentElement.parentElement).display !== 'none'))
              .map((el) => {
                const cls = el.getAttribute('class') || '';
                return (el.textContent?.trim() || '') + '|' + cls;
              }).sort();
            resolve({ scene, workMs: +(tWorkDone - t0).toFixed(2), frameMs: +(t1 - t0).toFixed(2), labels });
          });
        });
      })`);
      frameLog.push(sample);
    }

    // Analyze within-scene label changes, oscillations, same-scene full SVG rebuilds, long tasks, avg frame time
    let sameSceneLabelChanges = 0;
    let sameSceneLabelOscillations = 0;
    const seenTransitionsByScene = new Map();
    for (let i = 1; i < frameLog.length; i++) {
      const prev = frameLog[i - 1];
      const cur = frameLog[i];
      if (prev.scene !== cur.scene) continue;
      const prevSet = new Set(prev.labels);
      const curSet = new Set(cur.labels);
      let mapByKey = seenTransitionsByScene.get(cur.scene);
      if (!mapByKey) {
        mapByKey = new Map();
        seenTransitionsByScene.set(cur.scene, mapByKey);
      }
      for (const lbl of curSet) {
        if (!prevSet.has(lbl)) {
          sameSceneLabelChanges++;
          mapByKey.set(lbl, (mapByKey.get(lbl) || 0) + 1);
        }
      }
      for (const lbl of prevSet) {
        if (!curSet.has(lbl)) {
          sameSceneLabelChanges++;
          mapByKey.set(lbl, (mapByKey.get(lbl) || 0) + 1);
        }
      }
    }
    for (const sceneMap of seenTransitionsByScene.values()) {
      for (const cnt of sceneMap.values()) {
        if (cnt >= 2) sameSceneLabelOscillations++;
      }
    }

    const perfAudit = await b.evaluate(`(() => {
      const a = window.__p5aAudit;
      let sameSceneRebuilds = 0;
      for (let i = 1; i < a.svgRebuilds.length; i++) {
        if (a.svgRebuilds[i].scene === a.svgRebuilds[i - 1].scene) sameSceneRebuilds++;
      }
      return {
        totalSvgRebuilds: a.svgRebuilds.length,
        sameSceneSvgRebuilds: sameSceneRebuilds,
        longTasksOver50ms: a.longTasks.filter((t) => t.duration > 50).length,
        longTaskMaxMs: a.longTasks.length ? +Math.max(...a.longTasks.map((t) => t.duration)).toFixed(1) : 0,
      };
    })()`);

    const frameTimes = frameLog.map((f) => f.frameMs);
    const workTimes = frameLog.map((f) => f.workMs);
    const avgFrameMs = +(frameTimes.reduce((a, b) => a + b, 0) / Math.max(1, frameTimes.length)).toFixed(2);
    const maxFrameMs = +Math.max(...frameTimes).toFixed(2);
    const avgWorkMs = +(workTimes.reduce((a, b) => a + b, 0) / Math.max(1, workTimes.length)).toFixed(2);
    const maxWorkMs = +Math.max(...workTimes).toFixed(2);
    const slowFramesOver50ms = workTimes.filter((x) => x > 50).length;

    // Touch test over 底璧 (place-debir) + scroll + pill overlap + dismiss
    await b.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })");
    await sleep(150);
    // Scroll until #scene-04 底璧 ref button is in view in lower half
    const debirBtnPos = await b.evaluate(`(() => {
      const btn = document.querySelector('#scene-04 button.jld-place-ref[data-place-ref="place-debir"], button.jld-place-ref[data-place-ref="place-debir"]');
      if (!btn) return null;
      const topY = Math.max(0, window.scrollY + btn.getBoundingClientRect().top - window.innerHeight * 0.72);
      window.scrollTo({ top: topY, behavior: 'instant' });
      const r = btn.getBoundingClientRect();
      return { x: +(r.left + r.width / 2).toFixed(1), y: +(r.top + r.height / 2).toFixed(1), text: btn.textContent };
    })()`);
    await sleep(180);

    let touchScrollPillStuck = false;
    let touchTapPillShown = false;
    let pillLabelOverlaps = 0;
    let dismissAfterScroll = false;
    let dismissAfterOutsideTap = false;

    if (debirBtnPos) {
      // 1. Touch drag scroll starting directly on 底璧 (must NOT trigger hover or edge pill)
      await b.send('Input.dispatchTouchEvent', {
        type: 'touchStart',
        touchPoints: [{ x: debirBtnPos.x, y: debirBtnPos.y, radiusX: 10, radiusY: 10, id: 1 }],
      });
      for (let step = 1; step <= 6; step++) {
        await b.send('Input.dispatchTouchEvent', {
          type: 'touchMove',
          touchPoints: [{ x: debirBtnPos.x, y: debirBtnPos.y - step * 28, radiusX: 10, radiusY: 10, id: 1 }],
        });
        await b.evaluate(`window.scrollBy(0, 28)`);
        await sleep(16);
      }
      await b.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      await sleep(120);
      touchScrollPillStuck = await b.evaluate(`(() => {
        const pill = document.querySelector('.jld-story-map-col .jld-edge-pill');
        return Boolean(pill && !pill.hidden);
      })()`);

      // Scroll to Scene 18 (zoomed to Timnath-serah so place-debir is guaranteed outside the viewport), then tap place-debir ref
      await scrollToSceneProgress(b, 18, 0.35);
      await sleep(320);
      const tapCheck = await b.evaluate(`(() => {
        const btn = document.querySelector('#scene-04 button.jld-place-ref[data-place-ref="place-debir"]');
        if (!btn) return { found: false };
        btn.dispatchEvent(new MouseEvent('click', { bubbles: true }));
        return new Promise((resolve) => {
          requestAnimationFrame(() => {
            const pill = document.querySelector('.jld-story-map-col .jld-edge-pill');
            const shown = Boolean(pill && !pill.hidden);
            let overlaps = 0;
            if (shown && pill) {
              const pr = pill.getBoundingClientRect();
              for (const lbl of document.querySelectorAll('.jld-story-map-col svg.jld-map-svg .jld-map-label')) {
                const lr = lbl.getBoundingClientRect();
                if (pr.right > lr.left && pr.left < lr.right && pr.bottom > lr.top && pr.top < lr.bottom) {
                  overlaps++;
                }
              }
            }
            resolve({ found: true, shown, overlaps, text: pill?.textContent || '' });
          });
        });
      })()`);
      touchTapPillShown = Boolean(tapCheck.shown);
      pillLabelOverlaps = tapCheck.overlaps ?? 0;

      // Test scroll dismissal
      await b.evaluate(`window.scrollBy(0, 60)`);
      await sleep(120);
      dismissAfterScroll = await b.evaluate(`(() => {
        const pill = document.querySelector('.jld-story-map-col .jld-edge-pill');
        return Boolean(!pill || pill.hidden);
      })()`);

      // Trigger again and test tapping outside
      await b.evaluate(`(() => {
        document.querySelector('#scene-04 button.jld-place-ref[data-place-ref="place-debir"]')?.click();
      })()`);
      await sleep(80);
      await b.evaluate(`(() => {
        const svg = document.querySelector('.jld-story-map-col .jld-map-svg');
        svg?.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, pointerType: 'touch' }));
        svg?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      })()`);
      await sleep(80);
      dismissAfterOutsideTap = await b.evaluate(`(() => {
        const pill = document.querySelector('.jld-story-map-col .jld-edge-pill');
        return Boolean(!pill || pill.hidden);
      })()`);
    }

    return {
      viewport: '手機直式 390×844 (DPR 3, Touch)',
      scrollFrames: frameLog.length,
      sameSceneLabelChanges,
      sameSceneLabelOscillations,
      ...perfAudit,
      avgFrameMs,
      maxFrameMs,
      avgWorkMs,
      maxWorkMs,
      slowFramesOver50ms,
      touchScrollPillStuck,
      touchTapPillShown,
      pillLabelOverlaps,
      dismissAfterScroll,
      dismissAfterOutsideTap,
    };
  } finally {
    await b.close();
  }
}

const desktop = await runViewportSurveyorAudit({ label: '桌機 1440×900', width: 1440, height: 900, mobile: false, dpr: 1 });
const mobilePortrait = await runViewportSurveyorAudit({ label: '手機直式 390×844', width: 390, height: 844, mobile: true, dpr: 3 });
const mobileLandscape = await runViewportSurveyorAudit({ label: '手機橫式 844×390', width: 844, height: 390, mobile: true, dpr: 3 });
const scrollAndTouch = await runMobileScrollAndTouchAudit();

const report = { desktop, mobilePortrait, mobileLandscape, scrollAndTouch };
writeFileSync(OUT_JSON, JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
