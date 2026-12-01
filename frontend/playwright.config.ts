import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  use: {
    baseURL: process.env.ATLAS_WEB_URL || "http://localhost:3000",
    browserName: "chromium",
  },
});
