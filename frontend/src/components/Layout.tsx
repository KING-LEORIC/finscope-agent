/// <reference types="vite/client" />
// 테마 상태 유지 및 DOM data-theme 속성 동기화 목적
import { useEffect, useState } from 'react';
// React Router 내비게이션 링크, 현재 경로 및 자식 라우트 슬롯 렌더링 목적
import { NavLink, Outlet, useLocation } from 'react-router-dom';
// 금액 단위 미검증 안내 상수 참조 목적
import { UNVERIFIED_SCALE_NOTICE } from '../utils/formatters';

/**
 * 상단 내비게이션(시안 A/B/C)과 좌측 딥 네이비 고정 사이드바(시안 D)를 전환 제공하는 앱 레이아웃
 */

export type DesignTheme = 'a' | 'b' | 'c' | 'd';

type LayoutProps = {
  selectedCount: number;
};

const THEME_OPTIONS: Array<{ id: DesignTheme; label: string }> = [
  { id: 'a', label: '시안 A · 핀테크' },
  { id: 'b', label: '시안 B · 다크' },
  { id: 'c', label: '시안 C · 미니멀' },
  { id: 'd', label: '시안 D · 스튜디오' },
];

/**
 * 현재 URL 경로에 대응하는 브레드크럼 라벨 반환
 */
function routeLabel(pathname: string): string {
  if (pathname.startsWith('/companies/')) return '기업 상세';
  if (pathname.startsWith('/compare')) return '기업 비교';
  if (pathname.startsWith('/agent')) return 'AI Agent';
  return '기업 탐색';
}

/**
 * 시안별 셸 구조(상단 헤더형 vs 좌측 사이드바 워크스페이스형)와 테마 스위치 렌더링
 */
export function Layout({ selectedCount }: LayoutProps) {
  const isMock = import.meta.env.VITE_API_MODE === 'mock';
  const location = useLocation();
  const [theme, setTheme] = useState<DesignTheme>(() => {
    const saved = localStorage.getItem('finsight_theme');
    return saved === 'a' || saved === 'b' || saved === 'c' || saved === 'd' ? saved : 'a';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('finsight_theme', theme);
  }, [theme]);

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

  // 시안 D: 첨부된 reportstudio 스타일의 좌측 딥 네이비 사이드바 + 우측 밝은 워크스페이스
  if (theme === 'd') {
    return (
      <div className="flex min-h-screen" style={{ backgroundColor: 'var(--fs-bg-page)', color: 'var(--fs-text-main)' }}>
        <aside className="hidden w-64 shrink-0 flex-col justify-between bg-[#0e1526] p-4 text-slate-200 lg:flex">
          <div className="space-y-6">
            {/* 좌측 상단 브랜드 헤더 */}
            <div className="flex items-center gap-2.5 px-1 pt-1">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-black text-white">
                F
              </span>
              <div>
                <p className="text-sm font-bold tracking-tight text-white">FinSight AI</p>
                <p className="text-[10px] tracking-widest text-slate-400">FINANCIAL WORKSPACE</p>
              </div>
            </div>

            {/* 워크스페이스 컨텍스트 박스 */}
            <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-3">
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600/30 text-xs font-bold text-indigo-300">
                  D
                </span>
                <div>
                  <p className="text-xs font-semibold text-white">2025 DART Workspace</p>
                  <p className="text-[11px] text-slate-400">Financial analysis</p>
                </div>
              </div>
            </div>

            {/* WORKSPACE 메뉴 */}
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
                      isActive ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-300 hover:bg-slate-800/70'
                    }`
                  }
                >
                  <span>AI Agent</span>
                </NavLink>
              </nav>
            </div>
          </div>

          {/* 좌측 하단 API 연결 상태 카드 */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/90 p-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-200">{isMock ? 'Mock 연결' : 'API 연결'}</span>
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
            </div>
            <p className="mt-0.5 text-[11px] text-slate-400">
              {isMock ? '합성 시나리오 활성' : 'FastAPI 서버 연결됨'}
            </p>
          </div>
        </aside>

        {/* 우측 상단 브레드크럼 바 + 메인 캔버스 */}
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
 * 시안 D 선택 시 셸 구조 자체를 좌측 딥 네이비 사이드바 워크스페이스로 전환해 4종 시안 비교 폭을 넓힌 레이아웃
 */