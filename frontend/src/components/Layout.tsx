/// <reference types="vite/client" />
// 테마·채팅 목록 상태 동기화 목적
import { useEffect, useState } from 'react';
// React Router 내비게이션 링크, 현재 경로, 프로그래밍 이동 및 자식 라우트 슬롯 렌더링 목적
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
// 금액 단위 미검증 안내 상수 참조 목적
import { UNVERIFIED_SCALE_NOTICE } from '../utils/formatters';
// 시안 E 좌측 사이드바용 채팅 세션 저장소 연동 목적
import {
  type ChatSession,
  deleteSession,
  getActiveSessionId,
  loadSessions,
  setActiveSessionId,
  subscribeChatHistory,
} from '../utils/chatHistory';

/**
- 상단 내비게이션(시안 A/B/C), 메뉴형 스튜디오(시안 D), 사이드바 채팅 통합형(시안 E)을 제공하는 앱 레이아웃
 */

export type DesignTheme = 'a' | 'b' | 'c' | 'd' | 'e';

type LayoutProps = {
  selectedCount: number;
};

const THEME_OPTIONS: Array<{ id: DesignTheme; label: string }> = [
  { id: 'a', label: '시안 A · 핀테크' },
  { id: 'b', label: '시안 B · AI 코파일럿' },
  { id: 'c', label: '시안 C · AI 커맨드' },
  { id: 'd', label: '시안 D · AI 스튜디오' },
  { id: 'e', label: '시안 E · 사이드바 채팅' },
];

/**
- 현재 URL 경로에 대응하는 브레드크럼 라벨 반환
 */
function routeLabel(pathname: string): string {
  if (pathname.startsWith('/companies/')) return '기업 상세';
  if (pathname.startsWith('/compare')) return '기업 비교';
  if (pathname.startsWith('/agent')) return 'AI Agent';
  return '기업 탐색';
}

/**
- 시안별 셸 구조(상단 헤더형 vs 뷰포트 고정 사이드바형)와 테마 스위치·채팅 사이드바 렌더링
 */
