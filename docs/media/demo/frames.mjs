// The scenes of docs/media/demo/scenes.html as pictures, for docs/media/make_demo_video.py:   node frames.mjs <job.json>
// Each scene's page is drawn for every frame's own second and photographed; the pictures go straight into ffmpeg.
import fs from 'node:fs';
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';

const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const puppeteer = (await import(pathToFileURL(job.puppeteer).href)).default;
const browser = await puppeteer.launch({ executablePath: job.browser, headless: 'shell', args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--hide-scrollbars'] });
const work = [...job.scenes];
async function hand() {
  for (let s = work.shift(); s; s = work.shift()) {
    const page = await browser.newPage(), wrong = [];
    page.on('pageerror', (e) => wrong.push(String(e)));
    await page.setViewport({ width: 1920, height: 1080 });
    await page.goto(pathToFileURL(s.page).href);
    await page.evaluate(() => window.ready).catch((e) => wrong.push(String(e)));
    if (wrong.length) { console.log(`${s.name}: ${wrong.join(' | ')}`); process.exitCode = 1; await page.close(); continue; }
    if (s.stills) {
      for (const [k, t] of s.stills.entries()) { await page.evaluate((x) => window.draw(x), t); await page.screenshot({ path: `${s.out}-${k}.jpg`, type: 'jpeg', quality: 80 }); }
    } else {
      const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(job.fps), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'fast', '-crf', '12',
        '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', s.out], { stdio: ['pipe', 'inherit', 'inherit'] });
      for (let k = 0; k < s.frames; k++) {
        await page.evaluate((x) => window.draw(x), k / job.fps);
        const shot = await page.screenshot({ type: 'jpeg', quality: 95 });
        if (!ff.stdin.write(shot)) await new Promise((r) => ff.stdin.once('drain', r));
      }
      ff.stdin.end(); await new Promise((r) => ff.on('close', r));
    }
    console.log(`${s.name}: done`);
    await page.close();
  }
}
await Promise.all(Array.from({ length: job.hands || 3 }, hand));
await browser.close();
