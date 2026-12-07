// 상세 화면 이동 링크 제공 목적
// - Link : 기업명 클릭 시 /companies/:corpCode 상세 페이지로 이동
import { Link } from 'react-router-dom';
// 검색 행·기간·정렬 타입 참조 목적
// - Key, Period, SearchRow, Sort : 서버 계산 행과 정렬 상태 타입 보장
import type { Key, Period, SearchRow, Sort } from '../api/types';
// 특정 키·기간 값 탐색 헬퍼 참조 목적
// - findValue : row.values에서 대상 지표·계정 Value 추출
import { findValue } from '../api/client';
// 정밀 문자열 포맷 및 N/A 사유 참조 목적
// - formatStatusReason, formatValue : 원문 Decimal 문자열과 결측 사유 표시
import { formatStatusReason, formatValue } from '../utils/formatters';

/**
 * 검색 결과 행을 서버 정렬·Decimal 정밀도·결측 사유·근거 버튼과 함께 렌더링하는 재무 테이블
 */

type FinanceTableProps = {
  rows: SearchRow[];
  period: Period;
  selectedCodes: string[];
  sort?: Sort;
  onToggleSelect: (corpCode: string) => void;
  onSortChange?: (key: Sort['key']) => void;
  onInspectEvidence: (title: string, evidenceIds: string[]) => void;
};

const COLUMNS: Array<{ key: Key; label: string }> = [
  { key: 'revenue', label: '매출액' },
  { key: 'operating_income', label: '영업이익' },
  { key: 'operating_margin', label: '영업이익률' },
  { key: 'debt_ratio', label: '부채비율' },
  { key: 'roe', label: 'ROE' },
];

/**
 * 좁은 화면 가로 스크롤과 비교 선택·정렬·근거 버튼을 지원하는 검색 결과 표 렌더링
 */
export function FinanceTable({
  rows,
  period,
  selectedCodes,
  sort,
  onToggleSelect,
  onSortChange,
  onInspectEvidence,
}: FinanceTableProps) {
  const sortIndicator = (key: Sort['key']) =>
    sort?.key === key ? (sort.direction === 'asc' ? ' ▲' : ' ▼') : '';

  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
          <tr>
            <th className="px-4 py-3">비교</th>
            <th className="px-4 py-3">
              {onSortChange ? (
                <button type="button" onClick={() => onSortChange('corp_name')} className="hover:text-blue-600">
                  기업명 (종목코드){sortIndicator('corp_name')}
                </button>
              ) : (
                '기업명 (종목코드)'
              )}
            </th>
            <th className="px-4 py-3">FS / 통화</th>
            {COLUMNS.map((col) => (
              <th key={col.key} className="px-4 py-3 text-right">
                {onSortChange ? (
                  <button type="button" onClick={() => onSortChange(col.key)} className="hover:text-blue-600">
                    {col.label}
                    {sortIndicator(col.key)}
                  </button>
                ) : (
                  col.label
                )}
              </th>
            ))}
          </tr>
        </thead>

        <tbody className="divide-y divide-slate-100">
          {rows.map((row) => {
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

                {COLUMNS.map((col) => {
                  const val = findValue(row.values, col.key, period);
                  const text = formatValue(val);
                  const reason = formatStatusReason(val);
                  return (
                    <td key={col.key} className="px-4 py-3 text-right">
                      <div className="flex flex-col items-end">
                        <span className={`font-mono ${text === 'N/A' ? 'text-slate-400' : 'text-slate-900'}`}>
                          {text}
                        </span>
                        {reason && <span className="text-[11px] text-amber-700">{reason}</span>}
                        {val && val.evidence_ids.length > 0 && (
                          <button
                            type="button"
                            onClick={() =>
                              onInspectEvidence(`${row.company.corp_name} · ${col.label}`, val.evidence_ids)
                            }
                            className="mt-0.5 text-[11px] text-blue-600 hover:underline"
                          >
                            근거
                          </button>
                        )}
                      </div>
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * 탐색 화면과 Agent 검색 결과 패널이 동일한 표 규칙(원문 문자열·N/A·근거 버튼)을 재사용하도록 분리한 테이블
 */