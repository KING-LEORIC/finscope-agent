// JSON Schema draft 2020-12 기반 OpenAPI 응답 구조 검증 목적
// - Ajv2020 : api_contract.json의 2020-12 스키마 및 내부 $ref 해석용 컴파일러
import Ajv2020 from 'ajv/dist/2020';
// 복사된 OpenAPI 계약 원본 로드 목적
// - contract : 런타임 응답 검증에 사용할 스키마 정의 원본
import contract from './fixtures/api_contract.json';
// API 응답 모델 타입 안전성 확보 목적
// - DetailResult, SearchResult 등 : 의미 검증 함수의 입력 타입 지정
import type {
  AgentResponse,
  AnalysisResult,
  CompareResult,
  DetailResult,
  Key,
  Period,
  SearchRequest,
  SearchResult,
  Series,
  Value,
} from './types';

/**
 * Ajv 2020-12 구조 검증과 v7.3 단위 경고(UNIT_SCALE_UNVERIFIED)·통화 일관성 의미 검증을 결합한 런타임 검증기
 */

const accounts: Key[] = [
  'assets',
  'liabilities',
  'equity',
  'current_assets',
  'current_liabilities',
  'revenue',
  'operating_income',
  'net_income',
  'operating_cash_flow',
];
const metrics: Key[] = [
  'operating_margin',
  'net_margin',
  'debt_ratio',
  'current_ratio',
  'revenue_growth',
  'roe',
];
const keys = [...accounts, ...metrics];
const periods: Period[] = ['two_back', 'previous', 'current'];

/**
 * 두 JSON 값의 깊은 구조적 동등성 비교 목적
 */
const eq = (a: unknown, b: unknown): boolean => {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((x, i) => eq(x, b[i]));
  }
  if (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b)) {
    const x = a as Record<string, unknown>;
    const y = b as Record<string, unknown>;
    return (
      Object.keys(x).length === Object.keys(y).length &&
      Object.keys(x).every((k) => Object.hasOwn(y, k) && eq(x[k], y[k]))
    );
  }
  return false;
};

// 배열 내 중복 문자열 존재 여부 판별용 헬퍼
const unique = (a: string[]) => new Set(a).size === a.length;
// 순서 무관 집합 일치 여부 검증용 헬퍼
const sameSet = (a: string[], b: string[]) => unique(a) && a.length === b.length && a.every((x) => b.includes(x));
// v7.3 필수 단위 미검증 경고 전파 여부 확인용 헬퍼
const hasUnitWarning = (r: { warnings: string[] }) => r.warnings.includes('UNIT_SCALE_UNVERIFIED');
// 계정/지표 키와 기간 슬롯을 단일 식별 문자열로 결합
const slot = (v: Value) => `${v.key}:${v.period}`;

/**
 * 시계열 포인트의 기간 순서(전전기→전기→당기) 및 키 일관성 검증
 */
const seriesOK = (s: Series) =>
  eq(s.points.map((v) => v.period), periods) && s.points.every((v) => v.key === s.key);

/**
 * 기업 상세 응답의 단위 경고 포함, 27개 계정·18개 지표·15개 시계열 커버리지 및 단위 일치 검증
 */
const detailOK = (r: DetailResult) => {
  const all = [...r.accounts, ...r.metrics];
  return (
    hasUnitWarning(r) &&
    eq(r.accounts.map(slot), accounts.flatMap((k) => periods.map((p) => `${k}:${p}`))) &&
    eq(r.metrics.map(slot), metrics.flatMap((k) => periods.map((p) => `${k}:${p}`))) &&
    r.accounts.every((v) => v.unit === r.company.currency) &&
    r.metrics.every((v) => v.unit === '%') &&
    eq(r.series.map((s) => s.key), keys) &&
    r.series.every(
      (s) =>
        seriesOK(s) &&
        s.corp_code === r.company.corp_code &&
        eq(s.points, periods.map((p) => all.find((v) => v.key === s.key && v.period === p)))
    )
  );
};

/**
 * 검색 결과의 단위 경고, 페이지네이션 경계, 결측 제외 건수, 평균·중간값 표본 수 및 과거 시계열 통화 일치 검증
 */
