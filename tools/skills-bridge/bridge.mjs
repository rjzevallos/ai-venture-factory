// One JSON request on stdin, one JSON reply on stdout. Uses the public API of the pinned `skills` package
// to search skills.sh and to stage one skill of one GitHub repository, pinned to a commit, in a given folder.
// It never installs into an agent, never writes a lock file and never decides whether a skill is acceptable.
import { lstat, realpath, rename, writeFile } from 'node:fs/promises';
import { isAbsolute, join, sep } from 'node:path';

const write = process.stdout.write.bind(process.stdout);
console.log = console.info = console.debug = console.error; // stdout carries the reply and nothing else

const REPO = /^[A-Za-z0-9][A-Za-z0-9-]{0,38}\/(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}$/;
const REF = /^(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$/;
const SKILL = /^[A-Za-z0-9][A-Za-z0-9 ._:-]{0,79}$/;
const COMMIT = /^[0-9a-f]{40}$/;
const LICENSES = ['LICENSE', 'LICENSE.md', 'LICENSE.txt', 'LICENCE', 'COPYING'];
const LICENSE_LIMIT = 100_000;

class Refusal extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

function need(value, pattern, code) {
  if (typeof value !== 'string' || !pattern.test(value)) throw new Refusal(code);
  return value;
}

async function readRequest() {
  const chunks = [];
  let size = 0;
  for await (const chunk of process.stdin) {
    size += chunk.length;
    if (size > 8192) throw new Refusal('INVALID_REQUEST');
    chunks.push(chunk);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } catch {
    throw new Refusal('INVALID_REQUEST');
  }
}

async function search({ query, limit }) {
  if (typeof query !== 'string' || !query.trim() || query.length > 80) throw new Refusal('INVALID_QUERY');
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 20) throw new Refusal('INVALID_LIMIT');
  const { searchSkills } = await import('skills');
  const { skills } = await searchSkills(query, { limit, signal: AbortSignal.timeout(30_000) });
  return { skills: skills.slice(0, limit).map(({ name, source, match, installs }) => ({ name, source, match, installs })) };
}

// The skills API copies only the skill folder; the repository licence is read from the same commit.
async function fetchLicense(repo, commit, target) {
  for (const name of LICENSES) {
    try {
      const reply = await fetch(`https://raw.githubusercontent.com/${repo}/${commit}/${name}`, {
        redirect: 'error',
        signal: AbortSignal.timeout(10_000),
      });
      if (!reply.ok || Number(reply.headers.get('content-length') ?? 0) > LICENSE_LIMIT) continue;
      const text = await reply.text();
      if (!text.trim() || text.length > LICENSE_LIMIT) continue;
      await writeFile(target, text, { flag: 'wx', mode: 0o600 });
      return name;
    } catch {
      // No licence text means "unknown licence", which the policy sends to the founder.
    }
  }
  return null;
}

async function stage(request) {
  const repo = need(request.source, REPO, 'INVALID_SOURCE');
  const ref = need(request.ref, REF, 'INVALID_REF');
  const skill = need(request.skill, SKILL, 'INVALID_SKILL');
  const { dir } = request;
  if (typeof dir !== 'string' || !isAbsolute(dir) || (await realpath(dir).catch(() => null)) !== dir) {
    throw new Refusal('INVALID_DIR');
  }
  const { resolveSource, installSkills } = await import('skills');
  const source = await resolveSource(repo, { cwd: dir, ref });
  try {
    const { type, commit } = source.source;
    if (type !== 'github') throw new Refusal('NOT_A_GITHUB_SOURCE');
    if (!COMMIT.test(commit ?? '')) throw new Refusal('UNPINNED_SOURCE');
    if (COMMIT.test(ref) && ref !== commit) throw new Refusal('COMMIT_MISMATCH');
    const result = await installSkills(source, {
      cwd: dir,
      scope: 'project',
      skills: [skill],
      agents: ['universal'],
      mode: 'copy',
      lockfile: false,
      gitignore: false,
      telemetry: false,
      duplicates: 'error',
      symlinks: 'reject',
    });
    if (result.failed.length || result.installed.length !== 1) throw new Refusal('STAGE_FAILED');
    const { path } = result.installed[0];
    const real = await realpath(path);
    if (!real.startsWith(join(dir, '.agents', 'skills') + sep) || !(await lstat(path)).isDirectory()) {
      throw new Refusal('STAGED_OUTSIDE');
    }
    await rename(real, join(dir, 'skill'));
    return { commit, license_file: await fetchLicense(repo, commit, join(dir, 'LICENSE.upstream')) };
  } finally {
    await source.dispose();
  }
}

let reply;
try {
  const request = await readRequest();
  const actions = { search, stage };
  if (!request || !Object.hasOwn(actions, request.action ?? '')) throw new Refusal('INVALID_REQUEST');
  reply = { ok: true, ...(await actions[request.action](request)) };
} catch (error) {
  const code = typeof error?.code === 'string' && /^[A-Z][A-Z_]{2,60}$/.test(error.code) ? error.code : 'BRIDGE_FAILED';
  reply = { ok: false, code };
}
write(JSON.stringify(reply) + '\n', () => process.exit(0));
