// 비교 대상 변경 시 이전 결과 폐기, 기간·지표 탭 전환, 복사·다운로드 및 근거 모달 상태 관리 목적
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
// 정밀 문자열 포맷터, 내부 경고 필터 및 복사·다운로드 유틸리티 참조 목적
import { type DisplayScale, SCALE_OPTIONS, filterVisibleWarnings, formatDeltaValue, formatPeriodLabel, formatStatusReason, formatValue, getSavedDisplayScale, saveDisplayScale } from '../utils/formatters';
import {
  copyTextToClipboard,
  getTodayTag,
  triggerCsvDownload,
  triggerMarkdownDownload,
} from '../utils/exportHelpers';
// 계약 타입 참조 목적
import type { AnalysisResult, CompareResult, Key, Period } from '../api/types';

/**
 * 2~5개 기업을 동일 기준(통화/FS/연도/보고서)으로 비교하고 좌측 요약·추이 레이어와 우측 AI 분석 레이어를 분리해 제공하는 페이지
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

const CHART_TABS: Array<{ key: Key; label: string; isRatio: boolean }> = [
  { key: 'revenue', label: '매출액', isRatio: false },
  { key: 'operating_income', label: '영업이익', isRatio: false },
  { key: 'operating_margin', label: '영업이익률', isRatio: true },
  { key: 'roe', label: 'ROE', isRatio: true },
  { key: 'debt_ratio', label: '부채비율', isRatio: true },
];

const PERIODS: Period[] = ['two_back', 'previous', 'current'];

/**
 * 기업 비교 요약 표와 3개년 전체 시계열을 CSV 2차원 배열로 직렬화
 */
function formatCompareCsvRows(cmp: CompareResult, baseCode: string, scale: DisplayScale): string[][] {
  const summaryHeaders = [
    '구분',
    ...cmp.companies.flatMap((d, idx) =>
      idx === 0 ? [`${d.company.corp_name} (기준)`] : [d.company.corp_name, `${d.company.corp_name} 차이`]
    ),
  ];
  const rows: string[][] = [
    [`[비교 요약 · ${formatPeriodLabel(cmp.period)}]`],
    summaryHeaders,
  ];

  for (const row of COMPARE_ROWS) {
    const cells: string[] = [row.label];
    cmp.companies.forEach((d, idx) => {
      const val = findValue([...d.accounts, ...d.metrics], row.key, cmp.period);
      cells.push(formatValue(val, scale));
      if (idx > 0) {
        const diff = cmp.differences.find(
          (x) =>
            x.base_corp_code === baseCode &&
            x.target_corp_code === d.company.corp_code &&
            x.key === row.key &&
            x.period === cmp.period
        );
        cells.push(diff ? formatDeltaValue(diff.delta, diff.unit, scale) : '-');
      }
    });
    rows.push(cells);
  }

  rows.push([], ['[3개년 전체 시계열]'], ['기업', '지표', ...PERIODS.map((p) => formatPeriodLabel(p))]);
  for (const d of cmp.companies) {
    const allVals = [...d.accounts, ...d.metrics];
    for (const row of COMPARE_ROWS) {
      rows.push([
        d.company.corp_name,
        row.label,
        ...PERIODS.map((p) => formatValue(findValue(allVals, row.key, p), scale)),
      ]);
    }
  }

  return rows;
}

/**
 * 기업 비교 요약 표, 3개년 전체 시계열 및 AI 비교 분석 결과(존재 시)를 마크다운 문자열로 직렬화
 */
