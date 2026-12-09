import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

import {
  parseUnifiedDiff,
  scanUnifiedDiff,
} from '../preflight-diff-checks.mjs';

const root = fileURLToPath(new URL('../../../../../..', import.meta.url));
const preflightCli = path.join(root, 'domains/perps/skills/perps-review-pr/scripts/preflight-diff-checks.mjs');

function makeHunk(oldStart, newStart, lines) {
  let oldCount = 0;
  let newCount = 0;
  for (const line of lines) {
    if (line.startsWith('+')) newCount += 1;
    else if (line.startsWith('-')) oldCount += 1;
    else if (line.startsWith(' ')) {
      oldCount += 1;
      newCount += 1;
    }
  }
  return [`@@ -${oldStart},${oldCount} +${newStart},${newCount} @@`, ...lines];
}

function makeFileDiff(file, hunks) {
  return [
    `diff --git a/${file} b/${file}`,
    'index 1111111..2222222 100644',
    `--- a/${file}`,
    `+++ b/${file}`,
    ...hunks.flat(),
  ].join('\n');
}

describe('parseUnifiedDiff', () => {
  test('tracks exact new-file line numbers across context, removed lines, and multiple hunks', () => {
    const diff = makeFileDiff('src/features/perpetuals/order/submit.ts', [
      makeHunk(10, 10, [
        ' const keep10 = 1;',
        '-const old11 = 2;',
        '+const added11 = payload as any;',
        '+const added12 = 3;',
        ' const keep13 = 4;',
      ]),
      makeHunk(40, 41, [
        ' const keep41 = 5;',
        '+const added42 = value as unknown as Order;',
        ' const keep43 = 6;',
      ]),
    ]);

    const { files, addedLines } = parseUnifiedDiff(diff);
    assert.deepEqual(files, ['src/features/perpetuals/order/submit.ts']);
    assert.deepEqual(
      addedLines.map(({ file, line }) => `${file}:${line}`),
      [
        'src/features/perpetuals/order/submit.ts:11',
        'src/features/perpetuals/order/submit.ts:12',
        'src/features/perpetuals/order/submit.ts:42',
      ],
    );
  });

  test('treats added lines starting with ++ (rendered as +++) as hunk additions, not file headers', () => {
    const diff = makeFileDiff('src/features/perpetuals/order/counter.ts', [
      makeHunk(1, 1, [
        ' let counter = 0;',
        '+++ counter;',
        '+const leaky = payload as any;',
      ]),
    ]);

    const result = scanUnifiedDiff(diff);
    assert.deepEqual(
      result.findings.map(({ rule, file, line }) => ({ rule, file, line })),
      [{ rule: 'unsafe-type-cast', file: 'src/features/perpetuals/order/counter.ts', line: 3 }],
    );
  });

  test('ignores deleted files and binary diffs', () => {
    const diff = [
      'diff --git a/src/features/perpetuals/old.ts b/src/features/perpetuals/old.ts',
      'deleted file mode 100644',
      '--- a/src/features/perpetuals/old.ts',
      '+++ /dev/null',
      '@@ -1,1 +0,0 @@',
      '-const x = y as any;',
      'diff --git a/assets/icon.png b/assets/icon.png',
      'Binary files a/assets/icon.png and b/assets/icon.png differ',
    ].join('\n');

    const { files, addedLines } = parseUnifiedDiff(diff);
    assert.deepEqual(files, []);
    assert.deepEqual(addedLines, []);
  });
});

