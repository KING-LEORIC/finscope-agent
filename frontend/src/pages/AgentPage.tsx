// 세션 메모리 기반 대화 이력, 탐색 화면 전달 질문 자동 실행 및 근거 모달 관리 목적
import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
// Agent 질의 API 호출 및 허용 패널 분기 헬퍼 참조 목적
import { agentPanels, apiClient, findValue } from '../api/client';
// 요청 취소·stale 방어 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 공통 결과 패널 컴포넌트 참조 목적
import { FinanceTable } from '../components/FinanceTable';
import { MetricCard } from '../components/MetricCard';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { EvidenceModal } from '../components/EvidenceModal';
// 정밀 문자열 포맷터 및 단위 타입 참조 목적
import { type DisplayScale, formatPeriodLabel, formatValue } from '../utils/formatters';
// 계약 타입 참조 목적
import type { AgentRequest, AgentResponse, Context, Key } from '../api/types';

/**
 * 자연어 질의 및 탐색 화면 전달 질문 자동 실행, 콤마·단위 전환과 상태별 패널 조합을 렌더링하는 AI Agent 페이지
 */

type ChatEntry = {
  id: number;
  question: string;
  response?: AgentResponse;
  error?: string;
};

type AgentPageProps = {
  selectedCodes: string[];
  onToggleSelect: (corpCode: string) => void;
};

const DETAIL_KEYS: Array<{ key: Key; label: string }> = [
  { key: 'revenue', label: '매출액' },
  { key: 'operating_income', label: '영업이익' },
  { key: 'net_income', label: '당기순이익' },
  { key: 'operating_margin', label: '영업이익률' },
  { key: 'debt_ratio', label: '부채비율' },
  { key: 'roe', label: 'ROE' },
];

