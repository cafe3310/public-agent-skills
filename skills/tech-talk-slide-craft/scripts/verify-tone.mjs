#!/usr/bin/env node
// Copy, declutter, Chinese quote, tone, and desensitization verifier (T01–T07) for open-slide decks.
// Usage: node verify-tone.mjs [--repo <path>] [--slide-id <id>] [--desensitize-file <json>]

import fs from 'node:fs';
import path from 'node:path';
import { parseCliArgs, resolveDeck, loadDesensitizeRules, checkCopyAndTone } from './lib/deck-parser.mjs';

const args = parseCliArgs(process.argv.slice(2));
const repoRoot = path.resolve(args.repo || process.env.VERIFY_REPO_ROOT || process.cwd());
const deck = resolveDeck(repoRoot, args['slide-id']);
const desensitizeRules = loadDesensitizeRules(args['desensitize-file'] || process.env.DESENSITIZE_FILE);

const allErrors = [];
const allWarnings = [];

// 1. Check every active page TSX (deduplicated for single-file decks)
const checkedFiles = new Set();
for (const page of deck.activePages) {
  if (checkedFiles.has(page.filePath)) continue;
  checkedFiles.add(page.filePath);
  const code = fs.readFileSync(page.filePath, 'utf8');
  const label = page.isSingleFileIndex
    ? page.relPath
    : `${page.relPath} (P${String(page.pageNumber).padStart(2, '0')})`;
  const res = checkCopyAndTone(code, label, {
    isNotes: false,
    baseLine: 1,
    desensitizeRules,
  });
  allErrors.push(...res.errors);
  allWarnings.push(...res.warnings);
}

// 2. Check all active notes in index.tsx
for (const note of deck.notes) {
  if (!note.text) continue;
  const res = checkCopyAndTone(note.text, `${deck.indexRelPath} [notes P${String(note.pageNumber).padStart(2, '0')}]`, {
    isNotes: true,
    baseLine: note.startLine,
    desensitizeRules,
  });
  allErrors.push(...res.errors);
  allWarnings.push(...res.warnings);
}

console.log(
  `[verify-tone] Deck=${deck.slideId} | scanned=${checkedFiles.size} files + ${deck.notes.length} notes | errors=${allErrors.length} | warnings=${allWarnings.length}`,
);

for (const e of allErrors) {
  console.error(`  [ERROR][${e.rule}] ${e.file}:${e.line} - ${e.message}\n    > ${e.snippet}`);
}
for (const w of allWarnings) {
  console.log(`  [WARN ][${w.rule}] ${w.file}:${w.line} - ${w.message}\n    > ${w.snippet}`);
}

if (allErrors.length > 0) {
  process.exit(1);
}
