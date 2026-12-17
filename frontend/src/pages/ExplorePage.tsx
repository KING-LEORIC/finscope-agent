// 검색 조건 유지, 페이지 전환, 표시 단위 전환, 복사·다운로드 및 근거 모달 상태 관리 목적
import { useCallback, useEffect, useState } from 'react';
// 비교 화면 이동, Agent 직행 이동 및 현재 테마 수신 목적
import { Link, useNavigate, useOutletContext } from 'react-router-dom';
// 계약 검증 기반 검색 API 및 상태 판별·값 탐색 헬퍼 참조 목적
import { apiClient, chartPoints, findValue, pageState } from '../api/client';
// 요청 취소·stale 응답 방어 및 직전 데이터 유지 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 탐색 화면 조합 컴포넌트 참조 목적
import { FilterPanel } from '../components/FilterPanel';
import { FinanceTable } from '../components/FinanceTable';
import { EvidenceModal } from '../components/EvidenceModal';
import { RequestState, type RequestViewKind } from '../components/RequestState';
import type { DesignTheme } from '../components/Layout';
import { type DisplayScale, SCALE_OPTIONS, formatPeriodLabel, formatValue, getSavedDisplayScale, saveDisplayScale } from '../utils/formatters';
import {
  copyTextToClipboard,
  getTodayTag,
  triggerCsvDownload,
  triggerMarkdownDownload,
} from '../utils/exportHelpers';
// 계약 타입 참조 목적
import type { MetricKey, SearchRequest, SearchResult, SearchRow, Sort } from '../api/types';

/**
 * 시안 A~E의 AI 질문 입력 시 즉시 AI Agent 화면(/agent)으로 넘어가 새 채팅으로 질의를 실행하는 기업 탐색 페이지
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
  '영업이익률 10% 이상 기업 찾아줘',
  '부채비율이 100% 이하인 기업',
  '삼성전자 수익성 분석해줘',
];

/**
 * 3기간 매출 시계열을 텍스트 추세 표기로 변환
 */
function formatExploreRevenueTrend(row: SearchRow): string {
  const revSeries = row.series.find((s) => s.key === 'revenue');
  if (!revSeries) return '-';
  const valid = chartPoints(revSeries)
    .map((pt) => pt.y)
    .filter((v): v is number => v !== null);
  if (valid.length < 2) return 'N/A';
  const first = valid[0];
  const last = valid[valid.length - 1];
  if (last > first) return '상승 ↗';
  if (last < first) return '하락 ↘';
  return '보합 →';
}

/**
 * 현재 탐색 표를 마크다운 문자열로 직렬화
 */
function formatExploreMarkdown(data: SearchResult, scale: DisplayScale): string {
  const p = data.applied.period;
  const parts: string[] = [
    `# 기업 탐색 결과 (${formatPeriodLabel(p)} · 페이지 ${data.page})`,
    `- 전체 ${data.total}건 중 현재 페이지 ${data.rows.length}건 (기준: ${data.applied.currency} · ${data.applied.fs_div ?? '전체 FS'})`,
    '',
    '| 기업명 | 종목코드 | 기준 | 매출액 | 영업이익 | 영업이익률 | 부채비율 | ROE | 매출 추이 |',
    '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | :---: |',
    ...data.rows.map((row) => {
      const rev = formatValue(findValue(row.values, 'revenue', p), scale);
      const op = formatValue(findValue(row.values, 'operating_income', p), scale);
      const opm = formatValue(findValue(row.values, 'operating_margin', p), scale);
      const debt = formatValue(findValue(row.values, 'debt_ratio', p), scale);
      const roe = formatValue(findValue(row.values, 'roe', p), scale);
      return `| ${row.company.corp_name} | ${row.company.stock_code} | ${row.company.fs_div}/${row.company.currency} | ${rev} | ${op} | ${opm} | ${debt} | ${roe} | ${formatExploreRevenueTrend(row)} |`;
    }),
  ];
  return parts.join('\n');
}

/**
 * 현재 탐색 표를 CSV 2차원 배열로 직렬화
 */
