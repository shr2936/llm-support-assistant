import { existsSync } from "node:fs";
import { defineConfig } from "@playwright/test";

const venvPython = process.platform === "win32" ? "..\\backend\\.venv\\Scripts\\python.exe" : "../backend/.venv/bin/python";
const python = process.env.PYTHON ?? (existsSync(venvPython) ? venvPython : "python");
const port = 8112;

export default defineConfig({
  testDir: "e2e",
  use: { baseURL: `http://127.0.0.1:${port}` },
  // The real entry point: the Python server serving the built UI, with a throwaway database.
  webServer: {
    command: `"${python}" -m app --port ${port}`,
    cwd: "../backend",
    url: `http://127.0.0.1:${port}/api/health`,
    env: { SUPPORT_DB: `data/e2e-${Date.now()}.db`, SUPPORT_PROVIDER: "extractive" },
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
