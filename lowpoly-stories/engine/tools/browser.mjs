// Launches headless Chrome (or Microsoft Edge on Windows) for rendering.
// On Linux servers without a GPU it uses SwiftShader (software WebGL); elsewhere the GPU is used.
import fs from 'node:fs';
import { chromium } from 'playwright-core';
export function findChrome() {
  const local = process.env.LOCALAPPDATA || '';
  const c = [process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    local && `${local}/Google/Chrome/Application/chrome.exe`,
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge'];
  for (const p of c) if (p && fs.existsSync(p)) return p;
  return null;
}
export async function launch({ gpu } = {}) {
  const executablePath = findChrome();
  const useGpu = gpu ?? (process.env.M3D_GPU ? process.env.M3D_GPU === '1' : process.platform !== 'linux');
  const args = ['--ignore-gpu-blocklist', '--enable-webgl', '--disable-dev-shm-usage', '--font-render-hinting=none', '--autoplay-policy=no-user-gesture-required'];
  if (!useGpu) args.push('--use-angle=swiftshader', '--enable-unsafe-swiftshader');
  if (executablePath) return chromium.launch({ headless: true, executablePath, args });
  try { return await chromium.launch({ headless: true, args }); } // a browser installed with `npx playwright-core install chromium`
  catch (e) { throw new Error('Chrome or Edge was not found. Install Google Chrome, set CHROME_PATH to chrome.exe / msedge.exe, or run: npx playwright-core install chromium'); }
}
