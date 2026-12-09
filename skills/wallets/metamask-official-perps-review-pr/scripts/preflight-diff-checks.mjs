#!/usr/bin/env node
// Deterministic pre-flight diff scanner for mechanical Perps review rules.
// Pure Node ESM (zero external dependencies).
//
// Programmatic API:
//   import { parseUnifiedDiff, scanUnifiedDiff, RULES } from './preflight-diff-checks.mjs';
//
// CLI usage:
//   node preflight-diff-checks.mjs --diff <patch-file> [--out <json-file>]
//   node preflight-diff-checks.mjs <base> <head> [--cwd <repo>] [--out <json-file>]
//   git diff main..HEAD | node preflight-diff-checks.mjs [--out <json-file>]
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const SCHEMA_VERSION = 1;

export const RULES = Object.freeze({
  'unsafe-type-cast': {
    id: 'unsafe-type-cast',
    severity: 'blocking',
    family: 'reuse-and-types',
    message: 'Unsafe type cast (`as unknown as` / `as any`) in non-test source; narrow or validate types instead.',
  },
  'refetch-interval': {
    id: 'refetch-interval',
    severity: 'blocking',
    family: 'connection-websocket-architecture',
    message: '`refetchInterval` in query hook/source; Perps data should come from the shared stream channel rather than polling.',
  },
  'raw-detailed-order-type': {
    id: 'raw-detailed-order-type',
    severity: 'blocking',
    family: 'protocol-abstraction',
    message: 'Raw `detailedOrderType` rendered in JSX; map provider-native text through a locale string or normalized constant.',
  },
  'ticket-or-pr-comment': {
    id: 'ticket-or-pr-comment',
    severity: 'advisory',
    family: 'base-review',
    message: 'Ticket key or PR number in source comment; comments should explain why without referencing tracker IDs.',
  },
  'todo-comment': {
    id: 'todo-comment',
    severity: 'advisory',
    family: 'base-review',
    message: 'Leftover TODO/FIXME/HACK/XXX comment in source; resolve or remove before merge.',
  },
  'console-log': {
    id: 'console-log',
    severity: 'blocking',
    family: 'base-review',
    message: 'Debug `console.log(` in non-test source; remove or use structured logger.',
  },
  'per-call-intl-formatter': {
    id: 'per-call-intl-formatter',
    severity: 'blocking',
    family: 'shared-formatting-display-precision',
    message: 'Per-call `new Intl.NumberFormat(` or `.toLocaleString(`; reuse a cached formatter or shared `@metamask/perps-controller` formatter.',
  },
  'test-real-settimeout': {
    id: 'test-real-settimeout',
    severity: 'blocking',
    family: 'test-layer-coverage',
    message: 'Real `setTimeout(` wait in unit test; use fake timers or deterministic async synchronization.',
  },
  'legacy-to-precision-5': {
    id: 'legacy-to-precision-5',
    severity: 'blocking',
    family: 'protocol-abstraction',
    message: 'Legacy `.toPrecision(5)` price truncation; use `@metamask/perps-controller` provider precision helpers with `szDecimals`.',
  },
  'nullish-zero-fallback': {
    id: 'nullish-zero-fallback',
    severity: 'advisory-verify',
    family: 'missing-numeric-data-stays-undefined',
    message: 'Candidate `?? 0` / `|| 0` fallback in financial/perps code; verify whether `0` is a confirmed zero or conceals missing/loading data.',
  },
});

const CODE_FILE_RE = /\.(?:[cm]?[jt]sx?)$/i;
const TS_FILE_RE = /\.(?:[cm]?tsx?)$/i;
const JSX_FILE_RE = /\.[jt]sx$/i;
const DECLARATION_FILE_RE = /\.d\.[cm]?ts$/i;
const TEST_OR_MOCK_DIR_RE = /(?:^|\/)(?:__tests__|__mocks__|test|tests)\//i;
const TEST_OR_MOCK_FILE_RE = /\.(?:test|spec|stories|mock)\.[cm]?[jt]sx?$/i;
const UNIT_TEST_FILE_RE = /\.(?:test|spec)\.[cm]?[jt]sx?$/i;
const E2E_PATH_RE = /(?:^|\/)e2e\//i;
const CLI_OR_SCRIPT_PATH_RE = /(?:^|\/)(?:cli|scripts|bin)\//i;
const STYLE_FILE_RE = /\.(?:styles?|theme|css)\.[cm]?[jt]sx?$/i;

