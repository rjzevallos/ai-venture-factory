// Fixed visitor of the factory: opens one generated page in Chromium (no network), uses the declared controls, records
// errors, measures and takes pictures on a desktop and on a phone screen. Runs only inside the isolation.
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';

const [page, nonce, service, phone] = process.argv.slice(2);
const steps = JSON.parse(readFileSync('/work/_factory_play.json', 'utf8'));
const chrome = spawn('/opt/chromium/chrome-headless-shell', ['--no-sandbox', '--disable-gpu', '--remote-debugging-port=0',
  '--user-data-dir=/tmp/profile', '--hide-scrollbars', '--mute-audio', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
let said = '';
const endpoint = await new Promise((done, fail) => {
  chrome.stderr.on('data', (data) => { said += data; const hit = /ws:\/\/\S+/.exec(said); if (hit) done(hit[0]); });
  setTimeout(() => fail(new Error('Chromium did not start: ' + said.slice(-300))), 15000);
});
// The page of a service comes from another isolation through a socket file; the phone gets a second one, with untouched records.
const open = async (socket, port) => {
  if (!socket) return `file:///work/${page}`;
  const address = `http://127.0.0.1:${port}/?account=demo-a`;
  spawn('/usr/bin/python3', ['-I', '-B', '/work/_factory_serve.py', '--relay', socket, `/work/${page}`, String(port)], { stdio: 'ignore' });
  for (let n = 0; n < 100; n++) { if (await fetch(address).then((r) => r.arrayBuffer()).then(() => true, () => false)) break; await pause(100); }
  return address;
};
const address = await open(service, 8123), pocket = await open(phone, 8124);
const tab = await (await fetch(`http://127.0.0.1:${new URL(endpoint).port}/json/new?about:blank`, { method: 'PUT' })).json();
const socket = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((done) => { socket.onopen = done; });
let last = 0;
const waiting = new Map(), errors = [];
socket.onmessage = (message) => {
  const data = JSON.parse(message.data);
  if (data.id) return waiting.get(data.id)?.(data);
  if (data.method === 'Runtime.exceptionThrown') {
    const { exceptionDetails: d } = data.params;
    errors.push(`${d.exception?.description?.split('\n')[0] ?? d.text} (line ${d.lineNumber + 1})`);
  }
  // A service that refuses something (400-499) did its work; the browser still writes it down as a failed resource.
  if (data.method === 'Log.entryAdded' && data.params.entry.level === 'error'
    && !(service && data.params.entry.source === 'network' && /status of 4\d\d/.test(data.params.entry.text))) errors.push(data.params.entry.text);
};
const send = (method, params = {}) => new Promise((done, fail) => {
  waiting.set(++last, (data) => (data.error ? fail(new Error(data.error.message)) : done(data.result)));
  socket.send(JSON.stringify({ id: last, method, params }));
});
let world; // a JavaScript world of its own over the same page: what the page redefines does not change what is read here
const enter = async () => {
  const { frameTree } = await send('Page.getFrameTree');
  world = (await send('Page.createIsolatedWorld', { frameId: frameTree.frame.id, worldName: 'factory' })).executionContextId;
};
let reloads = 0; // a page that loads itself again (a form without preventDefault, location.reload) takes its world away: enter the new one and go on
const value = async (expression) => {
  for (let tries = 0; ; tries++) {
    try {
      const reply = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, contextId: world });
      return reply.exceptionDetails ? undefined : reply.result.value;
    } catch (error) {
      if (tries >= 20) throw error;
      if (!tries) reloads++;
      await pause(150);
      await enter().catch(() => {});
    }
  }
};
const shot = async (name) => {
  const { data } = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(`/out/${name}.png`, Buffer.from(data, 'base64'));
  return data;
};
const screen = (width, height, mobile) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
const CODES = { ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Enter: 13, Escape: 27, Tab: 9, Space: 32, Shift: 16 };
const key = (name, type) => {
  const letter = /^[a-zA-Z0-9]$/.test(name), text = name === 'Space' ? ' ' : letter ? name : name === 'Enter' ? '\r' : undefined;
  return send('Input.dispatchKeyEvent', { type: type === 'down' ? (text ? 'keyDown' : 'rawKeyDown') : 'keyUp',
    key: name === 'Space' ? ' ' : name, code: letter ? (/\d/.test(name) ? 'Digit' : 'Key') + name.toUpperCase() : name,
    windowsVirtualKeyCode: CODES[name] ?? name.toUpperCase().charCodeAt(0), ...(type === 'down' && text ? { text } : {}) });
};
const at = (selector) => value(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return null;
  e.scrollIntoView({ block: 'center', behavior: 'instant' }); const r = e.getBoundingClientRect();
  return r.width && r.height ? [r.x + r.width / 2, r.y + r.height / 2] : null; })()`);
const read = (step) => value(`(() => { const e = document.querySelector(${JSON.stringify(step.target)}), p = ${JSON.stringify(step.property)};
  if (!e) return p === 'count' ? 0 : p === 'visible' ? false : null; // what was removed counts zero and is not visible
  if (p === 'visible') { const r = e.getBoundingClientRect(); return !!(r.width && r.height) && getComputedStyle(e).visibility !== 'hidden'; }
  if (p === 'count') return document.querySelectorAll(${JSON.stringify(step.target)}).length;
  const v = p === 'text' ? e.textContent.trim() : e[p]; return typeof v === 'object' ? String(v) : v; })()`);
const number = (v) => typeof v === 'number' ? v : typeof v === 'boolean' ? Number(v)
  : parseFloat(String(v ?? '').replace(/[^\d.,-]/g, '').replace(/\.(?=\d{3}\b)/g, '').replace(',', '.'));
const judge = (step, before, after, first) => ({
  changes: () => before !== after, same: () => before === after, increases: () => number(after) > number(before),
  decreases: () => number(after) < number(before), returns: () => after === first, 'at-least': () => number(after) >= step.value,
  'at-most': () => number(after) <= step.value, contains: () => String(after ?? '').includes(String(step.value)),
}[step.expect] ?? (() => false))();

for (const domain of ['Page', 'Runtime', 'Log', 'DOM']) await send(`${domain}.enable`);
const visit = async (keep) => { // one customer from the beginning; `keep` names the picture of each moment, or null to skip it
  const rows = [], start = {};
  const look = async (index, name) => { const as = keep(index, name); if (as) return shot(as); return (await send('Page.captureScreenshot', { format: 'png' })).data; };
  let picture = await look(0, 'start');
  for (const step of steps) if (step.target) start[`${step.target}/${step.property}`] ??= await read(step);
  for (const [index, step] of steps.entries()) {
    const before = step.target ? await read(step) : picture;
    let missing = null;
    if (step.reload) { await send('Page.reload'); await pause(1200); await enter(); }
    if (step.click) {
      const point = await at(step.click);
      if (!point) missing = `nothing visible to click at ${step.click}`;
      else for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) {
        await send('Input.dispatchMouseEvent', { type, x: point[0], y: point[1], button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 });
      }
    }
    if (step.type && !missing) {
      if (!(await value(`(() => { const e = document.querySelector(${JSON.stringify(step.type.selector)}); if (!e) return false; e.focus();
        e.select?.(); return true; })()`))) missing = `no field at ${step.type.selector}`;
      else await send('Input.insertText', { text: step.type.text });
    }
    for (const name of step.press ?? []) await key(name, 'down');
    await pause(1000 * (step.seconds ?? 0.4));
    const after = step.target ? await read(step) : null;
    const shown = await look(index + 1, step.id);
    for (const name of step.press ?? []) await key(name, 'up');
    if (step.target && after === null && !missing) missing = `nothing at ${step.target}`;
    const passed = !missing && (step.target ? judge(step, before, after, start[`${step.target}/${step.property}`])
      : (shown !== picture) === (step.expect !== 'same'));
    rows.push({ id: step.id, passed, detail: missing ?? (step.target
      ? `${step.target} ${step.property}: ${String(before).slice(0, 80)} -> ${String(after).slice(0, 1200)} (expected: ${step.expect})`
      : shown !== picture ? 'the picture changed' : 'the picture did not change') });
    picture = shown;
  }
  return rows;
};
await screen(1280, 720, false);
await send('Page.navigate', { url: address });
await pause(1200);
await enter();
const rows = await visit((index, name) => `${String(index).padStart(2, '0')}-${name}`);
// The same customer on a phone, from the beginning and with nothing remembered: the first screen, the middle and the end of the way.
await value('try { localStorage.clear(); sessionStorage.clear(); } catch {}');
await screen(360, 800, true);
await send('Page.navigate', { url: 'about:blank' }); // so that the second visit loads the page again
await pause(200);
await send('Page.navigate', { url: pocket });
await pause(1200);
await enter();
const middle = Math.ceil(steps.length / 2);
const small = await visit((index) => index === 0 ? '99-phone' : index === steps.length ? '99-phone-end' : index === middle ? '99-phone-middle' : null);
const audit = await value(`(() => ({
  overflow: document.documentElement.scrollWidth > 361, // not innerWidth: a phone zooms out and hides the overflow
  unnamed: [...document.querySelectorAll('button, a[href], input:not([type=hidden]), select, textarea')].filter((e) => !(e.textContent.trim()
    || e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || e.title || e.labels?.length || e.placeholder || e.value)).length,
  images: [...document.images].filter((e) => !e.hasAttribute('alt')).length }))()`);
process.stdout.write('\n' + nonce + JSON.stringify({ problem: '', errors: [...new Set(errors)].slice(0, 12), steps: rows, phone: small.filter((row) => !row.passed), audit, reloads }) + '\n',
  () => { chrome.kill('SIGKILL'); process.exit(0); });
