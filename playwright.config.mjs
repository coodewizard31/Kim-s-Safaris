import { defineConfig } from '@playwright/test'

const apiPort = Number(process.env.KIMS_E2E_API_PORT || 8013)
const webPort = Number(process.env.KIMS_E2E_WEB_PORT || 5178)

export default defineConfig({
  testDir: './tests/browser',
  outputDir: process.env.KIMS_E2E_OUTPUT_DIR || 'test-results/browser',
  timeout: 30000,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop', use: { browserName: 'chromium', viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', use: { browserName: 'chromium', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
  webServer: [
    {
      command: 'cd backend && PYTHON_DOTENV_DISABLED=1 PAYMENTS_ENABLED=false .venv/bin/python tests/serve_admin_fixture.py',
      url: `http://127.0.0.1:${apiPort}/safaris/`,
      env: { KIMS_FIXTURE_PORT: String(apiPort) },
      reuseExistingServer: false,
      timeout: 30000,
    },
    {
      command: 'npm run build:fixture && npm run preview -- --config tests/vite.admin-fixture.config.js --mode fixture',
      url: `http://127.0.0.1:${webPort}`,
      reuseExistingServer: false,
      timeout: 30000,
    },
  ],
})