const searchOK = (r: SearchResult) => {
  const a = r.applied;
  const mediansOK =
    r.medians === undefined ||
    (sameSet(r.medians.map((x) => x.key), metrics) &&
      r.medians.every((x) => x.count >= 0 && x.count <= r.total && (x.value === null) === (x.count === 0)));
  return (
    hasUnitWarning(r) &&
    unique(a.trends.map((t) => t.key)) &&
    r.page === a.page &&
    r.page_size === a.page_size &&
    r.total >= 0 &&
    r.total <= r.universe_count &&
    r.excluded_missing >= 0 &&
    r.excluded_missing <= r.universe_count - r.total &&
    r.rows.length === Math.max(0, Math.min(r.page_size, r.total - (r.page - 1) * r.page_size)) &&
    unique(r.rows.map((x) => x.company.corp_code)) &&
    sameSet(r.averages.map((x) => x.key), metrics) &&
    r.averages.every((x) => x.count >= 0 && x.count <= r.total && (x.value === null) === (x.count === 0)) &&
    mediansOK &&
    r.rows.every(
      (row) =>
        row.company.currency === a.currency &&
        (a.fs_div === null || row.company.fs_div === a.fs_div) &&
        sameSet(row.values.map(slot), keys.map((k) => `${k}:${a.period}`)) &&
        row.values.every((v) => v.unit === (metrics.includes(v.key) ? '%' : row.company.currency)) &&
        sameSet(row.series.map((s) => s.key), ['revenue', 'operating_income']) &&
        row.series.every(
          (s) =>
            seriesOK(s) &&
            s.points.every((v) => v.unit === row.company.currency) &&
            s.corp_code === row.company.corp_code &&
            eq(s.points.find((v) => v.period === a.period), row.values.find((v) => v.key === s.key))
        )
    )
  );
};

/**
 * 비교 결과의 단위 경고, 동일 기준(통화/FS/연도/보고서) 및 첫 기업 대비 차이(differences) 무결성 검증
 */
const compareOK = (r: CompareResult) => {
  const base = r.companies[0].company;
  const codes = r.companies.map((d) => d.company.corp_code);
  const value = (code: string, k: Key) => {
    const d = r.companies.find((x) => x.company.corp_code === code)!;
    return [...d.accounts, ...d.metrics].find((v) => v.key === k && v.period === r.period)!;
  };
  return (
    hasUnitWarning(r) &&
    unique(codes) &&
    r.companies.every(
      (d) =>
        detailOK(d) &&
        d.company.currency === base.currency &&
        d.company.fs_div === base.fs_div &&
        d.company.bsns_year === base.bsns_year &&
        d.company.reprt_code === base.reprt_code
    ) &&
    sameSet(
      r.differences.map((x) => `${x.target_corp_code}:${x.key}`),
      codes.slice(1).flatMap((c) => keys.map((k) => `${c}:${k}`))
    ) &&
    r.differences.every(
      (x) =>
        x.base_corp_code === codes[0] &&
        x.period === r.period &&
        x.unit === (metrics.includes(x.key) ? 'pp' : base.currency) &&
        (x.delta === null) === (value(codes[0], x.key).value === null || value(x.target_corp_code, x.key).value === null)
    )
  );
};

/**
 * unavailable 모드일 때 빈 섹션 배열 강제 및 정상/대체 분석 시 단위 경고 포함 여부 확인
 */
const analysisOK = (r: AnalysisResult) =>
  r.mode === 'unavailable' ? r.sections.length === 0 : hasUnitWarning(r);

/**
 * Agent 응답의 status·intent별 허용 패널 조합, 단위 경고 전파 및 분석 대상 기업 일치 검증
 */
