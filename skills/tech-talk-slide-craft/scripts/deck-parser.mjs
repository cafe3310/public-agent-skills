import fs from 'node:fs';
import path from 'node:path';

export function parseCliArgs(argv) {
  const opts = {};
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (!token.startsWith('--')) continue;
    const eqIdx = token.indexOf('=');
    if (eqIdx !== -1) {
      opts[token.slice(2, eqIdx)] = token.slice(eqIdx + 1);
    } else if (i + 1 < argv.length && !argv[i + 1].startsWith('--')) {
      opts[token.slice(2)] = argv[++i];
    } else {
      opts[token.slice(2)] = '1';
    }
  }
  return opts;
}

export function findSlidesBaseDir(repoRoot) {
  const flatDir = path.join(repoRoot, 'slides');
  if (fs.existsSync(flatDir)) return flatDir;
  const monorepoDir = path.join(repoRoot, 'projects', 'openslides', 'slides');
  if (fs.existsSync(monorepoDir)) return monorepoDir;
  throw new Error(`No slides/ directory found in ${repoRoot} (checked slides/ and projects/openslides/slides/)`);
}

export function discoverSlideId(repoRoot, explicitId) {
  if (explicitId) return explicitId;
  if (process.env.SLIDE_ID) return process.env.SLIDE_ID;

  const slidesDir = findSlidesBaseDir(repoRoot);
  const candidates = fs
    .readdirSync(slidesDir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && fs.existsSync(path.join(slidesDir, d.name, 'index.tsx')))
    .map((d) => d.name)
    .sort();

  if (candidates.length === 0) {
    throw new Error(`No deck with index.tsx found under ${slidesDir}`);
  }
  if (candidates.length > 1) {
    throw new Error(
      `Multiple decks found under ${path.relative(repoRoot, slidesDir)}/ (${candidates.join(', ')}). Pass --slide-id <id> or set SLIDE_ID.`,
    );
  }
  return candidates[0];
}

