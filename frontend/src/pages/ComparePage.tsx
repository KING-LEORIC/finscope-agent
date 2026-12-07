// 비교 대상 변경 시 이전 결과 폐기, 기간 전환 및 근거 모달 상태 관리 목적
import { useEffect, useState } from 'react';
// 탐색 화면 이동 링크 제공 목적
import { Link } from 'react-router-dom';
// 비교·AI 분석 API 호출 및 값 탐색 헬퍼 참조 목적
import { apiClient, findValue } from '../api/client';
// 요청 취소·stale 방어 훅 사용 목적
import { useApi } from '../hooks/useApi';
// 공통 UI 컴포넌트 참조 목적
import { CompanySelector } from '../components/CompanySelector';
import { RequestState } from '../components/RequestState';
import { TrendChart } from '../components/TrendChart';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { EvidenceModal } from '../components/EvidenceModal';
// 정밀 문자열 포맷터 참조 목적
import { formatPeriodLabel, formatStatusReason, formatValue } from '../utils/formatters';
// 계약 타입 참조 목적
import type { AnalysisResult, CompareResult, Key, Period } from '../api/types';

/**
 * 2~5개 기업을 동일 기준(통화/FS/연도/보고서)으로 비교하고 첫 기업 대비 차이(differences)와 AI 분석을 제공하는 페이지
 */

type ComparePageProps = {
  selectedCodes: string[];
  onToggleSelect: (corpCode: string) => void;
};

const COMPARE_ROWS: Array<{ key: Key; label: string }> = [
  { key: 'revenue', label: '매출액' },
  { key: 'operating_income', label: '영업이익' },
  { key: 'net_income', label: '당기순이익' },
  { key: 'assets', label: '자산총계' },
  { key: 'liabilities', label: '부채총계' },
  { key: 'equity', label: '자본총계' },
  { key: 'operating_margin', label: '영업이익률' },
  { key: 'net_margin', label: '순이익률' },
  { key: 'debt_ratio', label: '부채비율' },
  { key: 'current_ratio', label: '유동비율' },
  { key: 'revenue_growth', label: '매출증가율' },
  { key: 'roe', label: 'ROE' },
];

const PERIODS: Period[] = ['two_back', 'previous', 'current'];

/**
 * 2~5개 기업 비교표, 첫 기업 기준 차이, 금액/% 분리 차트 및 AI 비교 분석 렌더링
 */
