#!/usr/bin/env node
// Self-hosted video renderer: one personal video per lead. The lead's website is captured as a
// full-page screenshot and scrolls in the background; a round face bubble from the sender's own
// base recording sits in a corner. Output per lead: video.mp4, poster.jpg (page), vorschau.gif (mail).
//
// Ported from ac-video-kit (render.ts, model.ts) with the rights holder's consent. The campaign.json
// format is compatible with ac-video-kit; its "landing" and "leadSchemaMapping" fields are ignored here.
//
//   node render.mjs pruefen --kampagne <dir> [--anlegen]
//   node render.mjs test    --kampagne <dir> --website <url> --aus <dir>
//   node render.mjs stapel  --kampagne <dir> --auftrag <auftrag.json> --ziel <seiten-dir> --status <status.json>
//
// Needs Node >= 20, the npm package "playwright" with Chromium, and ffmpeg/ffprobe with libx264.
// Normally runs inside the Docker image from render/Dockerfile on the VPS (see werkzeuge/rendern.py).
// Work files (render cache, screenshots) go to --arbeit, default: <kampagne>/../arbeit.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createReadStream, mkdirSync } from 'node:fs';
import { copyFile, readFile, readdir, realpath, rename, rm, stat, statfs, writeFile } from 'node:fs/promises';
import dns from 'node:dns';
import net from 'node:net';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FFMPEG = ['-hide_banner', '-nostdin', '-y', '-loglevel', 'warning'];
const HIER = path.dirname(fileURLToPath(import.meta.url));

// Reasons a single lead fails; the tool on the user's side translates them (werkzeuge/rendern.py).
export class RenderError extends Error {
  constructor(reason) { super(reason); this.reason = reason; }
}

export function videoEncoder() {
  const value = process.env.VIDEO_ENCODER || (process.platform === 'darwin' ? 'h264_videotoolbox' : 'libx264');
  if (value !== 'h264_videotoolbox' && value !== 'libx264') throw new Error(`Invalid VIDEO_ENCODER "${value}": expected h264_videotoolbox or libx264`);
  return value;
}

export class Semaphore {
  constructor(limit) {
    if (!Number.isSafeInteger(limit) || limit < 1) throw new Error('Parallelism must be a positive integer');
    this.limit = limit; this.active = 0; this.waiting = [];
  }
  async run(task) {
    if (this.active >= this.limit) await new Promise(resolve => this.waiting.push(resolve));
    else this.active++;
    try { return await task(); }
    finally { const next = this.waiting.shift(); if (next) next(); else this.active--; }
  }
}

function ensureDir(dir) { mkdirSync(dir, { recursive: true }); return path.resolve(dir); }

let tempDir;
export async function mediaCommand(args, binary = 'ffmpeg') {
  return await new Promise((resolve, reject) => {
    const child = spawn(binary, args, { stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, ...(tempDir ? { TMPDIR: tempDir } : {}) } });
    let out = '', error = '';
    const timer = setTimeout(() => { child.kill('SIGKILL'); reject(new RenderError('media_timeout')); }, 20 * 60_000);
    child.stdout.on('data', chunk => { out += chunk; });
    child.stderr.on('data', chunk => { error = (error + chunk).slice(-10_000); });
    child.on('error', cause => { clearTimeout(timer); reject(cause); });
    child.on('close', code => { clearTimeout(timer); code === 0 ? resolve(out) : reject(new Error(`${binary} failed (${code}): ${error}`)); });
  });
}

export async function probe(file) {
  return JSON.parse(await mediaCommand(['-v', 'error', '-show_streams', '-show_format', '-of', 'json', file], 'ffprobe'));
}

// ---------------------------------------------------------------- campaign

export function safeHttpUrl(value) {
  if (typeof value !== 'string') return false;
  let url;
  try { url = new URL(value); } catch { return false; }
  if (!['http:', 'https:'].includes(url.protocol) || !url.hostname || url.username || url.password) return false;
  // Lead websites are public; never capture the VPS itself or a private network (tests only: ALLOW_PRIVATE_WEBSITES=1).
  if (process.env.ALLOW_PRIVATE_WEBSITES === '1') return true;
  const host = url.hostname.replace(/^\[|\]$/g, '').toLowerCase();
  if (host === 'localhost' || host.endsWith('.localhost') || host.endsWith('.local') || host.endsWith('.internal')) return false;
  if (net.isIPv4(host)) {
    const [a, b] = host.split('.').map(Number);
    if (a === 0 || a === 10 || a === 127 || (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127)) return false;
  }
  if (net.isIPv6(host) && (host === '::1' || host === '::' || /^f[cd]/.test(host) || /^fe[89ab]/.test(host) || host.startsWith('::ffff:'))) return false;
  return true;
}

