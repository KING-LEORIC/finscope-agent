// 검색 조건 유지, 페이지 전환 및 근거 모달 상태 관리 목적
import { useCallback, useEffect, useState } from 'react';
// 비교 화면 및 AI Agent 이동 링크 제공 목적
import { Link, useOutletContext } from 'react-router-dom';
// 계약 검증 기반 검색 API 및 상태 판별 헬퍼 참조 목적
import { apiClient, pageState } from '../api/client';
// 요청 취소·stale 응답 방어 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 탐색 화면 조합 컴포넌트 참조 목적
import { FilterPanel } from '../components/FilterPanel';
import { FinanceTable } from '../components/FinanceTable';
import { EvidenceModal } from '../components/EvidenceModal';
import { RequestState, type RequestViewKind } from '../components/RequestState';
import type { DesignTheme } from '../components/Layout';
// 평균 KPI 라벨·단위 매핑용 상수 참조 목적
import type { MetricKey, SearchRequest, SearchResult, Sort } from '../api/types';

/**
 * 시안 A/C(좌측 사이드 필터 2단)와 시안 B(상단 터미널 1단) 레이아웃을 실시간 전환해 비교할 수 있는 기업 탐색 페이지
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
 * 초기 자동 조회, 상단 KPI 요약 카드, AI Agent 안내 배너 및 시안별 1단/2단 레이아웃 렌더링
 */
export function ExplorePage({ selectedCodes, onToggleSelect }: ExplorePageProps) {
  // Layout Outlet context가 없는 단위 테스트 환경에서는 기본값 'a' 사용
  const outlet = useOutletContext<{ theme?: DesignTheme } | null>();
  const theme: DesignTheme = outlet?.theme ?? 'a';
  const useSidebarLayout = theme === 'a' || theme === 'c';

  const [lastRequest, setLastRequest] = useState<SearchRequest>({});
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);

  const { state, execute } = useApi<[SearchRequest], SearchResult>(
    (req, signal) => apiClient.search(req, signal)
  );

  const runSearch = useCallback(
    (req: SearchRequest) => {
      setLastRequest(req);
      void execute(req);
    },
    [execute]
  );

  useEffect(() => {
    runSearch({});
  }, [runSearch]);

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

  const handlePageChange = (nextPage: number) => {
    runSearch({ ...lastRequest, page: nextPage });
  };

  const viewKind: RequestViewKind = state.kind === 'success' ? pageState(state.data) : state.kind;
  const totalPages =
    state.kind === 'success' ? Math.max(1, Math.ceil(state.data.total / state.data.page_size)) : 1;

  return (
    <section className="space-y-6">
      {/* 상단 타이틀 및 선택 기업 비교 버튼 */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">기업 탐색</h1>
          <p className="fs-muted mt-1 text-sm">
            2025 사업보고서 원천 재무제표를 조건과 자연어로 탐색하고 비교 대상을 선택하세요.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/compare"
            className="fs-btn-primary rounded-lg px-4 py-2 text-sm font-semibold shadow-xs"
          >
            선택 기업 비교 ({selectedCodes.length}/5)
          </Link>
        </div>
      </div>

      {/* 참고 이미지(01_explore.webp) 스타일의 AI 자연어 검색 유도 배너 */}
      <div
        className="fs-card flex flex-wrap items-center justify-between gap-4 p-4"
        style={{ background: theme === 'a' ? 'linear-gradient(90deg, #eff6ff 0%, #f5f3ff 100%)' : undefined }}
      >
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span
              className="rounded-md px-2 py-0.5 text-xs font-bold"
              style={{ backgroundColor: 'var(--fs-accent-soft)', color: 'var(--fs-accent-text)' }}
            >
              AI 자연어 탐색
            </span>
            <span className="text-sm font-semibold">
              “영업이익률 10% 이상이면서 최근 3기간 매출이 증가한 기업 찾아줘”
            </span>
          </div>
          <p className="fs-muted text-xs">
            복잡한 조건 조합이나 비교·요약 설명이 필요하다면 AI Agent에서 자연어로 바로 실행할 수 있습니다.
          </p>
        </div>
        <Link
          to="/agent"
          className="fs-btn-primary rounded-lg px-4 py-2 text-xs font-semibold"
        >
          자연어로 물어보기 →
        </Link>
      </div>

      {/* 시안 A/C는 좌측 사이드바 2단 배치, 시안 B는 상단 전체 폭 1단 배치 */}
      <div className={useSidebarLayout ? 'grid grid-cols-1 gap-6 lg:grid-cols-[290px_1fr] lg:items-start' : 'space-y-6'}>
        <div className={useSidebarLayout ? 'lg:sticky lg:top-20' : ''}>
          <FilterPanel
            variant={useSidebarLayout ? 'sidebar' : 'horizontal'}
            disabled={state.kind === 'loading'}
            onSearch={(req) => runSearch(req)}
            onReset={() => runSearch({})}
          />
        </div>

        <div className="min-w-0 space-y-4">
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
                <div className="fs-card flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                  <span className="font-semibold">
                    검색 결과 {state.data.total}건 (원천 {state.data.universe_count}개 · 결측 제외 {state.data.excluded_missing}건)
                  </span>
                  <span className="fs-muted text-xs">
                    적용: {state.data.applied.currency} · {state.data.applied.fs_div ?? '전체 FS'} · {state.data.applied.period}
                  </span>
                </div>

                {/* 전체 통과 집합 기준 6개 비율 평균 KPI */}
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
                  {state.data.averages.map((avg) => (
                    <div key={avg.key} className="fs-card p-3.5">
                      <p className="fs-muted text-xs">{METRIC_LABELS[avg.key]} 평균</p>
                      <p className="fs-num mt-1 font-mono text-base font-bold">
                        {avg.value !== null ? `${avg.value}%` : 'N/A'}
                      </p>
                      <p className="fs-muted text-[11px]">유효 표본 {avg.count}건</p>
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

                <div className="fs-card flex items-center justify-between px-4 py-2.5 text-sm">
                  <span className="fs-muted">
                    페이지 {state.data.page} / {totalPages}
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={state.data.page <= 1}
                      onClick={() => handlePageChange(state.data.page - 1)}
                      className="fs-input rounded-md px-3 py-1 text-xs font-medium hover:opacity-80 disabled:opacity-40"
                    >
                      이전
                    </button>
                    <button
                      type="button"
                      disabled={state.data.page >= totalPages}
                      onClick={() => handlePageChange(state.data.page + 1)}
                      className="fs-input rounded-md px-3 py-1 text-xs font-medium hover:opacity-80 disabled:opacity-40"
                    >
                      다음
                    </button>
                  </div>
                </div>
              </div>
            )}
          </RequestState>
        </div>
      </div>

      <EvidenceModal
        title={evidenceTarget?.title ?? ''}
        evidenceIds={evidenceTarget?.ids ?? null}
        onClose={() => setEvidenceTarget(null)}
      />
    </section>
  );
}

/**
 * 단일 코드베이스 위에서 시안별 1단/2단 배치와 카드 토큰을 전환해 팀 내 디자인 비교를 지원하는 탐색 페이지
 */