// 검색 조건 유지, 페이지 전환, 터미널 프리뷰 및 근거 모달 상태 관리 목적
import { useCallback, useEffect, useState } from 'react';
// 비교 화면 이동, 상세 이동 및 현재 테마 수신 목적
import { Link, useNavigate, useOutletContext } from 'react-router-dom';
// 계약 검증 기반 검색 API, 값 추출, 차트 변환 및 상태 판별 헬퍼 참조 목적
import { apiClient, chartPoints, findValue, pageState } from '../api/client';
// 요청 취소·stale 응답 방어 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 탐색 화면 조합 컴포넌트 참조 목적
import { FilterPanel } from '../components/FilterPanel';
import { FinanceTable } from '../components/FinanceTable';
import { EvidenceModal } from '../components/EvidenceModal';
import { RequestState, type RequestViewKind } from '../components/RequestState';
import type { DesignTheme } from '../components/Layout';
// 정밀 문자열 포맷터 참조 목적
import { formatStatusReason, formatValue } from '../utils/formatters';
// 계약 타입 참조 목적
import type { Key, MetricKey, Period, SearchRequest, SearchResult, SearchRow, Sort } from '../api/types';

/**
 * 시안 A(핀테크 2단), 시안 B(다크 터미널), 시안 C(카드 보드), 시안 D(스튜디오 워크스페이스)를 전환 제공하는 탐색 페이지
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

const QUICK_PROMPTS = [
  '영업이익이 꾸준히 증가한 기업',
  '부채비율이 100% 이하인 기업',
  '영업이익률 10% 이상 기업',
];

/**
 * 시안 B 우측 패널에서 선택 기업의 3기간 매출·영업이익 미니 막대와 6대 지표를 즉시 보여주는 터미널 인스펙터
 */
