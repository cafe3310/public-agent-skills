#!/usr/bin/env node
/**
 * High-fidelity, slowest-speed PNG compressor for style-reference/ archives.
 *
 * Usage:
 *   node compress-style-pngs.mjs <target-dir-or-file> [--quality=80-95] [--speed=1] [--dry-run]
 *
 * Uses pngquant with --skip-if-larger, atomic temp-file replacement, and PNG
 * magic-byte verification. Designed for normal commits (no git history rewrite).
 */
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const PNG_SIG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

function parseArgs(argv) {
  const opts = { target: null, quality: '80-95', speed: '1', dryRun: false };
  for (const a of argv) {
    if (a === '--dry-run') opts.dryRun = true;
    else if (a.startsWith('--quality=')) opts.quality = a.slice('--quality='.length);
    else if (a.startsWith('--speed=')) opts.speed = a.slice('--speed='.length);
    else if (a === '-h' || a === '--help') {
      console.log('Usage: node compress-style-pngs.mjs <target-dir-or-file> [--quality=80-95] [--speed=1] [--dry-run]');
      process.exit(0);
    } else if (!opts.target) {
      opts.target = a;
    }
  }
  if (!opts.target) {
    console.error('Error: missing <target-dir-or-file>.');
    process.exit(2);
  }
  return opts;
}

function collectPngs(targetPath) {
  const abs = path.resolve(targetPath);
  if (!fs.existsSync(abs)) {
    console.error(`Error: path not found: ${abs}`);
    process.exit(2);
  }
  const st = fs.statSync(abs);
  if (st.isFile()) return abs.toLowerCase().endsWith('.png') ? [abs] : [];
  const out = [];
  (function walk(dir) {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) walk(full);
      else if (ent.name.toLowerCase().endsWith('.png') && !ent.name.includes('.pqtmp.')) out.push(full);
    }
  })(abs);
  return out.sort();
}

function hasValidPngHeader(filePath) {
  const buf = Buffer.alloc(8);
  const fd = fs.openSync(filePath, 'r');
  try {
    const n = fs.readSync(fd, buf, 0, 8, 0);
    return n === 8 && buf.equals(PNG_SIG);
  } finally {
    fs.closeSync(fd);
  }
}

function runPngquant(src, dst, quality, speed) {
  return new Promise((resolve) => {
    execFile(
      'pngquant',
      [`--quality=${quality}`, '--speed', String(speed), '--skip-if-larger', '--output', dst, '--force', src],
      (err) => resolve(err || null)
    );
  });
}

const opts = parseArgs(process.argv.slice(2));
const pngs = collectPngs(opts.target);
if (pngs.length === 0) {
  console.log('No PNG files found.');
  process.exit(0);
}

const tmpRoot = opts.dryRun ? fs.mkdtempSync(path.join(os.tmpdir(), 'compress-style-pngs-')) : null;
const concurrency = Math.max(2, Math.min(8, os.cpus().length));
let cursor = 0;
let compressed = 0;
let skipped = 0;
let failed = 0;
let beforeBytes = 0;
let afterBytes = 0;
const t0 = Date.now();

async function worker() {
  while (cursor < pngs.length) {
    const i = cursor++;
    const file = pngs[i];
    const origSz = fs.statSync(file).size;
    beforeBytes += origSz;
    const outPath = opts.dryRun ? path.join(tmpRoot, `${i}.png`) : `${file}.pqtmp.png`;

    const err = await runPngquant(file, outPath, opts.quality, opts.speed);
    if (err) {
      if (fs.existsSync(outPath)) fs.unlinkSync(outPath);
      if (err.code === 98 || err.code === 99) skipped++;
      else if (err.code === 'ENOENT') {
        console.error('Error: pngquant binary not found in PATH (install via `brew install pngquant`).');
        process.exit(127);
      } else {
        failed++;
      }
      afterBytes += origSz;
    } else if (fs.existsSync(outPath)) {
      const newSz = fs.statSync(outPath).size;
      if (newSz > 0 && newSz < origSz && hasValidPngHeader(outPath)) {
        if (!opts.dryRun) fs.renameSync(outPath, file);
        else fs.unlinkSync(outPath);
        compressed++;
        afterBytes += newSz;
      } else {
        fs.unlinkSync(outPath);
        skipped++;
        afterBytes += origSz;
      }
    } else {
      skipped++;
      afterBytes += origSz;
    }

    if ((i + 1) % 100 === 0 || i + 1 === pngs.length) {
      console.log(`progress: ${i + 1}/${pngs.length} (${Math.round((Date.now() - t0) / 1000)}s)`);
    }
  }
}

try {
  await Promise.all(Array.from({ length: concurrency }, () => worker()));
} finally {
  if (tmpRoot) fs.rmSync(tmpRoot, { recursive: true, force: true });
}

const mb = (b) => +(b / 1048576).toFixed(2);
console.log(JSON.stringify({
  mode: opts.dryRun ? 'dry-run' : 'in-place',
  quality: opts.quality,
  speed: Number(opts.speed),
  totalPngs: pngs.length,
  compressed,
  skipped,
  failed,
  beforeMB: mb(beforeBytes),
  afterMB: mb(afterBytes),
  savedMB: mb(beforeBytes - afterBytes),
  savedPct: beforeBytes > 0 ? `${Math.round((1 - afterBytes / beforeBytes) * 100)}%` : '0%',
  elapsedSec: Math.round((Date.now() - t0) / 1000),
}, null, 2));

if (failed > 0) process.exit(1);