function formatExploreCsvRows(data: SearchResult, scale: DisplayScale): string[][] {
  const p = data.applied.period;
  const periodLabel = formatPeriodLabel(p);
  const rows: string[][] = [
    ['기업명', '종목코드', '기준', '기간', '매출액', '영업이익', '영업이익률', '부채비율', 'ROE', '매출 추이'],
  ];
  for (const row of data.rows) {
    rows.push([
      row.company.corp_name,
      row.company.stock_code,
      `${row.company.fs_div}/${row.company.currency}`,
      periodLabel,
      formatValue(findValue(row.values, 'revenue', p), scale),
      formatValue(findValue(row.values, 'operating_income', p), scale),
      formatValue(findValue(row.values, 'operating_margin', p), scale),
      formatValue(findValue(row.values, 'debt_ratio', p), scale),
      formatValue(findValue(row.values, 'roe', p), scale),
      formatExploreRevenueTrend(row),
    ]);
  }
  return rows;
}

/**
 * 시안 B 전용: 탐색 테이블 오른쪽에 고정되어 질문을 입력하면 즉시 /agent로 연결해 주는 코파일럿 패널
 */
function CopilotSidePanel({
  selectedCodes,
  question,
  setQuestion,
  onAskAgent,
}: {
  selectedCodes: string[];
  question: string;
  setQuestion: (q: string) => void;
  onAskAgent: (q: string) => void;
}) {
  return (
    <aside className="fs-card sticky top-20 flex flex-col gap-4 p-4">
      <div className="border-b pb-3" style={{ borderColor: 'var(--fs-border)' }}>
        <div className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-indigo-500" />
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">FinSight Copilot</span>
        </div>
        <h2 className="mt-1 text-base font-bold">AI 재무 어시스턴트</h2>
      </div>

      <p className="fs-muted text-xs">
        {selectedCodes.length > 0
          ? `선택된 ${selectedCodes.length}개 기업(${selectedCodes.join(', ')}) 문맥을 들고 AI Agent로 이동합니다.`
          : '질문을 입력하거나 추천 질문을 누르면 즉시 AI Agent 화면에서 분석을 시작합니다.'}
      </p>

      <div className="flex flex-wrap gap-1.5">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => onAskAgent(q)}
            className="rounded-full border border-indigo-200 bg-indigo-50/70 px-2.5 py-1 text-left text-[11px] font-medium text-indigo-700 hover:bg-indigo-100"
          >
            {q}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          onAskAgent(question);
        }}
        className="space-y-2"
      >
        <textarea
          rows={3}
          maxLength={1000}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="예: 삼성전자 수익성 분석해줘"
          className="fs-input w-full rounded-lg p-2.5 text-xs"
        />
        <button
          type="submit"
          disabled={!question.trim()}
          className="fs-btn-primary w-full rounded-lg py-2 text-xs font-semibold disabled:opacity-50"
        >
          AI Agent에서 물어보기 →
        </button>
      </form>
    </aside>
  );
}

/**
 * 시안 A~E 전환, [원문|만|억|조] 표시 단위 전환, 복사·다운로드 및 AI Agent 직행 연결을 지원하는 기업 탐색 페이지
 */