const agentOK = (r: AgentResponse) => {
  const fields = ['search', 'detail', 'comparison', 'analysis'] as const;
  const present = fields.filter((k) => r[k] !== null);
  if (r.status === 'NEED_CLARIFICATION' || r.status === 'UNSUPPORTED') {
    return present.length === 0 && (r.intent === 'UNSUPPORTED') === (r.status === 'UNSUPPORTED');
  }
  // v8.0 후속 질문 문맥(last_period, last_search)이 응답의 실제 적용 검색·기간과 일치하는지 검증
  const ctx = r.context;
  if (r.search) {
    const a = r.search.applied;
    if (ctx.last_period !== undefined && ctx.last_period !== a.period) return false;
    if (ctx.last_search !== undefined) {
      const c = ctx.last_search;
      if (
        c.query !== a.query ||
        c.currency !== a.currency ||
        c.fs_div !== a.fs_div ||
        !eq(c.filters, a.filters) ||
        !eq(c.trends, a.trends) ||
        !eq(c.sort, a.sort)
      ) {
        return false;
      }
    }
  } else {
    if (ctx.last_search !== undefined) return false;
    if (
      ctx.last_period !== undefined &&
      ((r.comparison && ctx.last_period !== r.comparison.period) ||
        (r.analysis && ctx.last_period !== r.analysis.period))
    ) {
      return false;
    }
  }
  const primary = { SEARCH: 'search', DETAIL: 'detail', COMPARE: 'comparison', ANALYZE: 'analysis', UNSUPPORTED: null }[
    r.intent
  ];
  if (
    !primary ||
    !present.some((k) => k === primary) ||
    present.some((k) => !(primary === 'analysis' ? ['analysis', 'detail', 'comparison'] : [primary, 'analysis']).includes(k)) ||
    (r.detail && r.comparison)
  ) {
    return false;
  }
  if (
    (r.search && !searchOK(r.search)) ||
    (r.detail && !detailOK(r.detail)) ||
    (r.comparison && !compareOK(r.comparison)) ||
    (r.analysis && !analysisOK(r.analysis))
  ) {
    return false;
  }
  // 수치 패널이나 유효 분석 결과가 포함된 응답에는 반드시 UNIT_SCALE_UNVERIFIED 경고를 전파해야 함
  if ((r.search || r.detail || r.comparison || (r.analysis && r.analysis.mode !== 'unavailable')) && !hasUnitWarning(r)) {
    return false;
  }
  if (r.analysis) {
    const a = r.analysis;
    if (r.detail && !eq(a.corp_codes, [r.detail.company.corp_code])) return false;
    if (
      r.comparison &&
      (!eq(a.corp_codes, r.comparison.companies.map((d) => d.company.corp_code)) || a.period !== r.comparison.period)
    ) {
      return false;
    }
    if (
      r.search &&
      (a.period !== r.search.applied.period ||
        !a.corp_codes.every((c) => r.search!.rows.slice(0, 5).some((x) => x.company.corp_code === c)))
    ) {
      return false;
    }
  }
  return true;
};

/**
 * JSON Schema 구조 검증을 통과한 응답 데이터에 대해 도메인 업무 의미 규칙을 수행
 */
export function validateSemantics(model: string, data: unknown): boolean {
  try {
    switch (model) {
      case 'DetailResult':
        return detailOK(data as DetailResult);
      case 'SearchResult':
        return searchOK(data as SearchResult);
      case 'CompareResult':
        return compareOK(data as CompareResult);
      case 'AgentResponse':
        return agentOK(data as AgentResponse);
      case 'AnalysisResult':
        return analysisOK(data as AnalysisResult);
      case 'SearchRequest':
      case 'AppliedSearch':
        return unique(((data as SearchRequest).trends ?? []).map((t) => t.key));
      case 'Series':
        return seriesOK(data as Series);
      default:
        return true;
    }
  } catch {
    return false;
  }
}

export type Contract = { components: { schemas: Record<string, unknown> } };
export type Compile = (schema: object) => (data: unknown) => boolean;

/**
 * 모델별 스키마 컴파일 결과를 캐싱하여 반복 검증 비용을 줄이는 검증기 팩토리
 */
export function createValidator(contractData: Contract, compile: Compile) {
  const cache = new Map<string, (data: unknown) => boolean>();
  return (model: string, data: unknown): boolean => {
    if (!Object.hasOwn(contractData.components.schemas, model)) return false;
    let check = cache.get(model);
    if (!check) {
      check = compile({
        $schema: 'https://json-schema.org/draft/2020-12/schema',
        components: contractData.components,
        $ref: `#/components/schemas/${model}`,
      });
      cache.set(model, check);
    }
    return check(data) && validateSemantics(model, data);
  };
}

// 설계 문서 규격에 맞춘 Ajv 2020-12 인스턴스 생성(강제 형변환·기본값 주입 비활성화)
const ajv = new Ajv2020({ strict: false, allErrors: true, coerceTypes: false, useDefaults: false });

/**
 * 실제 앱과 테스트에서 공통으로 사용하는 기본 API 응답 검증 함수
 */
export const validate = createValidator(contract as Contract, (schema) => {
  const compiled = ajv.compile(schema);
  return (data: unknown) => Boolean(compiled(data));
});

/**
 * v7.3 계약 기준의 UNIT_SCALE_UNVERIFIED 전파 및 시계열 통화 일치 검증을 포함해 무결성을 보장하는 구조
 */