// AC-Abweichung: SSRF-Schutz für jede Anfrage des Browsers (iframes, Ressourcen, JS-Navigation),
// nicht nur für die Start-URL. privateAdresse und anfrageErlaubt sind neu, safeHttpUrl unverändert.
// shortcut: DNS-Rebinding bleibt möglich (Chromium löst selbst noch einmal auf), Firewall-Regel auf dem VPS gegen private Ziele des Containers später.
const PRIVAT = new net.BlockList();
for (const [netz, bits] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.168.0.0', 16], ['198.18.0.0', 15]]) PRIVAT.addSubnet(netz, bits, 'ipv4');
PRIVAT.addAddress('::', 'ipv6');
PRIVAT.addAddress('::1', 'ipv6');
PRIVAT.addSubnet('fc00::', 7, 'ipv6');
PRIVAT.addSubnet('fe80::', 10, 'ipv6');
// shortcut: NAT64 (64:ff9b::/96) nicht gesperrt, ergänzen, falls ein VPS NAT64 nutzt

export function privateAdresse(ip) {
  const version = net.isIP(ip);
  if (!version) return false;
  return PRIVAT.check(ip, version === 4 ? 'ipv4' : 'ipv6');
}

export async function anfrageErlaubt(url, lookup = dns.promises.lookup) {
  if (process.env.ALLOW_PRIVATE_WEBSITES === '1') return true;
  let parsed;
  try { parsed = new URL(url); } catch { return false; }
  if (parsed.protocol === 'data:' || parsed.protocol === 'blob:') return true;
  if (!safeHttpUrl(url)) return false;
  const host = parsed.hostname.replace(/^\[|\]$/g, '');
  if (net.isIP(host)) return !privateAdresse(host);
  let adressen;
  try { adressen = await lookup(host, { all: true }); } catch { return false; }
  if (!Array.isArray(adressen) || adressen.length === 0) return false;
  return !adressen.some(eintrag => privateAdresse(eintrag.address));
}

export function validateCampaign(c, durationSec) {
  function require(ok, message) { if (!ok) throw new Error(`campaign.json: ${message}`); }
  require(c && typeof c === 'object' && !Array.isArray(c), 'object required');
  require(c.id === undefined || (typeof c.id === 'string' && /^[A-Za-z0-9_-]{1,100}$/.test(c.id)), 'invalid id');
  const asset = p => typeof p === 'string' && p.length > 0 && !p.startsWith('/') && !p.split(/[\\/]/).some(s => s === '..' || s === '.') && !p.includes('\0');
  require(asset(c.baseVideo), 'relative baseVideo required');
  require(c.output && [c.output.width, c.output.height].every(n => Number.isInteger(n) && n >= 2 && n <= 4096 && n % 2 === 0), 'even output dimensions required');
  require(Number.isInteger(c.output.fps) && c.output.fps > 0 && c.output.fps <= 60, 'invalid fps');
  require(c.output.videoBitrateKbps === undefined || (Number.isInteger(c.output.videoBitrateKbps) && c.output.videoBitrateKbps >= 500 && c.output.videoBitrateKbps <= 8000), 'invalid video bitrate');
  require(c.bubble && ['bottom-left', 'bottom-right', 'top-left', 'top-right'].includes(c.bubble.corner), 'invalid bubble corner');
  require(Number.isFinite(c.bubble.diameterPct) && c.bubble.diameterPct > 0 && c.bubble.diameterPct <= 80 && Number.isFinite(c.bubble.marginPct) && c.bubble.marginPct >= 0 && c.bubble.marginPct <= 20 && c.bubble.diameterPct + 2 * c.bubble.marginPct <= 100, 'invalid bubble dimensions');
  require(c.bubble.shadowBlurPx === undefined || (Number.isFinite(c.bubble.shadowBlurPx) && c.bubble.shadowBlurPx >= 0 && c.bubble.shadowBlurPx <= 30), 'invalid bubble shadow blur');
  require(c.bubble.shadowOpacity === undefined || (Number.isFinite(c.bubble.shadowOpacity) && c.bubble.shadowOpacity >= 0 && c.bubble.shadowOpacity <= 1), 'invalid bubble shadow opacity');
  require(Number.isFinite(durationSec) && durationSec > 0 && Array.isArray(c.pages) && c.pages.length > 0, 'duration and pages required');
  let end = 0;
  for (const page of c.pages) {
    require(page && Number.isFinite(page.start) && Number.isFinite(page.end) && Math.abs(page.start - end) < 1e-6 && page.end > page.start, 'pages must be contiguous and increasing from zero');
    require(Math.abs(page.start * c.output.fps - Math.round(page.start * c.output.fps)) < 1e-5 && Math.abs(page.end * c.output.fps - Math.round(page.end * c.output.fps)) < 1e-5, 'page boundaries must align to frames');
    if (page.scroll !== undefined) {
      require(Array.isArray(page.scroll) && page.scroll.length <= 100, 'scroll must be a movement list');
      let previous = 0;
      for (const movement of page.scroll) {
        require(Array.isArray(movement) && movement.length === 3 && movement.every(Number.isFinite), 'invalid scroll movement');
        const [start, stop, delta] = movement;
        require(start >= previous && stop > start && stop <= page.end - page.start + 1e-6 && Math.abs(delta) <= 8000, 'scroll movements must be ordered inside the page');
        previous = stop;
      }
    }
    if (page.type === 'website') require(page.label === undefined || typeof page.label === 'string', 'website label must be a string');
    else if (page.type === 'image') { require(asset(page.src), 'relative image src required'); require(page.header === undefined || asset(page.header), 'relative image header required'); }
    else if (page.type === 'url') require(safeHttpUrl(page.url), 'valid page URL required');
    else throw new Error('campaign.json: unknown page type');
    end = page.end;
  }
  require(Math.abs(end - durationSec) <= 0.1, `pages must cover the base video duration (${durationSec.toFixed(2)} s, pages end at ${end} s)`);
}

export async function localAsset(dir, relative) {
  if (typeof relative !== 'string' || !relative || path.isAbsolute(relative) || /(^|[/])\.env/i.test(relative)) throw new Error('Assets must be relative local files');
  const root = await realpath(dir), asset = await realpath(path.resolve(root, relative));
  if (!asset.startsWith(root + path.sep) || !(await stat(asset)).isFile()) throw new Error('Asset escapes campaign directory');
  return asset;
}

async function baseVideoInfo(file) {
  const info = await probe(file);
  const durationSec = Number(info.format.duration);
  if (!Number.isFinite(durationSec) || durationSec <= 0 || info.streams.filter(s => s.codec_type === 'video').length !== 1 || info.streams.filter(s => s.codec_type === 'audio').length !== 1) throw new Error('Base video needs exactly one video and one audio stream');
  const video = info.streams.find(s => s.codec_type === 'video');
  return { durationSec, width: video.width, height: video.height };
}

export async function loadCampaign(dir) {
  const actual = await realpath(dir);
  const candidate = JSON.parse(await readFile(path.join(actual, 'campaign.json'), 'utf8'));
  const base = await localAsset(actual, candidate.baseVideo);
  const { durationSec } = await baseVideoInfo(base);
  validateCampaign(candidate, durationSec);
  for (const page of candidate.pages) if (page.type === 'image') { await localAsset(actual, page.src); if (page.header !== undefined) await localAsset(actual, page.header); }
  return { campaign: candidate, durationSec, dir: actual };
}

// Default campaign for a fresh base recording: the lead's website for the whole video, scrolling evenly.
export function defaultCampaign(baseVideo, durationSec, id) {
  const fps = 25, end = Math.round(durationSec * fps) / fps;
  return {
    id, name: id, baseVideo,
    output: { width: 1280, height: 720, fps, videoBitrateKbps: 3000 },
    bubble: { corner: 'bottom-right', diameterPct: 24, marginPct: 3, shadowBlurPx: 12, shadowOpacity: 0.3 },
    pages: [{ start: 0, end, type: 'website', variable: 'website', label: 'Website des Leads' }],
  };
}

async function fileHash(file) {
  const digest = createHash('sha256');
  for await (const bytes of createReadStream(file)) digest.update(bytes);
  return digest.digest('hex');
}

export async function campaignCacheKey(campaign, dir) {
  const digest = createHash('sha256').update('videoseiten-render-v1\n').update(JSON.stringify({ ...campaign, landing: undefined, leadSchemaMapping: undefined }));
  for (const relative of [campaign.baseVideo, ...campaign.pages.flatMap(page => page.type === 'image' ? [page.src, ...(page.header ? [page.header] : [])] : [])]) digest.update(relative).update(await fileHash(await localAsset(dir, relative)));
  return digest.digest('hex');
}

// ---------------------------------------------------------------- website capture

// These selectors only hide known consent layers; no consent is granted and no button is clicked.
// Visible body overflow keeps height:100% pages painting below the fold instead of trapping them in a viewport-high scroll box.
export const CMP_CSS = `#usercentrics-root,#usercentrics-cmp-ui,#CybotCookiebotDialog,#CybotCookiebotDialogBodyUnderlay,#BorlabsCookieBox,.borlabs-cookie,#onetrust-consent-sdk,#onetrust-banner-sdk,.onetrust-pc-dark-filter,.cmplz-cookiebanner,.cmplz-popup-overlay,.rcb-banner,.rcb-consent,.cky-consent-container,.cky-overlay,#cookie-law-info-bar,.cli-modal-backdrop,[data-cookiebanner],#CookiebotWidget{display:none!important;visibility:hidden!important}html{overflow:auto!important;scroll-behavior:auto!important}body{overflow:visible!important;scroll-behavior:auto!important}`;

async function chromiumExecutable() {
  if (process.env.CHROMIUM_EXECUTABLE) return process.env.CHROMIUM_EXECUTABLE;
  const { chromium } = await import('playwright');
  try { await stat(chromium.executablePath()); return undefined; } catch {}
  if (process.platform === 'darwin') {
    const cache = path.join(process.env.HOME || '', 'Library/Caches/ms-playwright');
    const versions = (await readdir(cache).catch(() => [])).filter(name => /^chromium_headless_shell-\d+$/.test(name)).sort((a, b) => Number(b.split('-').at(-1)) - Number(a.split('-').at(-1)));
    for (const version of versions) {
      const executable = path.join(cache, version, `chrome-headless-shell-mac-${process.arch === 'arm64' ? 'arm64' : 'x64'}`, 'chrome-headless-shell');
      try { await stat(executable); return executable; } catch {}
    }
  }
  return undefined;
}

export class Screenshotter {
  constructor(workDir, parallel = 1, timeoutMs = Number(process.env.SCREENSHOT_TIMEOUT_MS ?? 45_000)) {
    if (!Number.isSafeInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 2_147_483_647) throw new Error('SCREENSHOT_TIMEOUT_MS must be a positive timer-safe integer');
    this.workDir = ensureDir(workDir); this.timeoutMs = timeoutMs; this.queue = new Semaphore(parallel);
  }
  async getBrowser() {
    this.browser ??= (async () => {
      const { chromium } = await import('playwright');
      const temp = ensureDir(path.join(this.workDir, 'tmp'));
      process.env.TMPDIR = temp;
      return await chromium.launch({ headless: true, timeout: this.timeoutMs, executablePath: await chromiumExecutable(), downloadsPath: temp, args: [`--disk-cache-dir=${path.join(temp, 'chromium-cache')}`], env: { ...process.env, TMPDIR: temp } });
    })();
    return this.browser;
  }
  async capture(url, output) {
    if (!safeHttpUrl(url)) throw new RenderError('website_unreachable');
    ensureDir(path.dirname(path.resolve(output)));
    return await this.queue.run(async () => {
      const browser = await this.getBrowser();
      // Some sites answer the default HeadlessChrome user agent with an empty body.
      const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1, serviceWorkers: 'block', locale: 'de-DE', userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36' });
      // AC-Abweichung: jede Anfrage des Browsers gegen private Ziele prüfen (SSRF-Schutz), WebSockets sperren.
      if (process.env.ALLOW_PRIVATE_WEBSITES !== '1') {
        const adressen = new Map();
        const lookup = (host, optionen) => {
          if (!adressen.has(host)) adressen.set(host, dns.promises.lookup(host, optionen));
          return adressen.get(host);
        };
        await context.route('**/*', async route => {
          let ok = false;
          try { ok = await anfrageErlaubt(route.request().url(), lookup); } catch { ok = false; }
          await (ok ? route.continue() : route.abort('blockedbyclient')).catch(() => {});
        });
        await context.routeWebSocket(/.*/, ws => ws.close());
      }
      const deadline = Date.now() + this.timeoutMs;
      const remaining = () => { const ms = deadline - Date.now(); if (ms <= 0) throw new RenderError('render_failed'); return ms; };
      let timer;
      const expired = new Promise((_resolve, reject) => { timer = setTimeout(() => { reject(new RenderError('render_failed')); void context.close().catch(() => {}); }, this.timeoutMs); });
      try {
        return await Promise.race([(async () => {
          const page = await context.newPage();
          const response = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: remaining() }).catch(error => {
            // AC-Abweichung: BLOCKED_BY_CLIENT ergänzt (eigene Sperre aus context.route, SSRF-Schutz).
            if (/net::ERR_(BLOCKED_BY_CLIENT|NAME_NOT_RESOLVED|CONNECTION_\w+|ADDRESS_UNREACHABLE|NETWORK_UNREACHABLE|INTERNET_DISCONNECTED|PROXY_CONNECTION_FAILED|TUNNEL_CONNECTION_FAILED|EMPTY_RESPONSE|INVALID_RESPONSE|SSL_\w+|CERT_\w+)\b/.test(error.message)) throw new RenderError('website_unreachable');
            throw new RenderError('render_failed');
          });
          if (!response || response.status() >= 400) throw new RenderError('website_unreachable');
          // A redirect to a private address (e.g. a router login) is never captured.
          if (!safeHttpUrl(page.url())) throw new RenderError('website_unreachable');
          // Hanging trackers or huge images delay the load event; capture anyway after a short grace period.
          try { await page.waitForLoadState('load', { timeout: Math.min(15_000, this.timeoutMs * 0.4, remaining()) }); } catch { remaining(); }
          await page.addStyleTag({ content: CMP_CSS });
          await page.evaluate(timeout => Promise.race([document.fonts.ready, new Promise(resolve => setTimeout(resolve, timeout))]), Math.min(1500, remaining()));
          // Blank pages answer HTTP 200 with an empty body; fail them instead of rendering a white video.
          const blank = () => document.body.innerText.trim() === '' && document.body.querySelector('img,svg,canvas,video,picture,iframe') === null;
          if (await page.evaluate(blank)) {
            await page.waitForTimeout(Math.min(1500, remaining()));
            if (await page.evaluate(blank)) throw new RenderError('website_blank');
          }
          // Trigger JS and native lazy images.
          for (let y = 800; y < 8000 && remaining() > 2000; y += 800) {
            const bottom = await page.evaluate(top => { window.scrollTo({ left: 0, top, behavior: 'instant' }); return Math.min(8000, Math.max(document.documentElement.scrollHeight, document.body.scrollHeight)) - innerHeight; }, y);
            await page.waitForTimeout(Math.min(250, remaining()));
            if (y >= bottom) break;
          }
          // Wide top headers up to 220 px stay pinned in the video; other fixed or sticky layers are hidden.
          const headerHeight = await page.evaluate(() => {
            let height = 0;
            for (const el of document.querySelectorAll('body *')) {
              const style = getComputedStyle(el), rect = el.getBoundingClientRect();
              if (!['fixed', 'sticky'].includes(style.position) || rect.width === 0 || rect.height === 0) continue;
              if (style.position === 'sticky' && rect.width >= innerWidth * .5 && rect.height > 220 && !el.closest('header,nav,aside,dialog,[role="banner"],[role="navigation"],[role="dialog"],[role="alertdialog"],[aria-modal="true"],[aria-hidden="true"],[hidden],[id*="cookie" i],[class*="cookie" i],[id*="consent" i],[class*="consent" i]')) {
                el.style.setProperty('position', 'relative', 'important');
                continue;
              }
              el.setAttribute('data-vs-fixed', '');
              if (style.visibility === 'visible' && Number(style.opacity) > 0 && rect.top >= -1 && rect.top < 10 && rect.width >= innerWidth * .5 && rect.height <= 220) {
                el.setAttribute('data-vs-header', '');
                height = Math.max(height, Math.ceil(rect.bottom));
              }
            }
            return height;
          });
          try { await page.waitForLoadState('networkidle', { timeout: Math.min(800, remaining()) }); } catch { remaining(); }
          await page.addStyleTag({ content: '*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}' });
          const capture = { path: output };
          if (headerHeight > 0) {
            capture.headerPath = output + '.header.png'; capture.headerHeight = headerHeight;
            await page.evaluate(() => {
              for (const el of document.querySelectorAll('html,body,body *')) {
                if (el.closest('[data-vs-header]')) continue;
                el.setAttribute('data-vs-original-style', el.getAttribute('style') ?? '');
                if (!el.hasAttribute('style')) el.setAttribute('data-vs-no-style', '');
                if (el.querySelector('[data-vs-header]')) {
                  el.setAttribute('data-vs-header-ancestor', '');
                  el.style.setProperty('background', 'none', 'important');
                  el.style.setProperty('box-shadow', 'none', 'important');
                  el.style.setProperty('backdrop-filter', 'none', 'important');
                } else {
                  el.style.setProperty('opacity', '0', 'important');
                }
              }
              for (const el of [document.body, document.documentElement]) el.style.setProperty('background', 'transparent', 'important');
              // Frosted glass loses its blur in isolation, so give blurred header parts an almost opaque background.
              for (const el of document.querySelectorAll('[data-vs-header],[data-vs-header] *')) {
                for (let kind = 0; kind < 3; kind++) {
                  const style = kind === 0 ? getComputedStyle(el) : getComputedStyle(el, kind === 1 ? '::before' : '::after');
                  const plain = style.getPropertyValue('backdrop-filter'), webkit = style.getPropertyValue('-webkit-backdrop-filter');
                  if ((plain === '' || plain === 'none') && (webkit === '' || webkit === 'none')) continue;
                  const match = style.backgroundColor.match(/rgba?\(([^)]+)\)/);
                  const parts = match ? match[1].split(',').map(part => parseFloat(part)) : null;
                  const opaque = !parts || parts.length < 3 || (parts[3] ?? 1) === 0 ? 'rgba(255,255,255,0.92)' : `rgba(${parts[0]},${parts[1]},${parts[2]},0.92)`;
                  if (!el.hasAttribute('data-vs-original-style')) {
                    el.setAttribute('data-vs-original-style', el.getAttribute('style') ?? '');
                    if (!el.hasAttribute('style')) el.setAttribute('data-vs-no-style', '');
                  }
                  if (kind === 0) el.style.setProperty('background-color', opaque, 'important');
                  else if (kind === 1) { el.style.setProperty('--vs-frosted-before', opaque, 'important'); el.setAttribute('data-vs-frosted-before', ''); }
                  else { el.style.setProperty('--vs-frosted-after', opaque, 'important'); el.setAttribute('data-vs-frosted-after', ''); }
                }
              }
            });
            const isolation = await page.addStyleTag({ content: '[data-vs-header-ancestor]::before,[data-vs-header-ancestor]::after{visibility:hidden!important}[data-vs-frosted-before]::before{background-color:var(--vs-frosted-before)!important}[data-vs-frosted-after]::after{background-color:var(--vs-frosted-after)!important}' });
            try { await page.screenshot({ path: capture.headerPath, clip: { x: 0, y: 0, width: 1920, height: headerHeight }, timeout: remaining(), omitBackground: true }); }
            finally {
              await isolation.evaluate(style => {
                style.parentNode?.removeChild(style);
                for (const el of document.querySelectorAll('[data-vs-original-style]')) {
                  if (el.hasAttribute('data-vs-no-style')) el.removeAttribute('style');
                  else el.setAttribute('style', el.getAttribute('data-vs-original-style'));
                  for (const name of ['data-vs-original-style', 'data-vs-no-style', 'data-vs-header-ancestor', 'data-vs-frosted-before', 'data-vs-frosted-after']) el.removeAttribute(name);
                }
              });
            }
          }
          await page.addStyleTag({ content: '[data-vs-fixed]{visibility:hidden!important}' });
          await page.evaluate(() => window.scrollTo({ left: 0, top: 0, behavior: 'instant' }));
          await page.waitForTimeout(Math.min(50, remaining()));
          // Reveal-on-scroll content (opacity 0, moved off screen) is shown in its final state.
          await page.evaluate(() => {
            const excluded = 'nav,header,dialog,[role="navigation"],[role="banner"],[role="dialog"],[role="alertdialog"],[role="menu"],[role="menubar"],[aria-modal="true"],[aria-hidden="true"],[hidden],[popover],details:not([open]),[id*="cookie" i],[class*="cookie" i],[id*="consent" i],[class*="consent" i],#usercentrics-root,#usercentrics-cmp-ui';
            const blocked = new Set(), transparent = new Set(), reveal = [];
            for (const el of document.querySelectorAll('body *')) {
              const style = getComputedStyle(el), rect = el.getBoundingClientRect();
              const zeroOpacity = Number(style.opacity) === 0;
              if (zeroOpacity || transparent.has(el.parentElement)) transparent.add(el);
              let inactivePanel = zeroOpacity && style.position === 'absolute' && style.pointerEvents === 'none';
              if (inactivePanel) {
                const panels = [...el.parentElement.children].filter(sibling => {
                  const box = sibling.getBoundingClientRect();
                  return getComputedStyle(sibling).position === 'absolute' && box.width > 0 && box.height > 0;
                });
                inactivePanel = panels.length < 2 || panels[0] !== el || panels.some(panel => Number(getComputedStyle(panel).opacity) > 0);
              }
              if (blocked.has(el.parentElement) || el.matches(excluded) || ['fixed', 'sticky'].includes(style.position) || inactivePanel) {
                if (!blocked.has(el.parentElement)) {
                  if (transparent.has(el)) el.style.setProperty('opacity', '0', 'important');
                  if (style.visibility !== 'visible') el.style.setProperty('visibility', 'hidden', 'important');
                }
                blocked.add(el); continue;
              }
              if (rect.width <= 0 || rect.height <= 0) continue;
              const movedOffscreen = style.transform !== 'none' && (rect.right <= 0 || rect.left >= innerWidth || rect.bottom + scrollY <= 0);
              if (zeroOpacity || style.visibility !== 'visible' || movedOffscreen) reveal.push(el);
            }
            for (const el of reveal) {
              el.style.setProperty('opacity', '1', 'important');
              el.style.setProperty('visibility', 'visible', 'important');
              el.style.setProperty('transform', 'none', 'important');
            }
          });
          const height = await page.evaluate(() => Math.max(1080, Math.min(8000, Math.max(document.documentElement.scrollHeight, document.body.scrollHeight))));
          await page.screenshot({ path: output, fullPage: true, clip: { x: 0, y: 0, width: 1920, height }, timeout: remaining() });
          // A single-color first screen must never become a finished video; unreadable probe values count as OK.
          const stats = await mediaCommand([...FFMPEG, '-i', output, '-vf', 'crop=1920:1080:0:0,scale=256:-1,signalstats,metadata=print:file=-', '-f', 'null', '-']).catch(() => '');
          const ymin = Number(/YMIN=([0-9.]+)/.exec(stats)?.[1]), ymax = Number(/YMAX=([0-9.]+)/.exec(stats)?.[1]);
          if (Number.isFinite(ymin) && Number.isFinite(ymax) && ymax - ymin <= 12) throw new RenderError('website_blank');
          // A solid footer would scroll into emptiness; end the capture at the last content row plus a margin.
          await (async () => {
            const rowsFile = output + '.rows.bin', cropped = output + '.trim.png';
            try {
              await mediaCommand([...FFMPEG, '-i', output, '-vf', 'scale=64:ih:flags=area,format=gray', '-f', 'rawvideo', rowsFile]);
              const rows = await readFile(rowsFile), width = 64, full = Math.floor(rows.length / width);
              let last = -1;
              for (let y = 0; y < full; y++) {
                let min = 255, max = 0;
                for (let x = 0; x < width; x++) { const value = rows[y * width + x]; if (value < min) min = value; if (value > max) max = value; }
                if (max - min > 4) last = y;
              }
              const trimmed = Math.max(1080, Math.min(full, last + 81 + ((last + 81) & 1)));
              if (trimmed < full) {
                await mediaCommand([...FFMPEG, '-i', output, '-vf', `crop=iw:${trimmed}:0:0`, cropped]);
                await rename(cropped, output);
              }
            } finally {
              await rm(rowsFile, { force: true }); await rm(cropped, { force: true });
            }
          })().catch(() => {});
          return capture;
        })(), expired]);
      } finally { clearTimeout(timer); await context.close().catch(() => {}); }
    }).catch(error => { throw error instanceof RenderError ? error : new RenderError('render_failed'); });
  }
  async close() { if (this.browser) await (await this.browser).close(); }
}