describe('preflight-diff-checks mechanical rules', () => {
  test('unsafe-type-cast: catches as unknown as and as any in non-test TS only', () => {
    const diff = [
      makeFileDiff('src/features/perpetuals/order/submit.ts', [
        makeHunk(1, 1, [
          '-const removed = old as any;',
          ' const unchanged = ctx as unknown as Foo;',
          '+const a = payload as unknown as OrderRequest;',
          '+const b = raw as any;',
          '+const safeConst = "limit" as const;',
          '+const safeNarrow = raw as OrderRequest;',
          '+// comment mentioning as any and as unknown as',
          '+const msg = "do not use as any here";',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/order/submit.test.ts', [
        makeHunk(1, 1, [
          '+const mockOrder = {} as unknown as OrderRequest;',
          '+const mockAny = {} as any;',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/types.d.ts', [
        makeHunk(1, 1, [
          '+declare const x: unknown; // as any',
        ]),
      ]),
    ].join('\n');

    const result = scanUnifiedDiff(diff);
    const hits = result.findings.filter(f => f.rule === 'unsafe-type-cast');
    assert.deepEqual(
      hits.map(({ file, line, severity }) => ({ file, line, severity })),
      [
        { file: 'src/features/perpetuals/order/submit.ts', line: 2, severity: 'blocking' },
        { file: 'src/features/perpetuals/order/submit.ts', line: 3, severity: 'blocking' },
      ],
    );
  });

  test('refetch-interval: blocks unconditional polling, marks conditional false fallback advisory-verify, skips false and comments', () => {
    const diff = [
      makeFileDiff('src/features/perpetuals/queries/usePositionsQuery.ts', [
        makeHunk(10, 10, [
          '-  refetchInterval: 3000,',
          '+  refetchInterval: 5000,',
          '+  refetchIntervalInBackground: true,',
          '+  refetchInterval: isConnected ? false : 5000,',
          '+  refetchInterval: false,',
          '+  refetchIntervalInBackground: false,',
          '+  // refetchInterval: 1000',
          '+  const note = "refetchInterval: 1000";',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/queries/usePositionsQuery.test.ts', [
        makeHunk(1, 1, [
          '+expect(opts).toEqual({ refetchInterval: 5000 });',
        ]),
      ]),
    ].join('\n');

    const result = scanUnifiedDiff(diff);
    const hits = result.findings.filter(f => f.rule === 'refetch-interval');
    assert.deepEqual(
      hits.map(({ file, line, severity }) => ({ file, line, severity })),
      [
        { file: 'src/features/perpetuals/queries/usePositionsQuery.ts', line: 10, severity: 'blocking' },
        { file: 'src/features/perpetuals/queries/usePositionsQuery.ts', line: 11, severity: 'blocking' },
        { file: 'src/features/perpetuals/queries/usePositionsQuery.ts', line: 12, severity: 'advisory-verify' },
      ],
    );
  });

  test('raw-detailed-order-type: catches direct and aliased JSX rendering and ignores mapped/compared/non-JSX usage', () => {
    const diff = [
      makeFileDiff('src/features/perpetuals/components/OrderRow.tsx', [
        makeHunk(20, 20, [
          '-  return <Text>{order.detailedOrderType}</Text>;',
          '+  const { detailedOrderType } = order;',
          '+  const { detailedOrderType: aliasedType } = order;',
          '+  const rawCopy = order?.detailedOrderType ?? "--";',
          '+  const safeLabel = formatOrderType(order.detailedOrderType);',
          '+  const rawList = orders.map((item) => { return item.detailedOrderType; });',
          '+  return (',
          '+    <View>',
          '+      <Text>{order.detailedOrderType}</Text>',
          '+      <Badge label={order?.detailedOrderType ?? "--"} />',
          '+      {detailedOrderType}',
          '+      <Text>{aliasedType}</Text>',
          '+      <Badge title={rawCopy} />',
          '+      <Text>{safeLabel}</Text>',
          '+      <Text>{formatOrderType(order.detailedOrderType)}</Text>',
          '+      <Text>{formatOrderType(aliasedType)}</Text>',
          '+      <Text>{ORDER_TYPE_LABELS[order.detailedOrderType]}</Text>',
          '+      {order.detailedOrderType === "Stop Limit" && <StopIcon />}',
          '+      {order.detailedOrderType ? <TypeDot /> : null}',
          '+      {/* <Text>{order.detailedOrderType}</Text> */}',
          '+    </View>',
          '+  );',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/components/OrderRow.test.tsx', [
        makeHunk(1, 1, [
          '+render(<Text>{order.detailedOrderType}</Text>);',
        ]),
      ]),
    ].join('\n');

    const result = scanUnifiedDiff(diff);
    const hits = result.findings.filter(f => f.rule === 'raw-detailed-order-type');
    assert.deepEqual(
      hits.map(({ file, line, severity }) => ({ file, line, severity })),
      [
        { file: 'src/features/perpetuals/components/OrderRow.tsx', line: 27, severity: 'blocking' },
        { file: 'src/features/perpetuals/components/OrderRow.tsx', line: 28, severity: 'blocking' },
        { file: 'src/features/perpetuals/components/OrderRow.tsx', line: 29, severity: 'blocking' },
        { file: 'src/features/perpetuals/components/OrderRow.tsx', line: 30, severity: 'blocking' },
        { file: 'src/features/perpetuals/components/OrderRow.tsx', line: 31, severity: 'blocking' },
      ],
    );
  });

  test('noise rules: catches TAT-id, PR numbers in comments, TODO, and console.log while skipping hex colors, CLI scripts, and tests', () => {
    const diff = [
      makeFileDiff('src/features/perpetuals/order/flow.ts', [
        makeHunk(1, 1, [
          '+// Workaround for TAT-4477 until controller bump',
          '+// Follow-up to PR #424',
          '+// TODO: clean up legacy state',
          '+console.log("debug order", order);',
          '+console.error("fatal order error", err);',
          '+// color token #123456 and #333 are hex colors',
          '+const label = "TAT-9999 TODO console.log(1)";',
          '+/* multi-line block comment',
          '+ * see #426 for details',
          '+ */',
        ]),
      ]),
      makeFileDiff('cli/mm-terminal/index.ts', [
        makeHunk(1, 1, [
          '+console.log("cli stdout output");',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/order/flow.test.ts', [
        makeHunk(1, 1, [
          '+// TAT-1234',
          '+// TODO: add more cases',
          '+console.log("test debug");',
        ]),
      ]),
    ].join('\n');

    const result = scanUnifiedDiff(diff);
    assert.deepEqual(
      result.findings.map(({ rule, file, line, severity }) => ({ rule, file, line, severity })),
      [
        { rule: 'ticket-or-pr-comment', file: 'src/features/perpetuals/order/flow.ts', line: 1, severity: 'advisory' },
        { rule: 'ticket-or-pr-comment', file: 'src/features/perpetuals/order/flow.ts', line: 2, severity: 'advisory' },
        { rule: 'todo-comment', file: 'src/features/perpetuals/order/flow.ts', line: 3, severity: 'advisory' },
        { rule: 'console-log', file: 'src/features/perpetuals/order/flow.ts', line: 4, severity: 'blocking' },
        { rule: 'ticket-or-pr-comment', file: 'src/features/perpetuals/order/flow.ts', line: 9, severity: 'advisory' },
      ],
    );
  });

  test('per-call-intl-formatter: catches per-call new Intl.NumberFormat and .toLocaleString but allows module-level singleton', () => {
    const diff = makeFileDiff('src/features/perpetuals/utils/display.ts', [
      makeHunk(1, 1, [
        '+const CACHED_USD = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });',
        '+export const inlineArrow = (n: number) => new Intl.NumberFormat("en-US").format(n);',
        '+export function renderPrice(n: number) {',
        '+  const fmt = new Intl.NumberFormat("en-US");',
        '+  return n.toLocaleString("en-US");',
        '+}',
        '+// new Intl.NumberFormat("en-US") and n.toLocaleString()',
        '+const text = "n.toLocaleString()";',
      ]),
    ]);

    const result = scanUnifiedDiff(diff);
    const hits = result.findings.filter(f => f.rule === 'per-call-intl-formatter');
    assert.deepEqual(
      hits.map(({ file, line, severity }) => ({ file, line, severity })),
      [
        { file: 'src/features/perpetuals/utils/display.ts', line: 2, severity: 'blocking' },
        { file: 'src/features/perpetuals/utils/display.ts', line: 4, severity: 'blocking' },
        { file: 'src/features/perpetuals/utils/display.ts', line: 5, severity: 'blocking' },
      ],
    );
  });

  test('test-real-settimeout: catches real setTimeout waits in unit tests and ignores spyOn, E2E, and non-test source', () => {
    const diff = [
      makeFileDiff('src/features/perpetuals/order/useOrder.test.ts', [
        makeHunk(10, 10, [
          '-  await new Promise((r) => setTimeout(r, 10));',
          '+  await new Promise((resolve) => setTimeout(resolve, 100));',
          '+  window.setTimeout(() => done(), 50);',
          '+  jest.spyOn(global, "setTimeout");',
          '+  vi.useFakeTimers();',
          '+  // setTimeout(() => {}, 10)',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/connection/backoff.ts', [
        makeHunk(1, 1, [
          '+const timer = setTimeout(reconnect, delayMs);',
        ]),
      ]),
      makeFileDiff('test/e2e/tests/perps/order.spec.ts', [
        makeHunk(1, 1, [
          '+await new Promise((r) => setTimeout(r, 500));',
        ]),
      ]),
    ].join('\n');

    const result = scanUnifiedDiff(diff);
    const hits = result.findings.filter(f => f.rule === 'test-real-settimeout');
    assert.deepEqual(
      hits.map(({ file, line, severity }) => ({ file, line, severity })),
      [
        { file: 'src/features/perpetuals/order/useOrder.test.ts', line: 10, severity: 'blocking' },
        { file: 'src/features/perpetuals/order/useOrder.test.ts', line: 11, severity: 'blocking' },
      ],
    );
  });

  test('legacy-to-precision-5: catches .toPrecision(5) in non-test source only', () => {
    const diff = [
      makeFileDiff('electron/services/mm-perps-bot-runner.ts', [
        makeHunk(2885, 2885, [
          '-  return px.toPrecision(5);',
          '+  const truncated = Number(px.toPrecision(5));',
          '+  const other = px.toPrecision(8);',
          '+  // avoid px.toPrecision(5)',
          '+  const note = "px.toPrecision(5)";',
        ]),
      ]),
      makeFileDiff('electron/services/mm-perps-bot-runner.test.ts', [
        makeHunk(1, 1, [
          '+expect(px.toPrecision(5)).toBe("10000");',
        ]),
      ]),
    ].join('\n');

    const result = scanUnifiedDiff(diff);
    const hits = result.findings.filter(f => f.rule === 'legacy-to-precision-5');
    assert.deepEqual(
      hits.map(({ file, line, severity }) => ({ file, line, severity })),
      [
        { file: 'electron/services/mm-perps-bot-runner.ts', line: 2885, severity: 'blocking' },
      ],
    );
  });

  test('nullish-zero-fallback: emits advisory-verify for single-line and multi-line fallbacks in financial/perps files only', () => {
    const diff = [
      makeFileDiff('src/features/perpetuals/domain/margin.ts', [
        makeHunk(15, 15, [
          '-  const old = account.free ?? 0;',
          '+  const margin = account.margin ?? 0;',
          '+  const fee = account.fee || 0;',
          '+  const size = account.size ?? "0";',
          '+  const half = account.ratio ?? 0.5;',
          '+  const splitNullish = account.estimatedFee ??',
          '+    0;',
          '   const splitContext = account.maintenanceMargin ||',
          '+    "0";',
          '+  // account.balance ?? 0',
          '+  const msg = "account.balance ?? 0";',
        ]),
      ]),
      makeFileDiff('packages/perps-controller/src/utils/calculations.ts', [
        makeHunk(5, 5, [
          '+  const pnl = position.unrealizedPnl ?? 0.0;',
        ]),
      ]),
      makeFileDiff('src/components/ui/Tooltip.tsx', [
        makeHunk(1, 1, [
          '+  const offset = props.offset ?? 0;',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/components/OrderForm.styles.ts', [
        makeHunk(1, 1, [
          '+  const padding = spacing ?? 0;',
        ]),
      ]),
      makeFileDiff('src/features/perpetuals/domain/margin.test.ts', [
        makeHunk(1, 1, [
          '+  const expected = val ?? 0;',
        ]),
      ]),
    ].join('\n');

    const result = scanUnifiedDiff(diff);
    const hits = result.findings.filter(f => f.rule === 'nullish-zero-fallback');
    assert.deepEqual(
      hits.map(({ file, line, severity }) => ({ file, line, severity })),
      [
        { file: 'src/features/perpetuals/domain/margin.ts', line: 15, severity: 'advisory-verify' },
        { file: 'src/features/perpetuals/domain/margin.ts', line: 16, severity: 'advisory-verify' },
        { file: 'src/features/perpetuals/domain/margin.ts', line: 17, severity: 'advisory-verify' },
        { file: 'src/features/perpetuals/domain/margin.ts', line: 20, severity: 'advisory-verify' },
        { file: 'src/features/perpetuals/domain/margin.ts', line: 22, severity: 'advisory-verify' },
        { file: 'packages/perps-controller/src/utils/calculations.ts', line: 5, severity: 'advisory-verify' },
      ],
    );
  });

  test('CLI mode reads --diff file and writes JSON output', () => {
    const temp = mkdtempSync(path.join(tmpdir(), 'preflight-cli-'));
    try {
      const patchFile = path.join(temp, 'sample.diff');
      const outFile = path.join(temp, 'out/findings.json');
      writeFileSync(
        patchFile,
        makeFileDiff('src/features/perpetuals/order/submit.ts', [
          makeHunk(1, 1, [
            '+const req = input as any;',
            '+const fee = quote.fee ?? 0;',
          ]),
        ]),
      );
      execFileSync(process.execPath, [preflightCli, '--diff', patchFile, '--out', outFile], {
        encoding: 'utf8',
        stdio: 'pipe',
      });
      const parsed = JSON.parse(readFileSync(outFile, 'utf8'));
      assert.equal(parsed.schemaVersion, 1);
      assert.equal(parsed.summary.total, 2);
      assert.equal(parsed.summary.blocking, 1);
      assert.equal(parsed.summary.advisoryVerify, 1);
      assert.deepEqual(parsed.summary.byRule, {
        'unsafe-type-cast': 1,
        'nullish-zero-fallback': 1,
      });
    } finally {
      rmSync(temp, { recursive: true, force: true });
    }
  });
});

describe('review-task.mjs start integration with preflight-diff-checks', () => {
  test('emits inputs/preflight-findings.json on cold and rebased warm rounds without flagging upstream main lines', () => {
    const temp = mkdtempSync(path.join(tmpdir(), 'preflight-review-task-'));
    try {
      const repo = path.join(temp, 'repo');
      mkdirSync(path.join(repo, 'src/features/perpetuals/order'), { recursive: true });
      const env = {
        ...process.env,
        PATH: [path.dirname(process.execPath), '/usr/bin', '/bin'].join(path.delimiter),
        GIT_CONFIG_GLOBAL: '/dev/null',
        GIT_CONFIG_NOSYSTEM: '1',
      };
      const git = (...args) =>
        execFileSync(
          'git',
          ['-C', repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false', ...args],
          { encoding: 'utf8', stdio: 'pipe', env },
        ).trim();
      const put = (file, text) => {
        mkdirSync(path.dirname(path.join(repo, file)), { recursive: true });
        writeFileSync(path.join(repo, file), text);
      };
      const commit = message => {
        git('add', '-A');
        git('commit', '-qm', message);
        return git('rev-parse', 'HEAD');
      };

      git('init', '-q', '-b', 'main');
      put('.gitignore', '.agents/\n.claude/\n.cursor/\n');
      put(
        'src/features/perpetuals/order/submit.ts',
        [
          'export const upstreamSlot = 1;',
          'export const spacer1 = 1;',
          'export const spacer2 = 2;',
          'export const spacer3 = 3;',
          'export const spacer4 = 4;',
          'export const base = 1;',
          '',
        ].join('\n'),
      );
      commit('chore: base');

      const skillSource = path.join(temp, 'source');
      cpSync(
        path.join(root, 'domains/perps/skills/perps-review-pr'),
        path.join(skillSource, 'domains/perps/skills/perps-review-pr'),
        { recursive: true },
      );

      execFileSync(
        'bash',
        [
          path.join(root, 'tools/install'),
          '--source', skillSource,
          '--target', repo,
          '--repo', 'va-mmcx-terminal',
          '--domain', 'none',
          '--include', 'perps-review-pr',
        ],
        { stdio: 'pipe' },
      );

      // Stub out mm-harness so review-task uses a plain checklist deterministically.
      const bin = path.join(temp, 'bin');
      mkdirSync(bin);
      writeFileSync(path.join(bin, 'mm-harness'), '#!/bin/sh\nexit 1\n', { mode: 0o755 });
      env.PATH = `${bin}${path.delimiter}${env.PATH}`;

      const script = path.join(repo, '.agents/skills/mms-perps-review-pr/scripts/review-task.mjs');
      const task = (...args) =>
        execFileSync(process.execPath, [script, ...args], { cwd: repo, encoding: 'utf8', stdio: 'pipe', env });

      git('checkout', '-qb', 'feature');
      put(
        'src/features/perpetuals/order/submit.ts',
        [
          'export const upstreamSlot = 1;',
          'export const spacer1 = 1;',
          'export const spacer2 = 2;',
          'export const spacer3 = 3;',
          'export const spacer4 = 4;',
          'export const base = 1;',
          'export function send(payload: unknown, fee?: number) {',
          '  const req = payload as any;',
          '  const total = fee ?? 0;',
          '  return { req, total };',
          '}',
          '',
        ].join('\n'),
      );
      const firstHead = commit('feat: add send');

      const r1Out = task('start', 'main..feature', '--pr', '501');
      assert.match(r1Out, /preflight: temp\/tasks\/review\/pr-501\/r1\/inputs\/preflight-findings\.json \(2 findings: 1 blocking, 0 advisory, 1 advisory-verify/);

      const r1Dir = path.join(repo, 'temp/tasks/review/pr-501/r1');
      const r1Preflight = JSON.parse(readFileSync(path.join(r1Dir, 'inputs/preflight-findings.json'), 'utf8'));
      assert.equal(r1Preflight.scope, 'full');
      assert.equal(r1Preflight.head, firstHead);
      assert.deepEqual(
        r1Preflight.findings.map(({ rule, file, line, severity }) => ({ rule, file, line, severity })),
        [
          { rule: 'unsafe-type-cast', file: 'src/features/perpetuals/order/submit.ts', line: 8, severity: 'blocking' },
          { rule: 'nullish-zero-fallback', file: 'src/features/perpetuals/order/submit.ts', line: 9, severity: 'advisory-verify' },
        ],
      );

      const r1Record = JSON.parse(readFileSync(path.join(r1Dir, 'review.json'), 'utf8'));
      assert.equal(r1Record.preflight.file, 'inputs/preflight-findings.json');
      assert.equal(r1Record.preflight.total, 2);
      assert.equal(r1Record.preflight.blocking, 1);
      assert.equal(r1Record.preflight.advisoryVerify, 1);

      // Resuming the unfinished round keeps the preflight pointer in output.
      const resumeOut = task('start', 'main..feature', '--pr', '501');
      assert.match(resumeOut, /Resuming cold round r1/);
      assert.match(resumeOut, /preflight: temp\/tasks\/review\/pr-501\/r1\/inputs\/preflight-findings\.json/);

      // Complete r1.
      writeFileSync(
        path.join(r1Dir, 'artifacts/review-ledger.md'),
        readFileSync(path.join(r1Dir, 'artifacts/review-ledger.md'), 'utf8').replaceAll('Outcome:', 'Outcome: PASS checked'),
      );
      writeFileSync(path.join(r1Dir, 'artifacts/learnings.md'), '- None\n');
      writeFileSync(
        path.join(r1Dir, 'artifacts/line-comments.json'),
        JSON.stringify({
          recommendation: 'REQUEST_CHANGES',
          comments: [{ path: 'src/features/perpetuals/order/submit.ts', line: 8, body: 'Trigger: unsafe cast.', severity: 'must_fix' }],
        }),
      );
      writeFileSync(path.join(r1Dir, 'artifacts/review.md'), `VERDICT: REQUEST_CHANGES\nCOMMIT: ${firstHead}\n`);
      writeFileSync(
        path.join(r1Dir, 'CHECKLIST.md'),
        readFileSync(path.join(r1Dir, 'CHECKLIST.md'), 'utf8').replaceAll('- [ ]', '- [x]'),
      );
      task('finish', 'temp/tasks/review/pr-501/r1');

      // Upstream main introduces an unsafe cast in the same file; feature rebases onto main
      // and pushes a clean fix. Warm r2 preflight MUST NOT flag upstream main's line.
      git('checkout', '-q', 'main');
      put(
        'src/features/perpetuals/order/submit.ts',
        [
          'export const upstreamSlot = (1 as any);',
          'export const spacer1 = 1;',
          'export const spacer2 = 2;',
          'export const spacer3 = 3;',
          'export const spacer4 = 4;',
          'export const base = 1;',
          '',
        ].join('\n'),
      );
      commit('chore: upstream change on main');

      git('checkout', '-q', 'feature');
      git('rebase', '-q', 'main');
      put(
        'src/features/perpetuals/order/submit.ts',
        [
          'export const upstreamSlot = (1 as any);',
          'export const spacer1 = 1;',
          'export const spacer2 = 2;',
          'export const spacer3 = 3;',
          'export const spacer4 = 4;',
          'export const base = 1;',
          'export function send(payload: Record<string, unknown>, fee?: number) {',
          '  if (fee === undefined) return undefined;',
          '  return { req: payload, total: fee };',
          '}',
          '',
        ].join('\n'),
      );
      commit('fix: remove unsafe cast and nullish zero fallback');

      const r2Out = task('start', 'main..feature', '--pr', '501');
      assert.match(r2Out, /Started warm round r2:/);
      assert.match(r2Out, /preflight: temp\/tasks\/review\/pr-501\/r2\/inputs\/preflight-findings\.json \(0 findings across 1 files; mechanical checks clear\)/);

      const r2Preflight = JSON.parse(
        readFileSync(path.join(repo, 'temp/tasks/review/pr-501/r2/inputs/preflight-findings.json'), 'utf8'),
      );
      assert.equal(r2Preflight.scope, 'since-last');
      assert.equal(r2Preflight.summary.total, 0);
    } finally {
      rmSync(temp, { recursive: true, force: true });
    }
  });
});
