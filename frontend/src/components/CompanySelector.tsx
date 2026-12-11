// 비교 대상 추가를 위한 기업 검색·자동완성·기업명 캐시 상태 관리 목적
// - useCallback, useEffect, useState : 빈 검색어 기본 후보 노출, 디바운스 자동완성, 칩 기업명 병기 처리
import { useCallback, useEffect, useState } from 'react';
// 기업 검색 API 호출 목적
// - apiClient : 비교 화면에서도 직접 기업명/코드로 후보를 검색해 추가
import { apiClient } from '../api/client';
// 검색 결과 기업 타입 참조 목적
// - CompanyRef : 선택 후보의 기업명·코드·통화·FS 정보 표시
import type { CompanyRef } from '../api/types';

/**
 * 2~5개 비교 대상 기업을 추가·제거하고 빈 검색어 후보 추천, 자동완성, 기준 일치 우선 정렬 및 기업명 칩 표시를 제공하는 선택기 컴포넌트
 */

type CompanySelectorProps = {
  selectedCodes: string[];
  onAdd: (corpCode: string) => void;
  onRemove: (corpCode: string) => void;
};

/**
 * 선택된 기업 배지 목록(기업명 병기)과 실시간 비교 후보 검색·추가 UI 렌더링
 */
export function CompanySelector({ selectedCodes, onAdd, onRemove }: CompanySelectorProps) {
  const [query, setQuery] = useState('');
  const [candidates, setCandidates] = useState<CompanyRef[]>([]);
  const [searching, setSearching] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  // 선택된 기업 코드에 대응하는 기업명·통화·FS 정보를 캐시해 칩에 이름 표시 및 기준 비교에 활용
  const [companyMap, setCompanyMap] = useState<Record<string, CompanyRef>>({});

  /**
   * 검색 결과에서 받은 기업 정보를 캐시에 병합
   */
  const rememberCompanies = useCallback((items: CompanyRef[]) => {
    if (items.length === 0) return;
    setCompanyMap((prev) => {
      const next = { ...prev };
      let changed = false;
      for (const item of items) {
        if (!next[item.corp_code]) {
          next[item.corp_code] = item;
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, []);

  /**
   * 기업명 또는 코드로 비교 후보 조회(빈 검색어일 때는 기본 상위 10개 기업 추천)
   */
  const fetchCandidates = useCallback(
    async (rawQuery: string) => {
      const trimmed = rawQuery.trim();
      setSearching(true);
      setNotice(null);
      try {
        const res = await apiClient.search(
          trimmed ? { query: trimmed, page_size: 10 } : { page_size: 10 }
        );
        const list = res.rows.map((r) => r.company);
        rememberCompanies(list);
        setCandidates(list);
        if (list.length === 0) {
          setNotice('일치하는 기업을 찾지 못했습니다.');
        }
      } catch {
        setNotice('기업 검색 중 오류가 발생했습니다.');
      } finally {
        setSearching(false);
      }
    },
    [rememberCompanies]
  );

  // 이미 선택된 기업 코드 중 이름이 캐시에 없는 항목은 상세 조회로 기업명·기준 정보 보충
  useEffect(() => {
    const missing = selectedCodes.filter((code) => !companyMap[code]);
    if (missing.length === 0) return;

    let cancelled = false;
    Promise.all(
      missing.map((code) =>
        apiClient
          .detail(code)
          .then((d) => d.company)
          .catch(() => null)
      )
    ).then((loaded) => {
      if (cancelled) return;
      const valid = loaded.filter((c): c is CompanyRef => c !== null);
      rememberCompanies(valid);
    });

    return () => {
      cancelled = true;
    };
  }, [selectedCodes, companyMap, rememberCompanies]);

  // 검색어 입력 시 250ms 디바운스로 자동완성 후보 조회(검색어가 비어 있으면 자동 팝업은 유지/생략)
  useEffect(() => {
    if (!query.trim()) return;
    const timer = window.setTimeout(() => {
      void fetchCandidates(query);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [query, fetchCandidates]);

  /**
   * 폼 제출 시 빈 검색어여도 기본 후보 10개를 조회해 노출
   */
  const handleLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    await fetchCandidates(query);
  };

  /**
   * 중복 코드 및 최대 5개 상한 검증 후 기업 추가
   */
  const handleSelectCandidate = (company: CompanyRef) => {
    rememberCompanies([company]);
    if (selectedCodes.includes(company.corp_code)) {
      setNotice('이미 선택된 기업입니다.');
      return;
    }
    if (selectedCodes.length >= 5) {
      setNotice('비교는 최대 5개 기업까지 가능합니다.');
      return;
    }
    setNotice(null);
    onAdd(company.corp_code);
  };

  const baseCompany = selectedCodes.length > 0 ? companyMap[selectedCodes[0]] : undefined;

  // 기준 기업이 정해진 경우 동일 통화·FS 기업을 먼저 정렬해 노출
  const sortedCandidates = [...candidates].sort((a, b) => {
    if (!baseCompany) return 0;
    const aMatch = a.fs_div === baseCompany.fs_div && a.currency === baseCompany.currency ? 0 : 1;
    const bMatch = b.fs_div === baseCompany.fs_div && b.currency === baseCompany.currency ? 0 : 1;
    return aMatch - bMatch;
  });

  return (
    <div className="fs-card space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold">
          선택된 비교 기업 ({selectedCodes.length}/5)
        </span>
        <span className="fs-muted text-xs">
          동일 통화·동일 재무제표(CFS/OFS) 기업끼리만 비교 가능합니다.
        </span>
      </div>

      <div className="flex flex-wrap gap-2">
        {selectedCodes.map((code, idx) => {
          const info = companyMap[code];
          const label = info ? `${info.corp_name} (${code})` : code;
          return (
            <span
              key={code}
              className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium"
              style={{
                backgroundColor: 'var(--fs-accent-soft)',
                borderColor: 'var(--fs-border)',
                color: 'var(--fs-accent-text)',
              }}
            >
              {idx === 0 ? '기준: ' : ''}
              {label}
              <button
                type="button"
                onClick={() => onRemove(code)}
                aria-label={`${label} 선택 해제`}
                className="ml-1 opacity-75 hover:opacity-100"
              >
                ×
              </button>
            </span>
          );
        })}
        {selectedCodes.length < 2 && (
          <span className="text-xs text-amber-700">비교를 시작하려면 최소 2개 기업을 선택하세요.</span>
        )}
      </div>

      <form onSubmit={handleLookup} className="flex gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => {
            if (candidates.length === 0 && !query.trim()) {
              void fetchCandidates('');
            }
          }}
          placeholder="기업명 또는 코드 입력 (빈 칸으로 클릭·검색 시 추천 목록 표시)"
          className="fs-input flex-1 rounded-md px-3 py-1.5 text-sm"
        />
        <button
          type="submit"
          disabled={searching}
          className="fs-input rounded-md px-3 py-1.5 text-sm font-medium hover:opacity-80 disabled:opacity-50"
        >
          {searching ? '검색 중...' : '후보 찾기'}
        </button>
      </form>

      {notice && <p className="text-xs text-amber-700">{notice}</p>}

      {sortedCandidates.length > 0 && (
        <div className="flex flex-wrap gap-2 pt-1">
          {sortedCandidates.map((c) => {
            const isSelected = selectedCodes.includes(c.corp_code);
            const isMismatch =
              baseCompany !== undefined &&
              (c.fs_div !== baseCompany.fs_div || c.currency !== baseCompany.currency);
            return (
              <button
                key={c.corp_code}
                type="button"
                disabled={isSelected}
                onClick={() => handleSelectCandidate(c)}
                className={`rounded border px-2.5 py-1 text-xs transition-colors ${
                  isSelected
                    ? 'fs-subtle fs-muted cursor-default opacity-50'
                    : isMismatch
                      ? 'fs-subtle fs-muted opacity-65 hover:opacity-100'
                      : 'fs-input hover:opacity-90'
                }`}
              >
                {isSelected ? '✓ ' : '+ '}
                {c.corp_name} ({c.corp_code} · {c.fs_div}/{c.currency})
                {isMismatch ? ' · 기준 다름' : ''}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

/**
 * 탐색 화면뿐 아니라 비교 화면 내에서도 빈 검색어 추천·자동완성·기준 일치 정렬을 통해 2~5개 기업 구성을 즉시 수정할 수 있게 분리한 선택기 컴포넌트
 */