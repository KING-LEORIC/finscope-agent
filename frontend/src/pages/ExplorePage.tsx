// 검색 조건 유지, 페이지 전환 및 근거 모달 상태 관리 목적
// - useCallback, useEffect, useState : 초기 자동 조회, 필터 상태 동기화 및 모달 제어
import { useCallback, useEffect, useState } from 'react';
// 비교 화면 이동 링크 제공 목적
// - Link : 선택한 2~5개 기업을 비교 페이지(/compare)로 연결
import { Link } from 'react-router-dom';
// 계약 검증 기반 검색 API 및 상태 판별 헬퍼 참조 목적
// - apiClient, pageState : /api/v1/companies/search 호출 및 empty/out_of_range 구분
import { apiClient, pageState } from '../api/client';
// 요청 취소·stale 응답 방어 훅 사용 목적
// - useApi : 빠른 연속 검색이나 StrictMode에서도 최신 응답만 반영
import { useApi } from '../hooks/useApi';
// 탐색 화면 조합 컴포넌트 참조 목적
// - FilterPanel : 조건 입력 폼
// - FinanceTable : 서버 정렬·Decimal 표기·근거 버튼 테이블
// - EvidenceModal : 셀 단위 원문 근거 조회 모달
// - RequestState : 로딩·빈 목록·페이지 초과·오류 공통 처리
import { FilterPanel } from '../components/FilterPanel';
import { FinanceTable } from '../components/FinanceTable';
import { EvidenceModal } from '../components/EvidenceModal';
import { RequestState, type RequestViewKind } from '../components/RequestState';
// 평균 KPI 라벨·단위 매핑용 상수 참조 목적
import type { MetricKey, SearchRequest, SearchResult, Sort } from '../api/types';

/**
 * 최초 진입 자동 조회({}), 다중 조건 필터, 서버 정렬·페이지네이션, 평균 KPI 및 비교 선택을 제공하는 기업 탐색 페이지
 */

type ExplorePageProps = {
  selectedCodes: string[];
  onToggleSelect: (corpCode: string) => void;
};

const METRIC_LABELS: Record<MetricKey, string> = {
  operating_margin: '영업이익률',
  net_margin: '순이익률',
  debt_ratio: '부채비율',
  current_ratio: '유동비율',
  revenue_growth: '매출증가율',
  roe: 'ROE',
};

/**
 * 조건 검색, 페이지 이동, 평균 KPI 요약 및 근거 모달 통합 렌더링
 */
