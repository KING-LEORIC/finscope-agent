// React 18 동시성 렌더링 및 개발 모드 부수효과 점검 목적
// - StrictMode : 개발 중 비동기 요청 취소·재실행 내성 검증
import { StrictMode } from 'react';
// DOM 루트 마운트 목적
// - createRoot : index.html의 #root 요소에 React 앱 마운트
import { createRoot } from 'react-dom/client';
// 전역 Tailwind 스타일 로드 목적
import './styles.css';
// 루트 앱 컴포넌트 마운트 목적
import { App } from './App';

/**
 * 브라우저 DOM에 FinSight AI React 애플리케이션을 마운트하는 진입점
 */
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>
);

/**
 * StrictMode를 활성화해 개발 단계에서 Effect cleanup과 stale 응답 방어 동작을 상시 검증하는 진입 구조
 */