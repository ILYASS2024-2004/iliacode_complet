import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 30000,
  workers: 1,
  reporter: [
    ["list"],
    ["html", { open: "never", outputFolder: "playwright-report" }],
    ["junit", { outputFile: "junit-results.xml" }],
  ],
  use: {
    baseURL: process.env.B6_QA_BASE_URL || "http://127.0.0.1:8107",
  },
});