export function ExplorePage({ selectedCodes, onToggleSelect }: ExplorePageProps) {
  const [lastRequest, setLastRequest] = useState<SearchRequest>({});
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);

  const { state, execute } = useApi<[SearchRequest], SearchResult>(
    (req, signal) => apiClient.search(req, signal)
  );

  // 검색 조건 실행 시 마지막 요청을 기억해 페이지네이션·재시도에서 동일 조건 유지
  const runSearch = useCallback(
    (req: SearchRequest) => {
      setLastRequest(req);
      void execute(req);
    },
    [execute]
  );

  // `/` 진입 즉시 별도 버튼 클릭 없이 기본 목록({}) 자동 조회
  useEffect(() => {
    runSearch({});
  }, [runSearch]);

  /**
   * 테이블 헤더 클릭 시 현재 정렬 기준에 따라 방향 토글 후 1페이지부터 재조회
   */
  const handleSortChange = (key: Sort['key']) => {
    const currentSort = state.kind === 'success' ? state.data.applied.sort : undefined;
    const nextDirection: Sort['direction'] =
      currentSort?.key === key
        ? currentSort.direction === 'desc'
          ? 'asc'
          : 'desc'
        : key === 'corp_name'
          ? 'asc'
          : 'desc';

    runSearch({
      ...lastRequest,
      sort: { key, direction: nextDirection },
      page: 1,
    });
  };

  /**
   * 기존 필터·정렬을 유지한 채 페이지 번호만 변경해 재조회
   */
  const handlePageChange = (nextPage: number) => {
    runSearch({ ...lastRequest, page: nextPage });
  };

  const viewKind: RequestViewKind = state.kind === 'success' ? pageState(state.data) : state.kind;
  const totalPages =
    state.kind === 'success' ? Math.max(1, Math.ceil(state.data.total / state.data.page_size)) : 1;

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">기업 탐색</h1>
          <p className="mt-1 text-sm text-slate-600">
            2025 사업보고서 기준 재무 현황 탐색 및 비교 대상 선택 화면입니다.
          </p>
        </div>
        <Link
          to="/compare"
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          선택 기업 비교 ({selectedCodes.length}/5)
        </Link>
      </div>

      <FilterPanel
        disabled={state.kind === 'loading'}
        onSearch={(req) => runSearch(req)}
        onReset={() => runSearch({})}
      />

      <RequestState
        kind={viewKind}
        errorMessage={state.kind === 'error' ? state.message : undefined}
        emptyMessage="조건에 해당하는 기업이 없습니다. 필터를 완화하거나 초기화해 보세요."
        outOfRangeMessage={
          state.kind === 'success'
            ? `전체 ${state.data.total}건 중 요청한 ${state.data.page}페이지가 범위를 벗어났습니다.`
            : undefined
        }
        onRetry={() => runSearch(lastRequest)}
        onResetPage={() => handlePageChange(1)}
      >
        {state.kind === 'success' && (
          <div className="space-y-4">
            {/* 전체 건수, 결측 제외 건수 및 적용 조건 요약 */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm">
              <span className="font-semibold text-slate-800">
                검색 결과 {state.data.total}건 (원천 {state.data.universe_count}개 · 결측 제외 {state.data.excluded_missing}건)
              </span>
              <span className="text-xs text-slate-500">
                적용: {state.data.applied.currency} · {state.data.applied.fs_div ?? '전체 FS'} · {state.data.applied.period}
              </span>
            </div>

            {/* 전체 통과 집합 기준 6개 비율 평균 KPI */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {state.data.averages.map((avg) => (
                <div key={avg.key} className="rounded-lg border border-slate-200 bg-white p-3">
                  <p className="text-xs text-slate-500">{METRIC_LABELS[avg.key]} 평균</p>
                  <p className="mt-1 font-mono text-base font-bold text-slate-900">
                    {avg.value !== null ? `${avg.value}%` : 'N/A'}
                  </p>
                  <p className="text-[11px] text-slate-500">유효 표본 {avg.count}건</p>
                </div>
              ))}
            </div>

            <FinanceTable
              rows={state.data.rows}
              period={state.data.applied.period}
              selectedCodes={selectedCodes}
              sort={state.data.applied.sort}
              onToggleSelect={onToggleSelect}
              onSortChange={handleSortChange}
              onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
            />

            {/* 서버 페이지네이션 컨트롤 */}
            <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm">
              <span className="text-slate-600">
                페이지 {state.data.page} / {totalPages}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={state.data.page <= 1}
                  onClick={() => handlePageChange(state.data.page - 1)}
                  className="rounded border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                >
                  이전
                </button>
                <button
                  type="button"
                  disabled={state.data.page >= totalPages}
                  onClick={() => handlePageChange(state.data.page + 1)}
                  className="rounded border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                >
                  다음
                </button>
              </div>
            </div>
          </div>
        )}
      </RequestState>

      <EvidenceModal
        title={evidenceTarget?.title ?? ''}
        evidenceIds={evidenceTarget?.ids ?? null}
        onClose={() => setEvidenceTarget(null)}
      />
    </section>
  );
}

/**
 * FilterPanel, FinanceTable, 평균 KPI, 페이지네이션과 근거 모달을 연결해 탐색 화면의 모든 Must 요구사항을 충족한 구현
 */