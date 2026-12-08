// 상세 화면 이동 링크 제공 목적
import { Link } from 'react-router-dom';
// 검색 행·기간·정렬 타입 참조 목적
import type { Key, Period, SearchRow, Series, Sort } from '../api/types';
// 특정 키·기간 값 및 차트 좌표 변환 헬퍼 참조 목적
import { chartPoints, findValue } from '../api/client';
// 정밀 문자열 포맷, 단위 타입 및 N/A 사유 참조 목적
import { type DisplayScale, formatStatusReason, formatValue } from '../utils/formatters';

/**
 * 기업 이니셜 배지, 3기간 스파크라인, 천 단위 콤마·단위 표시 및 원문 툴팁을 제공하는 재무 테이블
 */

type FinanceTableProps = {
  rows: SearchRow[];
  period: Period;
  selectedCodes: string[];
  sort?: Sort;
  scale?: DisplayScale;
  activePreviewCode?: string;
  onToggleSelect: (corpCode: string) => void;
  onSortChange?: (key: Sort['key']) => void;
  onInspectEvidence: (title: string, evidenceIds: string[]) => void;
  onPreviewRow?: (row: SearchRow) => void;
};

const COLUMNS: Array<{ key: Key; label: string }> = [
  { key: 'revenue', label: '매출액' },
  { key: 'operating_income', label: '영업이익' },
  { key: 'operating_margin', label: '영업이익률' },
  { key: 'debt_ratio', label: '부채비율' },
  { key: 'roe', label: 'ROE' },
];

/**
 * 3기간 매출 시계열을 경량 인라인 SVG 선 그래프로 렌더링(결측 시 단절 처리)
 */
function MiniSparkline({ series }: { series: Series | undefined }) {
  if (!series) return <span className="fs-muted text-xs">-</span>;
  const pts = chartPoints(series).map((p) => p.y);
  const valid = pts.filter((v): v is number => v !== null);
  if (valid.length < 2) return <span className="fs-muted text-xs">N/A</span>;

  const min = Math.min(...valid);
  const max = Math.max(...valid);
  const span = max - min || 1;
  const coords = pts
    .map((v, i) => {
      if (v === null) return null;
      const x = 6 + i * 26;
      const y = 20 - ((v - min) / span) * 14;
      return `${x},${y.toFixed(1)}`;
    })
    .filter((c): c is string => c !== null);

  const first = valid[0];
  const last = valid[valid.length - 1];
  const stroke = last > first ? '#2563eb' : last < first ? '#e11d48' : '#64748b';

  return (
    <svg width="64" height="24" viewBox="0 0 64 24" aria-label="매출 3기간 추이" className="inline-block">
      <polyline fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" points={coords.join(' ')} />
      {coords.map((pt, idx) => {
        const [cx, cy] = pt.split(',');
        return <circle key={idx} cx={cx} cy={cy} r="2" fill={stroke} />;
      })}
    </svg>
  );
}

/**
 * 영업이익률·부채비율 수준에 따른 시각적 강조 색상 반환
 */
function metricTone(key: Key, rawValue: string | null | undefined): string {
  if (!rawValue) return '';
  const n = Number(rawValue);
  if (!Number.isFinite(n)) return '';
  if (key === 'operating_margin' || key === 'roe') {
    if (n >= 15) return 'text-emerald-600';
    if (n < 0) return 'text-rose-600';
  }
  if (key === 'debt_ratio') {
    if (n >= 150) return 'text-rose-600';
    if (n <= 60) return 'text-emerald-600';
  }
  return '';
}

/**
 * 서버 정렬·스파크라인·컬러 인디케이터·단위 표시·근거 버튼을 포함한 반응형 재무 테이블 렌더링
 */