export function ComparePage({ selectedCodes, onToggleSelect }: ComparePageProps) {
  const [period, setPeriod] = useState<Period>('current');
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);

  const compareApi = useApi<[string[], Period], CompareResult>((codes, p, signal) =>
    apiClient.compare({ corp_codes: codes, period: p }, signal)
  );
  const analyzeApi = useApi<[string[], Period], AnalysisResult>((codes, p, signal) =>
    apiClient.analyze({ corp_codes: codes, period: p }, signal)
  );

  // 선택 기업이나 기간이 바뀌면 기존 분석/비교 결과를 즉시 폐기하고 2개 이상일 때만 재조회
  useEffect(() => {
    analyzeApi.reset();
    if (selectedCodes.length < 2) {
      compareApi.reset();
      return;
    }
    void compareApi.execute(selectedCodes, period);
  }, [selectedCodes, period, compareApi.execute, compareApi.reset, analyzeApi.reset]);

  const baseCode = selectedCodes[0];

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">기업 비교</h1>
          <p className="mt-1 text-sm text-slate-600">
            첫 번째 선택 기업을 기준으로 나머지 기업과의 수치 차이(비율은 %p)를 비교합니다.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 rounded-md border border-slate-200 bg-white p-1">
            {PERIODS.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPeriod(p)}
                className={`rounded px-3 py-1 text-xs font-medium ${
                  period === p ? 'bg-blue-600 text-white' : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                {formatPeriodLabel(p)}
              </button>
            ))}
          </div>
          <Link to="/" className="text-sm font-medium text-blue-600 hover:underline">
            ← 탐색
          </Link>
        </div>
      </div>

      <CompanySelector
        selectedCodes={selectedCodes}
        onAdd={(code) => {
          if (!selectedCodes.includes(code)) onToggleSelect(code);
        }}
        onRemove={(code) => {
          if (selectedCodes.includes(code)) onToggleSelect(code);
        }}
      />

      {selectedCodes.length >= 2 && (
        <RequestState
          kind={compareApi.state.kind}
          errorMessage={compareApi.state.kind === 'error' ? compareApi.state.message : undefined}
          onRetry={() => void compareApi.execute(selectedCodes, period)}
        >
          {compareApi.state.kind === 'success' && (() => {
            const cmp = compareApi.state.data;
            const revenueItems = cmp.companies
              .map((d) => {
                const s = d.series.find((x) => x.key === 'revenue');
                return s ? { name: d.company.corp_name, series: s } : null;
              })
              .filter((x): x is NonNullable<typeof x> => x !== null);

            const opMarginItems = cmp.companies
              .map((d) => {
                const s = d.series.find((x) => x.key === 'operating_margin');
                return s ? { name: d.company.corp_name, series: s } : null;
              })
              .filter((x): x is NonNullable<typeof x> => x !== null);

            return (
              <div className="space-y-6">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3">
                  <span className="text-sm font-medium text-slate-800">
                    비교 기준: {cmp.companies[0].company.fs_div} · {cmp.companies[0].company.currency} ·{' '}
                    {formatPeriodLabel(cmp.period)}
                  </span>
                  <button
                    type="button"
                    disabled={analyzeApi.state.kind === 'loading'}
                    onClick={() => void analyzeApi.execute(selectedCodes, cmp.period)}
                    className="rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {analyzeApi.state.kind === 'loading' ? 'AI 비교 분석 중...' : 'AI 비교 분석'}
                  </button>
                </div>

                {cmp.warnings.length > 0 && (
                  <ul className="space-y-1 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">
                    {cmp.warnings.map((w, i) => (
                      <li key={i}>• {w}</li>
                    ))}
                  </ul>
                )}

                {analyzeApi.state.kind === 'error' && (
                  <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                    AI 분석 오류: {analyzeApi.state.message}
                  </div>
                )}

                {analyzeApi.state.kind === 'success' && (
                  <AnalysisPanel
                    analysis={analyzeApi.state.data}
                    onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                  />
                )}

                {/* 지표 행 × 기업 열 비교 테이블(첫 기업 기준 차이 병기) */}
                <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                      <tr>
                        <th className="px-4 py-3">항목</th>
                        {cmp.companies.map((d, idx) => (
                          <th key={d.company.corp_code} className="px-4 py-3 text-right">
                            {d.company.corp_name}
                            {idx === 0 ? ' (기준)' : ''}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {COMPARE_ROWS.map((row) => (
                        <tr key={row.key} className="hover:bg-slate-50">
                          <td className="px-4 py-2.5 font-medium text-slate-800">{row.label}</td>
                          {cmp.companies.map((d, idx) => {
                            const val = findValue([...d.accounts, ...d.metrics], row.key, cmp.period);
                            const text = formatValue(val);
                            const reason = formatStatusReason(val);
                            const diff =
                              idx === 0
                                ? null
                                : cmp.differences.find(
                                    (x) =>
                                      x.base_corp_code === baseCode &&
                                      x.target_corp_code === d.company.corp_code &&
                                      x.key === row.key &&
                                      x.period === cmp.period
                                  );

                            return (
                              <td key={d.company.corp_code} className="px-4 py-2.5 text-right">
                                <div className="flex flex-col items-end">
                                  <span className={`font-mono ${text === 'N/A' ? 'text-slate-400' : 'text-slate-900'}`}>
                                    {text}
                                  </span>
                                  {reason && <span className="text-[11px] text-amber-700">{reason}</span>}
                                  {diff && (
                                    <span className="text-[11px] text-slate-500">
                                      차이: {diff.delta !== null ? `${diff.delta} ${diff.unit}` : 'N/A'}
                                    </span>
                                  )}
                                  {val && val.evidence_ids.length > 0 && (
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setEvidenceTarget({
                                          title: `${d.company.corp_name} · ${row.label}`,
                                          ids: val.evidence_ids,
                                        })
                                      }
                                      className="text-[11px] text-blue-600 hover:underline"
                                    >
                                      근거
                                    </button>
                                  )}
                                </div>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* 금액(매출)과 비율(영업이익률) 축 분리 비교 차트 */}
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <TrendChart
                    title="매출액 비교 추이"
                    unit={cmp.companies[0].company.currency}
                    items={revenueItems}
                  />
                  <TrendChart title="영업이익률 비교 추이" unit="%" items={opMarginItems} />
                </div>
              </div>
            );
          })()}
        </RequestState>
      )}

      <EvidenceModal
        title={evidenceTarget?.title ?? ''}
        evidenceIds={evidenceTarget?.ids ?? null}
        onClose={() => setEvidenceTarget(null)}
      />
    </section>
  );
}

/**
 * 선택 변경 시 이전 응답을 즉시 폐기하고 409 기준 불일치 안내 및 서버 계산 차이를 그대로 노출하는 비교 페이지
 */