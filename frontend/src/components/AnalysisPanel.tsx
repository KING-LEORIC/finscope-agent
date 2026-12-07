// AI 분석 응답 타입 참조 목적
// - AnalysisResult : mode(llm/fallback/unavailable), summary, sections, warnings 타입 보장
import type { AnalysisResult } from '../api/types';
// 기간 슬롯 라벨 포맷터 참조 목적
// - formatPeriodLabel : 분석 대상 기간 한글 표시
import { formatPeriodLabel } from '../utils/formatters';

/**
 * AI 분석 결과의 실행 모드(llm/fallback/unavailable), 대상 기업, 근거 ID 연결 섹션 및 한계 경고를 표시하는 패널
 */

type AnalysisPanelProps = {
  analysis: AnalysisResult;
  onInspectEvidence: (title: string, evidenceIds: string[]) => void;
};

const MODE_BADGE: Record<AnalysisResult['mode'], { label: string; style: string }> = {
  llm: { label: 'AI 분석 (LLM)', style: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  fallback: { label: '규칙 기반 대체 (Fallback)', style: 'bg-amber-50 text-amber-800 border-amber-200' },
  unavailable: { label: '분석 불가 (Unavailable)', style: 'bg-slate-100 text-slate-700 border-slate-300' },
};

/**
 * 분석 모드 배지, 요약, 근거 연결 섹션 및 경고 목록 렌더링
 */
export function AnalysisPanel({ analysis, onInspectEvidence }: AnalysisPanelProps) {
  const badge = MODE_BADGE[analysis.mode];

  return (
    <div className="space-y-3 rounded-lg border border-indigo-200 bg-indigo-50/40 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-base font-bold text-slate-900">재무 분석 결과</h2>
          <span className="text-xs text-slate-600">
            대상: {analysis.corp_codes.join(', ')} · {formatPeriodLabel(analysis.period)}
          </span>
        </div>
        <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${badge.style}`}>
          {badge.label}
        </span>
      </div>

      <p className="text-sm leading-relaxed text-slate-800">{analysis.summary}</p>

      {analysis.sections.length > 0 && (
        <div className="space-y-2">
          {analysis.sections.map((sec, idx) => (
            <div key={idx} className="rounded-md border border-slate-200 bg-white p-3.5 text-sm">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-semibold text-slate-900">{sec.title}</h3>
                {sec.evidence_ids.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onInspectEvidence(sec.title, sec.evidence_ids)}
                    className="text-xs font-medium text-blue-600 hover:underline"
                  >
                    근거 보기 ({sec.evidence_ids.length})
                  </button>
                )}
              </div>
              <p className="mt-1 text-slate-700">{sec.text}</p>
            </div>
          ))}
        </div>
      )}

      {analysis.warnings.length > 0 && (
        <ul className="space-y-1 rounded bg-amber-50 p-3 text-xs text-amber-800">
          {analysis.warnings.map((w, i) => (
            <li key={i}>• {w}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/**
 * Detail·Compare·Agent 화면이 동일한 분석 모드 배지와 근거 연결 규칙을 공유하도록 분리한 패널 컴포넌트
 */