// Vitest 통합 설정 타입 지원을 위해 vite 대신 vitest/config에서 import
// - defineConfig : Vite 개발 서버와 Vitest 테스트 옵션을 단일 설정으로 결합하기 위함
// - PluginOption : Vite 6과 Vitest 2 내부 Vite 5 간 Plugin 타입 정의 불일치 해소 목적
import { defineConfig, type PluginOption } from 'vitest/config';
// React Fast Refresh 및 JSX 변환 플러그인 연결 목적
// - react : 컴포넌트 수정 시 상태 유지 및 JSX 트랜스파일 처리
import react from '@vitejs/plugin-react';
// Tailwind CSS v4 빌드 파이프라인 통합 목적
// - tailwindcss : 별도 PostCSS 설정 없이 유틸리티 스타일 번들링 처리
import tailwindcss from '@tailwindcss/vite';

/**
 * 프론트엔드 개발 서버 프록시(/api, /health)와 Vitest jsdom 테스트 환경을 통합 구성하는 설정 파일
 */
export default defineConfig({
  // Vite 6 플러그인 반환 타입을 Vitest 2 설정 스키마에 맞춰 단언
  plugins: [react(), tailwindcss()] as PluginOption[],
  server: {
    // 설계 문서(5173) 포트 고정 및 충돌 시 임의 포트 변경 방지
    port: 5173,
    strictPort: true,
    proxy: {
      // 개발 환경 CORS 우회 및 백엔드(8000) 경로 무변형 전달 목적
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      // 서버 준비 상태(/health) 확인 요청을 백엔드로 전달하기 위함
      '/health': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  test: {
    // 브라우저 DOM 환경 시뮬레이션으로 React 컴포넌트 단위 테스트 실행
    environment: 'jsdom',
    // 매 테스트 실행 전 jest-dom 매처 및 DOM 정리 훅 자동 로드
    setupFiles: './src/tests/setup.ts',
    globals: true,
    // Playwright E2E 파일이 Vitest 단위 테스트로 오인 실행되는 것 방지
    exclude: ['e2e/**', 'node_modules/**'],
  },
});

/**
 * Vite 개발 프록시와 Vitest 설정을 한 곳에 모아 개발·테스트 환경 불일치를 줄이고 E2E 충돌을 방지하는 구조
 */