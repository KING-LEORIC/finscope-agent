/// <reference types="vite/client" />
// 테마 상태 유지 및 DOM data-theme 속성 동기화 목적
import { useEffect, useState } from 'react';
// React Router 내비게이션 링크 및 자식 라우트 슬롯 렌더링 목적
import { NavLink, Outlet } from 'react-router-dom';
// 금액 단위 미검증 안내 상수 참조 목적
import { UNVERIFIED_SCALE_NOTICE } from '../utils/formatters';

/**
 * 상단 내비게이션, 실시간 디자인 비교 스위치(시안 A/B/C) 및 공통 경고를 제공하는 앱 레이아웃
 */

export type DesignTheme = 'a' | 'b' | 'c';

type LayoutProps = {
  selectedCount: number;
};

const THEME_OPTIONS: Array<{ id: DesignTheme; label: string }> = [
  { id: 'a', label: '시안 A · 핀테크' },
  { id: 'b', label: '시안 B · 다크' },
  { id: 'c', label: '시안 C · 미니멀' },
];

/**
 * 상단 헤더 메뉴, 테마 비교 스위치 및 본문 컨테이너 렌더링
 */
export function Layout({ selectedCount }: LayoutProps) {
  const isMock = import.meta.env.VITE_API_MODE === 'mock';
  const [theme, setTheme] = useState<DesignTheme>(() => {
    const saved = localStorage.getItem('finsight_theme');
    return saved === 'a' || saved === 'b' || saved === 'c' ? saved : 'a';
  });

  // 선택된 시안을 html[data-theme]와 localStorage에 즉시 반영해 새로고침 후에도 유지
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('finsight_theme', theme);
  }, [theme]);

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
            {/* 팀원 간 시안 비교용 실시간 테마 전환 스위치 */}
            <div
              role="group"
              aria-label="디자인 시안 선택"
              className="flex items-center rounded-lg border p-0.5"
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
 * Outlet context로 현재 테마(theme)를 하위 페이지에 전달해 색상뿐 아니라 레이아웃 구조까지 비교 가능하게 한 설계
 */