export function Layout({ selectedCount }: LayoutProps) {
  const isMock = import.meta.env.VITE_API_MODE === 'mock';
  const location = useLocation();
  const navigate = useNavigate();

  const [theme, setTheme] = useState<DesignTheme>(() => {
    const saved = localStorage.getItem('finsight_theme');
    return saved === 'a' || saved === 'b' || saved === 'c' || saved === 'd' || saved === 'e' ? saved : 'a';
  });
  const [chatSessions, setChatSessions] = useState<ChatSession[]>(() => loadSessions());
  const [activeChatId, setActiveChatId] = useState<string | null>(() => getActiveSessionId());

  useEffect(() => {
    // 시안 E는 시안 D의 디자인 토큰(data-theme="d")을 공유
    document.documentElement.setAttribute('data-theme', theme === 'e' ? 'd' : theme);
    localStorage.setItem('finsight_theme', theme);
  }, [theme]);

  useEffect(() => {
    return subscribeChatHistory(() => {
      setChatSessions(loadSessions());
      setActiveChatId(getActiveSessionId());
    });
  }, []);

  const handleNewChat = () => {
    setActiveSessionId(null);
    navigate('/agent', { state: { newChat: Date.now() } });
  };

  const handleSelectChat = (sessionId: string) => {
    setActiveSessionId(sessionId);
    navigate('/agent', { state: { selectSessionId: sessionId } });
  };

  const handleDeleteChat = (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    deleteSession(sessionId);
  };

  const themeSwitcher = (
    <div
      role="group"
      aria-label="디자인 시안 선택"
      className="flex flex-wrap items-center rounded-lg border p-0.5"
      style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
    >
      {THEME_OPTIONS.map((opt) => {
        const active = theme === opt.id;
        return (
          <button
            key={opt.id}
            type="button"
            onClick={() => setTheme(opt.id)}
            className={`rounded-md px-2.5 py-1 text-xs font-medium transition-all ${
              active ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
            }`}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );

  // 시안 D/E: 좌측 사이드바를 뷰포트 높이(h-screen sticky)에 고정하고, 시안 E에서는 새 채팅·최근 채팅 목록을 함께 표시
  if (theme === 'd' || theme === 'e') {
    return (
      <div className="flex min-h-screen" style={{ backgroundColor: 'var(--fs-bg-page)', color: 'var(--fs-text-main)' }}>
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col justify-between bg-[#0e1526] p-4 text-slate-200 lg:flex">
          <div className="flex min-h-0 flex-1 flex-col gap-5 overflow-hidden">
            <div className="flex items-center gap-2.5 px-1 pt-1">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-black text-white">
                F
              </span>
              <div>
                <p className="text-sm font-bold tracking-tight text-white">FinSight AI</p>
                <p className="text-[10px] tracking-widest text-slate-400">FINANCIAL WORKSPACE</p>
              </div>
            </div>

            {theme === 'e' ? (
              <button
                type="button"
                onClick={handleNewChat}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-2.5 text-xs font-bold text-white shadow-sm transition-colors hover:bg-indigo-500"
              >
                <span>+</span>
                <span>새 채팅</span>
              </button>
            ) : (
              <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/50 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-bold tracking-wider text-indigo-300">AI AGENT READY</span>
                  <span className="h-2 w-2 rounded-full bg-indigo-400" />
                </div>
                <p className="mt-1 text-xs font-semibold text-white">자연어 재무 탐색·비교</p>
                <p className="mt-0.5 text-[11px] text-slate-400">질문으로 필터와 요약 동시 실행</p>
              </div>
            )}

            <div className="space-y-1.5">
              <p className="px-2 text-[10px] font-semibold tracking-widest text-slate-500">WORKSPACE</p>
              <nav aria-label="주 메뉴" className="space-y-1">
                <NavLink
                  to="/"
                  end
                  className={({ isActive }) =>
                    `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-300 hover:bg-slate-800/70'
                    }`
                  }
                >
                  <span>기업 탐색</span>
                </NavLink>
                <NavLink
                  to="/compare"
                  className={({ isActive }) =>
                    `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-300 hover:bg-slate-800/70'
                    }`
                  }
                >
                  <span>기업 비교</span>
                  {selectedCount > 0 && (
                    <span className="rounded-full bg-white/15 px-2 py-0.5 text-xs">{selectedCount}</span>
                  )}
                </NavLink>
                <NavLink
                  to="/agent"
                  className={({ isActive }) =>
                    `flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-indigo-600 text-white shadow-sm'
                        : 'border border-indigo-500/30 bg-indigo-950/40 text-indigo-200 hover:bg-indigo-900/50'
                    }`
                  }
                >
                  <span>AI Agent</span>
                  <span className="rounded bg-indigo-500/30 px-1.5 py-0.5 text-[10px] font-bold text-indigo-200">
                    AI
                  </span>
                </NavLink>
              </nav>
            </div>

            {theme === 'e' && (
              <div className="flex min-h-0 flex-1 flex-col gap-1.5 overflow-hidden">
                <p className="px-2 text-[10px] font-semibold tracking-widest text-slate-500">RECENT CHATS</p>
                <div className="flex-1 space-y-1 overflow-y-auto pr-1">
                  {chatSessions.length === 0 ? (
                    <p className="px-2 py-2 text-[11px] text-slate-500">저장된 대화가 없습니다.</p>
                  ) : (
                    chatSessions.slice(0, 15).map((s) => {
                      const isCurrent = location.pathname.startsWith('/agent') && activeChatId === s.id;
                      return (
                        <div
                          key={s.id}
                          role="button"
                          tabIndex={0}
                          onClick={() => handleSelectChat(s.id)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              handleSelectChat(s.id);
                            }
                          }}
                          className={`group flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
                            isCurrent
                              ? 'bg-slate-800 font-semibold text-white'
                              : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
                          }`}
                        >
                          <span className="truncate">{s.title}</span>
                          <button
                            type="button"
                            aria-label={`${s.title} 삭제`}
                            onClick={(e) => handleDeleteChat(e, s.id)}
                            className="shrink-0 rounded px-1 text-[11px] text-slate-500 opacity-0 transition-opacity hover:text-red-300 group-hover:opacity-100"
                          >
                            ×
                          </button>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            )}
          </div>

          <div className="mt-3 shrink-0 rounded-xl border border-slate-800 bg-slate-900/90 p-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-200">{isMock ? 'Mock 연결' : 'API 연결'}</span>
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
            </div>
            <p className="mt-0.5 text-[11px] text-slate-400">
              {isMock ? '합성 시나리오 활성' : 'FastAPI 서버 연결됨'}
            </p>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header
            className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b px-6 py-3 backdrop-blur-md"
            style={{ backgroundColor: 'var(--fs-bg-header)', borderColor: 'var(--fs-border)' }}
          >
            <div className="flex items-center gap-2 text-xs">
              <span className="fs-muted">Workspace</span>
              <span className="fs-muted">/</span>
              <span className="font-semibold">{routeLabel(location.pathname)}</span>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              {themeSwitcher}
              <span className="rounded-full border border-amber-300/60 bg-amber-500/10 px-2.5 py-1 font-medium text-amber-600">
                {UNVERIFIED_SCALE_NOTICE}
              </span>
            </div>
          </header>

          <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-6">
            <Outlet context={{ theme }} />
          </main>
        </div>
      </div>
    );
  }

  // 시안 A/B/C: 상단 헤더 내비게이션 레이아웃
  return (
    <div className="min-h-screen transition-colors" style={{ backgroundColor: 'var(--fs-bg-page)', color: 'var(--fs-text-main)' }}>
      <header
        className="sticky top-0 z-30 border-b backdrop-blur-md"
        style={{ backgroundColor: 'var(--fs-bg-header)', borderColor: 'var(--fs-border)' }}
      >
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-2">
              <span
                className="flex h-8 w-8 items-center justify-center rounded-lg text-sm font-black text-white"
                style={{ backgroundColor: 'var(--fs-accent)' }}
              >
                F
              </span>
              <span className="text-lg font-bold tracking-tight">FinSight AI</span>
            </div>

            <nav aria-label="주 메뉴" className="flex items-center gap-1.5">
              <NavLink
                to="/"
                end
                className={({ isActive }) =>
                  `rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
                    isActive ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
                  }`
                }
              >
                기업 탐색
              </NavLink>
              <NavLink
                to="/compare"
                className={({ isActive }) =>
                  `rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
                    isActive ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
                  }`
                }
              >
                기업 비교{selectedCount > 0 ? ` (${selectedCount})` : ''}
              </NavLink>
              <NavLink
                to="/agent"
                className={({ isActive }) =>
                  `rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
                    isActive ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
                  }`
                }
              >
                AI Agent
              </NavLink>
            </nav>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            {themeSwitcher}
            <span className="rounded-full border border-amber-300/60 bg-amber-500/10 px-2.5 py-1 font-medium text-amber-600">
              {UNVERIFIED_SCALE_NOTICE}
            </span>
            {isMock && (
              <span
                className="rounded-full border px-2.5 py-1 font-medium"
                style={{
                  backgroundColor: 'var(--fs-accent-soft)',
                  color: 'var(--fs-accent-text)',
                  borderColor: 'var(--fs-border)',
                }}
              >
                Mock 모드
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6">
        <Outlet context={{ theme }} />
      </main>
    </div>
  );
}

/**
- 시안 D(메뉴형)와 시안 E(사이드바 채팅 통합형)를 나란히 비교할 수 있도록 확장한 앱 레이아웃
 */