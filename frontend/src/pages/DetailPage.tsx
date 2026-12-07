// URL 경로 파라미터(:corpCode) 추출 및 목록 복귀 링크 제공 목적
// - useParams, Link : 상세 조회 대상 기업코드 식별 및 탐색 화면 이동
import { Link, useParams } from 'react-router-dom';

/**
 * 기업 상세 화면 라우팅 확인용 Day 1 placeholder 페이지 (Day 2에 계정·비율·차트·근거 구현 예정)
 */
export function DetailPage() {
  const { corpCode } = useParams();

  return (
    <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-6">
      <h1 className="text-xl font-bold text-slate-900">기업 상세 ({corpCode ?? '미지정'})</h1>
      <p className="text-sm text-slate-600">Day 2에 9개 핵심 계정, 6개 비율, 3기간 차트 및 근거 모달이 연결됩니다.</p>
      <Link to="/" className="inline-block text-sm font-medium text-blue-600 hover:underline">
        ← 기업 탐색으로 돌아가기
      </Link>
    </section>
  );
}

/**
 * Day 1 라우팅 뼈대를 먼저 확정해 페이지 간 이동 계약을 조기에 검증하기 위한 임시 컴포넌트
 */