// API 응답 값·통화·상태·기간 타입 참조 목적
// - Currency, Period, Status, Value : 통화명 매핑 및 결측 사유 정적 타입 보장
import type { Currency, Period, Status, Value } from '../api/types';

/**
 * 서버 Decimal 문자열 정밀도를 유지하면서 천 단위 콤마, 만/억/조 단위 변환, 문장 내 금액 포맷 및 경고 문구를 제공하는 유틸리티
 */

export type DisplayScale = 'base' | 'man' | 'eok' | 'jo';

const SHIFTS: Record<DisplayScale, number> = { base: 0, man: 4, eok: 8, jo: 12 };
const SCALE_LABELS: Record<DisplayScale, string> = { base: '', man: '만', eok: '억', jo: '조' };
const CURRENCY_NAMES: Record<Currency, string> = { KRW: '원', USD: '달러', CNY: '위안', JPY: '엔' };
const DECIMAL_RE = /^-?[0-9]+(?:\.[0-9]+)?$(?![\s\S])/;

// 차트 외 화면 표시에서 JS number 변환 없이 원문 상태를 그대로 안내하기 위한 사유 사전
export const STATUS_REASON: Record<Status, string> = {
  OK: '',
  MISSING_ACCOUNT: '계정 없음',
  MISSING_AMOUNT: '금액 공란',
  INVALID_AMOUNT: '비정상 금액',
  AMBIGUOUS_ACCOUNT: '계정 값 충돌',
  INVALID_DENOMINATOR: '분모 0/음수',
  PERIOD_MISMATCH: '기수 불일치',
  UNAVAILABLE_PERIOD: '전전기 미지원',
};

// 기수명 공란 시 사용하는 슬롯 기본 한글명
export const PERIOD_LABELS: Record<Period, string> = {
  current: '당기',
  previous: '전기',
  two_back: '전전기',
};

// v7.4 명세(05_UI_SPEC.md) 기준 UNIT_SCALE_UNVERIFIED 공식 안내 문구
export const UNVERIFIED_SCALE_NOTICE = '기본 통화 단위 적용(표본 검증, 전체 단위 미확인)';

/**
 * DecimalString을 부호·정수부·소수부 문자열로 안전 분해(128자 초과 및 비정상 표기 차단)
 */
function parseDecimalParts(value: string) {
  if (value.length > 128 || !DECIMAL_RE.test(value)) {
    throw new Error('유효한 고정소수 숫자 형식이 아닙니다.');
  }
  const negative = value.startsWith('-');
  const [whole, fraction = ''] = (negative ? value.slice(1) : value).split('.');
  return { negative, whole, fraction };
}

/**
 * 앞자리 불필요한 0과 소수점 끝 0을 정리하고 음의 0을 0으로 정규화
 */
function canonicalDecimal(negative: boolean, whole: string, fraction: string): string {
  const w = whole.replace(/^0+(?=[0-9])/, '') || '0';
  const f = fraction.replace(/0+$/, '');
  return (negative && (w !== '0' || f) ? '-' : '') + w + (f ? '.' + f : '');
}

/**
 * BigInt·문자열 연산만으로 금액을 천 단위 콤마 포함 원문 또는 만/억/조 단위로 반올림(HALF_UP) 포맷
 */
export function formatCurrencyAmount(
  value: string | null,
  currency: Currency,
  scale: DisplayScale = 'base'
): string {
  if (value === null) return 'N/A';
  const { negative, whole, fraction } = parseDecimalParts(value);
  let w = whole;
  let f = fraction;
  const shift = SHIFTS[scale];

  if (shift > 0) {
    const digits = whole.padStart(shift + 1, '0');
    w = digits.slice(0, -shift);
    f = digits.slice(-shift) + fraction;
    let hundredths = BigInt(w) * 100n + BigInt(f.padEnd(2, '0').slice(0, 2));
    if ((f[2] ?? '0') >= '5') hundredths += 1n;
    w = String(hundredths / 100n);
    f = String(hundredths % 100n).padStart(2, '0');
  }

  const [intPart, fracPart] = canonicalDecimal(negative, w, f).split('.');
  return (
    intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',') +
    (fracPart ? '.' + fracPart : '') +
    SCALE_LABELS[scale] +
    ' ' +
    CURRENCY_NAMES[currency]
  );
}

/**
 * 사용자 필터 입력(예: 100억)을 서버 전송용 기본 통화 단위 DecimalString("10000000000")으로 정확 변환
 */
export function toBaseAmount(value: string, scale: DisplayScale = 'base'): string {
  const { negative, whole, fraction } = parseDecimalParts(value);
  const shift = SHIFTS[scale];
  const out = canonicalDecimal(
    negative,
    whole + fraction.padEnd(shift, '0').slice(0, shift),
    fraction.slice(shift)
  );
  if (out.length > 128) {
    throw new Error('입력 금액이 128자 제한을 초과합니다.');
  }
  return out;
}

/**
 * AI 요약 문장 안에 포함된 '숫자 + 통화코드(KRW/USD/CNY/JPY)'를 천 단위 콤마 또는 만/억/조로 가독성 있게 치환
 */
export function formatTextAmounts(text: string, scale: DisplayScale = 'base'): string {
  return text.replace(/(-?[0-9]+(?:\.[0-9]+)?)\s*(KRW|USD|CNY|JPY)\b/g, (raw, numStr: string, cur: Currency) => {
    try {
      return formatCurrencyAmount(numStr, cur, scale);
    } catch {
      return raw;
    }
  });
}

