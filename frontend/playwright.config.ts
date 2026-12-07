// Playwright E2E 테스트 설정 타입 및 헬퍼 참조 목적
// - defineConfig, devices : 브라우저 프로젝트 및 개발 서버 자동 실행 옵션 정의
import { defineConfig, devices } from '@playwright/test';

/**
 * 탐색→상세→비교→Agent E2E 시나리오 실행을 위해 Vite 개발 서버를 자동 기동·재사용하는 Playwright 설정
 */
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    // 이미 수동으로 띄워둔 개발 서버가 있으면 재사용
    reuseExistingServer: true,
    timeout: 60_000,
  },
});

/**
 * 07_TEST_PLAN.md 기준에 맞춰 이미 실행 중인 5173 서버를 재사용하고 Chromium 단일 환경으로 재현성을 확보한 설정
 */