// ---------------------------------------------------------------- encoding

export function segmentFrames(start, end, fps) { return Math.round(end * fps) - Math.round(start * fps); }

async function settle(tasks) {
  const results = await Promise.allSettled(tasks), failure = results.find(result => result.status === 'rejected');
  if (failure) throw failure.reason;
}

export function scrollExpression(page, duration) {
  if (page.scroll === undefined) return `(ih-oh)*min(t/${duration},1)`;
  return `max(0,min(ih-oh,${page.scroll.map(([start, end, delta]) => {
    const progress = `min(1,max(0,(t-${start})/${end - start}))`;
    return `${delta}*(${progress})*(${progress})*(3-2*(${progress}))`;
  }).join('+') || '0'}))`;
}

export function bubbleMaskFilter(diameter) {
  // Two output pixels interpolate alpha at the circumference instead of a binary staircase.
  return `nullsrc=size=${diameter}x${diameter},format=gray,geq=lum='255*clip((${diameter}/2-sqrt((X-(W-1)/2)^2+(Y-(H-1)/2)^2))/2,0,1)'`;
}

export function segmentArguments(campaign, pageIndex, background, base, mask, output, header) {
  const encoder = videoEncoder();
  const page = campaign.pages[pageIndex], { width, height, fps } = campaign.output;
  const frames = segmentFrames(page.start, page.end, fps), duration = frames / fps;
  const diameter = Math.max(2, 2 * Math.round(width * campaign.bubble.diameterPct / 200));
  const margin = Math.round(width * campaign.bubble.marginPct / 100);
  const left = campaign.bubble.corner.endsWith('left'), top = campaign.bubble.corner.startsWith('top');
  const fixed = header?.headerPath ? `[3:v]scale=${width}:-1,format=rgba[header];[background][header]overlay=0:0[bg]` : '[background]null[bg]';
  const shadow = (campaign.bubble.shadowBlurPx || 0) > 0 && (campaign.bubble.shadowOpacity ?? .25) > 0;
  const padding = Math.ceil((campaign.bubble.shadowBlurPx || 0) * 3), shadowSize = diameter + padding * 2;
  const shadowGraph = shadow ? `[2:v]split[alpha][rawshadow];[rawshadow]pad=${shadowSize}:${shadowSize}:${padding}:${padding}:color=black,gblur=sigma=${campaign.bubble.shadowBlurPx}[shadowalpha];color=black:size=${shadowSize}x${shadowSize}:r=${fps},format=rgba[black];[black][shadowalpha]alphamerge,colorchannelmixer=aa=${campaign.bubble.shadowOpacity ?? .25}[shadow];[bg][shadow]overlay=x=${left ? margin - padding : `W-w-${margin - padding}`}:y=${top ? margin - padding : `H-h-${margin - padding}`}[canvas]` : '[2:v]null[alpha];[bg]null[canvas]';
  const graph = `[0:v]scale=${width}:-2,pad=${width}:max(ih\\,${height}):0:0:color=white,format=yuv420p,loop=loop=-1:size=1:start=0,setpts=N/(${fps}*TB),crop=${width}:${height}:0:'${scrollExpression(page, duration)}'[background];${fixed};[1:v]setpts=PTS-STARTPTS,scale=${diameter}:${diameter}:force_original_aspect_ratio=increase,crop=${diameter}:${diameter}[small];${shadowGraph};[small][alpha]alphamerge,format=yuva420p[cam];[canvas][cam]overlay=x=${left ? margin : `W-w-${margin}`}:y=${top ? margin : `H-h-${margin}`}:format=yuv420:shortest=1[v]`;
  return [...FFMPEG, '-threads', '2', '-framerate', String(fps), '-i', background, '-ss', String(page.start), '-threads', '2', '-i', base, '-i', mask, ...(header?.headerPath ? ['-i', header.headerPath] : []), '-filter_complex_threads', '2', '-filter_complex', graph, '-map', '[v]', '-an', '-frames:v', String(frames), '-r', String(fps), '-fps_mode', 'cfr', '-c:v', encoder, ...(encoder === 'libx264' ? ['-preset', 'veryfast'] : ['-allow_sw', '0']), '-b:v', `${campaign.output.videoBitrateKbps ?? 4500}k`, '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-level:v', '4.1', '-g', String(fps * 2), '-bf', '0', '-force_key_frames', '0', '-video_track_timescale', '90000', '-movflags', '+faststart', output];
}

