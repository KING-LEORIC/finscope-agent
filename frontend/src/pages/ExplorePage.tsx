// 검색 조건 유지, 페이지 전환, 표시 단위 전환 및 근거 모달 상태 관리 목적
import { useCallback, useEffect, useState } from 'react';
// 비교 화면 이동, Agent 이동 및 현재 테마 수신 목적
import { Link, useNavigate, useOutletContext } from 'react-router-dom';
// 계약 검증 기반 검색·Agent API, 패널 판별 및 상태 판별 헬퍼 참조 목적
import { agentPanels, apiClient, pageState } from '../api/client';
// 요청 취소·stale 응답 방어 및 직전 데이터 유지 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 탐색 화면 조합 컴포넌트 참조 목적
import { FilterPanel } from '../components/FilterPanel';
import { FinanceTable } from '../components/FinanceTable';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { EvidenceModal } from '../components/EvidenceModal';
import { RequestState, type RequestViewKind } from '../components/RequestState';
import type { DesignTheme } from '../components/Layout';
import type { DisplayScale } from '../utils/formatters';
// 계약 타입 참조 목적
import type { AgentRequest, AgentResponse, MetricKey, SearchRequest, SearchResult, Sort } from '../api/types';

/**
 * 시안 A(고정)와 AI Agent 특화 시안 B/C/D, [원문|만|억|조] 표시 단위 전환 및 무깜빡임 재조회를 제공하는 탐색 페이지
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

const SCALE_OPTIONS: Array<{ id: DisplayScale; label: string }> = [
  { id: 'base', label: '원문' },
  { id: 'man', label: '만' },
  { id: 'eok', label: '억' },
  { id: 'jo', label: '조' },
];

/**
 * 시안 B/C/D에서 페이지 이동 없이 바로 실행되는 인라인 AI Agent 응답 카드
 */
function InlineAgentResult({
  response,
  onInspectEvidence,
  onOpenFullAgent,
}: {
  response: AgentResponse;
  onInspectEvidence: (title: string, ids: string[]) => void;
  onOpenFullAgent: () => void;
}) {
  const panels = agentPanels(response);

  return (
    <div className="fs-card space-y-3 border-indigo-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="rounded-md bg-indigo-600 px-2 py-0.5 text-[11px] font-bold text-white">AI 응답</span>
          <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
            {response.intent} · {response.status}
          </span>
        </div>
        <button
          type="button"
          onClick={onOpenFullAgent}
          className="fs-accent-link text-xs font-semibold hover:underline"
        >
          전체 대화창에서 계속 →
        </button>
      </div>

      <p className="text-sm text-slate-800">{response.message}</p>

      {panels.includes('search') && response.search && (
        <p className="fs-muted text-xs">
          검색 매칭 {response.search.total}건 중 상위 {response.search.rows.length}건 확인됨
        </p>
      )}

      {panels.includes('analysis') && response.analysis && (
        <AnalysisPanel analysis={response.analysis} onInspectEvidence={onInspectEvidence} />
      )}
    </div>
  );
}

/**
 * 시안 B 전용: 탐색 테이블 오른쪽에 고정되어 실시간 질의를 처리하는 AI 코파일럿 사이드 패널
 */
function CopilotSidePanel({
  selectedCodes,
  question,
  setQuestion,
  loading,
  error,
  response,
  onSubmit,
  onInspectEvidence,
  onOpenFullAgent,
}: {
  selectedCodes: string[];
  question: string;
  setQuestion: (q: string) => void;
  loading: boolean;
  error?: string;
  response?: AgentResponse;
  onSubmit: (q: string) => void;
  onInspectEvidence: (title: string, ids: string[]) => void;
  onOpenFullAgent: () => void;
}) {
  return (
    <aside className="fs-card sticky top-20 flex flex-col gap-4 p-4">
      <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--fs-border)' }}>
        <div>
          <div className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-indigo-500" />
            <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">FinSight Copilot</span>
          </div>
          <h2 className="mt-1 text-base font-bold">AI 재무 어시스턴트</h2>
        </div>
        <button
          type="button"
          onClick={onOpenFullAgent}
          className="fs-accent-link text-xs font-semibold hover:underline"
        >
          확대 →
        </button>
      </div>

      <p className="fs-muted text-xs">
        {selectedCodes.length > 0
          ? `선택된 ${selectedCodes.length}개 기업(${selectedCodes.join(', ')}) 문맥으로 질문할 수 있습니다.`
          : '표에서 기업을 체크하거나 자연어로 바로 조건 검색·비교·분석을 실행하세요.'}
      </p>

      <div className="flex flex-wrap gap-1.5">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={loading}
            onClick={() => onSubmit(q)}
            className="rounded-full border border-indigo-200 bg-indigo-50/70 px-2.5 py-1 text-left text-[11px] font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit(question);
        }}
        className="space-y-2"
      >
        <textarea
          rows={3}
          maxLength={1000}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="예: 영업이익률 10% 이상 기업 찾아줘"
          className="fs-input w-full rounded-lg p-2.5 text-xs"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="fs-btn-primary w-full rounded-lg py-2 text-xs font-semibold disabled:opacity-50"
        >
          {loading ? 'AI 분석 실행 중...' : 'Copilot에게 물어보기'}
        </button>
      </form>

      {error && (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {error}
        </div>
      )}

      {response && (
        <InlineAgentResult
          response={response}
          onInspectEvidence={onInspectEvidence}
          onOpenFullAgent={onOpenFullAgent}
        />
      )}
    </aside>
  );
}

