/*
 * #550 A：分辨產品建議檔名、Chromium 下載事件與實體落盤檔名。
 * GEOMETRY_CHROME=<執行檔> node tests/diagnostics/download_filename_probe.cjs
 *
 * 只啟動自己的 localhost 夾具、Chrome process 與暫存 profile；不連產品服務。
 * 原樣擷取 reference-workspace.js 的 download()，由真指標點擊執行。
 * attached-control 僅為獨立比較組，不修改產品或替原測試接受無副檔名檔案。
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const crypto = require('node:crypto');
const {spawn} = require('node:child_process');
const zip = require('../../geometry-web/vendor/fflate/umd/index.js');

const ROOT = path.resolve(__dirname, '../..');
const EXECUTABLE = process.env.GEOMETRY_CHROME;
if (!EXECUTABLE) throw Error('請指定 GEOMETRY_CHROME；探針不猜測或替換瀏覽器。');
const FLAGS = (process.env.GEOMETRY_CHROME_FLAGS || '').split(' ').filter(Boolean);
if (FLAGS.some(flag => /^--(?:user-data-dir|profile-directory|remote-debugging-port|remote-debugging-address|remote-debugging-pipe)(?:=|$)/.test(flag))) {
  throw Error('profile 與 CDP endpoint 由探針持有，不能由 GEOMETRY_CHROME_FLAGS 覆寫。');
}

const OUT = fs.mkdtempSync(path.join(os.tmpdir(), 'geometry-download-filename-'));
const sha256 = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const sourceBytes = fs.readFileSync(path.join(ROOT, 'geometry-web/reference-workspace.js'));
const source = sourceBytes.toString('utf8');
const matches = [...source.matchAll(/  function download\(bytes,name\) \{[\s\S]*?\n  \}/g)];
if (matches.length !== 1) throw Error('無法唯一擷取產品下載原函式；拒絕代寫它。');
const primitive = matches[0][0];
const payload = zip.zipSync({'probe.txt': zip.strToU8('A550 檔名與位元組探針\n')});
const result = {
  schema: 'geometry-download-filename-probe/1',
  out: OUT,
  executable: EXECUTABLE,
  flags: FLAGS,
  sourceSHA256: sha256(sourceBytes),
  primitiveSHA256: sha256(primitive),
  payloadSHA256: sha256(payload),
  cases: []
};

let browser, socket, server, startup = '', sequence = 0, currentCase = null;
let events = [], spawnError;
const pending = new Map();
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function until(check, label) {
  const end = Date.now() + 20000;
  while (Date.now() < end) {
    if (spawnError) throw spawnError;
    if (browser && browser.exitCode !== null) throw Error('Chromium 退出 ' + browser.exitCode);
    const value = await check();
    if (value) return value;
    await delay(20);
  }
  throw Error('探針逾時：' + label);
}

function send(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const id = ++sequence;
    const timer = setTimeout(() => {
      pending.delete(id);
      reject(Error('CDP 逾時：' + method));
    }, 20000);
    pending.set(id, message => {
      clearTimeout(timer);
      if (message.error) reject(Error('CDP ' + method + '：' + JSON.stringify(message.error)));
      else resolve(message.result);
    });
    socket.send(JSON.stringify({id, method, params, ...(sessionId ? {sessionId} : {})}));
  });
}

async function run() {
  server = http.createServer((request, response) => {
    response.writeHead(200, {'content-type': 'text/html; charset=utf-8'});
    response.end('<!doctype html><meta charset="utf-8"><button id="go">下載</button><script>' +
      primitive + '\nwindow.payload=new Uint8Array(' + JSON.stringify([...payload]) + ');' +
      'go.addEventListener("click",()=>window.action());</script>');
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const url = 'http://127.0.0.1:' + server.address().port + '/';
  result.fixtureURL = url;
  browser = spawn(EXECUTABLE, [
    '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', '--user-data-dir=' + path.join(OUT, 'profile'),
    ...FLAGS, 'about:blank'
  ]);
  browser.on('error', error => { spawnError = error; });
  browser.stdout.on('data', bytes => fs.appendFileSync(path.join(OUT, 'chrome.stdout'), bytes));
  browser.stderr.on('data', bytes => {
    startup += bytes.toString();
    fs.appendFileSync(path.join(OUT, 'chrome.stderr'), bytes);
  });
  const endpoint = await until(
    () => startup.match(/DevTools listening on (ws:\/\/\S+)/)?.[1],
    '自有瀏覽器 endpoint'
  );
  socket = new WebSocket(endpoint);
  await new Promise((resolve, reject) => {
    socket.onopen = resolve;
    socket.onerror = reject;
  });
  socket.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const callback = pending.get(message.id);
      pending.delete(message.id);
      callback?.(message);
    } else if (message.method?.startsWith('Browser.download')) {
      events.push(message);
      fs.appendFileSync(path.join(OUT, 'download-events.jsonl'),
        JSON.stringify({case: currentCase, event: message}) + '\n');
    }
  };
  result.version = await send('Browser.getVersion');
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'});
  const {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true});
  await send('Page.enable', {}, sessionId);
  await send('Runtime.enable', {}, sessionId);
  const evaluate = async expression => {
    const reply = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true}, sessionId);
    if (reply.exceptionDetails) throw Error(reply.exceptionDetails.exception?.description || reply.exceptionDetails.text);
    return reply.result.value;
  };
  await send('Page.navigate', {url}, sessionId);
  await until(() => evaluate("document.readyState==='complete'&&typeof download==='function'"), '夾具載入');

  for (const attached of [false, true]) {
    for (const filename of ['probe.gcanvas', '未命名專案.gcanvas']) {
      currentCase = (attached ? 'A550_ATTACHED_CONTROL_' : 'A550_PRODUCT_DETACHED_') +
        (filename === 'probe.gcanvas' ? 'ASCII' : 'UNICODE');
      const directory = path.join(OUT, currentCase);
      fs.mkdirSync(directory);
      events = [];
      await send('Browser.setDownloadBehavior', {behavior: 'allow', downloadPath: directory, eventsEnabled: true});
      const action = attached
        ? 'const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([payload],{type:"application/zip"}));' +
          'a.download=' + JSON.stringify(filename) + ';document.body.append(a);a.click();a.remove();'
        : 'download(payload,' + JSON.stringify(filename) + ');';
      await evaluate('window.action=()=>{' + action + '};void 0');
      const point = await evaluate('(()=>{const r=go.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()');
      await send('Input.dispatchMouseEvent', {type: 'mousePressed', button: 'left', clickCount: 1, ...point}, sessionId);
      await send('Input.dispatchMouseEvent', {type: 'mouseReleased', button: 'left', clickCount: 1, ...point}, sessionId);
      await until(() => events.some(event =>
        event.method === 'Browser.downloadProgress' && event.params.state === 'completed') &&
        fs.readdirSync(directory).some(name => !name.endsWith('.crdownload') &&
          fs.statSync(path.join(directory, name)).isFile()), '下載完成並落盤 ' + currentCase);
      const begun = events.filter(event => event.method === 'Browser.downloadWillBegin');
      const completed = events.filter(event =>
        event.method === 'Browser.downloadProgress' && event.params.state === 'completed');
      const files = fs.readdirSync(directory).map(name => {
        const bytes = fs.readFileSync(path.join(directory, name));
        return {name, bytes: bytes.length, sha256: sha256(bytes)};
      });
      const entry = {
        id: currentCase,
        requestedName: filename,
        suggestedNames: begun.map(event => event.params.suggestedFilename),
        files,
        events
      };
      entry.ok = begun.length === 1 && completed.length === 1 &&
        begun[0].params.guid === completed[0].params.guid &&
        entry.suggestedNames[0] === filename &&
        files.length === 1 && files[0].name === filename &&
        files[0].sha256 === result.payloadSHA256;
      result.cases.push(entry);
      console.log((entry.ok ? 'PASS ' : 'FAIL ') + entry.id + ' ' + JSON.stringify(entry));
    }
  }
  result.ok = result.cases.length === 4 && result.cases.every(entry => entry.ok);
}

run().catch(error => {
  result.error = error.stack;
  result.interruptedCase = currentCase;
  result.interruptedEvents = events;
  console.error(error.stack);
  process.exitCode = 1;
}).finally(async () => {
  try {
    if (socket?.readyState === WebSocket.OPEN) await send('Browser.close');
  } catch {}
  socket?.close();
  browser?.kill();
  if (server) await new Promise(resolve => server.close(resolve));
  fs.writeFileSync(path.join(OUT, 'result.json'), JSON.stringify(result, null, 2) + '\n');
  console.log('A550_PROBE_OUT ' + OUT);
  if (result.ok === false) process.exitCode = 1;
});