const PERPS_PATH_SEGMENT_RE = /(?:^|\/)[^/]*(?:perps|perpetual|hyperliquid|lighter)[^/]*(?:\/|$)/i;
const FINANCIAL_DIR_SEGMENT_RE =
  /(?:^|\/)(?:domain|order|orders|queries|trading|positions|balances|margin|pnl|fees|tpsl|liquidation|funding)(?:\/|$)/i;
const FINANCIAL_FILENAME_RE =
  /(?:^|\/)[^/]*(?:order|position|margin|leverage|pnl|fee|balance|price|funding|liquidation|tpsl|trade|sizing)[^/]*\.[cm]?[jt]sx?$/i;

const UNSAFE_CAST_RE = /\bas\s+unknown\s+as\b|\bas\s+any\b/;
const REFETCH_INTERVAL_RE = /\brefetchInterval(?:InBackground)?\s*(?::|=)/;
const REFETCH_DISABLED_OR_TYPE_RE =
  /\brefetchInterval(?:InBackground)?\s*(?::|=)\s*(?:false|number|boolean)\b/;
const REFETCH_CONDITIONAL_FALLBACK_RE =
  /\brefetchInterval(?:InBackground)?\s*(?::|=)\s*[^,}\n]*(?:\?\s*false\s*:|:\s*false\b)/;
const TICKET_OR_PR_COMMENT_RE =
  /\bTAT-\d+\b|\b(?:PR|pull\s+request|GH)\s*#?\d+\b|\(#\d+\)|\b(?:see|per|from|in|fix|fixes|fixed|close|closes|ref|refs|revert|reverts|follow[- ]?up(?:\s+to)?)\s+#\d+\b/i;