export function FinanceTable({
  rows,
  period,
  selectedCodes,
  sort,
  scale = 'base',
  activePreviewCode,
  onToggleSelect,
  onSortChange,
  onInspectEvidence,
  onPreviewRow,
}: FinanceTableProps) {
  const sortIndicator = (key: Sort['key']) =>
    sort?.key === key ? (sort.direction === 'asc' ? ' ▲' : ' ▼') : '';

  return (
    <div className="fs-card overflow-x-auto">
      <table className="min-w-full divide-y text-sm" style={{ borderColor: 'var(--fs-border)' }}>
        <thead className="fs-subtle fs-muted text-left text-xs font-semibold tracking-wide">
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
            <th className="px-3 py-3.5">구분</th>
            {COLUMNS.map((col) => (
              <th key={col.key} className="px-3 py-3.5 text-right">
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
            <th className="px-4 py-3.5 text-center">매출 추이</th>
          </tr>
        </thead>

        <tbody className="divide-y" style={{ borderColor: 'var(--fs-border)' }}>
          {rows.map((row) => {
            const checked = selectedCodes.includes(row.company.corp_code);
            const isActivePreview = activePreviewCode === row.company.corp_code;
            const revSeries = row.series.find((s) => s.key === 'revenue');

            return (
              <tr
                key={row.company.corp_code}
                onClick={() => onPreviewRow?.(row)}
                className={`transition-colors ${onPreviewRow ? 'cursor-pointer' : ''} ${
                  isActivePreview ? 'bg-cyan-500/10' : 'hover:bg-slate-500/5'
                }`}
              >
                <td className="px-4 py-3.5" onClick={(e) => e.stopPropagation()}>
                  <input
                    type="checkbox"
                    aria-label={`${row.company.corp_name} 비교 선택`}
                    checked={checked}
                    disabled={!checked && selectedCodes.length >= 5}
                    onChange={() => onToggleSelect(row.company.corp_code)}
                    className="h-4 w-4 rounded accent-blue-600"
                  />
                </td>

                <td className="px-4 py-3.5">
                  <div className="flex items-center gap-2.5">
                    <span
                      className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-bold"
                      style={{ backgroundColor: 'var(--fs-accent-soft)', color: 'var(--fs-accent-text)' }}
                    >
                      {row.company.corp_name.slice(0, 2)}
                    </span>
                    <div>
                      <Link
                        to={`/companies/${row.company.corp_code}`}
                        onClick={(e) => e.stopPropagation()}
                        className="fs-accent-link font-semibold hover:underline"
                      >
                        {row.company.corp_name} ({row.company.stock_code})
                      </Link>
                      <p className="fs-muted text-[11px]">{row.company.corp_code}</p>
                    </div>
                  </div>
                </td>

                <td className="px-3 py-3.5">
                  <span
                    className="inline-block rounded-md border px-2 py-0.5 text-[11px] font-medium"
                    style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
                  >
                    {row.company.fs_div}/{row.company.currency}
                  </span>
                </td>

                {COLUMNS.map((col) => {
                  const val = findValue(row.values, col.key, period);
                  const text = formatValue(val, scale);
                  const reason = formatStatusReason(val);
                  const tone = metricTone(col.key, val?.value);
                  const rawTooltip = val?.status === 'OK' && val.value !== null ? `원문: ${val.value} ${val.unit}` : undefined;

                  return (
                    <td key={col.key} className="px-3 py-3.5 text-right">
                      <div className="flex flex-col items-end">
                        <span
                          title={rawTooltip}
                          className={`fs-num font-mono font-semibold ${
                            text === 'N/A' ? 'fs-muted opacity-60' : tone
                          }`}
                        >
                          {text}
                        </span>
                        {reason && <span className="text-[11px] text-amber-600">{reason}</span>}
                        {val && val.evidence_ids.length > 0 && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onInspectEvidence(`${row.company.corp_name} · ${col.label}`, val.evidence_ids);
                            }}
                            className="fs-accent-link mt-0.5 text-[11px] font-medium hover:underline"
                          >
                            근거
                          </button>
                        )}
                      </div>
                    </td>
                  );
                })}

                <td className="px-4 py-3.5 text-center">
                  <MiniSparkline series={revSeries} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * 단위 변환 표시 시에도 title 툴팁으로 원문 수치를 즉시 확인할 수 있도록 설계한 재무 테이블
 */