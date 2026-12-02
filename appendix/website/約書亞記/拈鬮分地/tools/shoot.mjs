import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import { launch, sleep } from './cdp.mjs';

const output = fileURLToPath(new URL('./out/', import.meta.url));

function parseSize(size) {
  const match = /^(\d+)[x×](\d+)(?::(mobile))?$/.exec(size);
  if (!match) throw new Error(`無法辨識尺寸 ${size}，例如 390x844:mobile。`);
  const width = Number(match[1]);
  const height = Number(match[2]);
  if (!width || !height || !Number.isSafeInteger(width) || !Number.isSafeInteger(height)) {
    throw new Error(`無法辨識尺寸 ${size}。`);
  }
  return { width, height, mobile: Boolean(match[3]) };
}

async function capture(url, { width, height, mobile }) {
  const browser = await launch({ width, height, mobile });
  try {
    const { errorText } = await browser.send('Page.navigate', { url: url.href });
    if (errorText) throw new Error(errorText);
    await waitForPage(browser);
    const file = resolve(output, `${width}x${height}${mobile ? '-mobile' : ''}.png`);
    await browser.shot(file);
    console.log(file);
  } finally {
    await browser.close();
  }
}

async function waitForPage(browser) {
  const deadline = Date.now() + 15000;
  while (Date.now() < deadline) {
    if (await browser.evaluate("location.href !== 'about:blank' && document.readyState === 'complete'").catch(() => false)) {
      await browser.evaluate('document.fonts.ready.then(() => true)');
      return;
    }
    await sleep(100);
  }
  throw new Error('等待頁面載入逾時。');
}

const [target, ...sizes] = process.argv.slice(2);
if (!target || !sizes.length) throw new Error('用法：node tools/shoot.mjs <網址> 1440x900 390x844:mobile');
const url = new URL(target);
if (!['http:', 'https:', 'file:'].includes(url.protocol)) throw new Error('請提供 HTTP、HTTPS 或 file 網址。');
const dimensions = sizes.flatMap((item) => item.split(',')).map(parseSize);
mkdirSync(output, { recursive: true });
for (const size of dimensions) await capture(url, size);
