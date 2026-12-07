// API 응답 값·상태·기간 타입 참조 목적
// - Period, Status, Value : 결측 사유 및 기수 라벨 매핑 정적 타입 보장
import type { Period, Status, Value } from '../api/types';

/**
 * 서버 Decimal 문자열 정밀도를 유지하면서 N/A 사유, 기수, 통화 단위 및 미검증 경고를 포맷팅하는 유틸리티
 */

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

// 금액 단위 미검증 상태에서 전 화면에 공통 노출할 안내 문구
export const UNVERIFIED_SCALE_NOTICE = '원문 수치 기준 · 금액 단위 미검증';

/**
 * 서버가 내려준 Decimal 문자열을 JS number로 변환하지 않고 단위와 함께 그대로 포맷
 */
export function formatValue(v: Value | undefined): string {
  if (!v || v.status !== 'OK' || v.value === null) {
    return 'N/A';
  }
  return v.unit === '%' ? `${v.value}%` : `${v.value} ${v.unit}`;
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
 * 금액 정밀도 훼손 및 억/조 임의 환산을 막기 위해 문자열 기반 포맷과 상태 사유 분리를 강제한 설계
 */