// 비교 대상 추가를 위한 기업 검색 입력 상태 관리 목적
// - useState : 검색어 입력 및 중복·개수 제한 안내 메시지 관리
import { useState } from 'react';
// 기업 검색 API 호출 목적
// - apiClient : 비교 화면에서도 직접 기업명/코드로 후보를 검색해 추가
import { apiClient } from '../api/client';
// 검색 결과 기업 타입 참조 목적
// - CompanyRef : 선택 후보의 기업명·코드·통화·FS 정보 표시
import type { CompanyRef } from '../api/types';

/**
 * 2~5개 비교 대상 기업을 추가·제거하고 중복 및 통화/FS 불일치 가능성을 안내하는 선택기 컴포넌트
 */

type CompanySelectorProps = {
  selectedCodes: string[];
  onAdd: (corpCode: string) => void;
  onRemove: (corpCode: string) => void;
};

/**
 * 선택된 기업 배지 목록과 비교 후보 검색·추가 UI 렌더링
 */
export function CompanySelector({ selectedCodes, onAdd, onRemove }: CompanySelectorProps) {
  const [query, setQuery] = useState('');
  const [candidates, setCandidates] = useState<CompanyRef[]>([]);
  const [searching, setSearching] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  /**
   * 입력된 기업명 또는 8자리 코드로 비교 후보 조회
   */
  const handleLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;

    setSearching(true);
    setNotice(null);
    try {
      const res = await apiClient.search({ query: trimmed, page_size: 10 });
      setCandidates(res.rows.map((r) => r.company));
      if (res.rows.length === 0) {
        setNotice('일치하는 기업을 찾지 못했습니다.');
      }
    } catch {
      setNotice('기업 검색 중 오류가 발생했습니다.');
    } finally {
      setSearching(false);
    }
  };

  /**
   * 중복 코드 및 최대 5개 상한 검증 후 기업 추가
   */
  const handleSelectCandidate = (code: string) => {
    if (selectedCodes.includes(code)) {
      setNotice('이미 선택된 기업입니다.');
      return;
    }
    if (selectedCodes.length >= 5) {
      setNotice('비교는 최대 5개 기업까지 가능합니다.');
      return;
    }
    setNotice(null);
    onAdd(code);
  };

  return (
    <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-slate-800">
          선택된 비교 기업 ({selectedCodes.length}/5)
        </span>
        <span className="text-xs text-slate-500">
          동일 통화·동일 재무제표(CFS/OFS) 기업끼리만 비교 가능합니다.
        </span>
      </div>

      <div className="flex flex-wrap gap-2">
        {selectedCodes.map((code, idx) => (
          <span
            key={code}
            className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-800 border border-blue-200"
          >
            {idx === 0 ? '기준: ' : ''}
            {code}
            <button
              type="button"
              onClick={() => onRemove(code)}
              aria-label={`${code} 선택 해제`}
              className="ml-1 text-blue-600 hover:text-blue-900"
            >
              ×
            </button>
          </span>
        ))}
        {selectedCodes.length < 2 && (
          <span className="text-xs text-amber-700">비교를 시작하려면 최소 2개 기업을 선택하세요.</span>
        )}
      </div>

      <form onSubmit={handleLookup} className="flex gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="추가할 기업명 또는 코드 검색"
          className="flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
        />
        <button
          type="submit"
          disabled={searching}
          className="rounded-md border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
        >
          {searching ? '검색 중...' : '후보 찾기'}
        </button>
      </form>

      {notice && <p className="text-xs text-amber-700">{notice}</p>}

      {candidates.length > 0 && (
        <div className="flex flex-wrap gap-2 pt-1">
          {candidates.map((c) => (
            <button
              key={c.corp_code}
              type="button"
              onClick={() => handleSelectCandidate(c.corp_code)}
              className="rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700 hover:bg-blue-50 hover:border-blue-300"
            >
              + {c.corp_name} ({c.corp_code} · {c.fs_div}/{c.currency})
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/**
 * 탐색 화면뿐 아니라 비교 화면 내에서도 2~5개 기업 구성을 즉시 수정할 수 있게 분리한 선택기 컴포넌트
 */