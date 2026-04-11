import fs from 'fs';
import path from 'path';
import os from 'os';

export function resolveDataDir(exeDir?: string): string {
  let dataDir: string;

  // 1. Explicit override via env var
  if (process.env.MAILSTORE_DATA_DIR) {
    dataDir = process.env.MAILSTORE_DATA_DIR;
  }
  // 2. AppImage portable mode
  else if (process.env.APPIMAGE) {
    const appImageDir = path.dirname(process.env.APPIMAGE);
    dataDir = path.join(appImageDir, 'data');
  }
  // 3. Executable directory (if writable)
  else {
    const dir = exeDir ?? path.dirname(process.execPath);
    const candidateDir = path.join(dir, 'data');
    if (isWritable(dir)) {
      dataDir = candidateDir;
    }
    // 4. XDG fallback
    else {
      const xdgData = process.env.XDG_DATA_HOME ?? path.join(os.homedir(), '.local', 'share');
      dataDir = path.join(xdgData, 'mailstore');
    }
  }

  // Ensure directories exist
  fs.mkdirSync(path.join(dataDir, 'archives'), { recursive: true });
  return dataDir;
}

function isWritable(dir: string): boolean {
  try {
    fs.accessSync(dir, fs.constants.W_OK);
    return true;
  } catch {
    return false;
  }
}