export async function validateRender(file, campaign, durationSec) {
  const info = await probe(file), video = info.streams.filter(s => s.codec_type === 'video'), audio = info.streams.filter(s => s.codec_type === 'audio');
  const expected = Math.round(durationSec * campaign.output.fps);
  if (video.length !== 1 || audio.length !== 1 || video[0].codec_name !== 'h264' || audio[0].codec_name !== 'aac' || video[0].width !== campaign.output.width || video[0].height !== campaign.output.height || Math.abs(Number(video[0].nb_frames) - expected) > 1 || video[0].r_frame_rate !== `${campaign.output.fps}/1` || Math.abs(Number(info.format.duration) - durationSec) > 0.1 || Math.abs(Number(audio[0].duration) - durationSec) > 0.1) throw new RenderError('render_validation_failed');
  return info;
}

// Mail preview: 10 frames from the first 10 seconds with a play symbol, small enough for e-mail.
export async function renderMailGif(video, output) {
  await mediaCommand([...FFMPEG, '-t', '10', '-i', video, '-i', path.join(HIER, 'gif-play.png'), '-filter_complex',
    '[0:v]fps=1,scale=448:252:flags=lanczos,setpts=N/2/TB[v];[v][1:v]overlay=0:0:format=auto,split[a][b];[a]palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4',
    '-r', '2', '-frames:v', '10', '-loop', '0', output]);
}

