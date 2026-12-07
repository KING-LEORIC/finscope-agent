// 상세 화면 이동 링크 제공 목적
import { Link } from 'react-router-dom';
// 검색 행·기간·정렬 타입 참조 목적
import type { Key, Period, SearchRow, Sort } from '../api/types';
// 특정 키·기간 값 탐색 헬퍼 참조 목적
import { findValue } from '../api/client';
// 정밀 문자열 포맷 및 N/A 사유 참조 목적
import { formatStatusReason, formatValue } from '../utils/formatters';

/**
 * 디자인 토큰과 고정폭 숫자(tabular-nums)를 적용해 시안 A/B/C 모두에서 가독성을 높인 재무 테이블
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
 * 서버 정렬·Decimal 정밀도·결측 사유·근거 버튼을 포함한 반응형 표 렌더링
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
    <div className="fs-card overflow-x-auto">
      <table className="min-w-full divide-y text-sm" style={{ borderColor: 'var(--fs-border)' }}>
        <thead className="fs-subtle fs-muted text-left text-xs font-semibold">
          <tr>
            <th className="px-4 py-3.5">비교</th>
            <th className="px-4 py-3.5">
              {onSortChange ? (
                <button type="button" onClick={() => onSortChange('corp_name')} className="hover:opacity-80">
                  기업명 (종목코드){sortIndicator('corp_name')}
                </button>
              ) : (
                '기업명 (종목코드)'
              )}
            </th>
            <th className="px-4 py-3.5">FS / 통화</th>
            {COLUMNS.map((col) => (
              <th key={col.key} className="px-4 py-3.5 text-right">
                {onSortChange ? (
                  <button type="button" onClick={() => onSortChange(col.key)} className="hover:opacity-80">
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

        <tbody className="divide-y" style={{ borderColor: 'var(--fs-border)' }}>
          {rows.map((row) => {
            const checked = selectedCodes.includes(row.company.corp_code);
            return (
              <tr key={row.company.corp_code} className="transition-colors hover:bg-slate-500/5">
                <td className="px-4 py-3.5">
                  <input
                    type="checkbox"
                    aria-label={`${row.company.corp_name} 비교 선택`}
                    checked={checked}
                    disabled={!checked && selectedCodes.length >= 5}
                    onChange={() => onToggleSelect(row.company.corp_code)}
                    className="h-4 w-4 rounded accent-blue-600"
                  />
                </td>
                <td className="px-4 py-3.5 font-semibold">
                  <Link to={`/companies/${row.company.corp_code}`} className="fs-accent-link hover:underline">
                    {row.company.corp_name} ({row.company.stock_code})
                  </Link>
                </td>
                <td className="px-4 py-3.5">
                  <span
                    className="rounded-md border px-2 py-0.5 text-xs font-medium"
                    style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
                  >
                    {row.company.fs_div} / {row.company.currency}
                  </span>
                </td>

                {COLUMNS.map((col) => {
                  const val = findValue(row.values, col.key, period);
                  const text = formatValue(val);
                  const reason = formatStatusReason(val);
                  return (
                    <td key={col.key} className="px-4 py-3.5 text-right">
                      <div className="flex flex-col items-end">
                        <span className={`fs-num font-mono font-medium ${text === 'N/A' ? 'fs-muted opacity-60' : ''}`}>
                          {text}
                        </span>
                        {reason && <span className="text-[11px] text-amber-600">{reason}</span>}
                        {val && val.evidence_ids.length > 0 && (
                          <button
                            type="button"
                            onClick={() =>
                              onInspectEvidence(`${row.company.corp_name} · ${col.label}`, val.evidence_ids)
                            }
                            className="fs-accent-link mt-0.5 text-[11px] font-medium hover:underline"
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
 * 다크/라이트 테마 전환 시에도 행 경계·배지·수치 대비가 깨지지 않도록 CSS 변수 기반으로 스타일링한 테이블
 */