/**
 * 서버 Decimal 문자열을 %는 그대로, 금액은 선택 단위(기본 천 단위 콤마 원문)로 안전 포맷
 */
export function formatValue(v: Value | undefined, scale: DisplayScale = 'base'): string {
  if (!v || v.status !== 'OK' || v.value === null) {
    return 'N/A';
  }
  if (v.unit === '%') {
    return `${v.value}%`;
  }
  try {
    return formatCurrencyAmount(v.value, v.unit, scale);
  } catch {
    return `${v.value} ${v.unit}`;
  }
}

/**
 * 결측 또는 계산 불가 상태일 때 사용자에게 표시할 한글 사유 반환
 */
export function formatStatusReason(v: Value | undefined): string | null {
  if (!v || v.status === 'OK') return null;
  return STATUS_REASON[v.status] ?? v.status;
}

/**
 * 기수명이 있으면 원문 기수명을 우선 사용하고 없으면 기본 슬롯명 반환
 */
export function formatPeriodLabel(period: Period, periodLabel?: string | null): string {
  return periodLabel && periodLabel.trim().length > 0 ? periodLabel : PERIOD_LABELS[period];
}

/**
 * 표·카드뿐 아니라 AI 자연어 문장 속 금액까지 Number() 파싱 없이 안전하게 콤마/단위 변환하는 포맷터
 */

const HIDDEN_WARNING_CODES = new Set([
  'UNIT_SCALE_UNVERIFIED',
  'IS_CIS_DUPLICATE',
  'PERIOD_BASIS_UNVERIFIED',
]);

/**
 * 내부 데이터 품질 플래그(UNIT_SCALE_UNVERIFIED, IS_CIS_DUPLICATE 등)를 화면 노출 대상에서 제외
 */
export function filterVisibleWarnings(warnings: readonly string[] | undefined | null): string[] {
  if (!warnings || warnings.length === 0) return [];
  return warnings.filter((w) => {
    const trimmed = w.trim();
    if (!trimmed) return false;
    if (HIDDEN_WARNING_CODES.has(trimmed)) return false;
    if (/^[A-Z0-9_]{4,}$/.test(trimmed)) return false;
    return true;
  });
}

export const SCALE_OPTIONS: Array<{ id: DisplayScale; label: string }> = [
  { id: 'base', label: '원문' },
  { id: 'man', label: '만' },
  { id: 'eok', label: '억' },
  { id: 'jo', label: '조' },
];

const SCALE_STORAGE_KEY = 'finsight_display_scale';

/**
 * 사용자가 마지막으로 선택한 표시 단위(원문/만/억/조)를 localStorage에서 복원
 */
export function getSavedDisplayScale(): DisplayScale {
  try {
    const saved = localStorage.getItem(SCALE_STORAGE_KEY);
    if (saved === 'base' || saved === 'man' || saved === 'eok' || saved === 'jo') {
      return saved;
    }
  } catch {
    // storage 접근 불가 환경 무시
  }
  return 'base';
}

/**
 * 선택한 표시 단위(원문/만/억/조)를 전 화면에서 공유하도록 저장
 */
export function saveDisplayScale(scale: DisplayScale): void {
  try {
    localStorage.setItem(SCALE_STORAGE_KEY, scale);
  } catch {
    // storage 접근 불가 환경 무시
  }
}

/**
 * 기업 비교 차이값(delta)도 금액 단위(원문/만/억/조)에 맞춰 포맷
 */
export function formatDeltaValue(delta: string | null, unit: string, scale: DisplayScale = 'base'): string {
  if (delta === null) return 'N/A';
  if (unit === 'pp' || unit === '%p') {
    return `${delta}%p`;
  }
  if (unit === '%') {
    return `${delta}%`;
  }
  if (unit === 'KRW' || unit === 'USD' || unit === 'CNY' || unit === 'JPY') {
    try {
      return formatCurrencyAmount(delta, unit, scale);
    } catch {
      return `${delta} ${unit}`;
    }
  }
  return `${delta} ${unit}`;
}

/**
 * 차트 Y축 라벨용: 긴 원문 숫자가 잘리지 않도록 선택 단위(또는 원문 시 자동 조/억 축약)와 천 단위 콤마 적용
 */
export function formatChartAxisTick(val: number, unit: string, scale: DisplayScale = 'base'): string {
  if (!Number.isFinite(val)) return '';
  if (unit === '%') return `${val}%`;
  if (val === 0) return '0';

  const effectiveScale: DisplayScale =
    scale !== 'base'
      ? scale
      : Math.abs(val) >= 1e12
        ? 'jo'
        : Math.abs(val) >= 1e8
          ? 'eok'
          : Math.abs(val) >= 1e4
            ? 'man'
            : 'base';

  const divisor =
    effectiveScale === 'jo'
      ? 1e12
      : effectiveScale === 'eok'
        ? 1e8
        : effectiveScale === 'man'
          ? 1e4
          : 1;
  const suffix = SCALE_LABELS[effectiveScale];
  const scaled = val / divisor;
  const formatted = Number.isInteger(scaled)
    ? scaled.toLocaleString('ko-KR')
    : scaled.toLocaleString('ko-KR', { maximumFractionDigits: 1 });
  return `${formatted}${suffix}`;
}
