#!/usr/bin/env node
// Static engineering & index alignment verifier (S01–S08) for open-slide decks.
// Usage: node verify-static.mjs [--repo <path>] [--slide-id <id>]

import fs from 'node:fs';
import path from 'node:path';
import { parseCliArgs, resolveDeck, checkStaticSource } from './lib/deck-parser.mjs';

const args = parseCliArgs(process.argv.slice(2));
const repoRoot = path.resolve(args.repo || process.env.VERIFY_REPO_ROOT || process.cwd());
const deck = resolveDeck(repoRoot, args['slide-id']);

const allErrors = [];
const allWarnings = [];

// 1. Check index alignment (S06)
if (deck.hasDurations && deck.activePages.length !== deck.durations.length) {
  allErrors.push({
    rule: 'S06',
    file: deck.indexRelPath,
    line: 1,
    message: `export default 页数 (${deck.activePages.length}) 与 durations 长度 (${deck.durations.length}) 不一致`,
  });
}
if (deck.hasNotes && deck.activePages.length !== deck.notes.length) {
  allErrors.push({
    rule: 'S06',
    file: deck.indexRelPath,
    line: 1,
    message: `export default 页数 (${deck.activePages.length}) 与 notes 讲稿数量 (${deck.notes.length}) 不一致`,
  });
}
for (const n of deck.notes) {
  const len = n.text.replace(/\s+/g, '').length;
  if (len < 30) {
    allErrors.push({
      rule: 'S06',
      file: deck.indexRelPath,
      line: n.startLine,
      message: `第 ${String(n.pageNumber).padStart(2, '0')} 页讲稿过短 (${len} 字)，复杂细节应写在台词里支撑简洁画布`,
    });
  }
}

// 2. Check shared.tsx if present
if (fs.existsSync(deck.sharedPath)) {
  const res = checkStaticSource(fs.readFileSync(deck.sharedPath, 'utf8'), deck.sharedRelPath, { isShared: true });
  allErrors.push(...res.errors);
  allWarnings.push(...res.warnings);
}

// 3. Check each active page (deduplicated if single-file index.tsx)
const checkedFiles = new Set();
for (const page of deck.activePages) {
  if (checkedFiles.has(page.filePath)) continue;
  checkedFiles.add(page.filePath);
  const code = fs.readFileSync(page.filePath, 'utf8');
  const res = checkStaticSource(code, page.relPath);
  allErrors.push(...res.errors);
  allWarnings.push(...res.warnings);
}

const totalSec = deck.durations.reduce((acc, v) => acc + (typeof v === 'number' ? v : 0), 0);
const durStr = deck.hasDurations ? `${totalSec}s (${(totalSec / 60).toFixed(1)}m)` : 'unset';
console.log(
  `[verify-static] Deck=${deck.slideId} | activePages=${deck.activePages.length} | durations=${durStr} | errors=${allErrors.length} | warnings=${allWarnings.length}`,
);

for (const e of allErrors) {
  console.error(`  [ERROR][${e.rule}] ${e.file}:${e.line} - ${e.message}${e.snippet ? `\n    > ${e.snippet}` : ''}`);
}
for (const w of allWarnings) {
  console.log(`  [WARN ][${w.rule}] ${w.file}:${w.line} - ${w.message}`);
}

if (allErrors.length > 0) {
  process.exit(1);
}
