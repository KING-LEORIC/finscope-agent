// 필터 입력 폼 로컬 상태 및 금액 단위 검증 상태 관리 목적
import { useState } from 'react';
// 금액 필터 입력을 기본 통화 단위 문자열로 정확 변환 목적
// - DisplayScale, toBaseAmount : 원문/만/억/조 입력을 128자 이내 DecimalString으로 변환
import { type DisplayScale, toBaseAmount } from '../utils/formatters';
// 검색 요청 스키마 타입 참조 목적
import type { Currency, FsDiv, Period, SearchRequest, Sort } from '../api/types';

/**
 * 기업명/코드, 통화·금액 단위(원문/만/억/조), FS, 기간, 비율 및 추세 조건을 조합해 SearchRequest를 생성하는 필터 패널
 */

type FilterPanelProps = {
  disabled?: boolean;
  variant?: 'horizontal' | 'sidebar';
  onSearch: (req: SearchRequest) => void;
  onReset: () => void;
};

/**
 * 레이아웃 모드(sidebar/horizontal)에 맞춰 통화별 금액·비율 필터 입력 폼 렌더링
 */
export function FilterPanel({ disabled = false, variant = 'horizontal', onSearch, onReset }: FilterPanelProps) {
  const [query, setQuery] = useState('');
  const [currency, setCurrency] = useState<Currency>('KRW');
  const [fsDiv, setFsDiv] = useState<'ALL' | FsDiv>('ALL');
  const [period, setPeriod] = useState<Period>('current');
  const [minRevenue, setMinRevenue] = useState('');
  const [revenueScale, setRevenueScale] = useState<DisplayScale>('eok');
  const [amountError, setAmountError] = useState<string | null>(null);
  const [minOpMargin, setMinOpMargin] = useState('');
  const [maxDebtRatio, setMaxDebtRatio] = useState('');
  const [minRoe, setMinRoe] = useState('');
  const [revTrend, setRevTrend] = useState<'' | 'increasing' | 'decreasing'>('');
  const [sortKey, setSortKey] = useState<Sort['key']>('revenue');
  const [sortDir, setSortDir] = useState<Sort['direction']>('desc');

  const isSidebar = variant === 'sidebar';

  /**
   * 통화 변경 시 환율 혼선 방지를 위해 기존 금액 필터 입력값을 초기화(비율 필터는 유지)
   */
  const handleCurrencyChange = (nextCurrency: Currency) => {
    setCurrency(nextCurrency);
    setMinRevenue('');
    setAmountError(null);
  };

  /**
   * 폼 제출 시 금액 단위 변환 및 유효 숫자 필터를 검증해 SearchRequest 조립
   */
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setAmountError(null);

    const filters: NonNullable<SearchRequest['filters']> = [];
    const decimalPattern = /^-?(0|[1-9][0-9]*)(\.[0-9]+)?$/;

    // 금액 필터가 입력된 경우 선택한 단위(base/만/억/조)에 맞춰 기본 통화 문자열로 변환
    if (minRevenue.trim()) {
      try {
        const baseRevenue = toBaseAmount(minRevenue.trim(), revenueScale);
        filters.push({ key: 'revenue', op: 'gte', value: baseRevenue });
      } catch (err) {
        setAmountError(err instanceof Error ? err.message : '매출액 입력 형식을 확인해 주세요.');
        return;
      }
    }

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
   * 모든 입력값을 기본 KRW/당기/매출 내림차순 상태로 복원하고 초기 목록 재요청
   */
  const handleReset = () => {
    setQuery('');
    setCurrency('KRW');
    setFsDiv('ALL');
    setPeriod('current');
    setMinRevenue('');
    setRevenueScale('eok');
    setAmountError(null);
    setMinOpMargin('');
    setMaxDebtRatio('');
    setMinRoe('');
    setRevTrend('');
    setSortKey('revenue');
    setSortDir('desc');
    onReset();
  };

  return (
    <form onSubmit={handleSubmit} className="fs-card space-y-4 p-5">
      {isSidebar && (
        <div className="border-b pb-3" style={{ borderColor: 'var(--fs-border)' }}>
          <h2 className="text-sm font-bold">조건 필터</h2>
          <p className="fs-muted mt-0.5 text-xs">여러 조건을 AND로 조합해 탐색합니다.</p>
        </div>
      )}

      <div className={isSidebar ? 'space-y-3' : 'grid grid-cols-1 gap-3 md:grid-cols-4'}>
        <label className="block text-xs font-medium">
          <span className="fs-muted">기업명 또는 코드</span>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="예: 삼성전자 또는 005930"
            className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
          />
        </label>

        <div className={isSidebar ? 'grid grid-cols-2 gap-2' : 'contents'}>
          <label className="block text-xs font-medium">
            <span className="fs-muted">통화</span>
            <select
              value={currency}
              onChange={(e) => handleCurrencyChange(e.target.value as Currency)}
              className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
            >
              <option value="KRW">KRW</option>
              <option value="USD">USD</option>
              <option value="CNY">CNY</option>
              <option value="JPY">JPY</option>
            </select>
          </label>

          <label className="block text-xs font-medium">
            <span className="fs-muted">재무제표 구분</span>
            <select
              value={fsDiv}
              onChange={(e) => setFsDiv(e.target.value as 'ALL' | FsDiv)}
              className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
            >
              <option value="ALL">전체</option>
              <option value="CFS">연결 (CFS)</option>
              <option value="OFS">별도 (OFS)</option>
            </select>
          </label>
        </div>

        <label className="block text-xs font-medium">
          <span className="fs-muted">조회 기간</span>
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value as Period)}
            className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
          >
            <option value="current">당기</option>
            <option value="previous">전기</option>
            <option value="two_back">전전기</option>
          </select>
        </label>
      </div>

      {/* v7.3 통화별 매출액 하한 + 단위(원문/만/억/조) 입력 */}
      <div className={isSidebar ? 'space-y-1.5' : 'grid grid-cols-1 gap-3 md:grid-cols-3'}>
        <div className={isSidebar ? 'grid grid-cols-[1fr_92px] gap-2' : 'grid grid-cols-[1fr_92px] gap-2'}>
          <label className="block text-xs font-medium">
            <span className="fs-muted">매출액 이상 ({currency})</span>
            <input
              type="text"
              inputMode="decimal"
              value={minRevenue}
              onChange={(e) => setMinRevenue(e.target.value)}
              placeholder="예: 100"
              className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
            />
          </label>
          <label className="block text-xs font-medium">
            <span className="fs-muted">단위</span>
            <select
              aria-label="매출액 필터 단위"
              value={revenueScale}
              onChange={(e) => setRevenueScale(e.target.value as DisplayScale)}
              className="fs-input mt-1 w-full rounded-lg px-2 py-2 text-sm"
            >
              <option value="base">원문</option>
              <option value="man">만</option>
              <option value="eok">억</option>
              <option value="jo">조</option>
            </select>
          </label>
        </div>
        {amountError && <p className="text-xs text-red-600 md:col-span-2">{amountError}</p>}
      </div>

      <div className={isSidebar ? 'space-y-3 pt-1' : 'grid grid-cols-1 gap-3 md:grid-cols-5'}>
        <div className={isSidebar ? 'grid grid-cols-2 gap-2' : 'contents'}>
          <label className="block text-xs font-medium">
            <span className="fs-muted">영업이익률 ≥ (%)</span>
            <input
              type="text"
              inputMode="decimal"
              value={minOpMargin}
              onChange={(e) => setMinOpMargin(e.target.value)}
              placeholder="예: 10"
              className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
            />
          </label>

          <label className="block text-xs font-medium">
            <span className="fs-muted">부채비율 ≤ (%)</span>
            <input
              type="text"
              inputMode="decimal"
              value={maxDebtRatio}
              onChange={(e) => setMaxDebtRatio(e.target.value)}
              placeholder="예: 100"
              className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
            />
          </label>
        </div>

        <div className={isSidebar ? 'grid grid-cols-2 gap-2' : 'contents'}>
          <label className="block text-xs font-medium">
            <span className="fs-muted">ROE ≥ (%)</span>
            <input
              type="text"
              inputMode="decimal"
              value={minRoe}
              onChange={(e) => setMinRoe(e.target.value)}
              placeholder="예: 10"
              className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
            />
          </label>

          <label className="block text-xs font-medium">
            <span className="fs-muted">3기간 매출 추세</span>
            <select
              value={revTrend}
              onChange={(e) => setRevTrend(e.target.value as '' | 'increasing' | 'decreasing')}
              className="fs-input mt-1 w-full rounded-lg px-3 py-2 text-sm"
            >
              <option value="">조건 없음</option>
              <option value="increasing">연속 증가</option>
              <option value="decreasing">연속 감소</option>
            </select>
          </label>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <label className="block text-xs font-medium">
            <span className="fs-muted">정렬 기준</span>
            <select
              value={sortKey}
              onChange={(e) => setSortKey(e.target.value as Sort['key'])}
              className="fs-input mt-1 w-full rounded-lg px-2 py-2 text-sm"
            >
              <option value="revenue">매출액</option>
              <option value="operating_income">영업이익</option>
              <option value="operating_margin">영업이익률</option>
              <option value="debt_ratio">부채비율</option>
              <option value="roe">ROE</option>
              <option value="corp_name">기업명</option>
            </select>
          </label>
          <label className="block text-xs font-medium">
            <span className="fs-muted">방향</span>
            <select
              value={sortDir}
              onChange={(e) => setSortDir(e.target.value as Sort['direction'])}
              className="fs-input mt-1 w-full rounded-lg px-2 py-2 text-sm"
            >
              <option value="desc">내림차순</option>
              <option value="asc">오름차순</option>
            </select>
          </label>
        </div>
      </div>

      <div className={`flex gap-2 pt-2 ${isSidebar ? 'grid grid-cols-2' : 'justify-end'}`}>
        <button
          type="button"
          onClick={handleReset}
          disabled={disabled}
          className="fs-input rounded-lg px-4 py-2 text-sm font-medium hover:opacity-80 disabled:opacity-50"
        >
          초기화
        </button>
        <button
          type="submit"
          disabled={disabled}
          className="fs-btn-primary rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-50"
        >
          조건 검색
        </button>
      </div>
    </form>
  );
}

/**
 * 통화 전환 시 금액 필터를 초기화하고 만/억/조 입력을 반올림 없이 wire 문자열로 변환해 전송하는 필터 패널
 */