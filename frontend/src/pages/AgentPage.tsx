// 영속 세션 동기화, 탐색 화면 전달 질문 자동 실행 및 근거 모달 관리 목적
import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate, useOutletContext } from 'react-router-dom';
// Agent 질의 API 호출 및 허용 패널 분기 헬퍼 참조 목적
import { agentPanels, apiClient, chartPoints, findValue } from '../api/client';
// 요청 취소·stale 방어 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 공통 결과 패널 컴포넌트 참조 목적
import { FinanceTable } from '../components/FinanceTable';
import { MetricCard } from '../components/MetricCard';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { EvidenceModal } from '../components/EvidenceModal';
import type { DesignTheme } from '../components/Layout';
// 정밀 문자열 포맷터 및 단위 타입 참조 목적
import { type DisplayScale, SCALE_OPTIONS, formatPeriodLabel, formatValue, getSavedDisplayScale, saveDisplayScale } from '../utils/formatters';
// localStorage 기반 채팅 세션 저장·복원 유틸리티 참조 목적
import {
  type ChatEntry,
  type ChatSession,
  appendEntryToSession,
  deleteSession,
  getActiveSessionId,
  loadSessions,
  setActiveSessionId,
  subscribeChatHistory,
} from '../utils/chatHistory';
// 계약 타입 참조 목적
import type { AgentRequest, AgentResponse, Context, Key, Period, SearchRow } from '../api/types';

/**
 * 최신 스타일의 대화 중심 레이아웃(좁은 대화 컬럼 + 넓은 데이터 패널 가변 확장)을 제공하는 AI Agent 페이지
 */

type AgentPageProps = {
  selectedCodes: string[];
  onToggleSelect: (corpCode: string) => void;
};

type AgentLocationState = {
  pendingQuestion?: string;
  newChat?: number;
  selectSessionId?: string;
} | null;

const DETAIL_KEYS: Array<{ key: Key; label: string }> = [
  { key: 'revenue', label: '매출액' },
  { key: 'operating_income', label: '영업이익' },
  { key: 'net_income', label: '당기순이익' },
  { key: 'operating_margin', label: '영업이익률' },
  { key: 'debt_ratio', label: '부채비율' },
  { key: 'roe', label: 'ROE' },
];

const STATUS_BADGE: Record<AgentResponse['status'], { label: string; style: string }> = {
  OK: { label: '완료', style: 'bg-emerald-500/10 text-emerald-600 border-emerald-500/20' },
  PARTIAL: { label: '부분 성공', style: 'bg-amber-500/10 text-amber-600 border-amber-500/20' },
  NEED_CLARIFICATION: { label: '추가 확인 필요', style: 'bg-blue-500/10 text-blue-600 border-blue-500/20' },
  UNSUPPORTED: { label: '미지원 요청', style: 'bg-slate-500/10 text-slate-500 border-slate-500/20' },
};

// 첫 화면에서 바로 눌러 시작할 수 있는 예시 질문 목록
const STARTER_PROMPTS = [
  '매출 추이가 성장중인 기업 찾아줘',
  '삼성전자 수익성 분석해줘',
  '삼성전자와 SK하이닉스 비교해줘',
];

/**
 * 3기간 매출 시계열을 텍스트 추세 표기(상승 ↗ / 하락 ↘ / 보합 → / N/A)로 변환
 */
