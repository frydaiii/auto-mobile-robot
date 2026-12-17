#!/usr/bin/env node
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const UI_ROOT = path.resolve(__dirname, '..');
const SRC_DIR = path.join(UI_ROOT, 'src');
const DIST_DIR = path.join(UI_ROOT, 'dist');
const MAX_BUNDLE_BYTES = 150 * 1024;

const MODULE_ORDER = [
  'protocol.js',
  'store.js',
  'camera.js',
  'drive_controller.js',
  'renderer.js',
  'app.js',
];

function stripModuleSyntax(source) {
  const withoutImports = source.replace(
    /^\s*import\s+(?:[\s\S]*?)\s+from\s+['"]\.\/[^'"]+['"];?\s*$/gm,
    ''
  );
  const withoutReexports = withoutImports.replace(
    /^\s*export\s+\{[\s\S]*?\};?\s*$/gm,
    ''
  );
  return withoutReexports.replace(
    /^(\s*)export\s+(?=(?:async\s+)?(?:function|class|const|let|var)\b)/gm,
    '$1'
  );
}

function assertDistInvariants(filePath, content) {
  const checks = [
    { re: /https?:\/\//i, msg: 'external http(s) URL forbidden' },
    { re: /['"(]\s*data:/i, msg: 'data: URI forbidden under strict CSP' },
    { re: /\b(?:innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b/, msg: 'unsafe DOM sink forbidden' },
    { re: /\b(?:eval\s*\(|new\s+Function\s*\()/, msg: 'dynamic code execution forbidden' },
    { re: /emergency\s*stop|\be-stop\b/i, msg: 'software STOP must never be labeled EMERGENCY STOP / E-STOP' },
  ];
  for (const { re, msg } of checks) {
    if (re.test(content)) {
      throw new Error(`Build invariant failed in ${filePath}: ${msg}`);
    }
  }
  if (filePath.endsWith('.html')) {
    if (/<style\b/i.test(content)) {
      throw new Error(`Build invariant failed in ${filePath}: inline <style> forbidden`);
    }
    if (/\sstyle\s*=/i.test(content)) {
      throw new Error(`Build invariant failed in ${filePath}: inline style= attribute forbidden`);
    }
    const scriptTags = content.match(/<script\b[^>]*>[\s\S]*?<\/script>/gi) || [];
    for (const tag of scriptTags) {
      if (!/^<script\b[^>]*\bsrc="\.\/app\.js"[^>]*>\s*<\/script>$/i.test(tag)) {
        throw new Error(`Build invariant failed in ${filePath}: unexpected script tag ${tag}`);
      }
    }
  }
}

export function buildUi() {
  rmSync(DIST_DIR, { recursive: true, force: true });
  mkdirSync(DIST_DIR, { recursive: true });

  const parts = ['"use strict";', '(() => {'];
  for (const filename of MODULE_ORDER) {
    const raw = readFileSync(path.join(SRC_DIR, filename), 'utf8');
    parts.push(`// --- ${filename} ---`);
    parts.push(stripModuleSyntax(raw).trim());
  }
  parts.push('})();\n');

  const bundledJs = `${parts.join('\n\n')}`;
  const distJsPath = path.join(DIST_DIR, 'app.js');
  writeFileSync(distJsPath, bundledJs, 'utf8');

  for (const staticName of ['index.html', 'styles.css']) {
    const srcContent = readFileSync(path.join(SRC_DIR, staticName), 'utf8');
    writeFileSync(path.join(DIST_DIR, staticName), srcContent, 'utf8');
  }

  execFileSync(process.execPath, ['--check', distJsPath], { stdio: 'pipe' });

  const entries = readdirSync(DIST_DIR)
    .filter((name) => name !== 'asset-manifest.json')
    .sort((a, b) => a.localeCompare(b, 'en'));

  let totalBytes = 0;
  const files = [];
  for (const relName of entries) {
    const absPath = path.join(DIST_DIR, relName);
    const stat = statSync(absPath);
    if (!stat.isFile()) {
      continue;
    }
    const buf = readFileSync(absPath);
    assertDistInvariants(relName, buf.toString('utf8'));
    totalBytes += buf.byteLength;
    files.push({
      path: relName.replaceAll(path.sep, '/'),
      sha256: createHash('sha256').update(buf).digest('hex'),
      bytes: buf.byteLength,
    });
  }

  if (totalBytes > MAX_BUNDLE_BYTES) {
    throw new Error(`Bundle size ${totalBytes} exceeds ${MAX_BUNDLE_BYTES} bytes`);
  }

  const manifest = {
    schemaVersion: '1.0.0',
    entrypoint: 'index.html',
    files,
  };
  writeFileSync(
    path.join(DIST_DIR, 'asset-manifest.json'),
    `${JSON.stringify(manifest, null, 2)}\n`,
    'utf8'
  );
  return { totalBytes, manifest };
}

if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  const { totalBytes, manifest } = buildUi();
  process.stdout.write(
    `Built web-control-ui/dist (${manifest.files.length} files, ${totalBytes} bytes)\n`
  );
}
