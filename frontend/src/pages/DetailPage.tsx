// URL 기업코드 추출 및 로컬 기간/모달 상태 관리 목적
// - useEffect, useState : 상세 조회 자동 실행, 로컬 기간 슬롯 전환 및 근거 모달 제어
// - Link, useParams : 탐색 복귀 경로 및 :corpCode 파라미터 추출
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
// 상세 조회·AI 분석 API 호출 및 값 탐색 헬퍼 참조 목적
// - apiClient, findValue : /companies/{corp_code}, /analyze 호출 및 기간별 값 추출
import { apiClient, findValue } from '../api/client';
// 요청 취소·stale 방어 훅 사용 목적
// - useApi : 상세 조회와 AI 분석 요청의 비동기 상태를 독립적으로 관리
import { useApi } from '../hooks/useApi';
// 공통 UI 컴포넌트 참조 목적
import { RequestState } from '../components/RequestState';
import { MetricCard } from '../components/MetricCard';
import { TrendChart } from '../components/TrendChart';
import { AnalysisPanel } from '../components/AnalysisPanel';
import { EvidenceModal } from '../components/EvidenceModal';
// 정밀 문자열 포맷터 참조 목적
import { type DisplayScale, SCALE_OPTIONS, filterVisibleWarnings, formatPeriodLabel, formatStatusReason, formatValue, getSavedDisplayScale, saveDisplayScale } from '../utils/formatters';
// 계약 타입 참조 목적
import type { AnalysisResult, DetailResult, Key, Period } from '../api/types';

/**
 * 9개 핵심 계정, 6개 비율, 3기간 재무표, 금액/% 분리 차트, 근거 모달 및 AI 분석을 제공하는 기업 상세 페이지
 */

const ACCOUNT_ITEMS: Array<{ key: Key; label: string }> = [
  { key: 'assets', label: '자산총계' },
  { key: 'liabilities', label: '부채총계' },
  { key: 'equity', label: '자본총계' },
  { key: 'current_assets', label: '유동자산' },
  { key: 'current_liabilities', label: '유동부채' },
  { key: 'revenue', label: '매출액' },
  { key: 'operating_income', label: '영업이익' },
  { key: 'net_income', label: '당기순이익' },
  { key: 'operating_cash_flow', label: '영업활동현금흐름' },
];

const METRIC_ITEMS: Array<{ key: Key; label: string }> = [
  { key: 'operating_margin', label: '영업이익률' },
  { key: 'net_margin', label: '순이익률' },
  { key: 'debt_ratio', label: '부채비율' },
  { key: 'current_ratio', label: '유동비율' },
  { key: 'revenue_growth', label: '매출증가율' },
  { key: 'roe', label: 'ROE' },
];

const PERIODS: Period[] = ['two_back', 'previous', 'current'];

/**
 * 단일 기업의 3기간 재무 카드·표·시계열 차트·근거 및 AI 분석 결과 렌더링
 */
