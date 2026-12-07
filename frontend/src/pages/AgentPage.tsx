// 탐색 화면 복귀 링크 제공 목적
// - Link : 기본 화면으로 이동 경로 제공
import { Link } from 'react-router-dom';

/**
 * AI Agent 질의응답 화면 라우팅 확인용 Day 1 placeholder 페이지 (Day 3에 대화·패널 렌더 구현 예정)
 */
export function AgentPage() {
  return (
    <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-6">
      <h1 className="text-xl font-bold text-slate-900">AI Agent</h1>
      <p className="text-sm text-slate-600">
        Day 3에 자연어 검색·상세·비교·분석 질의 및 상태별 결과 패널이 연결됩니다.
      </p>
      <Link to="/" className="inline-block text-sm font-medium text-blue-600 hover:underline">
        ← 기업 탐색으로 돌아가기
      </Link>
    </section>
  );
}

/**
 * Day 1 라우팅 및 상단 내비게이션 연결 검증을 위한 최소 placeholder 페이지
 */