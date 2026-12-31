// Render one reviewed, self-contained HTML page at deterministic timestamps.
import { webkit } from 'playwright';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { realpath, mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';

const [input, seconds, output] = process.argv.slice(2);
const fps = 30;
const frames = Math.round(Number(seconds) * fps);
if (!input || !Number.isSafeInteger(frames) || frames < 2 || !output?.endsWith('.mp4')) {
  throw Error('Usage: node render.mjs page/index.html seconds output.mp4');
}

const entry = await realpath(input);
const root = path.dirname(entry);
const origin = 'https://reel.invalid';
const browser = await webkit.launch();
const scratch = await mkdtemp(path.join(tmpdir(), 'reel-'));
try {
  const page = await browser.newPage({
    viewport: { width: 1080, height: 1920 }, serviceWorkers: 'block'
  });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  // Serve only files in the page directory, including after symlink resolution.
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    try {
      if (url.origin !== origin) throw Error('External URL');
      const file = await realpath(path.resolve(root, '.' + decodeURIComponent(url.pathname)));
      const relative = path.relative(root, file);
      if (relative.startsWith('..') || path.isAbsolute(relative)) throw Error('Outside export');
      await route.fulfill({ path: file });
    } catch {
      errors.push('Unavailable asset ' + url.pathname);
      await route.abort();
    }
  });
  await page.goto(origin + '/' + encodeURIComponent(path.basename(entry)));
  await page.addStyleTag({content: 'img[data-asset-id^="library-"]{filter:none!important}'});
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all([...document.images].map(img => img.decode()));
    window.__msReplayAnimations?.();
    const animations = document.getAnimations();
    if (!animations.length) throw Error('No seekable animations');
    for (const a of animations) { a.pause(); a.currentTime = 0; }
  });
  let first, changed = false;
  for (let i = 0; i < frames; i++) {
    await page.evaluate(async time => {
      for (const a of document.getAnimations()) { a.pause(); a.currentTime = time; }
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }, i * 1000 / fps);
    if (errors.length) throw Error(errors.join('\n'));
    const png = await page.screenshot({ path: path.join(scratch, i + '.png') });
    first ??= png;
    changed ||= !first.equals(png);
  }
  if (!changed) throw Error('All captured frames are identical');
  const encoder = spawn('ffmpeg', [
    '-v','error','-n','-framerate',String(fps),'-i',path.join(scratch,'%d.png'),
    '-an','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',output
  ], { stdio: 'inherit' });
  const [code] = await once(encoder, 'close');
  if (code !== 0) throw Error('FFmpeg failed');
  console.log('Rendered', frames, 'frames in WebKit to', output);
} finally {
  await browser.close();
  await rm(scratch, { recursive: true });
}
