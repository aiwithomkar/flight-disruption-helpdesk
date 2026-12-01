import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { createInterface } from 'node:readline';
import { resolve } from 'node:path';
import { createServer } from 'vite';

const venvPython = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python';
const python = process.env.PYTHON || (existsSync(venvPython) ? venvPython : 'python3');
const api = spawn(python, ['web_desk.py', '--port', '0'], { stdio: ['ignore', 'pipe', 'inherit'] });
let vite;
let closing = false;
async function stop(code) {
  if (closing) return;
  closing = true;
  api.kill();
  await vite?.close();
  process.exit(code);
}
process.on('SIGINT', () => stop(0));
process.on('SIGTERM', () => stop(0));
api.on('error', (error) => { console.error(error.message); stop(1); });
api.on('exit', (code) => stop(code ?? 1));

for await (const line of createInterface({ input: api.stdout })) {
  const match = /^Flightdesk (http:\/\/127\.0\.0\.1:\d+)$/.exec(line);
  if (!match || vite) continue;
  try {
    vite = await createServer({
      root: 'frontend',
      server: {
        host: '127.0.0.1',
        fs: { allow: [resolve('frontend'), resolve('node_modules')] },
        proxy: { '/api': match[1] }
      }
    });
    await vite.listen();
    vite.printUrls();
  } catch (error) {
    console.error(error.message);
    await stop(1);
  }
}
