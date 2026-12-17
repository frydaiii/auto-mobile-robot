#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { readdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const UI_ROOT = path.resolve(__dirname, '..');
const REPO_ROOT = path.resolve(UI_ROOT, '..');
const TEST_DIR = path.join(UI_ROOT, 'test');

const testFiles = readdirSync(TEST_DIR)
  .filter((name) => name.endsWith('.test.js'))
  .sort((a, b) => a.localeCompare(b, 'en'))
  .map((name) => path.join('web-control-ui', 'test', name));

if (testFiles.length === 0) {
  process.stderr.write('No test files found under web-control-ui/test/\n');
  process.exit(1);
}

const helpRes = spawnSync(process.execPath, ['--help'], { encoding: 'utf8' });
const supportsIncludeAll = (helpRes.stdout || '').includes('--test-coverage-include-all');

const args = [
  '--test',
  '--experimental-test-coverage',
  '--test-coverage-lines=90',
  '--test-coverage-branches=90',
  '--test-coverage-functions=90',
  '--test-coverage-include=web-control-ui/src/**/*.js',
];
if (supportsIncludeAll) {
  args.push('--test-coverage-include-all');
}
args.push(...testFiles);

const res = spawnSync(process.execPath, args, {
  cwd: REPO_ROOT,
  stdio: 'inherit',
});
process.exit(res.status ?? 1);