export async function renderPoster(video, output, durationSec) {
  await mediaCommand([...FFMPEG, '-ss', String(Math.min(3, durationSec / 2)), '-i', video, '-frames:v', '1', '-update', '1', '-vf', 'scale=1280:-2', '-q:v', '3', output]);
}

export class Renderer {
  constructor(workDir, parallel = 1) {
    videoEncoder();
    this.workDir = ensureDir(workDir);
    tempDir = ensureDir(path.join(this.workDir, 'tmp'));
    this.encoders = new Semaphore(parallel); this.screenshots = new Screenshotter(this.workDir, parallel);
    this.preparing = new Map();
  }
  // Fixed parts (mask, audio, image and fixed-URL segments) are built once per campaign version.
  async prepare(campaign, dir, key) {
    if (this.preparing.has(key)) return this.preparing.get(key);
    const preparing = (async () => {
      const cache = ensureDir(path.join(this.workDir, 'render-cache', key));
      try { await stat(path.join(cache, 'ready.json')); return cache; } catch {}
      const base = await localAsset(dir, campaign.baseVideo);
      const diameter = Math.max(2, 2 * Math.round(campaign.output.width * campaign.bubble.diameterPct / 200));
      await mediaCommand([...FFMPEG, '-f', 'lavfi', '-i', bubbleMaskFilter(diameter), '-frames:v', '1', '-update', '1', path.join(cache, 'mask.png')]);
      await mediaCommand([...FFMPEG, '-i', base, '-vn', '-c:a', 'aac', '-b:a', '128k', path.join(cache, 'audio.m4a')]);
      const captures = new Map();
      await settle(campaign.pages.map(async (page, index) => {
        if (page.type === 'website') return;
        let background, capture;
        if (page.type === 'image') { background = await localAsset(dir, page.src); if (page.header !== undefined) capture = { path: background, headerPath: await localAsset(dir, page.header) }; }
        else {
          if (!captures.has(page.url)) captures.set(page.url, this.screenshots.capture(page.url, path.join(cache, `fixed-${index}.png`)));
          capture = await captures.get(page.url); background = capture.path;
        }
        await this.encoders.run(() => mediaCommand(segmentArguments(campaign, index, background, base, path.join(cache, 'mask.png'), path.join(cache, `segment-${index}.mp4`), capture)));
      }));
      await writeFile(path.join(cache, 'ready.json'), JSON.stringify({ key }));
      return cache;
    })();
    this.preparing.set(key, preparing);
    try { return await preparing; } catch (error) { this.preparing.delete(key); throw error; }
  }
  // Renders one video for one website into outDir (video.mp4, poster.jpg, vorschau.gif).
  async render(campaignInfo, website, outDir) {
    const started = performance.now(), { campaign, durationSec, dir } = campaignInfo;
    if (!safeHttpUrl(website)) throw new RenderError('website_unreachable');
    const key = campaignInfo.key ??= await campaignCacheKey(campaign, dir);
    const cache = await this.prepare(campaign, dir, key);
    const runDir = ensureDir(path.join(this.workDir, 'runs', `${Date.now()}-${createHash('sha256').update(website).update(String(Math.random())).digest('hex').slice(0, 12)}`));
    const output = path.join(outDir, 'video.mp4'), partial = path.join(runDir, 'video.partial.mp4');
    let captureMs = 0;
    try {
      const base = await localAsset(dir, campaign.baseVideo);
      const captureStart = performance.now();
      const capture = campaign.pages.some(page => page.type === 'website') ? await this.screenshots.capture(website, path.join(runDir, 'website.png')) : null;
      captureMs = performance.now() - captureStart;
      const segments = [];
      await settle(campaign.pages.map(async (page, index) => {
        if (page.type !== 'website') { segments[index] = path.join(cache, `segment-${index}.mp4`); return; }
        segments[index] = path.join(runDir, `segment-${index}.mp4`);
        await this.encoders.run(() => mediaCommand(segmentArguments(campaign, index, capture.path, base, path.join(cache, 'mask.png'), segments[index], capture)));
      }));
      const list = path.join(runDir, 'concat.txt');
      await writeFile(list, segments.map(segment => `file '${segment.replaceAll("'", "'\\''")}'`).join('\n'));
      await mediaCommand([...FFMPEG, '-f', 'concat', '-safe', '0', '-i', list, '-i', path.join(cache, 'audio.m4a'), '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy', '-t', String(durationSec), '-movflags', '+faststart', partial]);
      await validateRender(partial, campaign, durationSec);
      // AC-Abweichung: outDir wird hier nicht angelegt (gelöschte Seiten nie neu anlegen); cmdTest legt --aus selbst an.
      await renderPoster(partial, path.join(runDir, 'poster.jpg'), durationSec);
      await renderMailGif(partial, path.join(runDir, 'vorschau.gif'));
      // video.mp4 last: its presence marks a finished lead (a re-run skips it).
      await copyFile(path.join(runDir, 'poster.jpg'), path.join(outDir, 'poster.jpg'));
      await copyFile(path.join(runDir, 'vorschau.gif'), path.join(outDir, 'vorschau.gif'));
      await copyFile(partial, output + '.neu');
      await rename(output + '.neu', output);
      return { durationSec, captureSec: Math.round(captureMs) / 1000, totalSec: Math.round(performance.now() - started) / 1000 };
    } finally {
      await rm(output + '.neu', { force: true });
      if (!process.env.KEEP_RUNS) await rm(runDir, { recursive: true, force: true });
    }
  }
  async close() { await this.screenshots.close(); }
}

