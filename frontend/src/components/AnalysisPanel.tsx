// AI 분석 응답 타입 참조 목적
import type { AnalysisResult } from '../api/types';
// 기간 슬롯 라벨, 경고 필터 및 문장 내 금액 포맷터 참조 목적
import {
  type DisplayScale,
  filterVisibleWarnings,
  formatPeriodLabel,
  formatTextAmounts,
} from '../utils/formatters';

/**
 * AI 분석 결과의 실행 모드, 대상 기업, 콤마·단위가 적용된 요약·근거 섹션을 카드 레이어로 표시하는 패널
 */

type AnalysisPanelProps = {
  analysis: AnalysisResult;
  scale?: DisplayScale;
  onInspectEvidence: (title: string, evidenceIds: string[]) => void;
};

const MODE_BADGE: Record<AnalysisResult['mode'], { label: string; style: string }> = {
  llm: { label: 'AI 재무 분석', style: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  fallback: { label: '규칙 기반 대체 (Fallback)', style: 'bg-amber-50 text-amber-800 border-amber-200' },
  unavailable: { label: '분석 불가 (Unavailable)', style: 'bg-slate-100 text-slate-700 border-slate-300' },
};

/**
 * 분석 모드 배지, 핵심 요약 콜아웃, 근거 연결 섹션 렌더링
 */
export function AnalysisPanel({ analysis, scale = 'base', onInspectEvidence }: AnalysisPanelProps) {
  const badge = MODE_BADGE[analysis.mode];
  const visibleWarnings = filterVisibleWarnings(analysis.warnings);

  return (
    <div className="fs-card space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3" style={{ borderColor: 'var(--fs-border)' }}>
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-base font-bold">AI 비교 · 재무 분석</h2>
          <span className="fs-muted text-xs">
            {analysis.corp_codes.join(', ')} · {formatPeriodLabel(analysis.period)}
          </span>
        </div>
        <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${badge.style}`}>
          {badge.label}
        </span>
      </div>

      <div
        className="rounded-xl border p-3.5 text-sm leading-relaxed"
        style={{
          backgroundColor: 'var(--fs-accent-soft)',
          borderColor: 'var(--fs-border)',
          color: 'var(--fs-text-main)',
        }}
      >
        {formatTextAmounts(analysis.summary, scale)}
      </div>

      {analysis.sections.length > 0 && (
        <div className="space-y-2.5">
          {analysis.sections.map((sec, idx) => (
            <div key={idx} className="fs-subtle rounded-xl border p-3.5 text-sm">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-semibold">{sec.title}</h3>
                {sec.evidence_ids.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onInspectEvidence(sec.title, sec.evidence_ids)}
                    className="fs-accent-link text-xs font-medium hover:underline"
                  >
                    근거 보기 ({sec.evidence_ids.length})
                  </button>
                )}
              </div>
              <p className="fs-muted mt-1.5 leading-relaxed">{formatTextAmounts(sec.text, scale)}</p>
            </div>
          ))}
        </div>
      )}

      {visibleWarnings.length > 0 && (
        <ul className="space-y-1 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">
          {visibleWarnings.map((w, i) => (
            <li key={i}>• {w}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/**
 * 서버 원본 응답은 그대로 검증하고 화면 출력 단계에서만 문장 속 금액에 콤마·단위 적용 및 내부 경고 코드를 숨기는 분석 패널
 */
