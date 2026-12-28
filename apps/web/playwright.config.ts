import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: '../../tests/e2e',
  workers: 1,
  timeout: 50000,
  expect: { timeout: 10000 },
  use: {
    baseURL: process.env.BASE_URL || 'http://127.0.0.1:3100',
    channel: process.env.PW_CHANNEL || 'chrome',
    viewport: { width: 1400, height: 980 },
    screenshot: 'only-on-failure',
  },
  reporter: 'line',
})
