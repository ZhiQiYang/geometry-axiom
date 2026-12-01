/* Executable U4 candidate driver. Reuses the unchanged CDP harness and P5194.
 * GEOMETRY_TEST_URL=http://127.0.0.1:PORT/ GEOMETRY_U4_ISOLATED=1 \
 * GEOMETRY_FEEDBACK_DIR=/tmp/u4-feedback GEOMETRY_CHROME=/usr/bin/chromium \
 * GEOMETRY_U4_OUT=/tmp/u4-browser-new node tests/diagnostics/u4_stagger_browser.cjs
 * The service must use this checkout and the same dedicated feedback directory.
 * Candidate execution is acceptance=false; official count/cost stays unfilled.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const {spawn} = require('node:child_process');
const ROOT = path.resolve(__dirname, '../..');
const address = new URL(process.env.GEOMETRY_TEST_URL || 'about:blank');
const output = process.env.GEOMETRY_U4_OUT;
if (process.env.GEOMETRY_U4_ISOLATED !== '1' || !output || !['http:', 'https:'].includes(address.protocol) ||
    !['127.0.0.1', 'localhost', '[::1]'].includes(address.hostname))
  throw Error('Explicit isolated loopback service, GEOMETRY_U4_ISOLATED=1 and a new output directory are required.');
const relative = path.relative(os.tmpdir(), path.resolve(output));
if (!relative || relative.startsWith('..') || path.isAbsolute(relative) || fs.existsSync(output))
  throw Error('GEOMETRY_U4_OUT must be a new dedicated directory beneath os.tmpdir().');
fs.mkdirSync(output, {recursive: true});
const hash = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const report = {schema: 'u4-stagger-browser/1', acceptance: false, fullFlowComplete: false,
  source: {driver: hash(__filename), module: hash(path.join(ROOT, 'geometry-web/canvas_sections/P5194.js'))},
  screenshots: [], cases: [], errors: []};
const reportPath = path.join(output, 'report.json');

async function main() {
  const response = await fetch(new URL('/runtime', address));
  if (!response.ok) throw Error('U4_RUNTIME_HTTP: ' + response.status);
  report.runtime = await response.json();
  if (report.runtime.fresh !== true || fs.realpathSync(report.runtime.root) !== fs.realpathSync(ROOT))
    throw Error('U4_RUNTIME_NOT_FRESH_FOR_CHECKOUT: ' + JSON.stringify(report.runtime));
  const command = [process.execPath, path.join(ROOT, 'geometry-web/cdp_test.js')];
  const environment = {...process.env, GEOMETRY_CANVAS_MODULE_ONLY: '1', GEOMETRY_CANVAS_MODULE: 'P5194'};
  report.command = command;
  const stdout = fs.createWriteStream(path.join(output, 'stdout.log'));
  const stderr = fs.createWriteStream(path.join(output, 'stderr.log'));
  const child = spawn(command[0], command.slice(1), {cwd: ROOT, env: environment, stdio: ['ignore', 'pipe', 'pipe']});
  let buffer = '';
  child.stdout.on('data', bytes => {
    stdout.write(bytes); buffer += bytes.toString();
    while (buffer.includes('\n')) {
      const end = buffer.indexOf('\n'), line = buffer.slice(0, end); buffer = buffer.slice(end + 1);
      try {
        if (line.startsWith('U4_BROWSER_SCREENSHOT ')) {
          const capture = JSON.parse(line.slice('U4_BROWSER_SCREENSHOT '.length));
          if (![1400, 390].includes(capture.width) || !['refusal', 'candidate', 'committed'].includes(capture.stage)) throw Error('Invalid screenshot identity');
          const name = capture.width + '-' + capture.stage + '.png', file = path.join(output, name);
          fs.writeFileSync(file, Buffer.from(capture.data, 'base64'));
          report.screenshots.push({file: name, sha256: hash(file)});
          console.log('SCREENSHOT ' + name);
        } else if (line.startsWith('U4_BROWSER_CASE ')) {
          report.cases.push(JSON.parse(line.slice('U4_BROWSER_CASE '.length)));
          console.log('CASE ' + report.cases.at(-1).width);
        } else {
          console.log(line);
          if (line.startsWith('CDP_RESULT ')) report.cdp = JSON.parse(line.slice('CDP_RESULT '.length));
        }
      } catch (error) { report.errors.push(error.message); }
    }
  });
  child.stderr.on('data', bytes => { stderr.write(bytes); process.stderr.write(bytes); });
  const result = await new Promise((resolve, reject) => {
    child.once('error', reject);
    child.once('close', (code, signal) => resolve({code, signal}));
  });
  await Promise.all([new Promise(resolve => stdout.end(resolve)), new Promise(resolve => stderr.end(resolve))]);
  Object.assign(report, result);
  report.completed = result.code === 0 && report.errors.length === 0 && report.cdp?.completed === true &&
    report.cdp.failedAssertions === 0 && report.cdp.unexpectedBrowserExceptions === 0 &&
    report.cdp.scope?.mode === 'partial' && report.cdp.scope.module === 'P5194' && report.cdp.scope.acceptance === false &&
    report.cases.length === 2 && new Set(report.cases.map(row => row.width)).size === 2 &&
    report.screenshots.length === 6 && new Set(report.screenshots.map(row => row.file)).size === 6;
  process.exitCode = report.completed ? 0 : result.code || 1;
}

main().catch(error => {
  report.errors.push(error.stack || error.message); report.completed = false; process.exitCode = 2;
  console.error(error.stack || error.message);
}).finally(() => {
  fs.writeFileSync(reportPath, JSON.stringify(report, null, 2) + '\n');
  console.log('U4_BROWSER_REPORT ' + reportPath);
});