export function ExplorePage({ selectedCodes, onToggleSelect }: ExplorePageProps) {
  const outlet = useOutletContext<{ theme?: DesignTheme } | null>();
  const theme: DesignTheme = outlet?.theme ?? 'a';
  const isStudioTheme = theme === 'e';
  const navigate = useNavigate();

  const [lastRequest, setLastRequest] = useState<SearchRequest>({});
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);
  const [agentInput, setAgentInput] = useState('');
  const [displayScale, setDisplayScale] = useState<DisplayScale>(() => getSavedDisplayScale());
  const [copied, setCopied] = useState(false);
  const [downloadMenuOpen, setDownloadMenuOpen] = useState(false);

  const { state, lastData, execute } = useApi<[SearchRequest], SearchResult>(
    (req, signal) => apiClient.search(req, signal)
  );

  const runSearch = useCallback(
    (req: SearchRequest) => {
      setLastRequest(req);
      setDownloadMenuOpen(false);
      void execute(req);
    },
    [execute]
  );

  useEffect(() => {
    runSearch({});
  }, [runSearch]);

  /**
   * 탐색 화면에서 AI 질문을 입력·클릭하면 즉시 /agent 화면으로 이동해 새 채팅으로 자동 질의 실행
   */
  const goToAgentWithQuestion = (rawQuestion: string) => {
    const trimmed = rawQuestion.trim();
    if (!trimmed) return;
    navigate('/agent', { state: { pendingQuestion: trimmed } });
  };

  const handleSortChange = (key: Sort['key']) => {
    const activeData = state.kind === 'success' ? state.data : lastData;
    const currentSort = activeData?.applied.sort;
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

  const displayData: SearchResult | null =
    state.kind === 'success' ? state.data : state.kind === 'loading' ? lastData : null;
  const isRefreshing = state.kind === 'loading' && lastData !== null;
  const viewKind: RequestViewKind = displayData ? pageState(displayData) : state.kind;
  const totalPages = displayData ? Math.max(1, Math.ceil(displayData.total / displayData.page_size)) : 1;
  // 백엔드가 medians를 제공하면 극단값 왜곡을 피하기 위해 중앙값을 주 수치로, 기존 averages를 보조 수치로 함께 표시
  const hasMedians = Boolean(displayData?.medians?.length);
  const summaryStats = displayData ? (hasMedians ? displayData.medians! : displayData.averages) : [];
  const summarySuffix = hasMedians ? '중앙값' : '평균';
  const avgByKey = new Map((displayData?.averages ?? []).map((a) => [a.key, a.value]));
  const formatAvgSubtext = (key: MetricKey) => {
    const val = avgByKey.get(key) ?? null;
    return val !== null ? `${val}%` : 'N/A';
  };

  const handleCopyTable = async () => {
    if (!displayData || displayData.rows.length === 0) return;
    const ok = await copyTextToClipboard(formatExploreMarkdown(displayData, displayScale));
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    }
  };

  const handleDownloadMarkdown = () => {
    if (!displayData || displayData.rows.length === 0) return;
    triggerMarkdownDownload(
      formatExploreMarkdown(displayData, displayScale),
      `finsight_explore_${getTodayTag()}_p${displayData.page}.md`
    );
    setDownloadMenuOpen(false);
  };

  const handleDownloadCsv = () => {
    if (!displayData || displayData.rows.length === 0) return;
    triggerCsvDownload(
      formatExploreCsvRows(displayData, displayScale),
      `finsight_explore_${getTodayTag()}_p${displayData.page}.csv`
    );
    setDownloadMenuOpen(false);
  };

  const scaleToggle = (
    <div
      role="group"
      aria-label="금액 표시 단위 선택"
      className="flex items-center rounded-full border p-0.5"
      style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
    >
      {SCALE_OPTIONS.map((opt) => (
        <button
          key={opt.id}
          type="button"
          onClick={() => { setDisplayScale(opt.id); saveDisplayScale(opt.id); }}
          className={`rounded-full px-2.5 py-0.5 text-xs font-medium transition-all ${
            displayScale === opt.id ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
          }`}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          {isStudioTheme && (
            <p className="mb-1 text-[11px] font-semibold tracking-widest text-indigo-500">
              — AI-POWERED DART WORKSPACE
            </p>
          )}
          <h1 className="text-2xl font-extrabold tracking-tight">
            {isStudioTheme ? (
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

        <div className="flex flex-wrap items-center gap-2">
          {displayData && displayData.rows.length > 0 && (
            <>
              <button
                type="button"
                aria-label="검색 결과 복사"
                title="현재 페이지 검색 결과 복사"
                onClick={() => void handleCopyTable()}
                className="fs-input inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium hover:opacity-80"
              >
                <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.8">
                  {copied ? (
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  ) : (
                    <>
                      <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                    </>
                  )}
                </svg>
                <span>{copied ? '복사됨' : '복사'}</span>
              </button>

              <div className="relative">
                <button
                  type="button"
                  aria-label="검색 결과 다운로드"
                  title="검색 결과 다운로드 (.md / .csv)"
                  onClick={() => setDownloadMenuOpen((prev) => !prev)}
                  className="fs-input inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium hover:opacity-80"
                >
                  <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
                    />
                  </svg>
                  <span>다운로드</span>
                </button>
                {downloadMenuOpen && (
                  <div
                    className="absolute right-0 top-full z-30 mt-1.5 flex w-40 flex-col rounded-xl border p-1 shadow-lg"
                    style={{ backgroundColor: 'var(--fs-bg-card)', borderColor: 'var(--fs-border)' }}
                  >
                    <button
                      type="button"
                      onClick={handleDownloadMarkdown}
                      className="rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors hover:bg-slate-100/80"
                    >
                      마크다운 (.md)
                    </button>
                    <button
                      type="button"
                      onClick={handleDownloadCsv}
                      className="rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors hover:bg-slate-100/80"
                    >
                      엑셀 표 (.csv)
                    </button>
                  </div>
                )}
              </div>
            </>
          )}
          {scaleToggle}
        </div>
      </div>

      {/* 시안 A (고정): 참고 이미지 스타일 AI 자연어 검색 히어로 배너 */}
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
                  onClick={() => goToAgentWithQuestion(q)}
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

      {/* 시안 C: 중앙 압도적 AI 커맨드 허브 (질문 시 즉시 /agent로 이동) */}
      {theme === 'c' && (
        <div
          className="fs-card space-y-4 border-indigo-200 p-6"
          style={{ background: 'linear-gradient(135deg, #ffffff 0%, #eef2ff 55%, #eff6ff 100%)' }}
        >
          <div className="flex items-center gap-2">
            <span className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-bold text-white">AI COMMAND HUB</span>
            <span className="text-sm font-bold text-slate-900">자연어 한 줄로 AI Agent 즉시 실행</span>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              goToAgentWithQuestion(agentInput);
            }}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <input
              type="text"
              maxLength={1000}
              value={agentInput}
              onChange={(e) => setAgentInput(e.target.value)}
              placeholder="무엇이든 물어보세요 (예: 삼성전자 수익성 분석해줘)"
              className="fs-input flex-1 rounded-xl px-4 py-3 text-sm shadow-xs"
            />
            <button
              type="submit"
              disabled={!agentInput.trim()}
              className="fs-btn-primary rounded-xl px-6 py-3 text-sm font-bold shadow-sm disabled:opacity-50"
            >
              AI Agent에서 실행 →
            </button>
          </form>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="fs-muted font-medium">빠른 질문:</span>
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => goToAgentWithQuestion(q)}
                className="rounded-full border border-indigo-200 bg-white px-3 py-1 font-medium text-indigo-700 hover:bg-indigo-50"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* 시안 D/E: 스튜디오 스타일 유지 + AI Agent 직행 커맨드 바 */}
      {isStudioTheme && (
        <div className="fs-card space-y-3 border-indigo-200 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-indigo-600 px-2 py-0.5 text-[11px] font-bold text-white">STUDIO AI</span>
              <span className="text-xs font-semibold text-slate-700">
                질문을 입력하면 AI Agent 화면으로 바로 연결되어 분석을 시작합니다
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => goToAgentWithQuestion(q)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-slate-700 hover:border-indigo-300 hover:text-indigo-700"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              goToAgentWithQuestion(agentInput);
            }}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <input
              type="text"
              maxLength={1000}
              value={agentInput}
              onChange={(e) => setAgentInput(e.target.value)}
              placeholder="AI Agent에게 조건 검색·비교·수익성 분석을 바로 요청하세요..."
              className="fs-input flex-1 rounded-lg px-3.5 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={!agentInput.trim()}
              className="fs-btn-primary rounded-lg px-5 py-2 text-sm font-semibold disabled:opacity-50"
            >
              AI Agent로 이동 →
            </button>
          </form>
        </div>
      )}

      <div
        className={
          theme === 'a'
            ? 'grid grid-cols-1 gap-6 lg:grid-cols-[290px_1fr] lg:items-start'
            : theme === 'b'
              ? 'grid grid-cols-1 gap-6 xl:grid-cols-[1fr_360px] xl:items-start'
              : 'space-y-6'
        }
      >
        {theme === 'a' && (
          <div className="lg:sticky lg:top-20">
            <FilterPanel
              variant="sidebar"
              disabled={state.kind === 'loading'}
              onSearch={(req) => runSearch(req)}
              onReset={() => runSearch({})}
            />
          </div>
        )}

        <div className="min-w-0 space-y-4">
          {theme !== 'a' && (
            <FilterPanel
              variant="horizontal"
              disabled={state.kind === 'loading'}
              onSearch={(req) => runSearch(req)}
              onReset={() => runSearch({})}
            />
          )}

          <RequestState
            kind={viewKind}
            errorMessage={state.kind === 'error' ? state.message : undefined}
            emptyMessage="조건에 해당하는 기업이 없습니다. 필터를 완화하거나 초기화해 보세요."
            outOfRangeMessage={
              displayData
                ? `전체 ${displayData.total}건 중 요청한 ${displayData.page}페이지가 범위를 벗어났습니다.`
                : undefined
            }
            onRetry={() => runSearch(lastRequest)}
            onResetPage={() => handlePageChange(1)}
          >
            {displayData && (
              <div className="space-y-4">
                {isStudioTheme ? (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                      <div
                        className="rounded-2xl p-5 text-white shadow-md"
                        style={{ background: 'linear-gradient(135deg, #4f46e5 0%, #2563eb 100%)' }}
                      >
                        <p className="text-xs font-medium text-indigo-100">검색 결과</p>
                        <p className="fs-num mt-2 font-mono text-3xl font-extrabold">{displayData.total}건</p>
                        <p className="mt-2 text-[11px] text-indigo-100/90">
                          원천 {displayData.universe_count}개 · 결측 제외 {displayData.excluded_missing}건
                        </p>
                      </div>

                      {summaryStats.slice(0, 3).map((stat, idx) => (
                        <div key={stat.key} className="fs-card p-5">
                          <div className="flex items-center justify-between">
                            <p className="fs-muted text-xs font-medium">
                              {METRIC_LABELS[stat.key]} {summarySuffix}
                            </p>
                            <span
                              className={`h-2 w-2 rounded-full ${
                                idx === 0 ? 'bg-emerald-500' : idx === 1 ? 'bg-amber-500' : 'bg-indigo-500'
                              }`}
                            />
                          </div>
                          <p className="fs-num mt-2 font-mono text-3xl font-extrabold">
                            {stat.value !== null ? `${stat.value}%` : 'N/A'}
                          </p>
                          <p className="fs-muted mt-2 text-[11px]">
                            유효 표본 {stat.count}건{hasMedians ? ` · 평균 ${formatAvgSubtext(stat.key)}` : ''}
                          </p>
                        </div>
                      ))}
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                      {summaryStats.slice(3).map((stat) => (
                        <div key={stat.key} className="fs-card flex items-center justify-between px-4 py-3">
                          <div>
                            <p className="fs-muted text-xs">
                              {METRIC_LABELS[stat.key]} {summarySuffix}
                            </p>
                            <p className="fs-muted text-[11px]">
                              유효 표본 {stat.count}건{hasMedians ? ` · 평균 ${formatAvgSubtext(stat.key)}` : ''}
                            </p>
                          </div>
                          <p className="fs-num font-mono text-lg font-bold">
                            {stat.value !== null ? `${stat.value}%` : 'N/A'}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="fs-card flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                      <span className="font-semibold">
                        검색 결과 {displayData.total}건 (원천 {displayData.universe_count}개 · 결측 제외 {displayData.excluded_missing}건)
                      </span>
                      <span className="fs-muted text-xs">
                        적용: {displayData.applied.currency} · {displayData.applied.fs_div ?? '전체 FS'} · {displayData.applied.period}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
                      {summaryStats.map((stat) => (
                        <div key={stat.key} className="fs-card p-3.5">
                          <p className="fs-muted text-xs">
                            {METRIC_LABELS[stat.key]} {summarySuffix}
                          </p>
                          <p className="fs-num mt-1 font-mono text-base font-bold">
                            {stat.value !== null ? `${stat.value}%` : 'N/A'}
                          </p>
                          <p className="fs-muted text-[11px]">유효 표본 {stat.count}건</p>
                          {hasMedians && (
                            <p className="fs-muted text-[11px]">평균 {formatAvgSubtext(stat.key)}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  </>
                )}

                {isStudioTheme && (
                  <div className="fs-card flex items-center justify-between px-5 py-3.5">
                    <div>
                      <p className="text-[10px] font-semibold tracking-widest text-slate-400">LIBRARY</p>
                      <p className="text-sm font-bold">
                        전체 기업 목록 <span className="fs-muted font-normal">({displayData.total})</span>
                      </p>
                    </div>
                    <span className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-600">
                      <span className="h-2 w-2 rounded-full bg-emerald-500" />
                      {isRefreshing ? '조회 중...' : 'DART · KRX 검증 스냅샷'}
                    </span>
                  </div>
                )}

                <div className={`relative transition-opacity ${isRefreshing ? 'opacity-60' : 'opacity-100'}`}>
                  {isRefreshing && !isStudioTheme && (
                    <div className="mb-2 flex justify-end">
                      <span className="rounded-full bg-indigo-50 px-3 py-0.5 text-xs font-medium text-indigo-700">
                        목록 업데이트 중...
                      </span>
                    </div>
                  )}
                  <FinanceTable
                    rows={displayData.rows}
                    period={displayData.applied.period}
                    selectedCodes={selectedCodes}
                    sort={displayData.applied.sort}
                    scale={displayScale}
                    onToggleSelect={onToggleSelect}
                    onSortChange={handleSortChange}
                    onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                  />
                </div>

                <div className="fs-card flex items-center justify-between px-4 py-2.5 text-sm">
                  <span className="fs-muted">
                    페이지 {displayData.page} / {totalPages}
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={displayData.page <= 1 || isRefreshing}
                      onClick={() => handlePageChange(displayData.page - 1)}
                      className="fs-input rounded-md px-3 py-1 text-xs font-medium hover:opacity-80 disabled:opacity-40"
                    >
                      이전
                    </button>
                    <button
                      type="button"
                      disabled={displayData.page >= totalPages || isRefreshing}
                      onClick={() => handlePageChange(displayData.page + 1)}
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

        {theme === 'b' && (
          <CopilotSidePanel
            selectedCodes={selectedCodes}
            question={agentInput}
            setQuestion={setAgentInput}
            onAskAgent={goToAgentWithQuestion}
          />
        )}
      </div>

      {selectedCodes.length > 0 && (
        <div className="pointer-events-none fixed inset-x-0 bottom-5 z-40 flex justify-center px-4">
          <div className="fs-card pointer-events-auto flex flex-wrap items-center gap-3 px-4 py-2.5 shadow-xl">
            <span className="text-sm font-semibold">
              선택 기업 <span className="fs-accent-link">{selectedCodes.length}/5</span>
            </span>
            <span className="fs-muted hidden text-xs sm:inline">
              {selectedCodes.length < 2
                ? '비교하려면 1개 더 선택하세요'
                : '바로 비교 화면으로 이동할 수 있습니다'}
            </span>
            <Link
              to="/compare"
              className="fs-btn-primary rounded-lg px-4 py-1.5 text-xs font-semibold shadow-xs"
            >
              선택 기업 비교하기 ({selectedCodes.length}/5) →
            </Link>
          </div>
        </div>
      )}

      <EvidenceModal
        title={evidenceTarget?.title ?? ''}
        evidenceIds={evidenceTarget?.ids ?? null}
        onClose={() => setEvidenceTarget(null)}
      />
    </section>
  );
}

/**
 * 시안 E까지 확장된 스튜디오 UI와 일원화된 Agent 직행 연결을 제공하는 기업 탐색 페이지
 */