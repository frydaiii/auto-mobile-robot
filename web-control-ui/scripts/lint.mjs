#!/usr/bin/env node
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const UI_ROOT = path.resolve(__dirname, '..');

function listFiles(dir) {
  if (!existsSync(dir)) {
    return [];
  }
  const results = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const abs = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...listFiles(abs));
    } else if (entry.isFile()) {
      results.push(abs);
    }
  }
  return results.sort((a, b) => a.localeCompare(b, 'en'));
}

function checkTextFormatting(filePath, content, maxLen, errors) {
  if (content.includes('\r')) {
    errors.push(`${filePath}: CRLF line endings forbidden`);
  }
  const lines = content.split('\n');
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    if (/[ \t]+$/.test(line)) {
      errors.push(`${filePath}:${i + 1}: trailing whitespace`);
    }
    if (maxLen > 0 && line.length > maxLen) {
      errors.push(`${filePath}:${i + 1}: line length ${line.length} > ${maxLen}`);
    }
  }
}

function checkSecurityAndUx(filePath, content, errors) {
  const rules = [
    { re: /https?:\/\//i, msg: 'external http(s) URL forbidden' },
    { re: /['"(]\s*data:/i, msg: 'data: URI forbidden under strict CSP' },
    { re: /\b(?:innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b/, msg: 'unsafe DOM sink forbidden' },
    { re: /\b(?:eval\s*\(|new\s+Function\s*\()/, msg: 'dynamic code execution forbidden' },
    { re: /emergency\s*stop|\be-stop\b/i, msg: 'forbidden EMERGENCY STOP / E-STOP label' },
  ];
  for (const { re, msg } of rules) {
    if (re.test(content)) {
      errors.push(`${filePath}: ${msg}`);
    }
  }
  if (filePath.endsWith('.html')) {
    if (/<style\b/i.test(content)) {
      errors.push(`${filePath}: inline <style> forbidden`);
    }
    if (/\sstyle\s*=/i.test(content)) {
      errors.push(`${filePath}: inline style= attribute forbidden`);
    }
    const scripts = content.match(/<script\b[^>]*>[\s\S]*?<\/script>/gi) || [];
    for (const tag of scripts) {
      if (!/^<script\b[^>]*\bsrc="\.\/app\.js"[^>]*>\s*<\/script>$/i.test(tag)) {
        errors.push(`${filePath}: inline or non-local script tag forbidden`);
      }
    }
  }
}

export function lintUi() {
  const errors = [];
  const srcFiles = listFiles(path.join(UI_ROOT, 'src'));
  const distFiles = listFiles(path.join(UI_ROOT, 'dist'));
  const scriptFiles = listFiles(path.join(UI_ROOT, 'scripts'));
  const testFiles = listFiles(path.join(UI_ROOT, 'test'));

  for (const abs of [...srcFiles, ...scriptFiles, ...testFiles]) {
    const rel = path.relative(UI_ROOT, abs);
    const content = readFileSync(abs, 'utf8');
    const maxLen = rel.endsWith('.html') ? 160 : 120;
    checkTextFormatting(rel, content, maxLen, errors);
    if (abs.endsWith('.js') || abs.endsWith('.mjs')) {
      try {
        execFileSync(process.execPath, ['--check', abs], { stdio: 'pipe' });
      } catch (err) {
        errors.push(`${rel}: syntax error: ${err.stderr?.toString('utf8') || err.message}`);
      }
    }
  }

  for (const abs of [...srcFiles, ...distFiles]) {
    if (abs.endsWith('asset-manifest.json')) {
      continue;
    }
    const rel = path.relative(UI_ROOT, abs);
    const content = readFileSync(abs, 'utf8');
    checkSecurityAndUx(rel, content, errors);
    if (abs.endsWith('.js')) {
      try {
        execFileSync(process.execPath, ['--check', abs], { stdio: 'pipe' });
      } catch (err) {
        errors.push(`${rel}: syntax error: ${err.stderr?.toString('utf8') || err.message}`);
      }
    }
  }

  if (errors.length > 0) {
    throw new Error(`Lint failed (${errors.length} issue(s)):\n${errors.join('\n')}`);
  }
  return srcFiles.length + distFiles.length + scriptFiles.length + testFiles.length;
}

if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  const count = lintUi();
  process.stdout.write(`Lint passed (${count} files checked)\n`);
}
