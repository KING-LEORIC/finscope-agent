// 탐색 화면 복귀 링크 제공 목적
// - Link : 비교할 기업이 부족할 때 탐색 화면으로 이동
import { Link } from 'react-router-dom';

/**
 * 2~5개 기업 비교 화면 라우팅 확인용 Day 1 placeholder 페이지 (Day 3에 비교표·차트·AI 분석 구현 예정)
 */

type ComparePageProps = {
  selectedCodes: string[];
};

export function ComparePage({ selectedCodes }: ComparePageProps) {
  return (
    <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-6">
      <h1 className="text-xl font-bold text-slate-900">기업 비교</h1>
      <p className="text-sm text-slate-600">
        현재 선택된 기업: {selectedCodes.length > 0 ? selectedCodes.join(', ') : '없음'} (Day 3에 2~5개 비교 기능이 연결됩니다.)
      </p>
      <Link to="/" className="inline-block text-sm font-medium text-blue-600 hover:underline">
        ← 기업 탐색에서 기업 선택하기
      </Link>
    </section>
  );
}

/**
 * 탐색 화면에서 선택한 기업 코드 상태가 비교 라우트까지 전달되는지 사전 확인하는 뼈대 컴포넌트
 */