function formatRevenueTrend(row: SearchRow): string {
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
 * 상세(detail) 응답 카드·복사에 사용할 기준 기간을 결정(분석 기간 > 문맥 직전 기간 > 당기)
 */
function resolveDetailPeriod(res: AgentResponse): Period {
  return res.analysis?.period ?? res.context.last_period ?? 'current';
}

/**
 * AI 답변 본문과 검색 표·상세 지표·비교표·분석 섹션을 현재 선택된 표시 단위로 직렬화
 */
function formatAnswerForClipboard(res: AgentResponse, scale: DisplayScale): string {
  const parts: string[] = [res.message];
  const panels = agentPanels(res);

  if (panels.includes('search') && res.search) {
    const p = res.search.applied.period;
    parts.push(
      '',
      `[검색 결과 · ${formatPeriodLabel(p)} · 전체 ${res.search.total}건 중 ${res.search.rows.length}건]`,
      '| 기업명 | 종목코드 | 기준 | 매출액 | 영업이익 | 영업이익률 | 부채비율 | ROE | 매출 추이 |',
      '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | :---: |',
      ...res.search.rows.map((row) => {
        const rev = formatValue(findValue(row.values, 'revenue', p), scale);
        const op = formatValue(findValue(row.values, 'operating_income', p), scale);
        const opm = formatValue(findValue(row.values, 'operating_margin', p), scale);
        const debt = formatValue(findValue(row.values, 'debt_ratio', p), scale);
        const roe = formatValue(findValue(row.values, 'roe', p), scale);
        const trend = formatRevenueTrend(row);
        return `| ${row.company.corp_name} | ${row.company.stock_code} | ${row.company.fs_div}/${row.company.currency} | ${rev} | ${op} | ${opm} | ${debt} | ${roe} | ${trend} |`;
      })
    );
  }

  if (panels.includes('detail') && res.detail) {
    const all = [...res.detail.accounts, ...res.detail.metrics];
    const p = resolveDetailPeriod(res);
    parts.push(
      '',
      `[${res.detail.company.corp_name} (${res.detail.company.stock_code}) · ${res.detail.company.fs_div}/${res.detail.company.currency} · ${formatPeriodLabel(p)}]`,
      ...DETAIL_KEYS.map((dk) => `- ${dk.label}: ${formatValue(findValue(all, dk.key, p), scale)}`)
    );
  }

  if (panels.includes('comparison') && res.comparison) {
    const p = res.comparison.period;
    parts.push(
      '',
      `[기업 비교 · ${formatPeriodLabel(p)}]`,
      '| 기업 | 매출액 | 영업이익률 | 부채비율 | ROE |',
      '| --- | ---: | ---: | ---: | ---: |',
      ...res.comparison.companies.map((d) => {
        const vals = [...d.accounts, ...d.metrics];
        const rev = formatValue(findValue(vals, 'revenue', p), scale);
        const opm = formatValue(findValue(vals, 'operating_margin', p), scale);
        const debt = formatValue(findValue(vals, 'debt_ratio', p), scale);
        const roe = formatValue(findValue(vals, 'roe', p), scale);
        return `| ${d.company.corp_name} | ${rev} | ${opm} | ${debt} | ${roe} |`;
      })
    );
  }

  if (panels.includes('analysis') && res.analysis) {
    if (res.analysis.summary) {
      parts.push('', '[분석 요약]', res.analysis.summary);
    }
    for (const sec of res.analysis.sections) {
      parts.push('', `### ${sec.title}`, sec.text);
    }
  }

  return parts.join('\n');
}

/**
 * 응답에 CSV로 추출 가능한 검색/비교 표가 포함되어 있는지 확인
 */
function hasDownloadableTable(res: AgentResponse): boolean {
  const panels = agentPanels(res);
  return (
    (panels.includes('search') && Boolean(res.search?.rows.length)) ||
    (panels.includes('comparison') && Boolean(res.comparison?.companies.length))
  );
}

/**
 * CSV 셀 값의 쉼표·따옴표·줄바꿈을 안전하게 이스케이프
 */
function escapeCsvCell(value: string): string {
  if (/[",\n\r]/.test(value)) {
    return `"${value.replace(/"/g, '""')}"`;
  }
  return value;
}

/**
 * 검색·비교 표를 현재 선택된 표시 단위의 CSV 문자열로 직렬화
 */
function formatTableAsCsv(res: AgentResponse, scale: DisplayScale): string {
  const panels = agentPanels(res);
  const lines: string[] = [];

  if (panels.includes('search') && res.search?.rows.length) {
    const p = res.search.applied.period;
    const periodLabel = formatPeriodLabel(p);
    lines.push(['기업명', '종목코드', '기준', '기간', '매출액', '영업이익', '영업이익률', '부채비율', 'ROE', '매출 추이'].join(','));
    for (const row of res.search.rows) {
      const cells = [
        row.company.corp_name,
        row.company.stock_code,
        `${row.company.fs_div}/${row.company.currency}`,
        periodLabel,
        formatValue(findValue(row.values, 'revenue', p), scale),
        formatValue(findValue(row.values, 'operating_income', p), scale),
        formatValue(findValue(row.values, 'operating_margin', p), scale),
        formatValue(findValue(row.values, 'debt_ratio', p), scale),
        formatValue(findValue(row.values, 'roe', p), scale),
        formatRevenueTrend(row),
      ];
      lines.push(cells.map(escapeCsvCell).join(','));
    }
  } else if (panels.includes('comparison') && res.comparison?.companies.length) {
    const p = res.comparison.period;
    const periodLabel = formatPeriodLabel(p);
    lines.push(['기업', '기준', '기간', '매출액', '영업이익률', '부채비율', 'ROE'].join(','));
    for (const d of res.comparison.companies) {
      const vals = [...d.accounts, ...d.metrics];
      const cells = [
        d.company.corp_name,
        `${d.company.fs_div}/${d.company.currency}`,
        periodLabel,
        formatValue(findValue(vals, 'revenue', p), scale),
        formatValue(findValue(vals, 'operating_margin', p), scale),
        formatValue(findValue(vals, 'debt_ratio', p), scale),
        formatValue(findValue(vals, 'roe', p), scale),
      ];
      lines.push(cells.map(escapeCsvCell).join(','));
    }
  }

  return lines.join('\n');
}

/**
 * 생성된 텍스트를 브라우저 Blob 다운로드로 저장
 */
function triggerBlobDownload(content: string, filename: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/**
 * 좁은 대화 컬럼과 가변 확장 데이터 패널, 통합 하단 컴포저를 렌더링
 */
export function AgentPage({ selectedCodes, onToggleSelect }: AgentPageProps) {
  const outlet = useOutletContext<{ theme?: DesignTheme } | null>();
  const theme: DesignTheme = outlet?.theme ?? 'a';
  const location = useLocation();
  const navigate = useNavigate();
  const locState = (location.state as AgentLocationState) ?? null;
  const pendingQuestion = locState?.pendingQuestion;

  const [sessions, setSessions] = useState<ChatSession[]>(() => loadSessions());
  const [activeSessionId, setLocalActiveSessionId] = useState<string | null>(() => {
    if (pendingQuestion || locState?.newChat) return null;
    if (locState?.selectSessionId) return locState.selectSessionId;
    return getActiveSessionId() ?? loadSessions()[0]?.id ?? null;
  });
  const [historyOpen, setHistoryOpen] = useState(false);
  const [question, setQuestion] = useState('');
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);
  const [displayScale, setDisplayScale] = useState<DisplayScale>(() => getSavedDisplayScale());
  // 최근 복사된 답변 ID(복사 아이콘 체크 피드백 표시용)
  const [copiedId, setCopiedId] = useState<number | null>(null);
  // 표 포함 답변의 다운로드 형식 선택 메뉴가 열린 답변 ID
  const [downloadMenuId, setDownloadMenuId] = useState<number | null>(null);

  const handledNavKeyRef = useRef<string | null>(null);
  // 새 질문·답변 추가 시 최신 대화(하단)로 자동 스크롤하기 위한 앵커 참조
  const chatBottomRef = useRef<HTMLDivElement | null>(null);
  // 질문 길이에 따라 위로 자동 확장되는 입력창 참조
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const pendingRequestRef = useRef<{
    question: string;
    sessionId: string | null;
    corpCodes: string[];
  } | null>(null);

  const agentApi = useApi<[AgentRequest], AgentResponse>((req, signal) => apiClient.agent(req, signal));

  const activeSession = sessions.find((s) => s.id === activeSessionId) ?? null;
  const history: ChatEntry[] = activeSession?.entries ?? [];

  // 대화가 추가되거나 로딩이 시작될 때 최신 질문·답변이 있는 하단으로 부드럽게 스크롤
  useEffect(() => {
    chatBottomRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' });
  }, [history.length, agentApi.state.kind]);

  // 질문 텍스트 길이에 맞춰 입력창 높이를 1줄~최대 160px까지 자동 조절
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [question]);

  const context: Context = activeSession?.context ?? { corp_codes: selectedCodes.slice(0, 5), last_intent: null };

  useEffect(() => {
    return subscribeChatHistory(() => {
      setSessions(loadSessions());
      setLocalActiveSessionId(getActiveSessionId());
    });
  }, []);

  const submitQuestion = useCallback(
    (rawQuestion: string, options?: { forceNew?: boolean }) => {
      const trimmed = rawQuestion.trim();
      if (!trimmed || agentApi.state.kind === 'loading') return;

      const useNew = options?.forceNew || !activeSessionId;
      const reqContext: Context = useNew
        ? { corp_codes: selectedCodes.slice(0, 5), last_intent: null }
        : context;

      pendingRequestRef.current = {
        question: trimmed,
        sessionId: useNew ? null : activeSessionId,
        corpCodes: reqContext.corp_codes,
      };
      setQuestion('');
      void agentApi.execute({ question: trimmed, context: reqContext });
    },
    [activeSessionId, agentApi.execute, agentApi.state.kind, context, selectedCodes]
  );

  // 시안 E 사이드바의 '새 채팅'·세션 선택 또는 탐색 화면 질문 전달 처리
  useEffect(() => {
    if (locState?.newChat) {
      setActiveSessionId(null);
      setLocalActiveSessionId(null);
      setQuestion('');
      navigate(location.pathname, { replace: true, state: null });
      return;
    }

    if (locState?.selectSessionId) {
      setActiveSessionId(locState.selectSessionId);
      setLocalActiveSessionId(locState.selectSessionId);
      navigate(location.pathname, { replace: true, state: null });
      return;
    }

    if (pendingQuestion && pendingQuestion.trim() && handledNavKeyRef.current !== location.key) {
      // StrictMode 이중 마운트 및 응답 후 재실행 중복을 막기 위해 location.key당 1회만 실행 후 state 즉시 정리
      const timer = window.setTimeout(() => {
        handledNavKeyRef.current = location.key;
        submitQuestion(pendingQuestion, { forceNew: true });
        navigate(location.pathname, { replace: true, state: null });
      }, 0);
      return () => window.clearTimeout(timer);
    }
  }, [
    locState?.newChat,
    locState?.selectSessionId,
    location.key,
    location.pathname,
    navigate,
    pendingQuestion,
    submitQuestion,
  ]);

  // useApi 상태 확정 시 localStorage 세션 갱신
  useEffect(() => {
    const pending = pendingRequestRef.current;
    if (!pending) return;

    if (agentApi.state.kind === 'success') {
      const res = agentApi.state.data;
      const saved = appendEntryToSession(
        pending.sessionId,
        { id: Date.now(), question: pending.question, response: res, createdAt: new Date().toISOString() },
        res.context,
        pending.corpCodes
      );
      setLocalActiveSessionId(saved.id);
      pendingRequestRef.current = null;
    } else if (agentApi.state.kind === 'error') {
      const message = agentApi.state.message;
      const saved = appendEntryToSession(
        pending.sessionId,
        { id: Date.now(), question: pending.question, error: message, createdAt: new Date().toISOString() },
        null,
        pending.corpCodes
      );
      setLocalActiveSessionId(saved.id);
      pendingRequestRef.current = null;
    }
  }, [agentApi.state]);

  const handleStartNewChat = () => {
    setActiveSessionId(null);
    setLocalActiveSessionId(null);
    setQuestion('');
  };

  const handleSelectSession = (sessionId: string) => {
    setActiveSessionId(sessionId);
    setLocalActiveSessionId(sessionId);
  };

  const handleDeleteSession = (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    deleteSession(sessionId);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitQuestion(question);
  };

  /**
   * AI 답변 본문과 표·지표·분석 섹션을 현재 표시 단위에 맞춰 클립보드에 복사
   */
  const handleCopyAnswer = async (entryId: number, res: AgentResponse) => {
    try {
      await navigator.clipboard?.writeText(formatAnswerForClipboard(res, displayScale));
      setCopiedId(entryId);
      window.setTimeout(() => {
        setCopiedId((prev) => (prev === entryId ? null : prev));
      }, 1500);
    } catch {
      // 클립보드 권한이 없는 환경 무시
    }
  };

  /**
   * AI 답변 전체를 마크다운(.md) 파일로 다운로드
   */
  const handleDownloadMarkdown = (entryId: number, res: AgentResponse) => {
    const dateTag = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    triggerBlobDownload(
      formatAnswerForClipboard(res, displayScale),
      `finsight_${dateTag}_${entryId}.md`,
      'text/markdown;charset=utf-8'
    );
    setDownloadMenuId(null);
  };

  /**
   * 검색·비교 표를 엑셀 호환 UTF-8 BOM CSV(.csv) 파일로 다운로드
   */
  const handleDownloadCsv = (entryId: number, res: AgentResponse) => {
    const csv = formatTableAsCsv(res, displayScale);
    if (!csv) return;
    const dateTag = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    triggerBlobDownload(
      `\uFEFF${csv}`,
      `finsight_${dateTag}_${entryId}.csv`,
      'text/csv;charset=utf-8'
    );
    setDownloadMenuId(null);
  };

  return (
    <section className="flex min-h-[calc(100vh-7.5rem)] flex-col">
      {/* 상단 컴팩트 유틸 바: 대화에 방해되지 않도록 얇게 배치 */}
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 pb-4">
        <div className="flex items-center gap-2.5">
          <h1 className="text-base font-bold tracking-tight">AI Agent</h1>
          {activeSession && (
            <span className="fs-muted hidden max-w-[260px] truncate text-xs sm:inline">
              · {activeSession.title}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {theme !== 'e' && (
            <button
              type="button"
              onClick={() => setHistoryOpen((prev) => !prev)}
              className="fs-input rounded-full px-3 py-1 text-xs font-medium hover:opacity-80"
            >
              {historyOpen ? '기록 닫기' : `기록 (${sessions.length})`}
            </button>
          )}
          <button
            type="button"
            onClick={handleStartNewChat}
            className="fs-input rounded-full px-3 py-1 text-xs font-medium hover:opacity-80"
          >
            + 새 채팅
          </button>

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
        </div>
      </div>

      <div
        className={
          theme !== 'e' && historyOpen
            ? 'grid flex-1 grid-cols-1 gap-6 lg:grid-cols-[240px_1fr] lg:items-start'
            : 'flex flex-1 flex-col'
        }
      >
        {theme !== 'e' && historyOpen && (
          <aside className="fs-card space-y-3 p-3.5 lg:sticky lg:top-24">
            <div className="flex items-center justify-between border-b pb-2" style={{ borderColor: 'var(--fs-border)' }}>
              <span className="text-xs font-bold">채팅 기록 ({sessions.length})</span>
              <button
                type="button"
                onClick={handleStartNewChat}
                className="fs-accent-link text-xs font-semibold hover:underline"
              >
                + 새 채팅
              </button>
            </div>

            {sessions.length === 0 ? (
              <p className="fs-muted py-4 text-center text-xs">저장된 대화가 없습니다.</p>
            ) : (
              <ul className="max-h-[60vh] space-y-1 overflow-y-auto pr-1">
                {sessions.map((s) => {
                  const isActive = s.id === activeSessionId;
                  return (
                    <li
                      key={s.id}
                      onClick={() => handleSelectSession(s.id)}
                      className={`group flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs transition-colors ${
                        isActive ? 'fs-btn-primary font-semibold' : 'hover:bg-slate-100/80'
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate">{s.title}</p>
                        <p className={`text-[10px] ${isActive ? 'text-white/80' : 'fs-muted'}`}>
                          질문 {s.entries.length}건
                        </p>
                      </div>
                      <button
                        type="button"
                        aria-label={`${s.title} 삭제`}
                        onClick={(e) => handleDeleteSession(e, s.id)}
                        className={`shrink-0 rounded px-1 text-xs opacity-0 transition-opacity group-hover:opacity-100 ${
                          isActive ? 'text-white/80 hover:text-white' : 'text-slate-400 hover:text-red-500'
                        }`}
                      >
                        ×
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </aside>
        )}

        {/* 메인 대화 컬럼: 일반 텍스트는 max-w-3xl, 표·분석 패널은 max-w-6xl로 유동 확장 */}
        <div className="flex min-w-0 flex-1 flex-col justify-between">
          <div className="flex-1 space-y-8 pb-8">
            {history.length === 0 && agentApi.state.kind !== 'loading' && (
              <div className="mx-auto flex max-w-2xl flex-col items-center justify-center py-16 text-center">
                <div
                  className="mb-4 flex h-11 w-11 items-center justify-center rounded-2xl text-base font-black text-white shadow-sm"
                  style={{ backgroundColor: 'var(--fs-accent)' }}
                >
                  F
                </div>
                <h2 className="text-xl font-semibold tracking-tight">무엇을 분석해 드릴까요?</h2>
                <p className="fs-muted mt-1.5 text-sm">
                  기업 검색, 상세 지표 조회, 2~5개 기업 비교와 근거 기반 재무 분석을 자연어로 요청해 보세요.
                </p>
                <div className="mt-6 flex flex-wrap justify-center gap-2">
                  {STARTER_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => submitQuestion(prompt)}
                      className="fs-input rounded-full px-4 py-2 text-xs font-medium transition-colors hover:opacity-80"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {history.map((item) => {
              // 사용자 질문 말풍선(좁은 대화 컬럼 내 우측 정렬, 은은한 톤)
              const userBubble = (
                <div className="mx-auto flex w-full max-w-3xl justify-end">
                  <div
                    className="max-w-[78%] rounded-3xl rounded-br-md border px-4 py-2.5 text-[15px] leading-relaxed whitespace-pre-wrap"
                    style={{
                      backgroundColor: 'var(--fs-bg-subtle)',
                      borderColor: 'var(--fs-border)',
                      color: 'var(--fs-text-main)',
                    }}
                  >
                    {item.question}
                  </div>
                </div>
              );

              if (item.error) {
                return (
                  <div key={item.id} className="space-y-4">
                    {userBubble}
                    <div className="mx-auto w-full max-w-3xl rounded-2xl border border-red-200 bg-red-50/80 px-4 py-3 text-sm text-red-700">
                      <span className="font-semibold">오류: </span>
                      <span>{item.error}</span>
                    </div>
                  </div>
                );
              }

              const res = item.response;
              if (!res) return null;

              const badge = STATUS_BADGE[res.status];
              const panels = agentPanels(res);
              const isCopied = copiedId === item.id;
              const hasWidePanel =
                (panels.includes('search') && Boolean(res.search)) ||
                (panels.includes('detail') && Boolean(res.detail)) ||
                (panels.includes('comparison') && Boolean(res.comparison)) ||
                (panels.includes('analysis') && Boolean(res.analysis));

              return (
                <div key={item.id} className="space-y-4">
                  {userBubble}

                  {/* AI 텍스트 답변: 카드 테두리 없이 배경 위에 자연스럽게 흐르도록 배치 */}
                  <div className="mx-auto flex w-full max-w-3xl items-start gap-3.5">
                    <span
                      aria-hidden="true"
                      className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-black text-white"
                      style={{ backgroundColor: 'var(--fs-accent)' }}
                    >
                      F
                    </span>
                    <div className="min-w-0 flex-1 space-y-2">
                      <p className="text-[15px] leading-7 whitespace-pre-wrap">{res.message}</p>
                      {res.status !== 'OK' && (
                        <div className="flex items-center gap-1.5 pt-0.5">
                          <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${badge.style}`}>
                            {badge.label}
                          </span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* 넓은 데이터 결과(기업 리스트·상세·비교·분석)가 있을 때만 max-w-6xl 폭으로 확장 */}
                  {hasWidePanel && (
                    <div className="mx-auto w-full max-w-6xl space-y-4">
                      {panels.includes('search') && res.search && (
                        <div className="fs-card space-y-3 p-4">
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

                      {panels.includes('detail') && res.detail && (() => {
                        const detailPeriod = resolveDetailPeriod(res);
                        return (
                          <div className="fs-card space-y-3 p-4">
                            <p className="text-sm font-semibold">
                              {res.detail.company.corp_name} ({res.detail.company.stock_code}) · {res.detail.company.fs_div}/
                              {res.detail.company.currency} · {formatPeriodLabel(detailPeriod)}
                            </p>
                            <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
                              {DETAIL_KEYS.map((dk) => (
                                <MetricCard
                                  key={dk.key}
                                  label={dk.label}
                                  scale={displayScale}
                                  item={findValue([...res.detail!.accounts, ...res.detail!.metrics], dk.key, detailPeriod)}
                                  onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                                />
                              ))}
                            </div>
                          </div>
                        );
                      })()}

                      {panels.includes('comparison') && res.comparison && (
                        <div className="fs-card overflow-x-auto p-2">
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
                                    <td className="fs-num px-3 py-2 text-right font-mono">
                                      {formatValue(findValue(vals, 'revenue', p), displayScale)}
                                    </td>
                                    <td className="fs-num px-3 py-2 text-right font-mono">
                                      {formatValue(findValue(vals, 'operating_margin', p), displayScale)}
                                    </td>
                                    <td className="fs-num px-3 py-2 text-right font-mono">
                                      {formatValue(findValue(vals, 'debt_ratio', p), displayScale)}
                                    </td>
                                    <td className="fs-num px-3 py-2 text-right font-mono">
                                      {formatValue(findValue(vals, 'roe', p), displayScale)}
                                    </td>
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
                    </div>
                  )}

                  {/* 답변 하단 액션(좌측 정렬 복사·스마트 다운로드 아이콘) 및 추천 후속 질문 칩 */}
                  <div className="mx-auto w-full max-w-3xl space-y-2.5 pl-9">
                    <div className="relative flex items-center gap-2">
                      <button
                        type="button"
                        aria-label="답변 복사"
                        title="답변 복사"
                        onClick={() => void handleCopyAnswer(item.id, res)}
                        className="fs-muted inline-flex items-center gap-1 rounded-full p-1.5 text-xs transition-colors hover:bg-slate-200/60"
                      >
                        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8">
                          {isCopied ? (
                            <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                          ) : (
                            <>
                              <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                            </>
                          )}
                        </svg>
                        {isCopied && <span className="pr-1 text-[11px]">복사됨</span>}
                      </button>

                      <div className="relative">
                        <button
                          type="button"
                          aria-label="답변 다운로드"
                          title={hasDownloadableTable(res) ? '파일 다운로드 (.md / .csv)' : '마크다운(.md) 다운로드'}
                          onClick={() => {
                            if (hasDownloadableTable(res)) {
                              setDownloadMenuId((prev) => (prev === item.id ? null : item.id));
                            } else {
                              handleDownloadMarkdown(item.id, res);
                            }
                          }}
                          className="fs-muted inline-flex items-center gap-1 rounded-full p-1.5 text-xs transition-colors hover:bg-slate-200/60"
                        >
                          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8">
                            <path
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
                            />
                          </svg>
                        </button>

                        {downloadMenuId === item.id && hasDownloadableTable(res) && (
                          <div
                            className="absolute bottom-full left-0 z-30 mb-1.5 flex w-40 flex-col rounded-xl border p-1 shadow-lg"
                            style={{ backgroundColor: 'var(--fs-bg-card)', borderColor: 'var(--fs-border)' }}
                          >
                            <button
                              type="button"
                              onClick={() => handleDownloadMarkdown(item.id, res)}
                              className="rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors hover:bg-slate-100/80"
                            >
                              마크다운 (.md)
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDownloadCsv(item.id, res)}
                              className="rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors hover:bg-slate-100/80"
                            >
                              엑셀 표 (.csv)
                            </button>
                          </div>
                        )}
                      </div>
                    </div>

                    {res.suggestions.length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {res.suggestions.map((s, idx) => (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => submitQuestion(s)}
                            className="fs-input rounded-full px-3.5 py-1.5 text-xs transition-colors hover:opacity-80"
                          >
                            {s}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {/* 진행 중인 최신 요청 상태(로딩·오류)를 대화 컬럼 폭에 맞춰 표시 */}
            {agentApi.state.kind === 'loading' && (
              <div role="status" className="mx-auto flex w-full max-w-3xl items-center gap-3.5 py-2">
                <span
                  aria-hidden="true"
                  className="flex h-6 w-6 shrink-0 animate-pulse items-center justify-center rounded-full text-[11px] font-black text-white"
                  style={{ backgroundColor: 'var(--fs-accent)' }}
                >
                  F
                </span>
                <span className="fs-muted text-sm">재무 데이터를 분석하고 있습니다...</span>
              </div>
            )}

            {agentApi.state.kind === 'error' && (
              <div role="alert" className="mx-auto w-full max-w-3xl rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                요청 오류: {agentApi.state.message}
              </div>
            )}

            <div ref={chatBottomRef} />
          </div>

          {/* 최신 스타일 하단 통합 컴포저: 좁은 대화 컬럼 폭에 맞춰 하단 고정, 내용에 따라 위로 확장 */}
          <div className="sticky bottom-4 z-20 mx-auto w-full max-w-3xl pt-2">
            <form
              onSubmit={handleSubmit}
              className="rounded-3xl border px-4 pt-3 pb-2.5 shadow-lg transition-shadow focus-within:shadow-xl"
              style={{
                backgroundColor: 'var(--fs-bg-card)',
                borderColor: 'var(--fs-border)',
              }}
            >
              <textarea
                ref={textareaRef}
                rows={1}
                maxLength={1000}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    submitQuestion(question);
                  }
                }}
                placeholder="이어서 질문하세요"
                aria-label="AI Agent 질문 입력"
                className="max-h-40 min-h-[28px] w-full resize-none overflow-y-auto border-0 bg-transparent text-[15px] leading-6 focus:outline-none"
                style={{ color: 'var(--fs-text-main)' }}
              />
              <div className="mt-1.5 flex items-center justify-between gap-2">
                <span className="fs-muted text-[11px]">Enter 전송 · Shift+Enter 줄바꿈 · {question.length}/1,000자</span>
                <button
                  type="submit"
                  aria-label="질문하기"
                  title="질문하기"
                  disabled={agentApi.state.kind === 'loading' || !question.trim()}
                  className="fs-btn-primary flex h-9 w-9 shrink-0 items-center justify-center rounded-full disabled:opacity-35"
                >
                  {agentApi.state.kind === 'loading' ? (
                    <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                  ) : (
                    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M12 19V5m0 0-6 6m6-6 6 6" />
                    </svg>
                  )}
                </button>
              </div>
            </form>
          </div>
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
 * 좁은 대화 컬럼(max-w-3xl)과 넓은 결과 패널(max-w-6xl)을 분리한 최신 스타일 AI Agent 페이지
 */