export function resolveDeck(repoRoot, explicitSlideId) {
  const slideId = discoverSlideId(repoRoot, explicitSlideId);
  const slidesDir = findSlidesBaseDir(repoRoot);
  const deckDir = path.join(slidesDir, slideId);
  const indexPath = path.join(deckDir, 'index.tsx');
  if (!fs.existsSync(indexPath)) {
    throw new Error(`Deck index not found: ${indexPath}`);
  }
  const indexSrc = fs.readFileSync(indexPath, 'utf8');

  // Parse local ./pages/ imports if the deck uses split-file organization
  const importMap = new Map();
  const importRe = /^import\s+\{\s*([A-Za-z0-9_]+)\s*\}\s+from\s+['"](\.\/pages\/[^'"]+)['"];/gm;
  let m;
  while ((m = importRe.exec(indexSrc)) !== null) {
    const base = m[2].replace(/\.tsx?$/, '');
    importMap.set(m[1], path.join(deckDir, `${base}.tsx`));
  }

  // Parse active pages from export default [...] (supports `satisfies Page[]` or plain array)
  const defaultMatch = indexSrc.match(/export\s+default\s+\[([\s\S]*?)\](?:\s+satisfies\s+Page\[\])?;/);
  if (!defaultMatch) {
    throw new Error(`Could not locate export default [...] in ${indexPath}`);
  }

  const activePages = [];
  for (const rawLine of defaultMatch[1].split('\n')) {
    const cleaned = rawLine.replace(/\/\/.*$/, '').trim().replace(/,$/, '').trim();
    if (!cleaned) continue;
    const importedPath = importMap.get(cleaned);
    const filePath = importedPath || indexPath;
    activePages.push({
      pageNumber: activePages.length + 1,
      name: cleaned,
      filePath,
      isSingleFileIndex: !importedPath,
      relPath: path.relative(repoRoot, filePath),
    });
  }

  // Parse durations array (optional)
  const durMatch = indexSrc.match(/export\s+const\s+durations[^=]*=\s*\[([\s\S]*?)\];/);
  const durations = [];
  if (durMatch) {
    for (const rawLine of durMatch[1].split('\n')) {
      const cleaned = rawLine.replace(/\/\/.*$/, '').trim().replace(/,$/, '').trim();
      if (!cleaned) continue;
      if (cleaned === 'undefined') {
        durations.push(undefined);
      } else if (/^\d+$/.test(cleaned)) {
        durations.push(Number(cleaned));
      }
    }
  }

  // Parse notes entries (supports backtick template literals, single/double quotes, or undefined)
  const notesMatch = indexSrc.match(/export\s+const\s+notes[^=]*=\s*\[([\s\S]*?)\];/);
  const notes = [];
  if (notesMatch) {
    const notesStartIdx = indexSrc.indexOf(notesMatch[1]);
    const notesBlock = notesMatch[1];
    let i = 0;
    while (i < notesBlock.length) {
      if (notesBlock[i] === '/' && notesBlock[i + 1] === '/') {
        while (i < notesBlock.length && notesBlock[i] !== '\n') i++;
        continue;
      }
      if (notesBlock[i] === '/' && notesBlock[i + 1] === '*') {
        i += 2;
        while (i < notesBlock.length && !(notesBlock[i] === '*' && notesBlock[i + 1] === '/')) i++;
        i += 2;
        continue;
      }
      const ch = notesBlock[i];
      if (ch === '`' || ch === "'" || ch === '"') {
        const quote = ch;
        const startOffset = notesStartIdx + i;
        const startLine = indexSrc.slice(0, startOffset).split('\n').length;
        i++;
        let content = '';
        while (i < notesBlock.length) {
          if (notesBlock[i] === '\\' && i + 1 < notesBlock.length) {
            content += notesBlock[i + 1];
            i += 2;
            continue;
          }
          if (notesBlock[i] === quote) {
            i++;
            break;
          }
          content += notesBlock[i++];
        }
        notes.push({
          pageNumber: notes.length + 1,
          startLine,
          text: content,
        });
        continue;
      }
      if (notesBlock.slice(i, i + 9) === 'undefined' && !/[A-Za-z0-9_$]/.test(notesBlock[i + 9] || '')) {
        const startLine = indexSrc.slice(0, notesStartIdx + i).split('\n').length;
        notes.push({
          pageNumber: notes.length + 1,
          startLine,
          text: '',
        });
        i += 9;
        continue;
      }
      i++;
    }
  }

  return {
    slideId,
    deckDir,
    indexPath,
    indexRelPath: path.relative(repoRoot, indexPath),
    sharedPath: path.join(deckDir, 'shared.tsx'),
    sharedRelPath: path.relative(repoRoot, path.join(deckDir, 'shared.tsx')),
    indexSrc,
    activePages,
    hasDurations: Boolean(durMatch),
    durations,
    hasNotes: Boolean(notesMatch),
    notes,
  };
}

