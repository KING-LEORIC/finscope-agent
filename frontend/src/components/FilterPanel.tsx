// 필터 입력 폼 로컬 상태 관리 목적
// - useState : 사용자가 입력 중인 조건을 즉시 조합해 검색 요청으로 전달
import { useState } from 'react';
// 검색 요청 스키마 타입 참조 목적
// - Currency, FsDiv, Period, SearchRequest, Sort : 계약과 일치하는 필터 값 제한
import type { Currency, FsDiv, Period, SearchRequest, Sort } from '../api/types';

/**
 * 기업명/코드, 통화, FS 구분, 기간, 핵심 지표 조건 및 정렬을 조합해 SearchRequest를 생성하는 필터 패널
 */

type FilterPanelProps = {
  disabled?: boolean;
  onSearch: (req: SearchRequest) => void;
  onReset: () => void;
};

/**
 * 탐색 화면 상단 검색·필터·정렬 조건 입력 폼 렌더링
 */
export function FilterPanel({ disabled = false, onSearch, onReset }: FilterPanelProps) {
  const [query, setQuery] = useState('');
  const [currency, setCurrency] = useState<Currency>('KRW');
  const [fsDiv, setFsDiv] = useState<'ALL' | FsDiv>('ALL');
  const [period, setPeriod] = useState<Period>('current');
  const [minOpMargin, setMinOpMargin] = useState('');
  const [maxDebtRatio, setMaxDebtRatio] = useState('');
  const [minRoe, setMinRoe] = useState('');
  const [revTrend, setRevTrend] = useState<'' | 'increasing' | 'decreasing'>('');
  const [sortKey, setSortKey] = useState<Sort['key']>('revenue');
  const [sortDir, setSortDir] = useState<Sort['direction']>('desc');

  /**
   * 폼 제출 시 유효한 숫자 필터와 추세 조건만 추려 SearchRequest 조립
   */
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const filters: NonNullable<SearchRequest['filters']> = [];
    // DecimalString 형식에 맞는 고정소수 문자열만 필터에 포함
    const decimalPattern = /^-?(0|[1-9][0-9]*)(\.[0-9]+)?$/;

    if (minOpMargin.trim() && decimalPattern.test(minOpMargin.trim())) {
      filters.push({ key: 'operating_margin', op: 'gte', value: minOpMargin.trim() });
    }
    if (maxDebtRatio.trim() && decimalPattern.test(maxDebtRatio.trim())) {
      filters.push({ key: 'debt_ratio', op: 'lte', value: maxDebtRatio.trim() });
    }
    if (minRoe.trim() && decimalPattern.test(minRoe.trim())) {
      filters.push({ key: 'roe', op: 'gte', value: minRoe.trim() });
    }

    const trends: NonNullable<SearchRequest['trends']> = [];
    if (revTrend) {
      trends.push({ key: 'revenue', direction: revTrend });
    }

    onSearch({
      query: query.trim(),
      currency,
      fs_div: fsDiv === 'ALL' ? null : fsDiv,
      period,
      filters,
      trends,
      sort: { key: sortKey, direction: sortDir },
      page: 1,
      page_size: 20,
    });
  };

  /**
   * 모든 입력값을 기본 KRW/당기/매출 내림차순 상태로 되돌리고 초기 목록 재요청
   */
  const handleReset = () => {
    setQuery('');
    setCurrency('KRW');
    setFsDiv('ALL');
    setPeriod('current');
    setMinOpMargin('');
    setMaxDebtRatio('');
    setMinRoe('');
    setRevTrend('');
    setSortKey('revenue');
    setSortDir('desc');
    onReset();
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-4 rounded-lg border border-slate-200 bg-white p-4 shadow-xs"
    >
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <label className="block text-xs font-medium text-slate-700">
          기업명 또는 코드
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="예: 삼성전자 또는 005930"
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none"
          />
        </label>

        <label className="block text-xs font-medium text-slate-700">
          통화
          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value as Currency)}
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="KRW">KRW</option>
            <option value="USD">USD</option>
            <option value="CNY">CNY</option>
            <option value="JPY">JPY</option>
          </select>
        </label>

        <label className="block text-xs font-medium text-slate-700">
          재무제표 구분
          <select
            value={fsDiv}
            onChange={(e) => setFsDiv(e.target.value as 'ALL' | FsDiv)}
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="ALL">전체 (CFS+OFS)</option>
            <option value="CFS">연결 (CFS)</option>
            <option value="OFS">별도 (OFS)</option>
          </select>
        </label>

        <label className="block text-xs font-medium text-slate-700">
          조회 기간
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value as Period)}
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="current">당기</option>
            <option value="previous">전기</option>
            <option value="two_back">전전기</option>
          </select>
        </label>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
        <label className="block text-xs font-medium text-slate-700">
          영업이익률 이상 (%)
          <input
            type="text"
            inputMode="decimal"
            value={minOpMargin}
            onChange={(e) => setMinOpMargin(e.target.value)}
            placeholder="예: 10"
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
        </label>

        <label className="block text-xs font-medium text-slate-700">
          부채비율 이하 (%)
          <input
            type="text"
            inputMode="decimal"
            value={maxDebtRatio}
            onChange={(e) => setMaxDebtRatio(e.target.value)}
            placeholder="예: 100"
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
        </label>

        <label className="block text-xs font-medium text-slate-700">
          ROE 이상 (%)
          <input
            type="text"
            inputMode="decimal"
            value={minRoe}
            onChange={(e) => setMinRoe(e.target.value)}
            placeholder="예: 10"
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
        </label>

        <label className="block text-xs font-medium text-slate-700">
          3기간 매출 추세
          <select
            value={revTrend}
            onChange={(e) => setRevTrend(e.target.value as '' | 'increasing' | 'decreasing')}
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="">조건 없음</option>
            <option value="increasing">3기간 연속 증가</option>
            <option value="decreasing">3기간 연속 감소</option>
          </select>
        </label>

        <div className="grid grid-cols-2 gap-2">
          <label className="block text-xs font-medium text-slate-700">
            정렬 기준
            <select
              value={sortKey}
              onChange={(e) => setSortKey(e.target.value as Sort['key'])}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
            >
              <option value="revenue">매출액</option>
              <option value="operating_income">영업이익</option>
              <option value="operating_margin">영업이익률</option>
              <option value="debt_ratio">부채비율</option>
              <option value="roe">ROE</option>
              <option value="corp_name">기업명</option>
            </select>
          </label>
          <label className="block text-xs font-medium text-slate-700">
            방향
            <select
              value={sortDir}
              onChange={(e) => setSortDir(e.target.value as Sort['direction'])}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
            >
              <option value="desc">내림차순</option>
              <option value="asc">오름차순</option>
            </select>
          </label>
        </div>
      </div>

      <div className="flex justify-end gap-2">
        <button
          type="button"
          onClick={handleReset}
          disabled={disabled}
          className="rounded-md border border-slate-300 bg-white px-4 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
        >
          초기화
        </button>
        <button
          type="submit"
          disabled={disabled}
          className="rounded-md bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          조건 검색
        </button>
      </div>
    </form>
  );
}

/**
 * DecimalString 형식 검증과 page=1 리셋을 폼 계층에서 보장해 불필요한 422 오류와 페이지 꼬임을 방지하는 컴포넌트
 */