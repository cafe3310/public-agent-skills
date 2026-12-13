#!/usr/bin/env node
// Real 1920x1080 Headless Chrome CDP layout, overflow, orphan-wrap, side-bracket & density verifier (R01–R06).
// Usage: node verify-render.mjs [--repo <path>] [--slide-id <id>] [--url http://localhost:5173] [--out <dir>] [--strict-density]

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { parseCliArgs, resolveDeck } from './deck-parser.mjs';

const args = parseCliArgs(process.argv.slice(2));
const repoRoot = path.resolve(args.repo || process.env.VERIFY_REPO_ROOT || process.cwd());
const deck = resolveDeck(repoRoot, args['slide-id']);
const baseUrl = (args.url || process.env.SLIDE_URL || 'http://localhost:5173').replace(/\/$/, '');
const chromeBin =
  args.chrome || process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const evidenceDir = path.resolve(
  args.out || path.join(repoRoot, 'verifiers', 'evidence', 'latest'),
);
const strictDensity = args['strict-density'] === '1' || process.env.STRICT_DENSITY === '1';

function getFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on('error', reject);
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address();
      srv.close(() => resolve(port));
    });
  });
}

async function waitForUrl(url, timeoutMs = 8000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return true;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  return false;
}

class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.id = 0;
    this.pending = new Map();
  }

  connect() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.addEventListener('open', () => resolve());
      this.ws.addEventListener('error', (err) => reject(err));
      this.ws.addEventListener('message', (ev) => {
        const msg = JSON.parse(String(ev.data));
        if (msg.id && this.pending.has(msg.id)) {
          const { resolve: res, reject: rej } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) rej(new Error(msg.error.message || JSON.stringify(msg.error)));
          else res(msg.result);
        }
      });
    });
  }

  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  close() {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.close();
    }
  }
}

