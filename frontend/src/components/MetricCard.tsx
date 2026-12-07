// 수치·상태·근거 ID 타입 참조 목적
// - Value : 카드에 표시할 원문 Decimal 값과 결측 사유 타입 보장
import type { Value } from '../api/types';
// 문자열 정밀도 보존 및 결측 사유 포맷터 참조 목적
// - formatPeriodLabel, formatStatusReason, formatValue : JS number 변환 없는 안전한 표시
import { formatPeriodLabel, formatStatusReason, formatValue } from '../utils/formatters';

/**
 * 단일 계정 또는 재무비율을 카드 형태로 표시하고 N/A 사유 및 근거 조회 버튼을 제공하는 컴포넌트
 */

type MetricCardProps = {
  label: string;
  item: Value | undefined;
  onInspectEvidence?: (title: string, evidenceIds: string[]) => void;
};

/**
 * 원문 수치 카드와 근거 ID 버튼 렌더링
 */
export function MetricCard({ label, item, onInspectEvidence }: MetricCardProps) {
  const display = formatValue(item);
  const reason = formatStatusReason(item);
  const hasEvidence = Boolean(item && item.evidence_ids.length > 0 && onInspectEvidence);

  return (
    <div className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        {item && (
          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">
            {formatPeriodLabel(item.period, item.period_label)}
          </span>
        )}
      </div>

      <div className="mt-2">
        <p className={`font-mono text-lg font-bold ${display === 'N/A' ? 'text-slate-400' : 'text-slate-900'}`}>
          {display}
        </p>
        {reason && <p className="mt-0.5 text-xs text-amber-700">{reason}</p>}
      </div>

      {hasEvidence && (
        <div className="mt-3 pt-2 border-t border-slate-100">
          <button
            type="button"
            onClick={() => onInspectEvidence!(label, item!.evidence_ids)}
            className="text-xs font-medium text-blue-600 hover:underline"
          >
            근거 보기 ({item!.evidence_ids.length})
          </button>
        </div>
      )}
    </div>
  );
}

/**
 * 상세·Agent 화면에서 동일한 수치 정밀도와 근거 진입점을 재사용하도록 설계한 카드 컴포넌트
 */