const STATUS_BADGE: Record<AgentResponse['status'], { label: string; style: string }> = {
  OK: { label: '완료', style: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  PARTIAL: { label: '부분 성공', style: 'bg-amber-50 text-amber-800 border-amber-200' },
  NEED_CLARIFICATION: { label: '추가 확인 필요', style: 'bg-blue-50 text-blue-700 border-blue-200' },
  UNSUPPORTED: { label: '미지원 요청', style: 'bg-slate-100 text-slate-700 border-slate-300' },
};

const SCALE_OPTIONS: Array<{ id: DisplayScale; label: string }> = [
  { id: 'base', label: '원문' },
  { id: 'man', label: '만' },
  { id: 'eok', label: '억' },
  { id: 'jo', label: '조' },
];

/**
 * 세션 대화 이력, 탐색 화면 전달 질문 자동 실행 및 금액 단위 전환 지원 렌더링
 */
export function AgentPage({ selectedCodes, onToggleSelect }: AgentPageProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const pendingQuestion = (location.state as { pendingQuestion?: string } | null)?.pendingQuestion;

  const [question, setQuestion] = useState('');
  const [history, setHistory] = useState<ChatEntry[]>([]);
  const [context, setContext] = useState<Context>({ corp_codes: selectedCodes.slice(0, 5), last_intent: null });
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);
  const [displayScale, setDisplayScale] = useState<DisplayScale>('base');
  const pendingQuestionRef = useRef<string | null>(null);

  const agentApi = useApi<[AgentRequest], AgentResponse>((req, signal) => apiClient.agent(req, signal));

  const submitQuestion = useCallback(
    (rawQuestion: string) => {
      const trimmed = rawQuestion.trim();
      if (!trimmed || agentApi.state.kind === 'loading') return;

      pendingQuestionRef.current = trimmed;
      setQuestion('');
      void agentApi.execute({ question: trimmed, context });
    },
    [agentApi.execute, agentApi.state.kind, context]
  );

  // 탐색 화면에서 질문을 들고 넘어온 경우 도착 즉시 자동 실행
  useEffect(() => {
    if (pendingQuestion && pendingQuestion.trim()) {
      submitQuestion(pendingQuestion);
    }
  }, [pendingQuestion, submitQuestion]);

  // useApi 상태 확정 시 대화 이력·문맥 갱신 및 location.state 정리(새로고침 중복 실행 방지)
  useEffect(() => {
    const asked = pendingQuestionRef.current;
    if (!asked) return;

    if (agentApi.state.kind === 'success') {
      const res = agentApi.state.data;
      setContext(res.context);
      setHistory((prev) => [...prev, { id: Date.now(), question: asked, response: res }]);
      pendingQuestionRef.current = null;
      if (pendingQuestion) {
        navigate(location.pathname, { replace: true, state: null });
      }
    } else if (agentApi.state.kind === 'error') {
      const message = agentApi.state.message;
      setHistory((prev) => [...prev, { id: Date.now(), question: asked, error: message }]);
      pendingQuestionRef.current = null;
      if (pendingQuestion) {
        navigate(location.pathname, { replace: true, state: null });
      }
    }
  }, [agentApi.state, location.pathname, navigate, pendingQuestion]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitQuestion(question);
  };

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">AI Agent</h1>
          <p className="fs-muted mt-1 text-sm">
            자연어로 기업 검색, 상세 조회, 2~5개 비교 및 근거 기반 재무 분석을 요청할 수 있습니다. (최대 1,000자)
          </p>
        </div>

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
      </div>

      <form onSubmit={handleSubmit} className="fs-card flex flex-col gap-2 p-4 sm:flex-row">
        <input
          type="text"
          maxLength={1000}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="예: 최근 3기간 영업이익이 계속 감소한 기업을 찾아줘"
          aria-label="AI Agent 질문 입력"
          className="fs-input flex-1 rounded-md px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={agentApi.state.kind === 'loading' || !question.trim()}
          className="fs-btn-primary rounded-md px-5 py-2 text-sm font-medium disabled:opacity-50"
        >
          {agentApi.state.kind === 'loading' ? '분석 중...' : '질문하기'}
        </button>
      </form>

      {agentApi.state.kind === 'loading' && (
        <div role="status" className="fs-card p-6 text-center text-sm text-slate-600">
          AI Agent가 재무 데이터를 분석하고 있습니다...
        </div>
      )}

      {agentApi.state.kind === 'error' && (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          요청 오류: {agentApi.state.message}
        </div>
      )}

      <div className="space-y-6">
        {history.map((item) => {
          if (item.error) {
            return (
              <div key={item.id} className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                <p className="font-semibold">질문: {item.question}</p>
                <p className="mt-1">오류: {item.error}</p>
              </div>
            );
          }
          const res = item.response;
          if (!res) return null;

          const badge = STATUS_BADGE[res.status];
          const panels = agentPanels(res);

          return (
            <article key={item.id} className="fs-card space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3" style={{ borderColor: 'var(--fs-border)' }}>
                <p className="font-semibold">Q. {item.question}</p>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{res.intent}</span>
                  <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${badge.style}`}>
                    {badge.label}
                  </span>
                </div>
              </div>

              <p className="text-sm">{res.message}</p>

              {panels.includes('search') && res.search && (
                <div className="space-y-2">
                  <p className="fs-muted text-xs">
                    전체 {res.search.total}건 중 {res.search.rows.length}건 표시
                    {res.analysis ? ` · 분석 대상(${res.analysis.corp_codes.join(', ')})` : ''}
                  </p>
                  <FinanceTable
                    rows={res.search.rows}
                    period={res.search.applied.period}
                    selectedCodes={selectedCodes}
                    scale={displayScale}
                    onToggleSelect={onToggleSelect}
                    onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                  />
                </div>
              )}

              {panels.includes('detail') && res.detail && (
                <div className="space-y-3">
                  <p className="text-sm font-semibold">
                    {res.detail.company.corp_name} ({res.detail.company.stock_code}) · {res.detail.company.fs_div}/
                    {res.detail.company.currency}
                  </p>
                  <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
                    {DETAIL_KEYS.map((dk) => (
                      <MetricCard
                        key={dk.key}
                        label={dk.label}
                        scale={displayScale}
                        item={findValue([...res.detail!.accounts, ...res.detail!.metrics], dk.key, 'current')}
                        onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                      />
                    ))}
                  </div>
                </div>
              )}

              {panels.includes('comparison') && res.comparison && (
                <div className="overflow-x-auto rounded border" style={{ borderColor: 'var(--fs-border)' }}>
                  <table className="min-w-full divide-y text-xs" style={{ borderColor: 'var(--fs-border)' }}>
                    <thead className="fs-subtle">
                      <tr>
                        <th className="px-3 py-2 text-left">기업 ({formatPeriodLabel(res.comparison.period)})</th>
                        <th className="px-3 py-2 text-right">매출액</th>
                        <th className="px-3 py-2 text-right">영업이익률</th>
                        <th className="px-3 py-2 text-right">부채비율</th>
                        <th className="px-3 py-2 text-right">ROE</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y" style={{ borderColor: 'var(--fs-border)' }}>
                      {res.comparison.companies.map((d) => {
                        const vals = [...d.accounts, ...d.metrics];
                        const p = res.comparison!.period;
                        return (
                          <tr key={d.company.corp_code}>
                            <td className="px-3 py-2 font-medium">{d.company.corp_name}</td>
                            <td className="fs-num px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'revenue', p), displayScale)}</td>
                            <td className="fs-num px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'operating_margin', p), displayScale)}</td>
                            <td className="fs-num px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'debt_ratio', p), displayScale)}</td>
                            <td className="fs-num px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'roe', p), displayScale)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}

              {panels.includes('analysis') && res.analysis && (
                <AnalysisPanel
                  analysis={res.analysis}
                  scale={displayScale}
                  onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                />
              )}

              {res.suggestions.length > 0 && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {res.suggestions.map((s, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => submitQuestion(s)}
                      className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700 hover:bg-blue-50"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </article>
          );
        })}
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
 * 탐색 화면에서 넘어온 질의를 자동 실행하고 결과 표·카드·분석 문장 전체에 콤마·단위 전환을 적용한 Agent 페이지
 */