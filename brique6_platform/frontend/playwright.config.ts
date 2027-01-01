import { defineConfig } from "@playwright/test";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:3106",
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
  },
  webServer: [
    {
      command:
        "python -m uvicorn brique6_platform.backend.main:app --host 127.0.0.1 --port 8106",
      cwd: "../..",
      url: "http://127.0.0.1:8106/api/health",
      env: {
        AI_MODE: "mock",
        B6_DATA_DIR: mkdtempSync(join(tmpdir(), "ilia-e2e-")),
      },
    },
    {
      command: "npm run dev -- --hostname 127.0.0.1 --port 3106",
      url: "http://127.0.0.1:3106",
      env: { B6_BACKEND_URL: "http://127.0.0.1:8106" },
      timeout: 120000,
    },
  ],
});
