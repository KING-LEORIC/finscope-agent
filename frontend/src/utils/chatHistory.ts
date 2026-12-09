// Agent 대화 세션·응답·문맥 계약 타입 참조 목적
import type { AgentResponse, Context } from '../api/types';

/**
- AI Agent 대화 세션의 localStorage 저장·조회·용량 제한 정리 및 화면 간 동기화를 담당하는 유틸리티
 */

export type ChatEntry = {
  id: number;
  question: string;
  response?: AgentResponse;
  error?: string;
  createdAt: string;
};

export type ChatSession = {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  context: Context;
  entries: ChatEntry[];
};

const SESSIONS_KEY = 'finsight_agent_sessions_v1';
const ACTIVE_SESSION_KEY = 'finsight_agent_active_session_v1';
const CHAT_SYNC_EVENT = 'finsight:chat-history-changed';
const MAX_SESSIONS = 25;

/**
- 변경 사항을 Layout과 AgentPage 등 구독 컴포넌트에 전파
 */
function notifyHistoryChanged(): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event(CHAT_SYNC_EVENT));
  }
}

/**
- 첫 질문 문자열을 사이드바·목록용 짧은 세션 제목으로 변환
 */
export function buildSessionTitle(question: string): string {
  const normalized = question.trim().replace(/\s+/g, ' ');
  if (!normalized) return '새 대화';
  return normalized.length > 26 ? `${normalized.slice(0, 26)}...` : normalized;
}

/**
- 저장된 전체 채팅 세션 목록 조회 (손상된 JSON 방어)
 */
export function loadSessions(): ChatSession[] {
  try {
    const raw = localStorage.getItem(SESSIONS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as ChatSession[]) : [];
  } catch {
    return [];
  }
}

/**
- localStorage 용량 초과(QuotaExceededError) 시 오래된 세션의 대용량 표 데이터를 비워 저장 공간 확보
 */
function compactSessionsForQuota(sessions: ChatSession[]): ChatSession[] {
  return sessions.slice(0, 12).map((session, sIdx) => ({
    ...session,
    entries: session.entries.map((entry) => {
      if (sIdx < 3 || !entry.response) return entry;
      return {
        ...entry,
        response: {
          ...entry.response,
          search: null,
          detail: null,
          comparison: null,
        },
      };
    }),
  }));
}

/**
- 세션 목록을 최신순 최대 개수(MAX_SESSIONS)로 정리해 localStorage에 저장
 */
export function saveSessions(sessions: ChatSession[]): ChatSession[] {
  const trimmed = [...sessions]
    .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
    .slice(0, MAX_SESSIONS);

  try {
    localStorage.setItem(SESSIONS_KEY, JSON.stringify(trimmed));
  } catch {
    const compacted = compactSessionsForQuota(trimmed);
    try {
      localStorage.setItem(SESSIONS_KEY, JSON.stringify(compacted));
      notifyHistoryChanged();
      return compacted;
    } catch {
      return trimmed;
    }
  }

  notifyHistoryChanged();
  return trimmed;
}

/**
- 현재 선택된 활성 세션 ID 조회
 */
export function getActiveSessionId(): string | null {
  try {
    return localStorage.getItem(ACTIVE_SESSION_KEY);
  } catch {
    return null;
  }
}

/**
- 현재 활성 세션 ID 저장 및 구독자 동기화
 */
export function setActiveSessionId(sessionId: string | null): void {
  try {
    if (sessionId) {
      localStorage.setItem(ACTIVE_SESSION_KEY, sessionId);
    } else {
      localStorage.removeItem(ACTIVE_SESSION_KEY);
    }
  } catch {
    // 저장소 접근 제한 환경에서는 메모리 상태만 유지
  }
  notifyHistoryChanged();
}

/**
- 지정 세션 또는 신규 세션에 질의·응답 엔트리를 추가하고 최신순으로 갱신
 */
export function appendEntryToSession(
  sessionId: string | null,
  entry: ChatEntry,
  nextContext: Context | null,
  fallbackCorpCodes: string[]
): ChatSession {
  const now = new Date().toISOString();
  const current = loadSessions();
  const target = sessionId ? current.find((s) => s.id === sessionId) : undefined;

  let updatedSession: ChatSession;
  let rest: ChatSession[];

  if (target) {
    updatedSession = {
      ...target,
      title: target.entries.length === 0 ? buildSessionTitle(entry.question) : target.title,
      updatedAt: now,
      context: nextContext ?? target.context,
      entries: [...target.entries, entry],
    };
    rest = current.filter((s) => s.id !== target.id);
  } else {
    const newId = `chat-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    updatedSession = {
      id: newId,
      title: buildSessionTitle(entry.question),
      createdAt: now,
      updatedAt: now,
      context: nextContext ?? { corp_codes: fallbackCorpCodes.slice(0, 5), last_intent: null },
      entries: [entry],
    };
    rest = current;
  }

  saveSessions([updatedSession, ...rest]);
  setActiveSessionId(updatedSession.id);
  return updatedSession;
}

/**
- 특정 채팅 세션 삭제 및 활성 세션 정리
 */
export function deleteSession(sessionId: string): ChatSession[] {
  const next = loadSessions().filter((s) => s.id !== sessionId);
  saveSessions(next);

  if (getActiveSessionId() === sessionId) {
    setActiveSessionId(next[0]?.id ?? null);
  }
  return next;
}

/**
- 채팅 세션 변경 이벤트 구독 및 해제 함수 반환
 */
export function subscribeChatHistory(listener: () => void): () => void {
  if (typeof window === 'undefined') return () => {};
  const onStorage = (e: StorageEvent) => {
    if (e.key === SESSIONS_KEY || e.key === ACTIVE_SESSION_KEY) {
      listener();
    }
  };
  window.addEventListener(CHAT_SYNC_EVENT, listener);
  window.addEventListener('storage', onStorage);
  return () => {
    window.removeEventListener(CHAT_SYNC_EVENT, listener);
    window.removeEventListener('storage', onStorage);
  };
}

/**
- 백엔드 변경 없이 프론트엔드 단독으로 대화 이력·문맥 복원·용량 방어를 수행하는 채팅 저장소 모듈
 */