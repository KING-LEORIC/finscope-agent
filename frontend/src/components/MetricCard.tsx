// 수치·상태·근거 ID 타입 참조 목적
import type { Value } from '../api/types';
// 문자열 정밀도 보존, 표시 단위 및 결측 사유 포맷터 참조 목적
import { type DisplayScale, formatPeriodLabel, formatStatusReason, formatValue } from '../utils/formatters';

/**
 * 테마 변수(fs-card, fs-num)와 표시 단위·원문 툴팁을 적용한 지표 카드
 */

type MetricCardProps = {
  label: string;
  item: Value | undefined;
  scale?: DisplayScale;
  onInspectEvidence?: (title: string, evidenceIds: string[]) => void;
};

/**
 * 천 단위 콤마·단위가 적용된 수치 카드와 근거 ID 버튼 렌더링
 */
export function MetricCard({ label, item, scale = 'base', onInspectEvidence }: MetricCardProps) {
  const display = formatValue(item, scale);
  const reason = formatStatusReason(item);
  const hasEvidence = Boolean(item && item.evidence_ids.length > 0 && onInspectEvidence);
  const rawTooltip = item?.status === 'OK' && item.value !== null ? `원문: ${item.value} ${item.unit}` : undefined;

  return (
    <div className="fs-card flex flex-col justify-between p-4">
      <div className="flex items-start justify-between gap-2">
        <span className="fs-muted text-xs font-medium">{label}</span>
        {item && (
          <span
            className="rounded px-1.5 py-0.5 text-[11px]"
            style={{ backgroundColor: 'var(--fs-bg-subtle)' }}
          >
            {formatPeriodLabel(item.period, item.period_label)}
          </span>
        )}
      </div>

      <div className="mt-2">
        <p
          title={rawTooltip}
          className={`fs-num font-mono text-lg font-bold ${display === 'N/A' ? 'fs-muted opacity-60' : ''}`}
        >
          {display}
        </p>
        {reason && <p className="mt-0.5 text-xs text-amber-600">{reason}</p>}
      </div>

      {hasEvidence && (
        <div className="mt-3 border-t pt-2" style={{ borderColor: 'var(--fs-border)' }}>
          <button
            type="button"
            onClick={() => onInspectEvidence!(label, item!.evidence_ids)}
            className="fs-accent-link text-xs font-medium hover:underline"
          >
            근거 보기 ({item!.evidence_ids.length})
          </button>
        </div>
      )}
    </div>
  );
}

/**
 * 단위 변환 표시 중에도 원문 툴팁과 근거 모달을 통해 원본 수치를 검증할 수 있는 카드 컴포넌트
 */