// ---------------------------------------------------------------- commands

function option(args, name, required = true) {
  const index = args.indexOf(name), value = index >= 0 ? args[index + 1] : undefined;
  if (required && (!value || value.startsWith('--'))) throw new Error(`${name} fehlt`);
  return value;
}

async function writeJson(file, data) {
  await writeFile(file + '.neu', JSON.stringify(data, null, 2) + '\n');
  await rename(file + '.neu', file);
}

async function cmdPruefen(args) {
  const dir = path.resolve(option(args, '--kampagne'));
  const file = path.join(dir, 'campaign.json');
  const exists = await stat(file).then(() => true, () => false);
  if (!exists) {
    if (!args.includes('--anlegen')) throw new Error('campaign.json fehlt (mit --anlegen wird eine Standardvorlage aus dem Grundvideo erstellt)');
    const videos = (await readdir(dir)).filter(name => /\.(mp4|mov|m4v|webm|mkv)$/i.test(name));
    if (videos.length !== 1) throw new Error(`Im Kampagnenordner muss genau ein Grundvideo liegen (gefunden: ${videos.length})`);
    const { durationSec } = await baseVideoInfo(path.join(dir, videos[0]));
    await writeJson(file, defaultCampaign(videos[0], durationSec, path.basename(dir).replace(/[^A-Za-z0-9_-]/g, '-').slice(0, 100) || 'kampagne'));
  }
  const { campaign, durationSec } = await loadCampaign(dir);
  const base = await baseVideoInfo(await localAsset(dir, campaign.baseVideo));
  const hinweise = [];
  if (durationSec > 180) hinweise.push('Grundvideo ist länger als 3 Minuten: Rendern dauert entsprechend länger, die Datei wird groß.');
  if (base.width && base.height && base.width < base.height) hinweise.push('Grundvideo ist im Hochformat: die Bubble zeigt nur den mittleren Ausschnitt.');
  if (!campaign.pages.some(page => page.type === 'website')) hinweise.push('Keine Szene mit der Website des Leads: jedes Video wird gleich.');
  console.log(JSON.stringify({ ok: true, angelegt: !exists, dauer_s: Math.round(durationSec * 100) / 100, grundvideo: `${base.width}x${base.height}`, ausgabe: campaign.output, szenen: campaign.pages.map(p => ({ typ: p.type, von: p.start, bis: p.end })), hinweise }, null, 2));
}

