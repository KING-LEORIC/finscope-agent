// Recharts 반응형 선 그래프 구성 요소 및 이미지 복사/저장 참조 훅 참조 목적
import { useRef, useState } from 'react';
// - CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis : 다중 기간/기업 추이 시각화
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
// 차트 전용 유한 number 변환 헬퍼 참조 목적
// - chartPoints : OK 및 유효 숫자만 그래프로 변환하고 결측은 null 유지
import { chartPoints } from '../api/client';
// 표시 단위 포맷터 및 이미지 복사/다운로드 헬퍼 참조 목적
import {
  type DisplayScale,
  formatChartAxisTick,
  formatCurrencyAmount,
} from '../utils/formatters';
import { copySvgAsPngToClipboard, downloadSvgAsPng, getTodayTag } from '../utils/exportHelpers';
// 시계열 데이터 타입 참조 목적
// - Currency, Series : 3기간(전전기→전기→당기) 포인트 배열 타입 보장
import type { Currency, Series } from '../api/types';

/**
 * 3기간 재무 추이를 선 그래프로 그리되 결측 구간 연결을 금지(connectNulls=false)하고 선택 단위로 콤마·축·툴팁을 표시하는 차트
 */

export type ChartSeriesItem = {
  name: string;
  series: Series;
};

type TrendChartProps = {
  title: string;
  unit: string;
  items: ChartSeriesItem[];
  scale?: DisplayScale;
};

const COLORS = ['#2563eb', '#7c3aed', '#059669', '#d97706', '#dc2626'];

const SCALE_TAG: Record<DisplayScale, string> = {
  base: '원문',
  man: '만',
  eok: '억',
  jo: '조',
};

function formatTooltipRaw(raw: string, unit: string, scale: DisplayScale): string {
  if (raw === 'N/A') return 'N/A';
  if (unit === '%') return `${raw}%`;
  if (unit === 'KRW' || unit === 'USD' || unit === 'CNY' || unit === 'JPY') {
    try {
      return formatCurrencyAmount(raw, unit as Currency, scale);
    } catch {
      return `${raw} ${unit}`;
    }
  }
  return `${raw} ${unit}`;
}

/**
 * 동일 단위(금액 또는 %)의 1~5개 시계열을 단일 축 선 그래프로 렌더링하고 PNG 이미지 복사·저장을 제공
 */
export function TrendChart({ title, unit, items, scale = 'base' }: TrendChartProps) {
  const chartContainerRef = useRef<HTMLDivElement | null>(null);
  const [copyFeedback, setCopyFeedback] = useState<'idle' | 'copied' | 'unsupported'>('idle');

  if (items.length === 0) return null;

  const basePoints = chartPoints(items[0].series);
  // X축 기간 라벨별로 각 기업(시리즈)의 y 좌표와 원문 문자열을 병합
  const data = basePoints.map((bp, idx) => {
    const row: Record<string, string | number | null> = {
      label: bp.label,
    };
    items.forEach((item, sIdx) => {
      const pt = chartPoints(item.series)[idx];
      row[`s_${sIdx}`] = pt?.y ?? null;
      row[`raw_${sIdx}`] = pt?.original.value ?? 'N/A';
    });
    return row;
  });

  const unitLabel = unit === '%' ? '%' : `${unit} · ${SCALE_TAG[scale]}`;

  const getChartSvg = (): SVGSVGElement | null => {
    return chartContainerRef.current?.querySelector('svg') ?? null;
  };

  const handleCopyImage = async () => {
    const svg = getChartSvg();
    if (!svg) return;
    const ok = await copySvgAsPngToClipboard(svg, '#ffffff');
    setCopyFeedback(ok ? 'copied' : 'unsupported');
    window.setTimeout(() => setCopyFeedback('idle'), 1800);
  };

  const handleDownloadImage = async () => {
    const svg = getChartSvg();
    if (!svg) return;
    const safeTitle = title.replace(/[^\w가-힣-]+/g, '_');
    await downloadSvgAsPng(svg, `finsight_chart_${safeTitle}_${getTodayTag()}.png`, '#ffffff');
  };

  return (
    <div className="fs-card p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{title}</h3>
        <div className="flex items-center gap-1.5">
          <span className="fs-muted mr-1 text-xs">단위: {unitLabel}</span>
          <button
            type="button"
            aria-label={`${title} 이미지 복사`}
            title="차트 이미지 복사 (PNG)"
            onClick={() => void handleCopyImage()}
            className="fs-muted inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[11px] transition-colors hover:bg-slate-200/60"
          >
            <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.8">
              {copyFeedback === 'copied' ? (
                <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
              ) : (
                <>
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                </>
              )}
            </svg>
            {copyFeedback === 'copied' && <span>복사됨</span>}
            {copyFeedback === 'unsupported' && <span className="text-amber-600">저장 사용</span>}
          </button>
          <button
            type="button"
            aria-label={`${title} PNG 저장`}
            title="차트 이미지 저장 (.png)"
            onClick={() => void handleDownloadImage()}
            className="fs-muted inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[11px] transition-colors hover:bg-slate-200/60"
          >
            <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
              />
            </svg>
          </button>
        </div>
      </div>

      <div ref={chartContainerRef} className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, left: 8, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--fs-border, #e2e8f0)" />
            <XAxis dataKey="label" tick={{ fontSize: 12, fill: 'var(--fs-text-muted, #64748b)' }} />
            <YAxis
              tick={{ fontSize: 11, fill: 'var(--fs-text-muted, #64748b)' }}
              width={78}
              tickFormatter={(v: number) => formatChartAxisTick(v, unit, scale)}
            />
            <Tooltip
              formatter={(_val, _name, item) => {
                const key = String(item.dataKey ?? '').replace('s_', 'raw_');
                const raw = String(item.payload?.[key] ?? 'N/A');
                return [formatTooltipRaw(raw, unit, scale), String(item.name ?? '')];
              }}
            />
            {items.length > 1 && <Legend />}
            {items.map((item, idx) => (
              <Line
                key={item.series.corp_code + item.series.key + idx}
                type="monotone"
                dataKey={`s_${idx}`}
                name={item.name}
                stroke={COLORS[idx % COLORS.length]}
                strokeWidth={2}
                dot={{ r: 4 }}
                // 결측 기간을 선으로 이어 왜곡하는 현상 방지
                connectNulls={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/**
 * 금액과 비율(%) 축 혼용을 피하고 connectNulls=false, Y축 단위 축약, 세 자리 콤마 툴팁 및 PNG 이미지 복사·저장을 제공하는 차트 컴포넌트
 */