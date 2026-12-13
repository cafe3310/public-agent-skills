#!/usr/bin/env node
/**
 * Counterexample self-test for tech-talk-slide-craft deterministic verifiers.
 * Proves every static (S01-S05, S08) and copy/tone/desensitize (T01-T07) rule
 * catches real mistakes while a clean slide fixture passes with zero issues.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { checkStaticSource, checkCopyAndTone, loadDesensitizeRules } from './deck-parser.mjs';

const staticCases = [
  { rule: 'S01', code: `const x = items.map((i) => <div key={i}>{i}</div>);` },
  { rule: 'S02', code: `<div style={{ fontSize: '1.5rem', width: '50vw' }}>hi</div>` },
  { rule: 'S03', code: `<div style={{ overflow: 'hidden' }}>hi</div>` },
  { rule: 'S04', code: `<TopBar section="01" />` },
  { rule: 'S05', code: `<div style={{ opacity: 0.22 }}>muted text</div>` },
  { rule: 'S08', code: `<div style={{ borderLeft: '6px solid #B94A32', background: '#FDF4F2', borderRadius: 12 }}>callout</div>` },
  { rule: 'S08', code: `<div style={{ borderTop: '4px solid #2A6F6B', background: '#F3F9F8', borderRadius: 12 }}>panel</div>` },
];

for (const tc of staticCases) {
  const { errors } = checkStaticSource(tc.code, 'counterexample.tsx');
  assert.ok(
    errors.some((e) => e.rule === tc.rule),
    `Expected static rule ${tc.rule} to fail on: ${tc.code}`,
  );
}

// Prepare a temporary custom desensitize rule file to verify external rule loading
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'slide-verifier-selftest-'));
const customRulesFile = path.join(tmpDir, 'desensitize.json');
fs.writeFileSync(
  customRulesFile,
  JSON.stringify([
    'Internal-Codename-X',
    { pattern: 'secret-portal\\.corp', label: '内部测试域名' },
  ]),
  'utf8',
);

try {
  const desensitizeRules = loadDesensitizeRules(customRulesFile);

  const copyCases = [
    { rule: 'T01', code: `<div>“这是弯引号”</div>` },
    { rule: 'T02', code: `<div>01 · 产品视角</div>` },
    { rule: 'T03', code: `<div>本地路径 /Users/alice/work/secret.md</div>` },
    { rule: 'T03', code: `<div>工单 https://example.com/?workItemId=12345</div>` },
    { rule: 'T03', code: `<div>我们在 Internal-Codename-X 上跑了评测</div>` },
    { rule: 'T03', code: `<div>访问 https://secret-portal.corp/dashboard</div>` },
    { rule: 'T04', code: `<div>这套方案形成了完美闭环，核心是赋能业务抓手</div>` },
  ];

  for (const tc of copyCases) {
    const { errors } = checkCopyAndTone(tc.code, 'counterexample.tsx', {
      isNotes: false,
      desensitizeRules,
    });
    assert.ok(
      errors.some((e) => e.rule === tc.rule),
      `Expected copy rule ${tc.rule} to fail on: ${tc.code}`,
    );
  }

  const warnCases = [
    { rule: 'T05', code: `<span>CALL FOR ACTION</span>` },
    {
      rule: 'T06',
      code: `<div>这是一段故意塞在幻灯片画布上的超长中文段落用于测试单段字数上限是否能准确触发告警提示让讲者把复杂说明移入台词而不是堆满整页画面</div>`,
    },
    { rule: 'T07', code: `- **核心观点**：这段用了机械粗体冒号`, isNotes: true },
  ];

  for (const tc of warnCases) {
    const { warnings } = checkCopyAndTone(tc.code, 'counterexample.tsx', {
      isNotes: Boolean(tc.isNotes),
      desensitizeRules,
    });
    assert.ok(
      warnings.some((w) => w.rule === tc.rule),
      `Expected warning rule ${tc.rule} to trigger on: ${tc.code}`,
    );
  }

  const cleanSample = `
export const CleanSlide = () => (
  <div style={{ width: '100%', height: '100%', padding: 48 }}>
    <h1 style={{ fontSize: 48 }}>「清晰标题」</h1>
    <p style={{ fontSize: 28 }}>简短平实的结论陈述，细节放在台词中口述。</p>
  </div>
);
`;
  const cleanStatic = checkStaticSource(cleanSample, 'clean.tsx');
  const cleanCopy = checkCopyAndTone(cleanSample, 'clean.tsx', { desensitizeRules });
  assert.equal(cleanStatic.errors.length, 0, 'Clean sample had unexpected static errors');
  assert.equal(cleanStatic.warnings.length, 0, 'Clean sample had unexpected static warnings');
  assert.equal(cleanCopy.errors.length, 0, 'Clean sample had unexpected copy errors');
  assert.equal(cleanCopy.warnings.length, 0, 'Clean sample had unexpected copy warnings');

  console.log(
    `SELFTEST PASSED: ${staticCases.length} static errors + ${copyCases.length} copy/desensitize errors + ${warnCases.length} warnings caught; clean fixture passed with 0 issues.`,
  );
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
