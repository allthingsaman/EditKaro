// EK-043: draws the written jokes (jokes.html, jokes.js) as see-through pictures:   node draw.mjs <job.json>   (writes job.out)
// One browser without a window, a few tabs side by side; only the piece of the picture that a joke covers is taken, and while it only creeps
// every second picture is enough. The pages load nothing from the internet.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const puppeteer = (await import(pathToFileURL(job.puppeteer).href)).default;
const browser = await puppeteer.launch({ executablePath: job.browser, headless: 'shell',
  args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--hide-scrollbars', '--font-render-hinting=none', '--mute-audio', '--no-first-run'] });
const answers = {};
const todo = [...job.jokes];

async function tab() {
  const page = await browser.newPage();
  const wrong = [];
  page.on('pageerror', (e) => wrong.push(String(e.message || e)));
  await page.setRequestInterception(true);
  page.on('request', (r) => (/^(file|data|blob):/.test(r.url()) ? r.continue() : r.abort()));
  await page.setViewport({ width: job.W, height: job.H, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(job.page).href, { waitUntil: 'load' });
  await page.addScriptTag({ path: job.gsap });
  const cdp = await page.createCDPSession();
  await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  for (let j = todo.shift(); j; j = todo.shift()) {
    wrong.length = 0;
    try {
      const told = await page.evaluate((x) => window.EKJ.build(x), { ...j, W: job.W, H: job.H });
      const [x, y, w, h] = told.region;
      const n = Math.max(2, Math.round(j.dur * job.fps));
      const shots = [];
      let last = -1;
      fs.mkdirSync(j.out, { recursive: true });
      for (let k = 0; k < n; k++) {
        const t = k / job.fps;
        const moves = told.moving.some(([a, b]) => t >= a - 0.02 && t <= b + 0.02);
        if (last >= 0 && !moves && k % Math.max(1, Math.round(job.fps / 30))) { shots.push(last); continue; }
        await page.evaluate((s) => window.EKJ.at(s), t);
        const { data } = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, clip: { x, y, width: w, height: h, scale: 1 } });
        fs.writeFileSync(path.join(j.out, `s_${String(k).padStart(5, '0')}.png`), Buffer.from(data, 'base64'));
        last = k;
        shots.push(k);
      }
      if (wrong.length) throw new Error(wrong[0]);
      answers[j.id] = { region: [x, y, w, h], shots, hit: told.hit, small: told.small };
    } catch (e) { answers[j.id] = { problem: String(e.message || e).slice(0, 300) }; }
  }
  await page.close();
}
await Promise.all(Array.from({ length: Math.min(job.tabs || 4, todo.length) }, tab));
await browser.close();
fs.writeFileSync(job.out, JSON.stringify(answers));
