// One project's 3D office: the unmodified Agent Floor server behind a token, fed only by the project's spool.
//
//   node office.mjs --upstream DIR --spool FILE --token-file FILE
//
// Upstream answers anyone on loopback and lets them POST /events and /reset. Here its request listener is
// replaced by one that authenticates every request and refuses every write; events enter only through the
// spool file. A project session can write its own spool, so each line is treated as untrusted input.
import { createHash, randomBytes, timingSafeEqual } from 'node:crypto';
import { closeSync, constants, fstatSync, lstatSync, openSync, readFileSync, readSync, realpathSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

const TYPES = new Set(['join', 'status', 'tool', 'message', 'task', 'leave']); // 'reset' is never accepted
const ID = /^(?!constructor$)[a-z][a-z0-9-]{0,47}$/;
const TEXT = { name: 40, role: 40, source: 32, status: 16, activity: 120, tool: 40, text: 120, task: 120 };
const REPLAY = 4 * 1024 * 1024; // newest bytes replayed from an oversized spool
const CHUNK = 64 * 1024; // also the bound of one poll, so a flooded spool cannot stall the server
const MAX_LINE = 8 * 1024;
const MAX_AGENTS = 200;
const POLL_MS = 300;
const IDLE_MS = 12 * 60 * 60 * 1000; // nobody watched and nothing happened: the next session opens another one

const CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; "
  + "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

const plain = (value, cap) => typeof value === 'string'
  ? value.replace(/[^\p{L}\p{N} .,:;()/+#%_-]/gu, ' ').replace(/ +/g, ' ').trim().slice(0, cap) : undefined;

function clean(raw, state) {
  if (!raw || typeof raw !== 'object' || !TYPES.has(raw.type) || !ID.test(raw.agent)) return null;
  const known = Object.hasOwn(state.agents, raw.agent);
  if (!known && (raw.type === 'leave' || Object.keys(state.agents).length >= MAX_AGENTS)) return null;
  const event = { type: raw.type, agent: raw.agent, ts: Number.isFinite(raw.ts) ? Math.min(raw.ts, Date.now()) : Date.now() };
  for (const [key, cap] of Object.entries(TEXT)) {
    const text = plain(raw[key], cap);
    if (text) event[key] = text;
  }
  if (raw.team && ID.test(raw.team.id)) event.team = { id: raw.team.id, name: plain(raw.team.name, 40) || raw.team.id };
  if (!known && !event.team) return null; // nobody is seated outside a department
  if (raw.type === 'message') {
    event.to = (Array.isArray(raw.to) ? raw.to : []).filter((id) => ID.test(id) && Object.hasOwn(state.agents, id)).slice(0, 16);
    if (!event.to.length) return null; // upstream would open a desk for an unknown recipient
  }
  return event;
}

// Employees stay at their desks: upstream drops any agent silent for two hours, and replayed events are old.
// Presence therefore reads as "now" until the agent leaves; its history keeps the real event times.
function keepPresent(agent) {
  let left = agent.lastSeen;
  Object.defineProperty(agent, 'lastSeen', {
    enumerable: true, configurable: true,
    get() { return this.status === 'offline' ? left : Date.now(); },
    set(value) { left = value; },
  });
}

class Spool {
  constructor(path, onLine) {
    Object.assign(this, { path, onLine, fd: null, ino: 0, offset: 0, end: 0, rest: Buffer.alloc(0), skipping: false });
  }

  // Never follow a link out of the project: the opened file must be the plain file at the real path.
  open() {
    let fd;
    try {
      fd = openSync(this.path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
      const info = fstatSync(fd);
      const folder = dirname(this.path);
      if (!info.isFile() || info.nlink !== 1 || realpathSync.native(folder) !== folder
          || lstatSync(this.path).ino !== info.ino) throw new Error('refused');
      const offset = Math.max(0, info.size - REPLAY);
      Object.assign(this, { fd, ino: info.ino, offset, end: info.size, rest: Buffer.alloc(0), skipping: offset > 0 });
    } catch {
      if (fd !== undefined) closeSync(fd);
    }
  }

  close() {
    if (this.fd !== null) closeSync(this.fd);
    this.fd = null;
  }

  // Reads at most one chunk; true when there may be more.
  poll() {
    try {
      const now = lstatSync(this.path, { throwIfNoEntry: false });
      if (this.fd !== null && (!now || now.ino !== this.ino || now.size < this.offset)) this.close();
      if (this.fd === null) this.open();
      if (this.fd === null) return false;
      const chunk = Buffer.alloc(CHUNK);
      const size = readSync(this.fd, chunk, 0, CHUNK, this.offset);
      this.offset += size;
      this.feed(chunk.subarray(0, size));
      return size === CHUNK;
    } catch {
      this.close();
      return false;
    }
  }

  feed(chunk) {
    let data = Buffer.concat([this.rest, chunk]);
    for (let end = data.indexOf(10); end >= 0; end = data.indexOf(10)) {
      const line = data.subarray(0, end);
      data = data.subarray(end + 1);
      if (this.skipping) this.skipping = false;
      else if (line.length && line.length <= MAX_LINE) this.onLine(line.toString('utf8'), this.offset - data.length <= this.end);
    }
    if (data.length > MAX_LINE) {
      this.skipping = true;
      data = Buffer.alloc(0);
    }
    this.rest = Buffer.from(data);
  }
}

function guard(upstream, port, token, page, seen) {
  const digest = (value) => createHash('sha256').update(String(value)).digest();
  const same = (value, wanted) => timingSafeEqual(digest(value), digest(wanted));
  // Browsers share cookies between ports of one host: the name is per office, and the value is a throwaway
  // of this process, so another local server can never learn the office key itself.
  const cookie = `office_${port}`;
  const session = randomBytes(32).toString('hex');
  const hosts = new Set([`127.0.0.1:${port}`, `localhost:${port}`]);

  return (req, res) => {
    const refuse = (status, text, headers = {}) => {
      res.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store', Connection: 'close', ...headers });
      res.end(`${text}\n`);
    };
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Content-Security-Policy', CSP);
    const host = req.headers.host || '';
    if (!hosts.has(host)) return refuse(403, 'Forbidden host');
    if (req.method !== 'GET') return refuse(405, 'This office is read-only', { Allow: 'GET' });
    if (req.headers.origin && req.headers.origin !== `http://${host}`) return refuse(403, 'Forbidden origin');
    let url;
    try {
      url = new URL(req.url, `http://${host}`);
      decodeURIComponent(url.pathname);
    } catch {
      return refuse(400, 'Bad request');
    }
    const key = url.searchParams.get('key');
    if (key !== null) {
      if (!same(key, token)) return refuse(401, 'Wrong office key');
      return refuse(303, 'Welcome', { Location: '/', 'Set-Cookie': `${cookie}=${session}; Path=/; HttpOnly; SameSite=Strict` });
    }
    const sent = (req.headers.cookie || '').split(';').map((part) => part.trim())
      .filter((part) => part.startsWith(`${cookie}=`)).map((part) => part.slice(cookie.length + 1));
    if (!sent.some((value) => same(value, session))) return refuse(401, 'Open this office from the founder command');
    seen(1);
    res.on('close', () => seen(-1));
    if (page && url.pathname === '/') {
      let html;
      try {
        html = page(); // read each time: the interface can be built again while this office is open
      } catch {
        return refuse(503, 'The interface of the office is not there now');
      }
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      return res.end(html);
    }
    return Promise.resolve(upstream(req, res)).catch(() => (res.headersSent ? res.destroy() : refuse(400, 'Bad request')));
  };
}

async function main() {
  const { values } = parseArgs({ options: { upstream: { type: 'string' }, spool: { type: 'string' }, 'token-file': { type: 'string' }, 'idle-ms': { type: 'string' } } });
  if (!values.upstream || !values.spool || !values['token-file']) throw new Error('usage');
  const token = readFileSync(values['token-file'], 'utf8').trim();
  if (!/^[0-9a-f]{32}$/.test(token)) throw new Error('token');
  const { startServer } = await import(pathToFileURL(join(values.upstream, 'server', 'index.mjs')).href);
  const { server, state, ingest } = await startServer({
    port: 0, host: '127.0.0.1', staticDir: join(values.upstream, 'dist'), log() {},
  });
  // Runs before any connection is handled: accepting one needs a later turn of the event loop.
  const [upstream] = server.listeners('request');
  const { port } = server.address();
  server.removeAllListeners('request');
  // Several companies can be open at once: the browser tab and the sign of the page say which one it is. `plain` leaves nothing
  // that HTML or a CSS string could read, and the interface itself is not changed.
  const name = plain(process.env.OFFICE_NAME, 60);
  const page = name && (() => readFileSync(join(values.upstream, 'dist', 'index.html'), 'utf8').replace(/<title>[^<]*<\/title>/, () => `<title>${name}</title><style>.brand-name::before { content: "${name.slice(0, 40).trim()} - "; }</style>`));
  let watching = 0;
  let last = Date.now();
  server.on('request', guard(upstream, port, token, page, (change) => { watching += change; last = Date.now(); }));

  let newest = 0; // a compacted spool is read again: skip what it repeats (the writer keeps ts increasing)
  const spool = new Spool(values.spool, (line, reread) => {
    try {
      const event = clean(JSON.parse(line), state);
      if (!event || (reread && event.ts <= newest)) return;
      const known = Object.hasOwn(state.agents, event.agent);
      if (!ingest(event)) return;
      newest = event.ts;
      last = Date.now();
      if (!known) keepPresent(state.agents[event.agent]);
    } catch { /* a malformed line is not an event */ }
  });
  for (let chunks = REPLAY / CHUNK; chunks >= 0 && spool.poll(); chunks -= 1);
  const idle = Number(values['idle-ms']) || IDLE_MS;
  setInterval(() => {
    spool.poll();
    if (!watching && Date.now() - last > idle) process.exit(0);
  }, POLL_MS);
  for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => process.exit(0));
  process.stdout.write(`${JSON.stringify({ port })}\n`);
}

main().catch(() => {
  process.stdout.write('{"error":"office did not start"}\n');
  process.exit(1);
});
