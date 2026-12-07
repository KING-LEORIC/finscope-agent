// 초기 진입 시 자동 검색 호출 및 라우팅 이동 처리 목적
// - useEffect : 마운트 직후 기본 조건({}) 검색 자동 실행
// - Link : 기업 상세(/companies/:corpCode) 및 비교(/compare) 화면 이동
import { useEffect } from 'react';
import { Link } from 'react-router-dom';
// 계약 검증이 포함된 API 클라이언트 및 표시 헬퍼 참조 목적
// - apiClient, findValue, pageState : 초기 목록 조회 및 응답 상태 판별
import { apiClient, findValue, pageState } from '../api/client';
// 요청 취소 및 stale 응답 방어 훅 사용 목적
// - useApi : StrictMode 중복 마운트에서도 최신 응답만 안전하게 반영
import { useApi } from '../hooks/useApi';
// 공통 상태 UI 컴포넌트 사용 목적
// - RequestState : 로딩·빈 목록·페이지 초과·오류·재시도 화면 표준화
import { RequestState, type RequestViewKind } from '../components/RequestState';
// 정밀 문자열 포맷터 참조 목적
// - formatValue : Decimal 문자열 원문 유지 출력
import { formatValue } from '../utils/formatters';
// 검색 요청·응답 타입 참조 목적
// - SearchRequest, SearchResult : 초기 요청 {} 타입 보장
import type { SearchRequest, SearchResult } from '../api/types';

/**
 * `/` 진입 시 자동으로 기본 기업 목록(POST {})을 조회해 표시하는 기업 탐색 페이지(Day 1 뼈대)
 */

type ExplorePageProps = {
  selectedCodes: string[];
  onToggleSelect: (corpCode: string) => void;
};

/**
 * 초기 기업 목록 조회, 평균 KPI, 기업 선택 및 상세 이동 링크 렌더링
 */
export function ExplorePage({ selectedCodes, onToggleSelect }: ExplorePageProps) {
  const { state, execute } = useApi< [SearchRequest], SearchResult >(
    (req, signal) => apiClient.search(req, signal)
  );

  // 최초 진입 시 별도 검색 버튼 없이 기본 KRW/당기/매출 내림차순 20개 자동 조회
  useEffect(() => {
    void execute({});
  }, [execute]);

  // API 상태와 검색 결과 건수를 결합해 RequestState용 화면 상태 결정
  const viewKind: RequestViewKind =
    state.kind === 'success' ? pageState(state.data) : state.kind;

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">기업 탐색</h1>
          <p className="mt-1 text-sm text-slate-600">
            2025 사업보고서 기반 재무 현황 목록입니다.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void execute({})}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
          >
            목록 새로고침
          </button>
          <Link
            to="/compare"
            className="rounded-md bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            선택 기업 비교 ({selectedCodes.length}/5)
          </Link>
        </div>
      </div>

      <RequestState
        kind={viewKind}
        errorMessage={state.kind === 'error' ? state.message : undefined}
        emptyMessage="조건에 해당하는 기업이 없습니다."
        outOfRangeMessage={
          state.kind === 'success'
            ? `전체 ${state.data.total}건 중 요청 페이지가 범위를 초과했습니다.`
            : undefined
        }
        onRetry={() => void execute({})}
        onResetPage={() => void execute({ page: 1 })}
      >
        {state.kind === 'success' && (
          <div className="space-y-4">
            {/* 전체 건수, 결측 제외 건수 및 평균 KPI 요약 표시 */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm">
              <span className="font-medium text-slate-800">
                전체 {state.data.total}건 (원천 {state.data.universe_count}개 · 결측 제외 {state.data.excluded_missing}건)
              </span>
              <span className="text-slate-500">
                기준: {state.data.applied.currency} · {state.data.applied.period} · 페이지 {state.data.page}
              </span>
            </div>

            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                  <tr>
                    <th className="px-4 py-3">비교</th>
                    <th className="px-4 py-3">기업명 (종목코드)</th>
                    <th className="px-4 py-3">FS / 통화</th>
                    <th className="px-4 py-3 text-right">매출액</th>
                    <th className="px-4 py-3 text-right">영업이익률</th>
                    <th className="px-4 py-3 text-right">부채비율</th>
                    <th className="px-4 py-3 text-right">ROE</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {state.data.rows.map((row) => {
                    const period = state.data.applied.period;
                    const checked = selectedCodes.includes(row.company.corp_code);
                    return (
                      <tr key={row.company.corp_code} className="hover:bg-slate-50">
                        <td className="px-4 py-3">
                          <input
                            type="checkbox"
                            aria-label={`${row.company.corp_name} 비교 선택`}
                            checked={checked}
                            disabled={!checked && selectedCodes.length >= 5}
                            onChange={() => onToggleSelect(row.company.corp_code)}
                          />
                        </td>
                        <td className="px-4 py-3 font-medium text-blue-700">
                          <Link to={`/companies/${row.company.corp_code}`} className="hover:underline">
                            {row.company.corp_name} ({row.company.stock_code})
                          </Link>
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {row.company.fs_div} / {row.company.currency}
                        </td>
                        <td className="px-4 py-3 text-right font-mono">
                          {formatValue(findValue(row.values, 'revenue', period))}
                        </td>
                        <td className="px-4 py-3 text-right font-mono">
                          {formatValue(findValue(row.values, 'operating_margin', period))}
                        </td>
                        <td className="px-4 py-3 text-right font-mono">
                          {formatValue(findValue(row.values, 'debt_ratio', period))}
                        </td>
                        <td className="px-4 py-3 text-right font-mono">
                          {formatValue(findValue(row.values, 'roe', period))}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </RequestState>
    </section>
  );
}

/**
 * Day 1 단계에서 초기 POST {} 호출, Abort/stale 방어 및 기본 표 렌더링을 검증하기 위한 최소 완성 탐색 화면
 */