/**
 * 시안 A~D 전환, [원문|만|억|조] 표시 단위 전환 및 무깜빡임 재조회를 지원하는 기업 탐색 페이지
 */
export function ExplorePage({ selectedCodes, onToggleSelect }: ExplorePageProps) {
  const outlet = useOutletContext<{ theme?: DesignTheme } | null>();
  const theme: DesignTheme = outlet?.theme ?? 'a';
  const navigate = useNavigate();

  const [lastRequest, setLastRequest] = useState<SearchRequest>({});
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);
  const [agentInput, setAgentInput] = useState('');
  const [displayScale, setDisplayScale] = useState<DisplayScale>('base');

  const { state, lastData, execute } = useApi<[SearchRequest], SearchResult>(
    (req, signal) => apiClient.search(req, signal)
  );
  const inlineAgentApi = useApi<[AgentRequest], AgentResponse>(
    (req, signal) => apiClient.agent(req, signal)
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

  const runInlineAgent = (rawQuestion: string) => {
    const trimmed = rawQuestion.trim();
    if (!trimmed || inlineAgentApi.state.kind === 'loading') return;
    setAgentInput(trimmed);
    void inlineAgentApi.execute({
      question: trimmed,
      context: { corp_codes: selectedCodes.slice(0, 5), last_intent: null },
    });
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

  // 금액 표시 단위(원문/만/억/조) 전환 버튼 그룹
  const scaleToggle = (
    <div
      role="group"
      aria-label="금액 표시 단위 선택"
      className="flex items-center rounded-lg border p-0.5"
      style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
    >
      {SCALE_OPTIONS.map((opt) => (
        <button
          key={opt.id}
          type="button"
          onClick={() => setDisplayScale(opt.id)}
          className={`rounded-md px-2.5 py-1 text-xs font-medium transition-all ${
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
      {/* 상단 타이틀 + 단위 전환 + 선택 기업 비교 CTA */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          {theme === 'd' && (
            <p className="mb-1 text-[11px] font-semibold tracking-widest text-indigo-500">
              — AI-POWERED DART WORKSPACE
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

        <div className="flex flex-wrap items-center gap-2">
          {scaleToggle}
          <Link to="/compare" className="fs-btn-primary rounded-lg px-4 py-2 text-sm font-semibold shadow-xs">
            선택 기업 비교 ({selectedCodes.length}/5)
          </Link>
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

      {/* 시안 C: 중앙 압도적 AI 커맨드 허브 */}
      {theme === 'c' && (
        <div
          className="fs-card space-y-4 border-indigo-200 p-6"
          style={{ background: 'linear-gradient(135deg, #ffffff 0%, #eef2ff 55%, #eff6ff 100%)' }}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-bold text-white">AI COMMAND HUB</span>
              <span className="text-sm font-bold text-slate-900">자연어 한 줄로 검색·비교·분석 즉시 실행</span>
            </div>
            <button
              type="button"
              onClick={() => navigate('/agent')}
              className="fs-accent-link text-xs font-semibold hover:underline"
            >
              전체 대화 이력 보기 →
            </button>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              runInlineAgent(agentInput);
            }}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <input
              type="text"
              maxLength={1000}
              value={agentInput}
              onChange={(e) => setAgentInput(e.target.value)}
              placeholder="무엇이든 물어보세요 (예: 영업이익률 10% 이상이면서 최근 3기간 매출 증가 기업)"
              className="fs-input flex-1 rounded-xl px-4 py-3 text-sm shadow-xs"
            />
            <button
              type="submit"
              disabled={inlineAgentApi.state.kind === 'loading' || !agentInput.trim()}
              className="fs-btn-primary rounded-xl px-6 py-3 text-sm font-bold shadow-sm disabled:opacity-50"
            >
              {inlineAgentApi.state.kind === 'loading' ? '실행 중...' : 'AI 실행'}
            </button>
          </form>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="fs-muted font-medium">빠른 질문:</span>
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => runInlineAgent(q)}
                className="rounded-full border border-indigo-200 bg-white px-3 py-1 font-medium text-indigo-700 hover:bg-indigo-50"
              >
                {q}
              </button>
            ))}
          </div>

          {inlineAgentApi.state.kind === 'error' && (
            <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {inlineAgentApi.state.message}
            </div>
          )}
          {inlineAgentApi.state.kind === 'success' && (
            <InlineAgentResult
              response={inlineAgentApi.state.data}
              onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
              onOpenFullAgent={() => navigate('/agent')}
            />
          )}
        </div>
      )}

      {/* 시안 D: 기존 스튜디오 스타일 유지 + AI Agent 커맨드 바 전면 배치 */}
      {theme === 'd' && (
        <div className="fs-card space-y-3 border-indigo-200 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-indigo-600 px-2 py-0.5 text-[11px] font-bold text-white">STUDIO AI</span>
              <span className="text-xs font-semibold text-slate-700">
                탐색 중인 데이터에 대해 바로 AI Agent를 호출하세요
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => runInlineAgent(q)}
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
              runInlineAgent(agentInput);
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
              disabled={inlineAgentApi.state.kind === 'loading' || !agentInput.trim()}
              className="fs-btn-primary rounded-lg px-5 py-2 text-sm font-semibold disabled:opacity-50"
            >
              {inlineAgentApi.state.kind === 'loading' ? '분석 중...' : 'AI 실행'}
            </button>
          </form>

          {inlineAgentApi.state.kind === 'error' && (
            <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {inlineAgentApi.state.message}
            </div>
          )}
          {inlineAgentApi.state.kind === 'success' && (
            <InlineAgentResult
              response={inlineAgentApi.state.data}
              onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
              onOpenFullAgent={() => navigate('/agent')}
            />
          )}
        </div>
      )}

      {/* 시안 A(고정): 좌측 필터 사이드바 / 시안 B: 좌측 탐색 + 우측 AI 코파일럿 스플릿 / 시안 C,D: 상단 필터 */}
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
                {theme === 'd' ? (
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

                      {displayData.averages.slice(0, 3).map((avg, idx) => (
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
                      {displayData.averages.slice(3).map((avg) => (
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
                        검색 결과 {displayData.total}건 (원천 {displayData.universe_count}개 · 결측 제외 {displayData.excluded_missing}건)
                      </span>
                      <span className="fs-muted text-xs">
                        적용: {displayData.applied.currency} · {displayData.applied.fs_div ?? '전체 FS'} · {displayData.applied.period}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
                      {displayData.averages.map((avg) => (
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

                {theme === 'd' && (
                  <div className="fs-card flex items-center justify-between px-5 py-3.5">
                    <div>
                      <p className="text-[10px] font-semibold tracking-widest text-slate-400">LIBRARY</p>
                      <p className="text-sm font-bold">
                        전체 기업 목록 <span className="fs-muted font-normal">({displayData.total})</span>
                      </p>
                    </div>
                    <span className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-600">
                      <span className="h-2 w-2 rounded-full bg-emerald-500" />
                      {isRefreshing ? '업데이트 중...' : 'LIVE DATASET'}
                    </span>
                  </div>
                )}

                <div className={`relative transition-opacity ${isRefreshing ? 'opacity-60' : 'opacity-100'}`}>
                  {isRefreshing && theme !== 'd' && (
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
            loading={inlineAgentApi.state.kind === 'loading'}
            error={inlineAgentApi.state.kind === 'error' ? inlineAgentApi.state.message : undefined}
            response={inlineAgentApi.state.kind === 'success' ? inlineAgentApi.state.data : undefined}
            onSubmit={runInlineAgent}
            onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
            onOpenFullAgent={() => navigate('/agent')}
          />
        )}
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
 * 실시간 [원문|만|억|조] 표시 단위 전환과 재조회 무깜빡임, 4종 AI 시안 비교를 지원하는 탐색 페이지
 */