async function cmdTest(args) {
  const dir = option(args, '--kampagne'), website = option(args, '--website'), out = ensureDir(option(args, '--aus'));
  const info = await loadCampaign(dir);
  const renderer = new Renderer(option(args, '--arbeit', false) || path.join(path.resolve(dir), '..', 'arbeit'));
  try {
    const result = await renderer.render(info, website, out);
    // Control image per scene, so the agent can check the composition without watching the video.
    const bilder = [];
    for (let i = 0; i < info.campaign.pages.length; i++) {
      const page = info.campaign.pages[i], image = path.join(out, `szene-${i + 1}.jpg`);
      await mediaCommand([...FFMPEG, '-ss', String((page.start + page.end) / 2), '-i', path.join(out, 'video.mp4'), '-frames:v', '1', '-update', '1', '-q:v', '4', image]);
      bilder.push(path.basename(image));
    }
    await writeJson(path.join(out, 'test.json'), { website, ...result, bilder });
    console.log(JSON.stringify({ ok: true, website, ...result, bilder }, null, 2));
  } catch (error) {
    console.log(JSON.stringify({ ok: false, website, grund: error instanceof RenderError ? error.reason : String(error.message || error) }, null, 2));
    process.exitCode = 1;
  } finally { await renderer.close(); }
}