const EVAL_PAGE_SCRIPT = `(() => {
  const canvas = document.querySelector('[data-osd-canvas]') || document.body.firstElementChild;
  if (!canvas) return { error: 'No slide canvas element found' };
  const cRect = canvas.getBoundingClientRect();
  const scaleX = cRect.width / 1920 || 1;
  const scaleY = cRect.height / 1080 || 1;

  const scrollOverflowY = Math.round(canvas.scrollHeight - canvas.clientHeight);
  const scrollOverflowX = Math.round(canvas.scrollWidth - canvas.clientWidth);

  const outOfBounds = [];
  const orphanWraps = [];
  const tinyFonts = [];
  const sideBrackets = [];
  let borderedCardCount = 0;

  const walker = document.createTreeWalker(canvas, NodeFilter.SHOW_ELEMENT);
  const elements = [];
  while (walker.nextNode()) elements.push(walker.currentNode);

  for (const el of elements) {
    const tag = el.tagName.toLowerCase();
    if (tag === 'style' || tag === 'script') continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    if (cs.pointerEvents === 'none') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;

    const isSvgChild = el instanceof SVGElement && tag !== 'svg';

    // R01: Out-of-bounds in logical 1920x1080 px
    if (!isSvgChild) {
      const overRight = (r.right - cRect.right) / scaleX;
      const overBottom = (r.bottom - cRect.bottom) / scaleY;
      const overLeft = (cRect.left - r.left) / scaleX;
      const overTop = (cRect.top - r.top) / scaleY;
      if (overRight > 6 || overBottom > 6 || overLeft > 6 || overTop > 6) {
        outOfBounds.push({
          tag,
          text: (el.innerText || '').trim().slice(0, 40),
          over: {
            right: Math.round(overRight),
            bottom: Math.round(overBottom),
            left: Math.round(overLeft),
            top: Math.round(overTop),
          },
        });
      }
    }

    // R05 bordered cards + R06 single-side decorative bracket ("侧边 { 风格")
    if (!isSvgChild && tag !== 'svg') {
      const bt = parseFloat(cs.borderTopWidth) || 0;
      const br = parseFloat(cs.borderRightWidth) || 0;
      const bb = parseFloat(cs.borderBottomWidth) || 0;
      const bl = parseFloat(cs.borderLeftWidth) || 0;
      const hasAllFourBorders = bt >= 1 && br >= 1 && bb >= 1 && bl >= 1;
      const logW = r.width / scaleX;
      const logH = r.height / scaleY;
      if (hasAllFourBorders && logW > 140 && logH > 70 && logW < 1800 && logH < 950) {
        borderedCardCount++;
      }

      const maxRadius = Math.max(
        parseFloat(cs.borderTopLeftRadius) || 0,
        parseFloat(cs.borderTopRightRadius) || 0,
        parseFloat(cs.borderBottomLeftRadius) || 0,
        parseFloat(cs.borderBottomRightRadius) || 0,
      );
      const bgColor = cs.backgroundColor || '';
      const hasVisibleBg = bgColor !== '' && bgColor !== 'transparent' && bgColor !== 'rgba(0, 0, 0, 0)';
      const isLeftOrRightStripe = ((bl >= 3 && br === 0) || (br >= 3 && bl === 0)) && bt === 0 && bb === 0;
      const isRoundedTopOrBottomStripe =
        ((bt >= 3 && bb === 0) || (bb >= 3 && bt === 0)) && bl === 0 && br === 0 && maxRadius >= 4;

      if ((isLeftOrRightStripe && (maxRadius >= 2 || hasVisibleBg)) || isRoundedTopOrBottomStripe) {
        sideBrackets.push({
          tag,
          borders: [bt, br, bb, bl],
          radius: Math.round(maxRadius),
          text: (el.innerText || '').trim().slice(0, 36),
        });
      }
    }

    // R02 orphan wrap + R03 font size floor
    const hasDirectText = Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim().length > 0);
    if (hasDirectText && !isSvgChild) {
      const txt = (el.innerText || '').trim();
      const fontSize = parseFloat(cs.fontSize);
      const isPageNum = /^\\d{2}\\s*\\/\\s*\\d{2}$/.test(txt);
      if (!isPageNum && txt.length >= 6 && fontSize < 19.5) {
        tinyFonts.push({ tag, fontSize: Math.round(fontSize), text: txt.slice(0, 40) });
      }

      if ((tag === 'h1' || tag === 'h2' || fontSize >= 25) && txt.length >= 12) {
        const textNodes = Array.from(el.childNodes).filter((n) => n.nodeType === 3 && n.textContent.trim().length > 0);
        if (textNodes.length === 1) {
          const tn = textNodes[0];
          const str = tn.textContent.trim();
          const range = document.createRange();
          const lineMap = [];
          for (let i = 0; i < str.length; i++) {
            range.setStart(tn, i);
            range.setEnd(tn, i + 1);
            const rects = range.getClientRects();
            if (!rects.length) continue;
            const y = Math.round(rects[0].top / 4) * 4;
            if (!lineMap.length || Math.abs(lineMap[lineMap.length - 1].y - y) > 6) {
              lineMap.push({ y, chars: str[i] });
            } else {
              lineMap[lineMap.length - 1].chars += str[i];
            }
          }
          if (lineMap.length >= 2) {
            const last = lineMap[lineMap.length - 1].chars.replace(/[。，、；：！？「」『』（）()\\s]/g, '');
            if (last.length >= 1 && last.length <= 2 && /[\\u4e00-\\u9fff]/.test(last)) {
              orphanWraps.push({
                tag,
                fontSize: Math.round(fontSize),
                lastLine: lineMap[lineMap.length - 1].chars,
                fullText: str.slice(0, 50),
              });
            }
          }
        }
      }
    }
  }

  const rawText = (canvas.innerText || '').replace(/\\d{2}\\s*\\/\\s*\\d{2}/g, '');
  const cjkChars = (rawText.match(/[\\u4e00-\\u9fff]/g) || []).length;
  const latinWords = (rawText.match(/[A-Za-z0-9_.-]+/g) || []).length;

  return {
    canvasSize: { w: Math.round(cRect.width), h: Math.round(cRect.height) },
    scrollOverflowX,
    scrollOverflowY,
    outOfBounds: outOfBounds.slice(0, 6),
    orphanWraps,
    tinyFonts: tinyFonts.slice(0, 6),
    sideBrackets: sideBrackets.slice(0, 6),
    cjkChars,
    latinWords,
    borderedCardCount,
  };
})()`;

