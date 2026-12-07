// 비교 대상 기업 코드 상태 관리 목적
// - useState : 탐색·비교·Agent 화면 간 선택 기업 목록(최대 5개) 공유
import { useState } from 'react';
// SPA 라우팅 트리 구성 목적
// - BrowserRouter, Navigate, Route, Routes : 4개 화면 경로 매핑 및 미등록 경로 리다이렉트
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
// 공통 상단 레이아웃 및 각 화면 컴포넌트 연결 목적
import { Layout } from './components/Layout';
import { ExplorePage } from './pages/ExplorePage';
import { DetailPage } from './pages/DetailPage';
import { ComparePage } from './pages/ComparePage';
import { AgentPage } from './pages/AgentPage';

/**
 * 4개 화면 라우팅과 비교 대상 기업 선택 상태(2~5개 제약 준비)를 관리하는 루트 애플리케이션 컴포넌트
 */
export function App() {
  const [selectedCodes, setSelectedCodes] = useState<string[]>([]);

  /**
   * 비교 대상 기업 선택 토글(중복 방지 및 최대 5개 상한 강제)
   */
  const handleToggleSelect = (corpCode: string) => {
    setSelectedCodes((prev) => {
      if (prev.includes(corpCode)) {
        return prev.filter((c) => c !== corpCode);
      }
      if (prev.length >= 5) return prev;
      return [...prev, corpCode];
    });
  };

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout selectedCount={selectedCodes.length} />}>
          <Route
            path="/"
            element={<ExplorePage selectedCodes={selectedCodes} onToggleSelect={handleToggleSelect} />}
          />
          <Route path="/companies/:corpCode" element={<DetailPage />} />
          <Route
            path="/compare"
            element={<ComparePage selectedCodes={selectedCodes} onToggleSelect={handleToggleSelect} />}
          />
          <Route
            path="/agent"
            element={<AgentPage selectedCodes={selectedCodes} onToggleSelect={handleToggleSelect} />}
          />
          {/* 정의되지 않은 경로 접근 시 기본 탐색 화면으로 복귀 */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

/**
 * 선택 상태를 최상위 App에 두어 탐색·비교·Agent 간 이동 시에도 선택 목록이 유지되도록 한 설계
 */