const SEITEN_ID = /^[A-Za-z0-9]{22}$/;

async function cmdStapel(args) {
  const dir = option(args, '--kampagne'), ziel = path.resolve(option(args, '--ziel')), statusFile = path.resolve(option(args, '--status'));
  const auftrag = JSON.parse(await readFile(option(args, '--auftrag'), 'utf8'));
  const jobs = (Array.isArray(auftrag) ? auftrag : auftrag.leads || []).filter(job => job && SEITEN_ID.test(job.seiten_id || ''));
  const parallel = Number(process.env.RENDER_PARALLEL || 1);
  const info = await loadCampaign(dir);
  const renderer = new Renderer(option(args, '--arbeit', false) || path.join(path.resolve(dir), '..', 'arbeit'), parallel);
  const status = { gestartet: new Date().toISOString(), aktualisiert: null, beendet: null, gesamt: jobs.length, fertig: 0, neu: 0, offen: jobs.length, fehler: {}, fertige: [], sekunden_je_video: null };
  const save = async () => { status.aktualisiert = new Date().toISOString(); status.offen = status.gesamt - status.fertig - Object.keys(status.fehler).length; await writeJson(statusFile, status); };
  await save();
  let seconds = 0;
  // AC-Abweichung: unter 3 GiB freier Platte keinen Lead mehr beginnen (Durchgang endet, laufende rendern fertig).
  let abgebrochen = false;
  const platteVoll = async () => {
    if (abgebrochen) return true;
    let frei = null;
    try { const platte = await statfs(ziel); frei = platte.bavail * platte.bsize; } catch { frei = null; }
    if (abgebrochen) return true;
    if (frei !== null && frei < 3 * 1024 ** 3) {
      abgebrochen = true;
      status.abbruch = 'platte_voll';
      await save();
      return true;
    }
    return false;
  };
  try {
    const queue = new Semaphore(parallel);
    await Promise.all(jobs.map(job => queue.run(async () => {
      const pageDir = path.join(ziel, 'v', job.seiten_id);
      // Never create a page directory: a missing page was deleted after an objection or has expired.
      if (!(await stat(path.join(pageDir, 'index.html')).then(s => s.isFile(), () => false))) { status.fehler[job.seiten_id] = 'seite_fehlt'; await save(); return; }
      if (await stat(path.join(pageDir, 'video.mp4')).then(s => s.size > 0, () => false)) { status.fertig++; status.fertige.push(job.seiten_id); await save(); return; }
      if (await platteVoll()) return;
      try {
        const result = await renderer.render(info, job.website, pageDir);
        status.fertig++; status.neu++; status.fertige.push(job.seiten_id); seconds += result.totalSec;
        status.sekunden_je_video = Math.round(seconds / status.neu);
      } catch (error) {
        status.fehler[job.seiten_id] = error instanceof RenderError ? error.reason : 'render_failed';
        if (!(error instanceof RenderError)) console.error(`${job.seiten_id}: ${String(error.message || error).slice(0, 500)}`);
      }
      await save();
    })));
  } finally {
    status.beendet = new Date().toISOString();
    await save();
    await renderer.close();
  }
  console.log(JSON.stringify(status, null, 2));
}

export async function main(args = process.argv.slice(2)) {
  const [command, ...rest] = args;
  if (command === 'pruefen') return await cmdPruefen(rest);
  if (command === 'test') return await cmdTest(rest);
  if (command === 'stapel') return await cmdStapel(rest);
  throw new Error('Aufruf: render.mjs pruefen --kampagne <dir> [--anlegen] | test --kampagne <dir> --website <url> --aus <dir> | stapel --kampagne <dir> --auftrag <datei> --ziel <seiten> --status <datei>');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(`FEHLER: ${error instanceof Error ? error.message : error}`); process.exitCode = 1; });
}