async function main() {
  const serverOk = await waitForUrl(`${baseUrl}/s/${deck.slideId}/preview?p=1`, 2500);
  if (!serverOk) {
    console.error(`[DOCTOR FAIL] Local open-slide preview server is not reachable at ${baseUrl}`);
    console.error(`  Start it first with: npm run dev (or pass --url http://localhost:<port>)`);
    process.exit(1);
  }
  if (!fs.existsSync(chromeBin)) {
    console.error(`[DOCTOR FAIL] Chrome binary not found at ${chromeBin} (override via --chrome or CHROME_BIN)`);
    process.exit(1);
  }

  fs.mkdirSync(evidenceDir, { recursive: true });
  const port = await getFreePort();
  const profileDir = fs.mkdtempSync(path.join(os.tmpdir(), 'osd-verify-chrome-'));

  const chrome = spawn(
    chromeBin,
    [
      '--headless=new',
      '--disable-gpu',
      '--no-first-run',
      '--no-default-browser-check',
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${profileDir}`,
      '--window-size=1920,1080',
      'about:blank',
    ],
    { stdio: 'ignore' },
  );

  let client;
  const results = [];
  let hardErrors = 0;
  let warnCount = 0;

  try {
    const cdpReady = await waitForUrl(`http://127.0.0.1:${port}/json/version`, 8000);
    if (!cdpReady) {
      throw new Error('Headless Chrome CDP endpoint failed to start');
    }
    const pagesResp = await fetch(`http://127.0.0.1:${port}/json/list`);
    const targets = await pagesResp.json();
    const pageTarget = targets.find((t) => t.type === 'page') || targets[0];
    if (!pageTarget?.webSocketDebuggerUrl) {
      throw new Error('Could not find Chrome page target WebSocket URL');
    }

    client = new CDPClient(pageTarget.webSocketDebuggerUrl);
    await client.connect();
    await client.send('Page.enable');
    await client.send('Runtime.enable');
    await client.send('Emulation.setDeviceMetricsOverride', {
      width: 1920,
      height: 1080,
      deviceScaleFactor: 1,
      mobile: false,
    });

    for (const page of deck.activePages) {
      const url = `${baseUrl}/s/${deck.slideId}/preview?p=${page.pageNumber}`;
      await client.send('Page.navigate', { url });
      await new Promise((r) => setTimeout(r, 420));
      await client.send('Runtime.evaluate', {
        awaitPromise: true,
        expression: `document.fonts && document.fonts.ready ? Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 3000))]) : Promise.resolve()`,
      });
      await new Promise((r) => setTimeout(r, 120));

      const evalRes = await client.send('Runtime.evaluate', {
        expression: EVAL_PAGE_SCRIPT,
        returnByValue: true,
      });
      const metrics = evalRes.result?.value || { error: 'Evaluation returned empty' };

      const shot = await client.send('Page.captureScreenshot', { format: 'png' });
      const pngName = `p${String(page.pageNumber).padStart(2, '0')}.png`;
      fs.writeFileSync(path.join(evidenceDir, pngName), Buffer.from(shot.data, 'base64'));

      const noteObj = deck.notes[page.pageNumber - 1];
      const noteCjk = noteObj ? (noteObj.text.match(/[\u4e00-\u9fff]/g) || []).length : 0;

      const pageErrors = [];
      const pageWarns = [];

      if (metrics.error) {
        pageErrors.push(`R01: ${metrics.error}`);
      } else {
        if (metrics.scrollOverflowY > 2 || metrics.scrollOverflowX > 2) {
          pageErrors.push(`R01: 画布滚动溢出 (dx=${metrics.scrollOverflowX}px, dy=${metrics.scrollOverflowY}px)`);
        }
        if (metrics.outOfBounds.length > 0) {
          pageErrors.push(
            `R01: ${metrics.outOfBounds.length} 个元素超出 1920x1080 画布边界 (${metrics.outOfBounds
              .map((o) => `${o.tag} "${o.text}"`)
              .join(', ')})`,
          );
        }
        if (metrics.orphanWraps.length > 0) {
          for (const ow of metrics.orphanWraps) {
            pageErrors.push(`R02: 末行孤字换行「${ow.lastLine}」(${ow.tag} ${ow.fontSize}px: "${ow.fullText}")`);
          }
        }
        if (metrics.sideBrackets && metrics.sideBrackets.length > 0) {
          for (const sb of metrics.sideBrackets) {
            pageErrors.push(
              `R06: 检测到「侧边 { / 单边圆角粗边」装饰 (borders=${sb.borders.join('/')}, r=${sb.radius}: "${sb.text}")，请改用纯色块或留白`,
            );
          }
        }
        if (metrics.tinyFonts.length > 0) {
          for (const tf of metrics.tinyFonts) {
            pageWarns.push(`R03: 正文字号偏小 ${tf.fontSize}px (${tf.tag}: "${tf.text}")`);
          }
        }
        if (metrics.cjkChars > 220) {
          const msg = `R04: 画布过密 (${metrics.cjkChars} 中文字 > 220，台词 ${noteCjk} 字)，建议精简画布并下沉细节到台词`;
          if (strictDensity) pageErrors.push(msg);
          else pageWarns.push(msg);
        } else if (metrics.cjkChars > 160) {
          pageWarns.push(`R04: 画布偏密 (${metrics.cjkChars} 中文字，理想 <= 160；台词 ${noteCjk} 字)`);
        }
        if (metrics.borderedCardCount > 4) {
          pageWarns.push(`R05: 页面含 ${metrics.borderedCardCount} 个显性边框容器（建议 <= 4，可去框改用间距分隔）`);
        }
      }

      hardErrors += pageErrors.length;
      warnCount += pageWarns.length;

      results.push({
        pageNumber: page.pageNumber,
        name: page.name,
        relPath: page.relPath,
        screenshot: path.relative(repoRoot, path.join(evidenceDir, pngName)),
        cjkChars: metrics.cjkChars ?? -1,
        noteCjk,
        borderedCardCount: metrics.borderedCardCount ?? -1,
        overflow: { x: metrics.scrollOverflowX ?? 0, y: metrics.scrollOverflowY ?? 0 },
        errors: pageErrors,
        warnings: pageWarns,
      });
    }
  } finally {
    if (client) client.close();
    if (chrome.exitCode === null) {
      await new Promise((resolve) => {
        const timer = setTimeout(() => {
          try {
            chrome.kill('SIGKILL');
          } catch {
            // ignore
          }
          resolve();
        }, 2000);
        chrome.once('exit', () => {
          clearTimeout(timer);
          resolve();
        });
        try {
          chrome.kill('SIGTERM');
        } catch {
          clearTimeout(timer);
          resolve();
        }
      });
    }
    try {
      fs.rmSync(profileDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 120 });
    } catch {
      // ignore macOS temp lock
    }
  }

  const avgCjk =
    results.reduce((s, r) => s + (r.cjkChars > 0 ? r.cjkChars : 0), 0) / Math.max(1, results.length);
  const report = {
    generatedAt: new Date().toISOString(),
    slideId: deck.slideId,
    baseUrl,
    totalPages: results.length,
    avgCjkChars: Math.round(avgCjk),
    hardErrors,
    warnCount,
    pages: results,
  };
  fs.writeFileSync(path.join(evidenceDir, 'metrics.json'), JSON.stringify(report, null, 2));

  console.log(
    `[verify-render] Deck=${deck.slideId} | pages=${results.length} | avgCJK=${Math.round(avgCjk)} | hardErrors=${hardErrors} | warnings=${warnCount}`,
  );
  console.log(`  Evidence saved: ${evidenceDir}/ (p01..p${String(results.length).padStart(2, '0')}.png + metrics.json)`);

  for (const r of results) {
    const tag = r.errors.length > 0 ? 'FAIL' : r.warnings.length > 0 ? 'WARN' : 'PASS';
    console.log(
      `  [${tag}] P${String(r.pageNumber).padStart(2, '0')} ${r.name.padEnd(32)} | CJK=${String(r.cjkChars).padStart(3)} | notes=${String(r.noteCjk).padStart(3)} | boxes=${r.borderedCardCount}`,
    );
    for (const e of r.errors) console.log(`         [ERROR] ${e}`);
    for (const w of r.warnings) console.log(`         [WARN ] ${w}`);
  }

  if (hardErrors > 0) {
    process.exit(1);
  }
}

main().catch((err) => {
  console.error('[verify-render] FATAL:', err);
  process.exit(1);
});