export function DetailPage() {
  const { corpCode } = useParams();
  // 이미 받은 DetailResult에 3기간이 모두 포함되므로 기간 전환은 서버 재요청 없이 로컬 상태로 처리
  const [selectedPeriod, setSelectedPeriod] = useState<Period>('current');
  const [displayScale, setDisplayScale] = useState<DisplayScale>(() => getSavedDisplayScale());
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);

  const detailApi = useApi<[string], DetailResult>((code, signal) => apiClient.detail(code, signal));
  const analyzeApi = useApi<[string, Period], AnalysisResult>((code, period, signal) =>
    apiClient.analyze({ corp_codes: [code], period }, signal)
  );

  useEffect(() => {
    if (!corpCode) return;
    analyzeApi.reset();
    void detailApi.execute(corpCode);
  }, [corpCode, detailApi.execute, analyzeApi.reset]);

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link to="/" className="text-sm font-medium text-blue-600 hover:underline">
          ← 기업 탐색으로 돌아가기
        </Link>

        {/* 표시 단위 및 기간 슬롯 로컬 전환 버튼 */}
        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="금액 표시 단위 선택"
            className="flex items-center rounded-lg border p-0.5"
            style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
          >
            {SCALE_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => {
                  setDisplayScale(opt.id);
                  saveDisplayScale(opt.id);
                }}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-all ${
                  displayScale === opt.id ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1 rounded-md border border-slate-200 bg-white p-1">
          {PERIODS.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setSelectedPeriod(p)}
              className={`rounded px-3 py-1 text-xs font-medium ${
                selectedPeriod === p ? 'bg-blue-600 text-white' : 'text-slate-700 hover:bg-slate-100'
              }`}
            >
              {formatPeriodLabel(p)}
            </button>
          ))}
          </div>
        </div>
      </div>

      <RequestState
        kind={detailApi.state.kind}
        errorMessage={detailApi.state.kind === 'error' ? detailApi.state.message : undefined}
        onRetry={() => corpCode && void detailApi.execute(corpCode)}
      >
        {detailApi.state.kind === 'success' && (() => {
          const d = detailApi.state.data;
          const allValues = [...d.accounts, ...d.metrics];
          const amountSeries = (['revenue', 'operating_income', 'net_income'] as Key[])
            .map((k) => {
              const s = d.series.find((x) => x.key === k);
              const label = ACCOUNT_ITEMS.find((a) => a.key === k)?.label ?? k;
              return s ? { name: label, series: s } : null;
            })
            .filter((x): x is NonNullable<typeof x> => x !== null);

          const ratioSeries = (['operating_margin', 'roe'] as Key[])
            .map((k) => {
              const s = d.series.find((x) => x.key === k);
              const label = METRIC_ITEMS.find((m) => m.key === k)?.label ?? k;
              return s ? { name: label, series: s } : null;
            })
            .filter((x): x is NonNullable<typeof x> => x !== null);

          return (
            <div className="space-y-6">
              {/* 기업 메타 헤더 및 경고 */}
              <div className="rounded-lg border border-slate-200 bg-white p-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <h1 className="text-2xl font-bold text-slate-900">
                      {d.company.corp_name} ({d.company.stock_code})
                    </h1>
                    <p className="mt-1 text-xs text-slate-600">
                      기업코드 {d.company.corp_code} · 공시 {d.company.rcept_no} · {d.company.fs_div} · {d.company.currency}
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={analyzeApi.state.kind === 'loading'}
                    onClick={() => void analyzeApi.execute(d.company.corp_code, selectedPeriod)}
                    className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {analyzeApi.state.kind === 'loading' ? 'AI 분석 중...' : 'AI 재무 분석 요청'}
                  </button>
                </div>

                {(() => {
                  const visibleWarnings = filterVisibleWarnings(d.warnings);
                  return visibleWarnings.length > 0 ? (
                    <ul className="mt-3 space-y-1 rounded bg-amber-50 p-3 text-xs text-amber-800">
                      {visibleWarnings.map((w, i) => (
                        <li key={i}>• {w}</li>
                      ))}
                    </ul>
                  ) : null;
                })()}
              </div>

              {/* AI 분석 결과 (실패/unavailable 시에도 기존 재무 화면 유지) */}
              {analyzeApi.state.kind === 'error' && (
                <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
                  AI 분석 오류: {analyzeApi.state.message}
                </div>
              )}
              {analyzeApi.state.kind === 'success' && (
                <AnalysisPanel
                  analysis={analyzeApi.state.data}
                  scale={displayScale}
                  onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                />
              )}

              {/* 6개 재무비율 카드 */}
              <div>
                <h2 className="mb-3 text-base font-bold text-slate-900">핵심 재무비율</h2>
                <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
                  {METRIC_ITEMS.map((m) => (
                    <MetricCard
                      key={m.key}
                      label={m.label}
                      item={findValue(d.metrics, m.key, selectedPeriod)}
                      onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                    />
                  ))}
                </div>
              </div>

              {/* 9개 핵심 계정 카드 */}
              <div>
                <h2 className="mb-3 text-base font-bold text-slate-900">핵심 계정</h2>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                  {ACCOUNT_ITEMS.map((a) => (
                    <MetricCard
                      key={a.key}
                      label={a.label}
                      item={findValue(d.accounts, a.key, selectedPeriod)}
                      onInspectEvidence={(title, ids) => setEvidenceTarget({ title, ids })}
                    />
                  ))}
                </div>
              </div>

              {/* 금액과 비율(%) 축 분리 추이 차트 */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <TrendChart title="주요 손익 추이" unit={d.company.currency} items={amountSeries} scale={displayScale} />
                <TrendChart title="주요 수익성 비율 추이" unit="%" items={ratioSeries} scale={displayScale} />
              </div>

              {/* 3기간 전체 재무제표 요약 표 */}
              <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                    <tr>
                      <th className="px-4 py-3">항목</th>
                      {PERIODS.map((p) => (
                        <th key={p} className="px-4 py-3 text-right">
                          {formatPeriodLabel(p)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {[...ACCOUNT_ITEMS, ...METRIC_ITEMS].map((item) => (
                      <tr key={item.key} className="hover:bg-slate-50">
                        <td className="px-4 py-2.5 font-medium text-slate-800">{item.label}</td>
                        {PERIODS.map((p) => {
                          const v = findValue(allValues, item.key, p);
                          const txt = formatValue(v, displayScale);
                          const reason = formatStatusReason(v);
                          return (
                            <td key={p} className="px-4 py-2.5 text-right">
                              <div className="flex flex-col items-end">
                                <span className={`font-mono ${txt === 'N/A' ? 'text-slate-400' : 'text-slate-900'}`}>
                                  {txt}
                                </span>
                                {reason && <span className="text-[11px] text-amber-700">{reason}</span>}
                                {v && v.evidence_ids.length > 0 && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setEvidenceTarget({
                                        title: `${item.label} (${formatPeriodLabel(p, v.period_label)})`,
                                        ids: v.evidence_ids,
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
            </div>
          );
        })()}
      </RequestState>

      <EvidenceModal
        title={evidenceTarget?.title ?? ''}
        evidenceIds={evidenceTarget?.ids ?? null}
        onClose={() => setEvidenceTarget(null)}
      />
    </section>
  );
}

/**
 * 3기간 원문 데이터, 금액/% 축 분리 차트, 공통 AnalysisPanel 및 근거 모달을 결합한 기업 상세 페이지
 */