function formatCompareMarkdown(
  cmp: CompareResult,
  baseCode: string,
  scale: DisplayScale,
  analysis: AnalysisResult | null
): string {
  const baseCompany = cmp.companies[0].company;
  const headers = [
    '구분',
    ...cmp.companies.flatMap((d, idx) =>
      idx === 0 ? [`${d.company.corp_name} (기준)`] : [d.company.corp_name, `${d.company.corp_name} 차이`]
    ),
  ];
  const alignments = headers.map((_, idx) => (idx === 0 ? '---' : '---:'));

  const parts: string[] = [
    `# 기업 비교 요약 (${formatPeriodLabel(cmp.period)})`,
    `- 비교 기준: ${baseCompany.fs_div} · ${baseCompany.currency} · ${formatPeriodLabel(cmp.period)} (기준 기업: ${baseCompany.corp_name})`,
    '',
    `| ${headers.join(' | ')} |`,
    `| ${alignments.join(' | ')} |`,
  ];

  for (const row of COMPARE_ROWS) {
    const cells: string[] = [row.label];
    cmp.companies.forEach((d, idx) => {
      const val = findValue([...d.accounts, ...d.metrics], row.key, cmp.period);
      cells.push(formatValue(val, scale));
      if (idx > 0) {
        const diff = cmp.differences.find(
          (x) =>
            x.base_corp_code === baseCode &&
            x.target_corp_code === d.company.corp_code &&
            x.key === row.key &&
            x.period === cmp.period
        );
        cells.push(diff ? formatDeltaValue(diff.delta, diff.unit, scale) : '-');
      }
    });
    parts.push(`| ${cells.join(' | ')} |`);
  }

  parts.push(
    '',
    '## 3개년 전체 시계열 수치',
    `| 기업 | 지표 | ${PERIODS.map((p) => formatPeriodLabel(p)).join(' | ')} |`,
    '| --- | --- | ---: | ---: | ---: |'
  );
  for (const d of cmp.companies) {
    const allVals = [...d.accounts, ...d.metrics];
    for (const row of COMPARE_ROWS) {
      const periodVals = PERIODS.map((p) => formatValue(findValue(allVals, row.key, p), scale));
      parts.push(`| ${d.company.corp_name} | ${row.label} | ${periodVals.join(' | ')} |`);
    }
  }

  if (analysis) {
    if (analysis.summary) {
      parts.push('', '## AI 비교 분석 요약', analysis.summary);
    }
    for (const sec of analysis.sections) {
      parts.push('', `### ${sec.title}`, sec.text);
    }
  }

  return parts.join('\n');
}

/**
 * 좌측(비교 요약 표 + 주요 지표 추이 2분할 차트) / 우측(AI 비교 분석 패널) 레이어 구성
 */
