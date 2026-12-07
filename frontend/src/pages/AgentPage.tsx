// 세션 메모리 기반 대화 이력, 질문 입력, 비동기 상태 반영 및 근거 모달 관리 목적
import { useEffect, useRef, useState } from 'react';
// Agent 질의 API 호출 및 허용 패널 분기 헬퍼 참조 목적
import { agentPanels, apiClient, findValue } from '../api/client';
// 요청 취소·stale 방어 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 공통 결과 패널 컴포넌트 참조 목적
import { FinanceTable } from '../components/FinanceTable';
import { MetricCard } from '../components/MetricCard';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { EvidenceModal } from '../components/EvidenceModal';
// 정밀 문자열 포맷터 참조 목적
import { formatPeriodLabel, formatValue } from '../utils/formatters';
// 계약 타입 참조 목적
import type { AgentRequest, AgentResponse, Context, Key } from '../api/types';

/**
 * 자연어 질의를 통해 검색·상세·비교·분석 결과 패널과 재질문/미지원/부분성공 상태를 렌더링하는 AI Agent 페이지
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

/**
 * 세션 대화 이력 유지, 중복 전송 차단 및 Agent 응답 상태별 패널 조합 렌더링
 */
export function AgentPage({ selectedCodes, onToggleSelect }: AgentPageProps) {
  const [question, setQuestion] = useState('');
  const [history, setHistory] = useState<ChatEntry[]>([]);
  const [context, setContext] = useState<Context>({ corp_codes: selectedCodes.slice(0, 5), last_intent: null });
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);
  // 비동기 응답 완료 시점과 현재 질문을 안전하게 매칭하기 위한 임시 참조
  const pendingQuestionRef = useRef<string | null>(null);

  const agentApi = useApi<[AgentRequest], AgentResponse>((req, signal) => apiClient.agent(req, signal));

  // useApi 상태가 success 또는 error로 확정될 때만 대화 이력과 문맥 갱신(클로저 stale 참조 방지)
  useEffect(() => {
    const asked = pendingQuestionRef.current;
    if (!asked) return;

    if (agentApi.state.kind === 'success') {
      const res = agentApi.state.data;
      setContext(res.context);
      setHistory((prev) => [...prev, { id: Date.now(), question: asked, response: res }]);
      pendingQuestionRef.current = null;
    } else if (agentApi.state.kind === 'error') {
      const message = agentApi.state.message;
      setHistory((prev) => [...prev, { id: Date.now(), question: asked, error: message }]);
      pendingQuestionRef.current = null;
    }
  }, [agentApi.state]);

  /**
   * 질문 전송 중 중복 제출을 차단하고 요청 시작
   */
  const submitQuestion = (rawQuestion: string) => {
    const trimmed = rawQuestion.trim();
    if (!trimmed || agentApi.state.kind === 'loading') return;

    pendingQuestionRef.current = trimmed;
    setQuestion('');
    void agentApi.execute({ question: trimmed, context });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitQuestion(question);
  };

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">AI Agent</h1>
        <p className="mt-1 text-sm text-slate-600">
          자연어로 기업 검색, 상세 조회, 2~5개 비교 및 근거 기반 재무 분석을 요청할 수 있습니다. (최대 1,000자)
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-white p-4 sm:flex-row">
        <input
          type="text"
          maxLength={1000}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="예: 최근 3기간 영업이익이 계속 감소한 기업을 찾아줘"
          aria-label="AI Agent 질문 입력"
          className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={agentApi.state.kind === 'loading' || !question.trim()}
          className="rounded-md bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {agentApi.state.kind === 'loading' ? '분석 중...' : '질문하기'}
        </button>
      </form>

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
            <article key={item.id} className="space-y-4 rounded-lg border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <p className="font-semibold text-slate-900">Q. {item.question}</p>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{res.intent}</span>
                  <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${badge.style}`}>
                    {badge.label}
                  </span>
                </div>
              </div>

              <p className="text-sm text-slate-800">{res.message}</p>

              {/* 검색 결과 패널 */}
              {panels.includes('search') && res.search && (
                <div className="space-y-2">
                  <p className="text-xs text-slate-600">
                    전체 {res.search.total}건 중 {res.search.rows.length}건 표시
                    {res.analysis ? ` · 분석 대상(${res.analysis.corp_codes.join(', ')})` : ''}
                  </p>
                  <FinanceTable
                    rows={res.search.rows}
                    period={res.search.applied.period}
                    selectedCodes={selectedCodes}
                    onToggleSelect={onToggleSelect}
                    onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                  />
                </div>
              )}

              {/* 단일 기업 상세 패널 */}
              {panels.includes('detail') && res.detail && (
                <div className="space-y-3">
                  <p className="text-sm font-semibold text-slate-900">
                    {res.detail.company.corp_name} ({res.detail.company.stock_code}) · {res.detail.company.fs_div}/
                    {res.detail.company.currency}
                  </p>
                  <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
                    {DETAIL_KEYS.map((dk) => (
                      <MetricCard
                        key={dk.key}
                        label={dk.label}
                        item={findValue([...res.detail!.accounts, ...res.detail!.metrics], dk.key, 'current')}
                        onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                      />
                    ))}
                  </div>
                </div>
              )}

              {/* 비교 결과 패널 */}
              {panels.includes('comparison') && res.comparison && (
                <div className="overflow-x-auto rounded border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50">
                      <tr>
                        <th className="px-3 py-2 text-left">기업 ({formatPeriodLabel(res.comparison.period)})</th>
                        <th className="px-3 py-2 text-right">매출액</th>
                        <th className="px-3 py-2 text-right">영업이익률</th>
                        <th className="px-3 py-2 text-right">부채비율</th>
                        <th className="px-3 py-2 text-right">ROE</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {res.comparison.companies.map((d) => {
                        const vals = [...d.accounts, ...d.metrics];
                        const p = res.comparison!.period;
                        return (
                          <tr key={d.company.corp_code}>
                            <td className="px-3 py-2 font-medium">{d.company.corp_name}</td>
                            <td className="px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'revenue', p))}</td>
                            <td className="px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'operating_margin', p))}</td>
                            <td className="px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'debt_ratio', p))}</td>
                            <td className="px-3 py-2 text-right font-mono">{formatValue(findValue(vals, 'roe', p))}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}

              {/* 분석 결과 패널 */}
              {panels.includes('analysis') && res.analysis && (
                <AnalysisPanel
                  analysis={res.analysis}
                  onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                />
              )}

              {/* 추천 후속 질문 버튼 */}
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
 * agentPanels() 규칙으로 허용된 패널만 렌더링하고 HTTP 오류와 Agent 상태(PARTIAL/NEED_CLARIFICATION/UNSUPPORTED)를 분리한 구현
 */