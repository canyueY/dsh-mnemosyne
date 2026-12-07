/**
 * Spawn / supervise the Python mnemosyne subprocess.
 * SPDX-License-Identifier: Apache-2.0
 */

import { execFile, spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const execFileAsync = promisify(execFile);

function isServiceRoot(root) {
  return Boolean(root)
    && (fs.existsSync(path.join(root, 'src', 'mnemosyne', 'main.py'))
      || fs.existsSync(path.join(root, 'src', 'cognitive_memory', 'main.py')));
}

/** Walk candidates so DSH profile installs work without env/config. */
function resolveServiceRoot(explicit) {
  const tried = [];
  const push = (p) => {
    if (!p) return;
    const abs = path.resolve(p);
    if (!tried.includes(abs)) tried.push(abs);
  };

  if (explicit) push(explicit);
  if (process.env.DSH_MNEMOSYNE_ROOT) {
    // Legacy env var from dsh-cognitive-memory; kept for one migration cycle.
    push(process.env.DSH_MNEMOSYNE_ROOT);
  }

  // package root = …/dsh-mnemosyne (Host Adapter next to service/)
  push(path.join(__dirname, '..', 'service'));
  push(path.join(__dirname, '..', '..', 'service'));

  // walk up a few levels (node_modules nesting / profile copies)
  let cur = path.resolve(__dirname);
  for (let i = 0; i < 8; i += 1) {
    push(path.join(cur, 'service'));
    push(path.join(cur, 'services', 'mnemosyne'));
    const parent = path.dirname(cur);
    if (parent === cur) break;
    cur = parent;
  }

  // monorepo fallback (desktop pet checkout)
  push(path.join(__dirname, '..', '..', '..', 'services', 'mnemosyne'));

  for (const root of tried) {
    if (isServiceRoot(root)) return root;
  }

  const hint = [
    'mnemosyne Python service not found.',
    'Tried:',
    ...tried.map((p) => `  - ${p}`),
    'Fix: keep repo `service/` next to the plugin, or set',
    '  DSH_MNEMOSYNE_ROOT / config.service_root',
    'then: pip install -e "<that-path>" (optional; PYTHONPATH also works).',
  ].join('\n');
  throw new Error(hint);
}

function defaultServiceRoot() {
  return resolveServiceRoot(undefined);
}

/**
 * Build the Python command. Safe mode requires an explicit service root and
 * never falls back to the checkout beside this file.
 */
export function buildServiceCommand({
  serviceRoot,
  dataDir,
  token,
  python,
  startupReadOnly = false,
}) {
  if (startupReadOnly && !serviceRoot) {
    throw new Error('startup_read_only requires explicit serviceRoot');
  }
  const root = startupReadOnly
    ? path.resolve(serviceRoot)
    : resolveServiceRoot(serviceRoot || undefined);
  const mainPy = [
    path.join(root, 'src', 'mnemosyne', 'main.py'),
    path.join(root, 'src', 'cognitive_memory', 'main.py'),
  ].find((candidate) => fs.existsSync(candidate));
  if (!mainPy) throw new Error('mnemosyne Python entrypoint not found');
  const args = [
    mainPy,
    '--host', '127.0.0.1',
    '--port', '0',
    '--data-dir', dataDir,
    '--token', token,
  ];
  if (startupReadOnly) args.push('--startup-read-only', '--no-dispatcher');
  return { serviceRoot: root, mainPy, args, python };
}

export { resolveServiceRoot, isServiceRoot };

function defaultDataDir() {
  const envDir = process.env.MNEMOSYNE_MEMORY_BANK
    || process.env.MNEMOSYNE_DATA_DIR
    || process.env.DSH_MEMORY_DATA_DIR
    || process.env.DSH_MNEMOSYNE_DATA_DIR;
  if (envDir) return envDir;
  const local = process.env.LOCALAPPDATA || path.join(os.homedir(), '.local', 'share');
  return path.join(local, 'Mnemosyne Memory Bank');
}

function pythonBin() {
  return process.env.DSH_MEMORY_PYTHON
    || process.env.PYTHON
    || (process.platform === 'win32' ? 'python' : 'python3');
}

export function readReleasePointer(filename) {
  const data = JSON.parse(fs.readFileSync(filename, 'utf8'));
  if (data.format !== 'wp11.pointer.v1' || !['read_only', 'mirror', 'canary', 'writable'].includes(data.mode)
      || !path.isAbsolute(data.bank_root ?? '') || !path.isAbsolute(data.python ?? '')
      || !fs.statSync(data.python).isFile()
      || !fs.statSync(path.join(data.bank_root, 'data', 'memory.db')).isFile()) {
    throw new Error('Invalid WP11 release pointer');
  }
  return { dataDir: data.bank_root, python: data.python, mode: data.mode };
}

async function verifyReleaseSchema(pointer) {
  const probe = [
    'from contextlib import closing',
    'from pathlib import Path',
    'import sqlite3, sys',
    'from cognitive_memory.storage.migrations import MIGRATIONS',
    'uri = Path(sys.argv[1]).as_uri() + "?mode=ro"',
    'with closing(sqlite3.connect(uri, uri=True, timeout=2)) as connection:',
    '    applied = [row[0] for row in connection.execute("SELECT id FROM schema_migrations ORDER BY id")]',
    'print("match" if applied == sorted(key for key, _ in MIGRATIONS) else "mismatch")',
  ].join('\n');
  const db = path.join(pointer.dataDir, 'data', 'memory.db');
  let stdout;
  try {
    ({ stdout } = await execFileAsync(pointer.python, ['-IBc', probe, db], {
      timeout: 10000, windowsHide: true,
    }));
  } catch {
    throw new Error('WP11 release schema probe failed');
  }
  if (stdout.trim() !== 'match') throw new Error('WP11 release schema mismatch');
}

export class MemoryProcessHost {
  /**
   * @param {{ serviceRoot?: string, dataDir?: string, python?: string, token?: string }} [opts]
   */
  constructor(opts = {}) {
    // Defer resolve until start() so missing service fails with a full path list.
    this._serviceRootOpt = opts.serviceRoot || '';
    this.serviceRoot = this._serviceRootOpt
      ? path.resolve(this._serviceRootOpt)
      : '';
    this.dataDir = opts.dataDir || defaultDataDir();
    this.python = opts.python || pythonBin();
    this.token = opts.token || process.env.DSH_MEMORY_TOKEN || '';
    this.startupReadOnly = opts.startupReadOnly === true;
    this.releasePointer = opts.releasePointer || process.env.MNEMOSYNE_RELEASE_POINTER || '';
    this.child = null;
    this.baseUrl = '';
    this.ready = false;
  }

  serviceJsonPath() {
    return path.join(this.dataDir, 'runtime', 'service.json');
  }

  tokenPath() {
    return path.join(this.dataDir, 'runtime', 'token');
  }

  async start({ timeoutMs = 20000 } = {}) {
    if (this.child && !this.child.killed) return this.info();

    if (!this.token) {
      this.token = Buffer.from(cryptoGetRandom()).toString('base64url');
    }
    this.baseUrl = '';
    const pointer = this.releasePointer ? readReleasePointer(this.releasePointer) : null;
    if (pointer) {
      await verifyReleaseSchema(pointer);
      this.dataDir = pointer.dataDir;
    }
    const managedWriter = pointer && pointer.mode !== 'read_only';
    const command = pointer ? {
      serviceRoot: '',
      python: pointer.python,
      args: managedWriter ? ['-Im', 'cognitive_memory.release.managed_host',
        path.resolve(this.releasePointer), pointer.mode, this.token] : ['-Im', 'cognitive_memory.main', '--host', '127.0.0.1', '--port', '0',
        '--data-dir', pointer.dataDir, '--token', this.token, '--startup-read-only', '--no-dispatcher'],
    } : buildServiceCommand({
      serviceRoot: this._serviceRootOpt,
      dataDir: this.dataDir,
      token: this.token,
      python: this.python,
      startupReadOnly: this.startupReadOnly,
    });
    this.serviceRoot = command.serviceRoot;
    if (!managedWriter) {
      fs.mkdirSync(path.join(this.dataDir, 'runtime'), { recursive: true });
      // A previous DSH process may leave service.json pointing at a dead port.
      try { fs.rmSync(this.serviceJsonPath(), { force: true }); } catch { /* ignore */ }
    }

    const env = {
      ...process.env,
      DSH_MEMORY_TOKEN: this.token,
      DSH_MEMORY_DATA_DIR: this.dataDir,
      DSH_MEMORY_HOST: '127.0.0.1',
      DSH_MEMORY_PORT: '0',
      PYTHONPATH: [
        path.join(this.serviceRoot, 'src'),
        process.env.PYTHONPATH || '',
      ].filter(Boolean).join(path.delimiter),
    };

    this.child = spawn(command.python, command.args, {
      env,
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
    });

    this.child.stderr.on('data', (buf) => {
      const line = String(buf);
      if (process.env.DSH_MEMORY_DEBUG) process.stderr.write(`[mnemosyne] ${line}`);
    });
    this.child.stdout.on('data', (buf) => {
      const text = String(buf);
      const m = text.match(/DSH_MEMORY_BOUND\s+(\S+)/);
      if (m) {
        this.baseUrl = `http://${m[1]}`;
        this.ready = true;
      }
    });
    this.child.on('exit', () => {
      this.ready = false;
      this.child = null;
    });

    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if ((this.ready && this.baseUrl) || !this.child) break;
      // also poll service.json
      try {
        const sj = this.serviceJsonPath();
        if (!managedWriter && fs.existsSync(sj)) {
          const meta = JSON.parse(fs.readFileSync(sj, 'utf8'));
          if (meta.port) {
            this.baseUrl = `http://${meta.host || '127.0.0.1'}:${meta.port}`;
            this.ready = true;
            break;
          }
        }
      } catch { /* ignore */ }
      await sleep(100);
    }
    if (!this.ready) {
      this.stop();
      throw new Error('mnemosyne subprocess failed to become ready');
    }
    // health check (the port may be bound before the app is ready)
    const { MemoryClient } = await import('./memory-client.js');
    const client = new MemoryClient({ baseUrl: this.baseUrl, token: this.token });
    let healthy = false;
    let lastErr = null;
    for (let i = 0; i < 20; i += 1) {
      try {
        await client.health();
        healthy = true;
        break;
      } catch (err) {
        lastErr = err;
        await sleep(100);
      }
    }
    if (!healthy) {
      this.stop();
      throw new Error(`mnemosyne health check failed: ${lastErr?.message || 'unknown'}`);
    }
    return this.info();
  }

  info() {
    return {
      ready: this.ready,
      baseUrl: this.baseUrl,
      token: this.token,
      dataDir: this.dataDir,
      pid: this.child?.pid || null,
    };
  }

  stop() {
    if (this.child && !this.child.killed) {
      try { this.child.kill(); } catch { /* ignore */ }
    }
    this.child = null;
    this.ready = false;
  }
}

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function cryptoGetRandom() {
  // eslint-disable-next-line no-undef
  return globalThis.crypto?.getRandomValues
    ? globalThis.crypto.getRandomValues(new Uint8Array(24))
    : Buffer.from(String(Date.now()) + Math.random());
}