export function ComparePage({ selectedCodes, onToggleSelect }: ComparePageProps) {
  const [period, setPeriod] = useState<Period>('current');
  const [displayScale, setDisplayScale] = useState<DisplayScale>(() => getSavedDisplayScale());
  const [activeChartKey, setActiveChartKey] = useState<Key>('revenue');
  const [evidenceTarget, setEvidenceTarget] = useState<{ title: string; ids: string[] } | null>(null);
  const [copied, setCopied] = useState(false);
  const [downloadMenuOpen, setDownloadMenuOpen] = useState(false);

  const compareApi = useApi<[string[], Period], CompareResult>((codes, p, signal) =>
    apiClient.compare({ corp_codes: codes, period: p }, signal)
  );
  const analyzeApi = useApi<[string[], Period], AnalysisResult>((codes, p, signal) =>
    apiClient.analyze({ corp_codes: codes, period: p }, signal)
  );

  // 선택 기업이나 기간이 바뀌면 기존 분석/비교 결과를 즉시 폐기하고 2개 이상일 때만 재조회
  useEffect(() => {
    setCopied(false);
    setDownloadMenuOpen(false);
    analyzeApi.reset();
    if (selectedCodes.length < 2) {
      compareApi.reset();
      return;
    }
    void compareApi.execute(selectedCodes, period);
  }, [selectedCodes, period, compareApi.execute, compareApi.reset, analyzeApi.reset]);

  const baseCode = selectedCodes[0];

  const handleCopyCompare = async (cmp: CompareResult) => {
    const analysis = analyzeApi.state.kind === 'success' ? analyzeApi.state.data : null;
    const ok = await copyTextToClipboard(formatCompareMarkdown(cmp, baseCode, displayScale, analysis));
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    }
  };

  const handleDownloadMarkdown = (cmp: CompareResult) => {
    const analysis = analyzeApi.state.kind === 'success' ? analyzeApi.state.data : null;
    triggerMarkdownDownload(
      formatCompareMarkdown(cmp, baseCode, displayScale, analysis),
      `finsight_compare_${getTodayTag()}.md`
    );
    setDownloadMenuOpen(false);
  };

  const handleDownloadCsv = (cmp: CompareResult) => {
    triggerCsvDownload(
      formatCompareCsvRows(cmp, baseCode, displayScale),
      `finsight_compare_${getTodayTag()}.csv`
    );
    setDownloadMenuOpen(false);
  };

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">기업 비교</h1>
          <p className="fs-muted mt-1 text-sm">
            선택한 기업의 재무성과와 안정성을 한눈에 비교하고, AI 분석으로 인사이트를 확인하세요.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="금액 표시 단위 선택"
            className="flex items-center rounded-full border p-0.5"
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
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium transition-all ${
                  displayScale === opt.id ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div
            role="group"
            aria-label="조회 기간 선택"
            className="flex items-center rounded-full border p-0.5"
            style={{ backgroundColor: 'var(--fs-bg-subtle)', borderColor: 'var(--fs-border)' }}
          >
            {PERIODS.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPeriod(p)}
                className={`rounded-full px-2.5 py-0.5 text-xs font-medium transition-all ${
                  period === p ? 'fs-btn-primary shadow-xs' : 'fs-muted hover:opacity-80'
                }`}
              >
                {formatPeriodLabel(p)}
              </button>
            ))}
          </div>
          <Link to="/" className="fs-accent-link text-sm font-medium hover:underline">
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
            const visibleWarnings = filterVisibleWarnings(cmp.warnings);
            const primaryTab = CHART_TABS.find((t) => t.key === activeChartKey) ?? CHART_TABS[0];
            const secondaryTab =
              primaryTab.key === 'operating_income'
                ? CHART_TABS.find((t) => t.key === 'operating_margin')!
                : CHART_TABS.find((t) => t.key === 'operating_income')!;

            const buildSeriesItems = (targetKey: Key) =>
              cmp.companies
                .map((d) => {
                  const s = d.series.find((x) => x.key === targetKey);
                  return s ? { name: d.company.corp_name, series: s } : null;
                })
                .filter((x): x is NonNullable<typeof x> => x !== null);

            const primaryItems = buildSeriesItems(primaryTab.key);
            const secondaryItems = buildSeriesItems(secondaryTab.key);
            const baseCurrency = cmp.companies[0].company.currency;

            return (
              <div className="space-y-4">
                {/* 상단 기준 및 AI 비교·복사·다운로드 실행 바 */}
                <div className="fs-card flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="font-semibold">비교 기준</span>
                    <span className="fs-subtle rounded-full border px-2.5 py-0.5 text-xs font-medium">
                      {cmp.companies[0].company.fs_div} · {baseCurrency} · {formatPeriodLabel(cmp.period)}
                    </span>
                    <span className="fs-muted text-xs">
                      (기준 기업: {cmp.companies[0].company.corp_name})
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      aria-label="비교 결과 복사"
                      title="비교 요약·3개년 시계열·AI 분석 복사"
                      onClick={() => void handleCopyCompare(cmp)}
                      className="fs-input inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium hover:opacity-80"
                    >
                      <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.8">
                        {copied ? (
                          <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                        ) : (
                          <>
                            <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                          </>
                        )}
                      </svg>
                      <span>{copied ? '복사됨' : '복사'}</span>
                    </button>

                    <div className="relative">
                      <button
                        type="button"
                        aria-label="비교 결과 다운로드"
                        title="비교 결과 다운로드 (.md / .csv)"
                        onClick={() => setDownloadMenuOpen((prev) => !prev)}
                        className="fs-input inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium hover:opacity-80"
                      >
                        <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.8">
                          <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
                          />
                        </svg>
                        <span>다운로드</span>
                      </button>

                      {downloadMenuOpen && (
                        <div
                          className="absolute right-0 top-full z-30 mt-1.5 flex w-40 flex-col rounded-xl border p-1 shadow-lg"
                          style={{ backgroundColor: 'var(--fs-bg-card)', borderColor: 'var(--fs-border)' }}
                        >
                          <button
                            type="button"
                            onClick={() => handleDownloadMarkdown(cmp)}
                            className="rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors hover:bg-slate-100/80"
                          >
                            마크다운 (.md)
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDownloadCsv(cmp)}
                            className="rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors hover:bg-slate-100/80"
                          >
                            엑셀 표 (.csv)
                          </button>
                        </div>
                      )}
                    </div>

                    <button
                      type="button"
                      disabled={analyzeApi.state.kind === 'loading'}
                      onClick={() => void analyzeApi.execute(selectedCodes, cmp.period)}
                      className="fs-btn-primary rounded-lg px-4 py-1.5 text-sm font-semibold disabled:opacity-50"
                    >
                      {analyzeApi.state.kind === 'loading' ? 'AI 비교 분석 중...' : 'AI 비교 분석'}
                    </button>
                  </div>
                </div>

                {visibleWarnings.length > 0 && (
                  <ul className="space-y-1 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">
                    {visibleWarnings.map((w, i) => (
                      <li key={i}>• {w}</li>
                    ))}
                  </ul>
                )}

                {/* 2컬럼 레이어 분리: 좌측(비교 요약 표 + 주요 지표 추이) / 우측(AI 비교 분석) */}
                <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
                  {/* 좌측 메인 데이터 레이어 */}
                  <div className="space-y-6 xl:col-span-7">
                    {/* Layer 1: 비교 요약 테이블 */}
                    <div className="fs-card overflow-hidden">
                      <div className="flex items-center justify-between border-b px-5 py-3.5" style={{ borderColor: 'var(--fs-border)' }}>
                        <h2 className="text-base font-bold">비교 요약</h2>
                        <span className="fs-muted text-xs">첫 기업 대비 차이 병기</span>
                      </div>
                      <div className="overflow-x-auto">
                        <table className="min-w-full divide-y divide-slate-200 text-sm">
                          <thead className="fs-subtle text-left text-xs font-semibold">
                            <tr>
                              <th className="px-4 py-3">구분</th>
                              {cmp.companies.map((d, idx) => (
                                <th key={d.company.corp_code} className="px-4 py-3 text-right">
                                  <div className="font-bold">
                                    {d.company.corp_name}
                                    {idx === 0 && (
                                      <span
                                        className="ml-1.5 rounded px-1.5 py-0.5 text-[10px] font-semibold"
                                        style={{ backgroundColor: 'var(--fs-accent-soft)', color: 'var(--fs-accent-text)' }}
                                      >
                                        기준
                                      </span>
                                    )}
                                  </div>
                                  <div className="fs-muted mt-0.5 text-[11px] font-normal">
                                    {d.company.stock_code ?? d.company.corp_code}
                                  </div>
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {COMPARE_ROWS.map((row) => (
                              <tr key={row.key} className="hover:bg-slate-50/70">
                                <td className="px-4 py-2.5 font-medium">{row.label}</td>
                                {cmp.companies.map((d, idx) => {
                                  const val = findValue([...d.accounts, ...d.metrics], row.key, cmp.period);
                                  const text = formatValue(val, displayScale);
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
                                  const isPositive = diff?.delta !== null && diff?.delta !== undefined && !String(diff.delta).startsWith('-') && String(diff.delta) !== '0';
                                  const isNegative = diff?.delta !== null && diff?.delta !== undefined && String(diff.delta).startsWith('-');

                                  return (
                                    <td key={d.company.corp_code} className="px-4 py-2.5 text-right">
                                      <div className="flex flex-col items-end gap-0.5">
                                        <span className={`fs-num font-mono font-medium ${text === 'N/A' ? 'fs-muted' : ''}`}>
                                          {text}
                                        </span>
                                        {reason && <span className="text-[11px] text-amber-600">{reason}</span>}
                                        {diff && (
                                          <span
                                            className={`inline-flex items-center rounded px-1.5 py-0.5 text-[11px] font-medium ${
                                              isPositive
                                                ? 'bg-emerald-50 text-emerald-700'
                                                : isNegative
                                                  ? 'bg-rose-50 text-rose-700'
                                                  : 'fs-muted'
                                            }`}
                                          >
                                            차이: {formatDeltaValue(diff.delta, diff.unit, displayScale)}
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
                                            className="fs-accent-link text-[11px] hover:underline"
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

                    {/* Layer 2: 주요 지표 추이 */}
                    <div className="fs-card space-y-4 p-5">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <h2 className="text-base font-bold">주요 지표 추이</h2>
                        <div className="fs-subtle flex flex-wrap items-center gap-1 rounded-lg border p-1">
                          {CHART_TABS.map((tab) => (
                            <button
                              key={tab.key}
                              type="button"
                              onClick={() => setActiveChartKey(tab.key)}
                              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                                activeChartKey === tab.key ? 'fs-btn-primary' : 'fs-muted hover:opacity-80'
                              }`}
                            >
                              {tab.label}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                        <TrendChart
                          title={`${primaryTab.label} 추이`}
                          unit={primaryTab.isRatio ? '%' : baseCurrency}
                          items={primaryItems}
                          scale={displayScale}
                        />
                        <TrendChart
                          title={`${secondaryTab.label} 추이`}
                          unit={secondaryTab.isRatio ? '%' : baseCurrency}
                          items={secondaryItems}
                          scale={displayScale}
                        />
                      </div>
                    </div>
                  </div>

                  {/* 우측 AI 비교 분석 레이어 */}
                  <div className="xl:sticky xl:top-24 xl:col-span-5">
                    {analyzeApi.state.kind === 'error' && (
                      <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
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

                    {(analyzeApi.state.kind === 'idle' || analyzeApi.state.kind === 'loading') && (
                      <div className="fs-card space-y-4 p-5">
                        <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--fs-border)' }}>
                          <h2 className="text-base font-bold">AI 비교 분석</h2>
                          <span
                            className="rounded-full px-2.5 py-0.5 text-xs font-medium"
                            style={{ backgroundColor: 'var(--fs-accent-soft)', color: 'var(--fs-accent-text)' }}
                          >
                            AI 재무 분석
                          </span>
                        </div>
                        <div className="fs-subtle rounded-xl border p-4 text-sm leading-relaxed">
                          <p className="font-medium">
                            {analyzeApi.state.kind === 'loading'
                              ? '선택한 기업의 수익성·성장성·안정성을 비교 분석하고 있습니다...'
                              : '상단의 「AI 비교 분석」 버튼을 누르면 수익성·성장성·안정성 비교 및 근거 기반 종합 요약이 이 영역에 표시됩니다.'}
                          </p>
                          <p className="fs-muted mt-1.5 text-xs">
                            모든 분석 문장은 계산된 재무 수치와 원문 근거 ID(fact_ids) 검증을 거쳐 생성됩니다.
                          </p>
                        </div>
                        <button
                          type="button"
                          disabled={analyzeApi.state.kind === 'loading'}
                          onClick={() => void analyzeApi.execute(selectedCodes, cmp.period)}
                          className="fs-btn-primary w-full rounded-lg py-2.5 text-sm font-semibold disabled:opacity-50"
                        >
                          {analyzeApi.state.kind === 'loading' ? 'AI 비교 분석 중...' : 'AI 비교 분석 실행'}
                        </button>
                      </div>
                    )}
                  </div>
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
 * 선택 변경 시 이전 응답을 즉시 폐기하고 409 기준 불일치 안내, 서버 계산 차이, 2컬럼 레이어 및 단위 변환을 제공하는 비교 페이지
 */