export function stripLineComments(line) {
  const idx = line.search(/(?<!:)\/\//);
  return idx === -1 ? line : line.slice(0, idx);
}

/**
 * Pure static engineering rule checks (S01–S08) on a single slide TSX source.
 */
export function checkStaticSource(code, relPath, { isShared = false } = {}) {
  const errors = [];
  const warnings = [];
  const lines = code.split('\n');

  let cardBoxCount = 0;

  lines.forEach((rawLine, idx) => {
    const lineNo = idx + 1;
    const trimmed = rawLine.trim();
    if (trimmed.startsWith('//') || trimmed.startsWith('*') || trimmed.startsWith('/*')) {
      return;
    }
    const line = stripLineComments(rawLine);

    // S01: Ban array.map rendering
    if (!isShared && /\.map\s*\(/.test(line) && !rawLine.includes('@allow-map')) {
      errors.push({
        rule: 'S01',
        file: relPath,
        line: lineNo,
        message: '禁止使用 array.map 渲染重复 UI 元素，请在 JSX 中显式实例化以支持 Inspector 精准选中',
        snippet: trimmed.slice(0, 100),
      });
    }

    // S02: Ban rem / vw / vh relative units
    if (/['"`][^'"`]*\b\d+(?:\.\d+)?(?:rem|vw|vh)\b[^'"`]*['"`]/.test(line) && !rawLine.includes('@allow-unit')) {
      errors.push({
        rule: 'S02',
        file: relPath,
        line: lineNo,
        message: '固定 1920x1080 画布禁止使用 rem / vw / vh 单位，请改用绝对 px 数值',
        snippet: trimmed.slice(0, 100),
      });
    }

    // S03: Ban overflow: auto / scroll / hidden hiding overflow
    if (/overflow[XY]?\s*:\s*['"](auto|scroll|hidden)['"]/.test(line) && !rawLine.includes('@allow-overflow')) {
      errors.push({
        rule: 'S03',
        file: relPath,
        line: lineNo,
        message: '禁止使用 overflow: auto/scroll/hidden 遮盖溢出，请精简文字或拆页',
        snippet: trimmed.slice(0, 100),
      });
    }

    // S04: Ban redundant TopBar
    if (/\bTopBar\b/.test(line) && !rawLine.includes('@allow-topbar')) {
      errors.push({
        rule: 'S04',
        file: relPath,
        line: lineNo,
        message: '建议移除 TopBar 顶栏，为正文留出更多 1080px 垂直空间',
        snippet: trimmed.slice(0, 100),
      });
    }

    // S05: Ban low opacity (< 0.5) on text/card containers (PDF text rasterization artifact risk)
    const opMatch = line.match(/\bopacity\s*:\s*(0?\.\d+)/);
    if (opMatch && !isShared && !rawLine.includes('@allow-opacity')) {
      const val = Number(opMatch[1]);
      const isSvgOrDecor =
        /<(line|rect|path|circle|polygon|GridBg)\b/.test(line) ||
        /opacity=\{/.test(line) ||
        /background:/.test(line);
      if (val > 0 && val < 0.5 && !isSvgOrDecor) {
        errors.push({
          rule: 'S05',
          file: relPath,
          line: lineNo,
          message: `避免在文本或卡片容器使用低透明度 opacity: ${val}（导出 PDF 易产生文字粘连），请改用浅灰实色如 #A1A1AA / #D4D4D8`,
          snippet: trimmed.slice(0, 100),
        });
      }
    }

    if (/<CardBox\b/.test(line)) {
      cardBoxCount++;
    }
  });

  // S08: Ban decorative side-stripe callouts ("侧边 { 风格")
  if (!isShared) {
    const styleObjRe = /style=\{\{([\s\S]*?)\}\}/g;
    let sm;
    while ((sm = styleObjRe.exec(code)) !== null) {
      const body = sm[1];
      if (body.includes('@allow-side-border')) continue;
      const startLine = code.slice(0, sm.index).split('\n').length;
      const hasRadius = /\bborderRadius\s*:\s*(?!0\b)/.test(body);
      const hasBg = /\bbackground(?:Color)?\s*:\s*(?!['"]transparent['"])/.test(body);
      const hasFullBorder = /\bborder\s*:/.test(body);
      const hasSideBorder = /\bborder(?:Left|Right)\s*:/.test(body);
      const hasThickTopBottom = /\bborder(?:Top|Bottom)\s*:\s*[`'"][^`'"]*\b([3-9]|\d{2,})px\b/.test(body);

      if (!hasFullBorder && hasSideBorder && (hasRadius || hasBg)) {
        errors.push({
          rule: 'S08',
          file: relPath,
          line: startLine,
          message: '禁止使用「侧边 { / 单边彩条 + 色块或圆角」装饰，请直接改用纯色块、横线或自然留白',
          snippet: body.replace(/\s+/g, ' ').trim().slice(0, 100),
        });
      } else if (!hasFullBorder && hasThickTopBottom && hasRadius) {
        errors.push({
          rule: 'S08',
          file: relPath,
          line: startLine,
          message: '禁止在圆角色块上叠加单边粗边框（会产生弯弧括号角），请直接使用纯色块或直角细分割线',
          snippet: body.replace(/\s+/g, ' ').trim().slice(0, 100),
        });
      }
    }
  }

  if (!isShared && cardBoxCount > 4) {
    warnings.push({
      rule: 'S07',
      file: relPath,
      line: 1,
      message: `本页包含 ${cardBoxCount} 个 CardBox 边框容器（建议 <= 4），可去掉部分冗余边框改用间距与对齐分组`,
      snippet: `CardBox count = ${cardBoxCount}`,
    });
  }

  return { errors, warnings };
}

export const DEFAULT_DESENSITIZE_RULES = [
  { pattern: /\/Users\/[A-Za-z0-9_.-]+\//, label: '本机 macOS 绝对路径 (/Users/...)' },
  { pattern: /\/home\/[A-Za-z0-9_.-]+\//, label: '本机 Linux 绝对路径 (/home/...)' },
  { pattern: /[A-Z]:\\Users\\[A-Za-z0-9_.-]+\\/, label: '本机 Windows 绝对路径' },
  { pattern: /workItemId=/i, label: '疑似内部工单链接参数 (workItemId)' },
];

export function loadDesensitizeRules(filePath) {
  const rules = [...DEFAULT_DESENSITIZE_RULES];
  if (!filePath) return rules;
  const raw = JSON.parse(fs.readFileSync(filePath, 'utf8'));
  if (!Array.isArray(raw)) {
    throw new Error(`Desensitize file must contain a JSON array: ${filePath}`);
  }
  for (const item of raw) {
    if (typeof item === 'string') {
      rules.push({ pattern: new RegExp(item, 'i'), label: `自定义脱敏词 (${item})` });
    } else if (item && item.pattern) {
      rules.push({
        pattern: new RegExp(item.pattern, item.flags || 'i'),
        label: item.label || `自定义脱敏规则 (${item.pattern})`,
      });
    }
  }
  return rules;
}

export const HYPE_JARGON_TERMS = [
  '硬核实证',
  '全面击穿',
  '强势击穿',
  '霸榜',
  '终极铁律',
  '降维打击',
  '完美闭环',
  '完全闭环',
  '闭环',
  '核武器级',
  '彻底颠覆',
  '史诗级',
  '唯一正解',
  '赋能',
  '抓手',
  '护城河',
  '弹药库',
  '拉通对齐',
  '打法',
  '降载',
  '本质在于',
  '本质是',
  '本质上',
  '核心是',
  '彻底告别',
  '彻底解决',
  '颠覆性',
  '数据飞轮',
  '说白了',
  '值得注意的是',
  '不可否认',
  '毫不夸张',
];

const REDUNDANT_UPPER_STAMPS = [
  'CALL FOR ACTION',
  'INPUT VERIFIER',
  'OUTPUT VERIFIER',
  'VERIFY',
  'PART 01',
  'PART 02',
  'PART 03',
  'PART 04',
  'TAKEAWAY',
  'KEY INSIGHT',
  'ARCHITECTURE',
  'OVERVIEW',
];

/**
 * Copy, visual declutter, tone, and desensitization checks (T01–T07).
 */
export function checkCopyAndTone(
  text,
  relPath,
  { isNotes = false, baseLine = 1, desensitizeRules = DEFAULT_DESENSITIZE_RULES } = {},
) {
  const errors = [];
  const warnings = [];
  const lines = text.split('\n');

  let emDashCount = 0;

  lines.forEach((rawLine, idx) => {
    const lineNo = baseLine + idx;
    const trimmed = rawLine.trim();
    if (!isNotes) {
      if (
        trimmed.startsWith('import ') ||
        trimmed.startsWith('//') ||
        trimmed.startsWith('*') ||
        trimmed.startsWith('/*')
      ) {
        return;
      }
    }
    const line = isNotes ? rawLine : stripLineComments(rawLine);

    // T01: Chinese curly quotes
    if (/[“”‘’]/.test(line) && !rawLine.includes('@allow-quote')) {
      errors.push({
        rule: 'T01',
        file: relPath,
        line: lineNo,
        message: '发现中文弯引号 “” 或 ‘’，请统一替换为直角引号「」或嵌套『』',
        snippet: trimmed.slice(0, 100),
      });
    }

    // T02: Mechanical middle dot '·' on slide canvas
    if (!isNotes && line.includes('·') && !rawLine.includes('@allow-dot')) {
      errors.push({
        rule: 'T02',
        file: relPath,
        line: lineNo,
        message: '禁止使用中间圆点「·」拼接标签或短语，请改用空格、换行或独立视觉层级',
        snippet: trimmed.slice(0, 100),
      });
    }

    // T03: Desensitization rules
    for (const rule of desensitizeRules) {
      if (rule.pattern.test(line)) {
        errors.push({
          rule: 'T03',
          file: relPath,
          line: lineNo,
          message: `命中脱敏红线：${rule.label}，请移除或替换为公开通用表述`,
          snippet: trimmed.slice(0, 100),
        });
      }
    }

    // T04: Hype / corporate jargon / AI cliché blacklist
    if (!rawLine.includes('@allow-term')) {
      for (const term of HYPE_JARGON_TERMS) {
        if (line.includes(term)) {
          errors.push({
            rule: 'T04',
            file: relPath,
            line: lineNo,
            message: `命中大词/宣传腔/黑话「${term}」，请替换为平实具体的动作或机制描述`,
            snippet: trimmed.slice(0, 100),
          });
        }
      }
    }

    // T05: Redundant ALL-CAPS English stamps on slide canvas
    if (!isNotes && !rawLine.includes('@allow-stamp')) {
      for (const stamp of REDUNDANT_UPPER_STAMPS) {
        const escaped = stamp.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const re = new RegExp(`(>\\s*${escaped}\\s*<|^\\s*${escaped}\\s*$|['"]${escaped}['"])`);
        if (re.test(line)) {
          warnings.push({
            rule: 'T05',
            file: relPath,
            line: lineNo,
            message: `疑似同义全大写英文装饰标签「${stamp}」，若中文已说清建议直接删除`,
            snippet: trimmed.slice(0, 100),
          });
        }
      }
    }

    // T06a: Em-dash counting on slide canvas
    if (!isNotes) {
      const dashes = line.match(/——/g);
      if (dashes) emDashCount += dashes.length;
    }

    // T06b: Overly long single Chinese line on slide canvas (> 55 CJK chars)
    if (!isNotes && !rawLine.includes('@allow-long')) {
      const cjkCount = (line.match(/[\u4e00-\u9fff]/g) || []).length;
      if (cjkCount > 55) {
        warnings.push({
          rule: 'T06',
          file: relPath,
          line: lineNo,
          message: `单段画布中文达 ${cjkCount} 字（建议 <= 55 字），复杂解释请下沉到 export const notes 台词`,
          snippet: trimmed.slice(0, 100),
        });
      }
    }

    // T07: Bold-colon boilerplate (**xxx**：)
    if (/\*\*[^*]{1,24}\*\*\s*[:：]/.test(line)) {
      warnings.push({
        rule: 'T07',
        file: relPath,
        line: lineNo,
        message: '发现生硬的「**粗体**：描述」格式，请改写为自然陈述句',
        snippet: trimmed.slice(0, 100),
      });
    }
  });

  if (!isNotes && emDashCount > 1) {
    warnings.push({
      rule: 'T06',
      file: relPath,
      line: 1,
      message: `本页画布出现 ${emDashCount} 处破折号「——」（建议单页 <= 1），请改用句号、逗号或留白层级`,
      snippet: `emDashCount = ${emDashCount}`,
    });
  }

  return { errors, warnings };
}