function TerminalInspector({
  row,
  period,
  onInspectEvidence,
}: {
  row: SearchRow;
  period: Period;
  onInspectEvidence: (title: string, ids: string[]) => void;
}) {
  const revSeries = row.series.find((s) => s.key === 'revenue');
  const bars = revSeries ? chartPoints(revSeries) : [];
  const maxY = Math.max(1, ...bars.map((b) => Math.abs(b.y ?? 0)));

  const items: Array<{ key: Key; label: string }> = [
    { key: 'revenue', label: '매출액' },
    { key: 'operating_income', label: '영업이익' },
    { key: 'operating_margin', label: '영업이익률' },
    { key: 'net_margin', label: '순이익률' },
    { key: 'debt_ratio', label: '부채비율' },
    { key: 'roe', label: 'ROE' },
  ];

  return (
    <aside className="fs-card sticky top-20 space-y-4 p-4">
      <div className="flex items-start justify-between border-b pb-3" style={{ borderColor: 'var(--fs-border)' }}>
        <div>
          <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-[10px] font-bold text-cyan-400">
            QUICK INSPECTOR
          </span>
          <h3 className="mt-1.5 text-base font-bold">{row.company.corp_name}</h3>
          <p className="fs-muted text-xs">
            {row.company.stock_code} · {row.company.fs_div} · {row.company.currency}
          </p>
        </div>
        <Link
          to={`/companies/${row.company.corp_code}`}
          className="fs-btn-primary rounded-md px-2.5 py-1 text-xs font-semibold"
        >
          전체 상세 →
        </Link>
      </div>

      <div className="space-y-2">
        <p className="fs-muted text-[11px] font-semibold uppercase tracking-wider">3기간 매출 추이</p>
        <div className="grid grid-cols-3 gap-2 pt-1">
          {bars.map((b) => {
            const pct = b.y !== null ? Math.max(12, Math.round((Math.abs(b.y) / maxY) * 100)) : 8;
            return (
              <div key={b.period} className="flex flex-col items-center gap-1">
                <div className="fs-subtle flex h-20 w-full items-end rounded p-1">
                  <div
                    className="w-full rounded-sm transition-all"
                    style={{
                      height: `${pct}%`,
                      backgroundColor: b.y !== null ? 'var(--fs-accent)' : 'var(--fs-border)',
                    }}
                  />
                </div>
                <span className="fs-muted text-[10px]">{b.label}</span>
                <span className="fs-num font-mono text-[10px]">{b.original.value ?? 'N/A'}</span>
              </div>
            );
          })}
        </div>
      </div>

      <div className="space-y-2 border-t pt-3" style={{ borderColor: 'var(--fs-border)' }}>
        {items.map((it) => {
          const val = findValue(row.values, it.key, period);
          return (
            <div key={it.key} className="flex items-center justify-between text-xs">
              <span className="fs-muted">{it.label}</span>
              <div className="flex items-center gap-2">
                <span className="fs-num font-mono font-semibold">{formatValue(val)}</span>
                {val && val.evidence_ids.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onInspectEvidence(`${row.company.corp_name} · ${it.label}`, val.evidence_ids)}
                    className="fs-accent-link text-[11px] hover:underline"
                  >
                    근거
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </aside>
  );
}

/**
 * 시안 C 전용 3열 리서치 카드 그리드 뷰
 */
function ResearchCardGrid({
  rows,
  period,
  selectedCodes,
  onToggleSelect,
  onInspectEvidence,
}: {
  rows: SearchRow[];
  period: Period;
  selectedCodes: string[];
  onToggleSelect: (corpCode: string) => void;
  onInspectEvidence: (title: string, ids: string[]) => void;
}) {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
      {rows.map((row) => {
        const checked = selectedCodes.includes(row.company.corp_code);
        const rev = findValue(row.values, 'revenue', period);
        const opm = findValue(row.values, 'operating_margin', period);
        const debt = findValue(row.values, 'debt_ratio', period);
        const roe = findValue(row.values, 'roe', period);
        const revSeries = row.series.find((s) => s.key === 'revenue');
        const bars = revSeries ? chartPoints(revSeries) : [];
        const maxY = Math.max(1, ...bars.map((b) => Math.abs(b.y ?? 0)));

        return (
          <article key={row.company.corp_code} className="fs-card flex flex-col justify-between p-5 transition-transform hover:-translate-y-0.5">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <Link to={`/companies/${row.company.corp_code}`} className="text-base font-bold hover:underline">
                    {row.company.corp_name}
                  </Link>
                  <span className="fs-muted text-xs">{row.company.stock_code}</span>
                </div>
                <span
                  className="mt-1 inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium"
                  style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
                >
                  {row.company.fs_div} · {row.company.currency}
                </span>
              </div>

              <label className="flex items-center gap-1.5 text-xs">
                <input
                  type="checkbox"
                  aria-label={`${row.company.corp_name} 비교 선택`}
                  checked={checked}
                  disabled={!checked && selectedCodes.length >= 5}
                  onChange={() => onToggleSelect(row.company.corp_code)}
                  className="h-4 w-4 rounded accent-zinc-900"
                />
                <span className="fs-muted">비교</span>
              </label>
            </div>

            <div className="my-4 border-y py-3" style={{ borderColor: 'var(--fs-border)' }}>
              <p className="fs-muted text-xs">매출액</p>
              <p className="fs-num mt-0.5 font-mono text-xl font-extrabold tracking-tight">
                {formatValue(rev)}
              </p>
              {formatStatusReason(rev) && (
                <span className="text-[11px] text-amber-600">{formatStatusReason(rev)}</span>
              )}

              <div className="mt-3 flex h-8 items-end gap-1.5">
                {bars.map((b) => {
                  const h = b.y !== null ? Math.max(20, Math.round((Math.abs(b.y) / maxY) * 100)) : 12;
                  return (
                    <div
                      key={b.period}
                      title={`${b.label}: ${b.original.value ?? 'N/A'}`}
                      className="flex-1 rounded-t-sm"
                      style={{
                        height: `${h}%`,
                        backgroundColor: b.y !== null ? 'var(--fs-accent)' : 'var(--fs-border)',
                        opacity: b.period === 'current' ? 1 : 0.45,
                      }}
                    />
                  );
                })}
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2 text-xs">
              <div>
                <p className="fs-muted">영업이익률</p>
                <p className="fs-num font-mono font-semibold">{formatValue(opm)}</p>
              </div>
              <div>
                <p className="fs-muted">부채비율</p>
                <p className="fs-num font-mono font-semibold">{formatValue(debt)}</p>
              </div>
              <div>
                <p className="fs-muted">ROE</p>
                <p className="fs-num font-mono font-semibold">{formatValue(roe)}</p>
              </div>
            </div>

            <div className="mt-4 flex items-center justify-between pt-2">
              {rev && rev.evidence_ids.length > 0 ? (
                <button
                  type="button"
                  onClick={() => onInspectEvidence(`${row.company.corp_name} · 매출액`, rev.evidence_ids)}
                  className="fs-muted text-xs hover:underline"
                >
                  매출 근거 보기
                </button>
              ) : (
                <span />
              )}
              <Link to={`/companies/${row.company.corp_code}`} className="fs-accent-link text-xs font-semibold hover:underline">
                상세 리포트 →
              </Link>
            </div>
          </article>
        );
      })}
    </div>
  );
}

/**
 * 4가지 시안(대시보드/터미널/카드보드/스튜디오)을 실시간 전환해 팀 내 비교를 지원하는 탐색 페이지
 */
export function ExplorePage({ selectedCodes, onToggleSelect }: ExplorePageProps) {
  const outlet = useOutletContext<{ theme?: DesignTheme } | null>();
  const theme: DesignTheme = outlet?.theme ?? 'a';
  const navigate = useNavigate();

  const [lastRequest, setLastRequest] = useState<SearchRequest>({});
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);
  const [previewRow, setPreviewRow] = useState<SearchRow | null>(null);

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

  useEffect(() => {
    if (state.kind === 'success' && state.data.rows.length > 0) {
      setPreviewRow(state.data.rows[0]);
    } else {
      setPreviewRow(null);
    }
  }, [state]);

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
      {/* 상단 타이틀 (시안 D는 스튜디오 영문 아이브로우 + 블루 포인트 제목 강조) */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          {theme === 'd' && (
            <p className="mb-1 text-[11px] font-semibold tracking-widest text-indigo-500">
              — DART FINANCIALS, ORGANIZED
            </p>
          )}
          <h1 className="text-2xl font-extrabold tracking-tight">
            {theme === 'd' ? (
              <>
                기업 <span className="text-indigo-600">탐색</span> 워크스페이스
              </>
            ) : (
              '기업 탐색'
            )}
          </h1>
          <p className="fs-muted mt-1 text-sm">
            2025 사업보고서 원천 재무제표를 조건과 자연어로 탐색하고 비교 대상을 선택하세요.
          </p>
        </div>

        <Link to="/compare" className="fs-btn-primary rounded-lg px-4 py-2 text-sm font-semibold shadow-xs">
          선택 기업 비교 ({selectedCodes.length}/5)
        </Link>
      </div>

      {/* 시안 A: 참고 이미지(01_explore.webp) 스타일 AI 자연어 검색 히어로 배너 */}
      {theme === 'a' && (
        <div
          className="fs-card grid grid-cols-1 gap-4 p-5 lg:grid-cols-[1fr_260px]"
          style={{ background: 'linear-gradient(120deg, #eff6ff 0%, #ffffff 55%, #f5f3ff 100%)' }}
        >
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-blue-600 px-2 py-0.5 text-xs font-bold text-white">AI 자연어 검색</span>
              <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">Beta</span>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => navigate('/agent')}
                className="flex-1 rounded-xl border border-blue-200 bg-white px-4 py-2.5 text-left text-sm text-slate-500 shadow-xs hover:border-blue-400"
              >
                예) 최근 3기간 매출이 증가하고, 영업이익률이 10% 이상인 기업을 찾아줘...
              </button>
              <button
                type="button"
                onClick={() => navigate('/agent')}
                className="fs-btn-primary rounded-xl px-5 py-2.5 text-sm font-semibold"
              >
                Agent로 검색 →
              </button>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="fs-muted font-medium">추천 질문:</span>
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => navigate('/agent')}
                  className="rounded-full border border-slate-200 bg-white px-3 py-1 text-slate-700 hover:border-blue-300 hover:text-blue-700"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>

          <div className="hidden rounded-xl border border-indigo-100 bg-white/80 p-3.5 text-xs lg:block">
            <p className="font-bold text-slate-800">AI 검색으로 이런 게 가능해요</p>
            <ul className="mt-2 space-y-1.5 text-slate-600">
              <li>✓ 자연어로 재무 조건 즉시 필터링</li>
              <li>✓ 조건 해석 결과와 표·차트 동시 확인</li>
              <li>✓ DART 원문 근거 번호까지 교차 검증</li>
            </ul>
          </div>
        </div>
      )}

      {/* 시안 C: 모던 리서치 보드용 빠른 세그먼트 필터 바 */}
      {theme === 'c' && (
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => runSearch({})}
            className="fs-btn-primary rounded-full px-4 py-1.5 text-xs font-semibold"
          >
            전체 기업
          </button>
          <button
            type="button"
            onClick={() => runSearch({ fs_div: 'CFS' })}
            className="fs-input rounded-full px-4 py-1.5 text-xs font-medium hover:opacity-80"
          >
            연결 재무제표 (CFS)
          </button>
          <button
            type="button"
            onClick={() => runSearch({ fs_div: 'OFS' })}
            className="fs-input rounded-full px-4 py-1.5 text-xs font-medium hover:opacity-80"
          >
            별도 재무제표 (OFS)
          </button>
          <button
            type="button"
            onClick={() => runSearch({ filters: [{ key: 'operating_margin', op: 'gte', value: '10' }] })}
            className="fs-input rounded-full px-4 py-1.5 text-xs font-medium hover:opacity-80"
          >
            영업이익률 10% 이상
          </button>
        </div>
      )}

      <div className={theme === 'a' ? 'grid grid-cols-1 gap-6 lg:grid-cols-[290px_1fr] lg:items-start' : 'space-y-6'}>
        <div className={theme === 'a' ? 'lg:sticky lg:top-20' : ''}>
          <FilterPanel
            variant={theme === 'a' ? 'sidebar' : 'horizontal'}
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
                {/* 시안 D 전용 그라데이션 프라이머리 KPI 카드 + 6대 비율 KPI */}
                {theme === 'd' ? (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                      <div
                        className="rounded-2xl p-5 text-white shadow-md"
                        style={{ background: 'linear-gradient(135deg, #4f46e5 0%, #2563eb 100%)' }}
                      >
                        <p className="text-xs font-medium text-indigo-100">검색 결과</p>
                        <p className="fs-num mt-2 font-mono text-3xl font-extrabold">{state.data.total}건</p>
                        <p className="mt-2 text-[11px] text-indigo-100/90">
                          원천 {state.data.universe_count}개 · 결측 제외 {state.data.excluded_missing}건
                        </p>
                      </div>

                      {state.data.averages.slice(0, 3).map((avg, idx) => (
                        <div key={avg.key} className="fs-card p-5">
                          <div className="flex items-center justify-between">
                            <p className="fs-muted text-xs font-medium">{METRIC_LABELS[avg.key]} 평균</p>
                            <span
                              className={`h-2 w-2 rounded-full ${
                                idx === 0 ? 'bg-emerald-500' : idx === 1 ? 'bg-amber-500' : 'bg-indigo-500'
                              }`}
                            />
                          </div>
                          <p className="fs-num mt-2 font-mono text-3xl font-extrabold">
                            {avg.value !== null ? `${avg.value}%` : 'N/A'}
                          </p>
                          <p className="fs-muted mt-2 text-[11px]">유효 표본 {avg.count}건</p>
                        </div>
                      ))}
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                      {state.data.averages.slice(3).map((avg) => (
                        <div key={avg.key} className="fs-card flex items-center justify-between px-4 py-3">
                          <div>
                            <p className="fs-muted text-xs">{METRIC_LABELS[avg.key]} 평균</p>
                            <p className="fs-muted text-[11px]">유효 표본 {avg.count}건</p>
                          </div>
                          <p className="fs-num font-mono text-lg font-bold">
                            {avg.value !== null ? `${avg.value}%` : 'N/A'}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="fs-card flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                      <span className="font-semibold">
                        검색 결과 {state.data.total}건 (원천 {state.data.universe_count}개 · 결측 제외 {state.data.excluded_missing}건)
                      </span>
                      <span className="fs-muted text-xs">
                        적용: {state.data.applied.currency} · {state.data.applied.fs_div ?? '전체 FS'} · {state.data.applied.period}
                      </span>
                    </div>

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
                  </>
                )}

                {/* 시안 D는 LIBRARY 헤더가 붙은 일체형 리스트 카드 */}
                {theme === 'd' && (
                  <div className="fs-card flex items-center justify-between px-5 py-3.5">
                    <div>
                      <p className="text-[10px] font-semibold tracking-widest text-slate-400">LIBRARY</p>
                      <p className="text-sm font-bold">
                        전체 기업 목록 <span className="fs-muted font-normal">({state.data.total})</span>
                      </p>
                    </div>
                    <span className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-600">
                      <span className="h-2 w-2 rounded-full bg-emerald-500" />
                      LIVE DATASET
                    </span>
                  </div>
                )}

                {theme === 'c' ? (
                  <ResearchCardGrid
                    rows={state.data.rows}
                    period={state.data.applied.period}
                    selectedCodes={selectedCodes}
                    onToggleSelect={onToggleSelect}
                    onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                  />
                ) : theme === 'b' ? (
                  <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_320px] xl:items-start">
                    <FinanceTable
                      rows={state.data.rows}
                      period={state.data.applied.period}
                      selectedCodes={selectedCodes}
                      sort={state.data.applied.sort}
                      activePreviewCode={previewRow?.company.corp_code}
                      onToggleSelect={onToggleSelect}
                      onSortChange={handleSortChange}
                      onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                      onPreviewRow={(row) => setPreviewRow(row)}
                    />
                    {previewRow && (
                      <TerminalInspector
                        row={previewRow}
                        period={state.data.applied.period}
                        onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                      />
                    )}
                  </div>
                ) : (
                  <FinanceTable
                    rows={state.data.rows}
                    period={state.data.applied.period}
                    selectedCodes={selectedCodes}
                    sort={state.data.applied.sort}
                    onToggleSelect={onToggleSelect}
                    onSortChange={handleSortChange}
                    onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                  />
                )}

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
 * 4가지 상용 시안(핀테크 대시보드·터미널·카드 보드·스튜디오 워크스페이스)을 실시간 전환하는 탐색 페이지
 */