const TODO_COMMENT_RE = /\b(?:TODO|FIXME|HACK|XXX)\b/;
const CONSOLE_LOG_RE = /\bconsole\.log\s*\(/;
const TO_LOCALE_STRING_RE = /\.toLocaleString\s*\(/;
const NEW_INTL_NF_RE = /\bnew\s+Intl\.NumberFormat\s*\(/;
const MODULE_SINGLETON_INTL_RE =
  /^(?:export\s+)?(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*(?::\s*[^=]+)?=\s*new\s+Intl\.NumberFormat\s*\(/;
const SET_TIMEOUT_RE = /\b(?:globalThis\.|window\.)?setTimeout\s*\(/;
const LEGACY_TO_PRECISION_5_RE = /\.toPrecision\s*\(\s*5\s*\)/;
const NULLISH_ZERO_RE = /(?:\?\?|\|\|)\s*(?:0(?:n|\.0+)?(?![.\w])|'0')/;
const TRAILING_FALLBACK_OP_RE = /(?:\?\?|\|\|)\s*$/;
const LEADING_ZERO_LITERAL_RE = /^\s*(?:0(?:n|\.0+)?(?![.\w])|'0')/;

const JSX_DISPLAY_PROP_RE =
  /\b(?:label|title|text|value|children|subtitle|description|placeholder|heading|content|tooltip)\s*=\s*\{([^{}]+)\}/g;
const JSX_CHILD_EXPR_RE = /(?<!=)>[^<{}]*\{([^{}]+)\}/g;
const DESTRUCTURE_ALIAS_RE = /\bdetailedOrderType\s*:\s*([A-Za-z_$][\w$]*)\b/;
const ASSIGN_ALIAS_RE =
  /^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::\s*[^=]+)?=\s*(.+)$/;

function escapeRegex(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function normalizeDiffPath(rawHeaderPath) {
  let file = rawHeaderPath.trim();
  if (file.startsWith('"') && file.endsWith('"')) {
    file = file.slice(1, -1).replace(/\\(["\\])/g, '$1');
  }
  if (file === '/dev/null') return null;
  if (file.startsWith('b/')) file = file.slice(2);
  return file;
}

/**
 * Linear-time single-line splitter separating code (with string literals normalized),
 * comment text, and updated multi-line block comment state.
 * Preserves `'0'` / `"0"` / `` `0` `` as `'0'` in `codeNormalized` so `?? '0'` matches
 * while arbitrary string contents like `"as any"` or `"?? 0"` never trigger code rules.
 */
export function splitCodeAndComment(line, inBlockComment = false) {
  let code = '';
  let codeNormalized = '';
  let comment = '';
  let block = inBlockComment;
  let quote = null;
  let strBuf = '';
  let escaped = false;

  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    const next = line[i + 1];

    if (block) {
      if (ch === '*' && next === '/') {
        block = false;
        i += 1;
      } else {
        comment += ch;
      }
      continue;
    }

    if (quote !== null) {
      code += ch;
      if (escaped) {
        strBuf += ch;
        escaped = false;
      } else if (ch === '\\') {
        strBuf += ch;
        escaped = true;
      } else if (ch === quote) {
        codeNormalized += strBuf === '0' ? "'0'" : "''";
        quote = null;
        strBuf = '';
      } else {
        strBuf += ch;
      }
      continue;
    }

    if (ch === '/' && next === '/') {
      comment += line.slice(i + 2);
      break;
    }
    if (ch === '/' && next === '*') {
      block = true;
      i += 1;
      continue;
    }
    if (ch === '"' || ch === '`' || (ch === "'" && !(i > 0 && /[A-Za-z0-9]/.test(line[i - 1])))) {
      quote = ch;
      strBuf = '';
      code += ch;
      continue;
    }

    code += ch;
    codeNormalized += ch;
  }

  if (quote !== null) {
    codeNormalized += "''";
  }

  // Handle mid-block JSDoc continuation lines when a diff hunk starts inside a block comment.
  const trimmedCode = code.trim();
  const isJsDocContinuation = !inBlockComment && /^\*(?:\s|$)/.test(trimmedCode);
  if (isJsDocContinuation) {
    comment = `${trimmedCode.slice(1)} ${comment}`.trim();
    code = '';
    codeNormalized = '';
  }

  return { code, codeNormalized, comment, inBlockComment: block };
}

/**
 * Checks whether an expression uses any tracked raw `detailedOrderType` identifier directly
 * (as opposed to passing it to a mapping/formatting function, indexing a lookup table,
 * or comparing it in a condition).
 */
function exprRendersRawIdentifier(expr, identifiers) {
  const pattern = new RegExp(
    `(?:[A-Za-z_$][\\w$]*(?:\\?\\.|\\.))?(?:${identifiers.map(escapeRegex).join('|')})\\b`,
    'g',
  );
  let match;
  while ((match = pattern.exec(expr)) !== null) {
    const start = match.index;
    const end = start + match[0].length;
    const before = expr.slice(0, start);
    const after = expr.slice(end).trimStart();

    // Comparison or boolean guard condition (e.g. `order.detailedOrderType === 'Limit' && ...`,
    // `order.detailedOrderType ? <Icon /> : null`, `order.detailedOrderType && <Badge />`).
    if (/^(?:===|!==|==|!=|&&|\?(?!\.|\?))/.test(after)) {
      continue;
    }

    // Check enclosing parentheses/brackets immediately surrounding this reference.
    let parenDepth = 0;
    let bracketDepth = 0;
    let wrappedByCall = false;
    let wrappedByLookup = false;
    for (let i = before.length - 1; i >= 0; i -= 1) {
      const ch = before[i];
      if (ch === ')') parenDepth += 1;
      else if (ch === '(') {
        if (parenDepth === 0) {
          const calleeMatch = before.slice(0, i).trimEnd().match(/([A-Za-z_$][\w$]*)$/);
          if (calleeMatch && calleeMatch[1] !== 'String') {
            wrappedByCall = true;
          }
          break;
        }
        parenDepth -= 1;
      } else if (ch === ']') bracketDepth += 1;
      else if (ch === '[') {
        if (bracketDepth === 0) {
          wrappedByLookup = true;
          break;
        }
        bracketDepth -= 1;
      }
    }

    if (!wrappedByCall && !wrappedByLookup) {
      return true;
    }
  }
  return false;
}

/**
 * Extracts raw aliases of `detailedOrderType` declared in a line, e.g.:
 *   const { detailedOrderType: typeLabel } = order;
 *   const typeLabel = order?.detailedOrderType ?? '--';
 * Does NOT record mapped values like `const label = formatOrderType(order.detailedOrderType);`.
 */
function extractDetailedOrderTypeAlias(codeNormalized, trackedIdentifiers) {
  const trimmed = codeNormalized.trim();
  const destructure = trimmed.match(DESTRUCTURE_ALIAS_RE);
  if (destructure && /^(?:export\s+)?(?:const|let|var)\s*\{/.test(trimmed)) {
    return destructure[1];
  }
  const assign = trimmed.match(ASSIGN_ALIAS_RE);
  if (assign) {
    const [, lhs, rhs] = assign;
    if (trackedIdentifiers.some(id => rhs.includes(id)) && exprRendersRawIdentifier(rhs, trackedIdentifiers)) {
      return lhs;
    }
  }
  return null;
}

function lineRendersRawDetailedOrderType(codeNormalized, trackedIdentifiers) {
  if (!trackedIdentifiers.some(id => codeNormalized.includes(id))) return false;
  const trimmed = codeNormalized.trim();
  // Exclude TS/JS declarations, destructuring, and object literals.
  if (/^(?:export\s+)?(?:const|let|var|type|interface|function|return\s+\{)\b/.test(trimmed) && !trimmed.includes('<')) {
    return false;
  }

  const expressions = [];
  if (codeNormalized.includes('<')) {
    JSX_CHILD_EXPR_RE.lastIndex = 0;
    let m;
    while ((m = JSX_CHILD_EXPR_RE.exec(codeNormalized)) !== null) {
      expressions.push(m[1]);
    }
  }
  JSX_DISPLAY_PROP_RE.lastIndex = 0;
  let m;
  while ((m = JSX_DISPLAY_PROP_RE.exec(codeNormalized)) !== null) {
    expressions.push(m[1]);
  }
  // Standalone JSX child interpolation line: `{order.detailedOrderType}` or `{detailedOrderType ?? '--'}`
  if (trimmed.startsWith('{') && trimmed.endsWith('}')) {
    const inner = trimmed.slice(1, -1).trim();
    if (!/\breturn\b|;/.test(inner) && (!inner.includes(':') || inner.includes('?'))) {
      expressions.push(inner);
    }
  }

  return expressions.some(expr => exprRendersRawIdentifier(expr, trackedIdentifiers));
}

/**
 * Parses a unified git diff into added lines with exact new-file `file:line` coordinates.
 * Tracks hunk line counts so added source lines beginning with `++ ` (appearing as `+++ `)
 * are parsed as hunk additions rather than file headers, and preserves adjacent preceding
 * line code for multi-line fallback detection.
 */
export function parseUnifiedDiff(diffText) {
  const lines = String(diffText ?? '').split(/\r?\n/);
  const files = new Set();
  const addedLines = [];

  let currentFile = null;
  let newLine = 0;
  let inHunk = false;
  let oldRemaining = 0;
  let newRemaining = 0;
  let inBlockComment = false;
  let prevCodeNormalized = '';
  let prevText = '';

  for (const rawLine of lines) {
    if (inHunk && (oldRemaining > 0 || newRemaining > 0)) {
      if (rawLine.startsWith('+')) {
        const text = rawLine.slice(1);
        const parsed = splitCodeAndComment(text, inBlockComment);
        inBlockComment = parsed.inBlockComment;
        addedLines.push({
          file: currentFile,
          line: newLine,
          text,
          code: parsed.code,
          codeNormalized: parsed.codeNormalized,
          comment: parsed.comment,
          prevCodeNormalized,
          prevText,
        });
        prevCodeNormalized = parsed.codeNormalized;
        prevText = text;
        newLine += 1;
        newRemaining -= 1;
        if (oldRemaining <= 0 && newRemaining <= 0) inHunk = false;
        continue;
      }
      if (rawLine.startsWith(' ')) {
        const text = rawLine.slice(1);
        const parsed = splitCodeAndComment(text, inBlockComment);
        inBlockComment = parsed.inBlockComment;
        prevCodeNormalized = parsed.codeNormalized;
        prevText = text;
        newLine += 1;
        oldRemaining -= 1;
        newRemaining -= 1;
        if (oldRemaining <= 0 && newRemaining <= 0) inHunk = false;
        continue;
      }
      if (rawLine.startsWith('-')) {
        oldRemaining -= 1;
        if (oldRemaining <= 0 && newRemaining <= 0) inHunk = false;
        continue;
      }
      if (rawLine.startsWith('\\')) {
        // `\ No newline at end of file` does not decrement hunk line counts.
        continue;
      }
      // Unexpected non-hunk line (e.g., next `diff --git ` on a malformed synthetic hunk).
      inHunk = false;
    }

    if (rawLine.startsWith('diff --git ')) {
      currentFile = null;
      newLine = 0;
      inHunk = false;
      oldRemaining = 0;
      newRemaining = 0;
      inBlockComment = false;
      prevCodeNormalized = '';
      prevText = '';
      continue;
    }
    if (rawLine.startsWith('Binary files ') || rawLine === 'GIT binary patch') {
      currentFile = null;
      inHunk = false;
      oldRemaining = 0;
      newRemaining = 0;
      continue;
    }
    if (rawLine.startsWith('+++ ')) {
      currentFile = normalizeDiffPath(rawLine.slice(4));
      inHunk = false;
      oldRemaining = 0;
      newRemaining = 0;
      inBlockComment = false;
      prevCodeNormalized = '';
      prevText = '';
      if (currentFile) files.add(currentFile);
      continue;
    }
    if (rawLine.startsWith('--- ')) {
      continue;
    }
    if (rawLine.startsWith('@@ ')) {
      const match = rawLine.match(/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/);
      if (match && currentFile) {
        oldRemaining = match[2] === undefined ? 1 : Number(match[2]);
        newLine = Number(match[3]);
        newRemaining = match[4] === undefined ? 1 : Number(match[4]);
        inHunk = oldRemaining > 0 || newRemaining > 0;
        inBlockComment = false;
        prevCodeNormalized = '';
        prevText = '';
      } else {
        inHunk = false;
        oldRemaining = 0;
        newRemaining = 0;
      }
    }
  }

  return { files: [...files].sort(), addedLines };
}

function isNonTestSourceFile(file) {
  return (
    CODE_FILE_RE.test(file) &&
    !DECLARATION_FILE_RE.test(file) &&
    !TEST_OR_MOCK_DIR_RE.test(file) &&
    !TEST_OR_MOCK_FILE_RE.test(file)
  );
}

function isUnitTestFile(file) {
  return UNIT_TEST_FILE_RE.test(file) && !E2E_PATH_RE.test(file);
}

function isFinancialPerpsFile(file) {
  return (
    isNonTestSourceFile(file) &&
    !STYLE_FILE_RE.test(file) &&
    (PERPS_PATH_SEGMENT_RE.test(file) ||
      FINANCIAL_DIR_SEGMENT_RE.test(file) ||
      FINANCIAL_FILENAME_RE.test(file))
  );
}

function makeFinding(ruleId, entry, overrides = {}) {
  const rule = RULES[ruleId];
  return {
    rule: rule.id,
    severity: overrides.severity ?? rule.severity,
    family: rule.family,
    file: entry.file,
    line: entry.line,
    snippet: (overrides.snippet ?? entry.text.trim()).slice(0, 160),
    message: overrides.message ?? rule.message,
  };
}

/**
 * Scans a unified diff string and returns a structured pre-flight findings payload.
 * Pass `metadata.allowedCoords` (a `Set` of `${file}:${line}` strings) to restrict findings
 * to a subset of target coordinates (e.g., PR-owned additions during a rebased warm round).
 */
export function scanUnifiedDiff(diffText, metadata = {}) {
  const { files, addedLines } = parseUnifiedDiff(diffText);
  const allowedCoords = metadata.allowedCoords instanceof Set ? metadata.allowedCoords : null;
  const scopedAddedLines = allowedCoords
    ? addedLines.filter(entry => allowedCoords.has(`${entry.file}:${entry.line}`))
    : addedLines;
  const scannedFilesSet = allowedCoords ? new Set(scopedAddedLines.map(entry => entry.file)) : new Set(files);

  const findings = [];
  const aliasesByFile = new Map();

  for (const entry of scopedAddedLines) {
    const { file, codeNormalized, comment, prevCodeNormalized, prevText } = entry;
    const nonTestSource = isNonTestSourceFile(file);
    const unitTest = isUnitTestFile(file);

    if (nonTestSource) {
      // 1. Unsafe type casts (`as unknown as`, `as any`) in non-test TS files.
      if (TS_FILE_RE.test(file) && UNSAFE_CAST_RE.test(codeNormalized)) {
        findings.push(makeFinding('unsafe-type-cast', entry));
      }

      // 2. `refetchInterval` in streamed Perps query hooks/files.
      if (REFETCH_INTERVAL_RE.test(codeNormalized) && !REFETCH_DISABLED_OR_TYPE_RE.test(codeNormalized)) {
        if (REFETCH_CONDITIONAL_FALLBACK_RE.test(codeNormalized)) {
          findings.push(
            makeFinding('refetch-interval', entry, {
              severity: 'advisory-verify',
              message:
                'Conditional `refetchInterval` fallback detected; verify polling stops when stream is connected and has a unit test.',
            }),
          );
        } else {
          findings.push(makeFinding('refetch-interval', entry));
        }
      }

      // 3. Raw `detailedOrderType` (including local destructured/assigned aliases) rendered in JSX.
      if (JSX_FILE_RE.test(file)) {
        if (!aliasesByFile.has(file)) aliasesByFile.set(file, ['detailedOrderType']);
        const tracked = aliasesByFile.get(file);
        const alias = extractDetailedOrderTypeAlias(codeNormalized, tracked);
        if (alias && !tracked.includes(alias)) tracked.push(alias);
        if (lineRendersRawDetailedOrderType(codeNormalized, tracked)) {
          findings.push(makeFinding('raw-detailed-order-type', entry));
        }
      }

      // 4. Noise in source: ticket IDs / PR numbers in comments, TODO comments, `console.log(`.
      if (comment) {
        if (TICKET_OR_PR_COMMENT_RE.test(comment)) {
          findings.push(makeFinding('ticket-or-pr-comment', entry));
        }
        if (TODO_COMMENT_RE.test(comment)) {
          findings.push(makeFinding('todo-comment', entry));
        }
      }
      if (!CLI_OR_SCRIPT_PATH_RE.test(file) && CONSOLE_LOG_RE.test(codeNormalized)) {
        findings.push(makeFinding('console-log', entry));
      }

      // 5. Per-call `new Intl.NumberFormat(` / `.toLocaleString(`.
      if (
        TO_LOCALE_STRING_RE.test(codeNormalized) ||
        (NEW_INTL_NF_RE.test(codeNormalized) && !MODULE_SINGLETON_INTL_RE.test(codeNormalized))
      ) {
        findings.push(makeFinding('per-call-intl-formatter', entry));
      }

      // 7. Legacy Hyperliquid `.toPrecision(5)` price truncation.
      if (LEGACY_TO_PRECISION_5_RE.test(codeNormalized)) {
        findings.push(makeFinding('legacy-to-precision-5', entry));
      }

      // 8. Candidate `?? 0` / `|| 0` in financial/perps domain/order/queries files (`advisory-verify`),
      // including expressions split across adjacent lines (`expr ??\n  0`).
      if (isFinancialPerpsFile(file)) {
        if (NULLISH_ZERO_RE.test(codeNormalized)) {
          findings.push(makeFinding('nullish-zero-fallback', entry));
        } else if (
          TRAILING_FALLBACK_OP_RE.test(prevCodeNormalized) &&
          LEADING_ZERO_LITERAL_RE.test(codeNormalized)
        ) {
          findings.push(
            makeFinding('nullish-zero-fallback', entry, {
              snippet: `${prevText.trim()} ${entry.text.trim()}`.trim(),
            }),
          );
        }
      }
    }

    // 6. Real `setTimeout(` waits in unit test files (`*.test.*`, `*.spec.*`).
    if (unitTest && SET_TIMEOUT_RE.test(codeNormalized)) {
      findings.push(makeFinding('test-real-settimeout', entry));
    }
  }

  const byRule = {};
  let blocking = 0;
  let advisory = 0;
  let advisoryVerify = 0;
  for (const finding of findings) {
    byRule[finding.rule] = (byRule[finding.rule] ?? 0) + 1;
    if (finding.severity === 'blocking') blocking += 1;
    else if (finding.severity === 'advisory-verify') advisoryVerify += 1;
    else advisory += 1;
  }

  return {
    schemaVersion: SCHEMA_VERSION,
    ...(metadata.scope ? { scope: metadata.scope } : {}),
    ...(metadata.base ? { base: metadata.base } : {}),
    ...(metadata.head ? { head: metadata.head } : {}),
    scannedFiles: scannedFilesSet.size,
    scannedAddedLines: scopedAddedLines.length,
    summary: {
      total: findings.length,
      blocking,
      advisory,
      advisoryVerify,
      byRule,
    },
    findings,
  };
}

function runCli() {
  const args = process.argv.slice(2);
  let diffPath;
  let outPath;
  let cwd = process.cwd();
  const positional = [];

  for (let i = 0; i < args.length; i += 1) {
    const arg = args[i];
    if (arg === '--diff') {
      if (i + 1 >= args.length) {
        console.error('preflight-diff-checks: --diff requires a file path');
        process.exit(1);
      }
      diffPath = args[++i];
    } else if (arg === '--out') {
      if (i + 1 >= args.length) {
        console.error('preflight-diff-checks: --out requires a file path');
        process.exit(1);
      }
      outPath = args[++i];
    } else if (arg === '--cwd') {
      if (i + 1 >= args.length) {
        console.error('preflight-diff-checks: --cwd requires a directory');
        process.exit(1);
      }
      cwd = args[++i];
    } else if (arg === '--help' || arg === '-h') {
      console.log(
        'Usage: preflight-diff-checks.mjs [--diff <patch-file> | <base> <head>] [--cwd <repo>] [--out <json-file>]',
      );
      process.exit(0);
    } else if (arg.startsWith('--')) {
      console.error(`preflight-diff-checks: unknown option: ${arg}`);
      process.exit(1);
    } else {
      positional.push(arg);
    }
  }

  let diffText = '';
  const metadata = {};

  if (diffPath) {
    diffText = fs.readFileSync(path.resolve(diffPath), 'utf8');
  } else if (positional.length === 2) {
    const [base, head] = positional;
    const res = spawnSync('git', ['diff', '--no-color', '--no-ext-diff', '--no-renames', base, head], {
      cwd,
      encoding: 'utf8',
      maxBuffer: 1 << 28,
    });
    if (res.status !== 0) {
      console.error(`preflight-diff-checks: git diff failed: ${(res.stderr || '').trim()}`);
      process.exit(1);
    }
    diffText = res.stdout;
    metadata.base = base;
    metadata.head = head;
    metadata.scope = 'full';
  } else if (positional.length === 0) {
    diffText = fs.readFileSync(0, 'utf8');
  } else {
    console.error('preflight-diff-checks: pass --diff <file>, <base> <head>, or pipe a diff on stdin');
    process.exit(1);
  }

  const report = scanUnifiedDiff(diffText, metadata);
  const serialized = `${JSON.stringify(report, null, 2)}\n`;
  if (outPath) {
    fs.mkdirSync(path.dirname(path.resolve(outPath)), { recursive: true });
    fs.writeFileSync(path.resolve(outPath), serialized);
  } else {
    process.stdout.write(serialized);
  }
}

const invokedDirectly =
  process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (invokedDirectly) {
  runCli();
}
