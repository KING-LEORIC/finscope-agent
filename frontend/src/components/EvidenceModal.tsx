// 모달 열림 시 근거 ID별 병렬 조회 및 키보드(ESC) 닫기 제어 목적
// - useEffect, useState : 개별 근거 성공/실패 결과를 독립적으로 수집·렌더링
import { useEffect, useState } from 'react';
// 근거 단건 조회 API 클라이언트 참조 목적
// - apiClient : 계약 검증을 거친 /api/v1/evidence/{id} 호출
import { apiClient, HttpError } from '../api/client';
// 근거 응답 타입 참조 목적
// - Evidence : 원문 금액, 원본 행 번호, 공시번호, 계정 ID 타입 보장
import type { Evidence } from '../api/types';
// 기수 라벨 및 단위 미검증 안내 상수 참조 목적
// - UNVERIFIED_SCALE_NOTICE : 근거 모달에도 동일한 단위 미검증 고지 노출
// - formatPeriodLabel : 기수명 공란 시 기본 슬롯명 보완
import { UNVERIFIED_SCALE_NOTICE, formatPeriodLabel } from '../utils/formatters';

/**
 * 복수 evidence_ids를 독립적으로 조회해 일부가 실패해도 성공한 원문 근거와 단위 경고를 유지 표시하는 모달
 */

type EvidenceItemState =
  | { id: string; ok: true; data: Evidence }
  | { id: string; ok: false; error: string };

type EvidenceModalProps = {
  title: string;
  evidenceIds: string[] | null;
  onClose: () => void;
};

/**
 * 선택된 수치의 DART 공시 원문, 계정명, 원문 금액, 행 번호를 모달로 표시
 */
export function EvidenceModal({ title, evidenceIds, onClose }: EvidenceModalProps) {
  const [loading, setLoading] = useState(false);
  const [items, setItems] = useState<EvidenceItemState[]>([]);

  // 모달이 열리거나 evidenceIds가 바뀔 때마다 모든 ID를 병렬 조회(일부 실패 허용)
  useEffect(() => {
    if (!evidenceIds || evidenceIds.length === 0) {
      setItems([]);
      return;
    }

    const controller = new AbortController();
    let active = true;
    setLoading(true);

    Promise.allSettled(evidenceIds.map((id) => apiClient.evidence(id, controller.signal))).then((results) => {
      if (!active || controller.signal.aborted) return;
      const mapped: EvidenceItemState[] = results.map((res, idx) => {
        const id = evidenceIds[idx];
        if (res.status === 'fulfilled') {
          return { id, ok: true, data: res.value };
        }
        const err = res.reason;
        const msg =
          err instanceof HttpError
            ? `${err.message}${err.body ? ` (${err.body.error.request_id})` : ''}`
            : '근거를 불러오지 못했습니다.';
        return { id, ok: false, error: msg };
      });
      setItems(mapped);
      setLoading(false);
    });

    return () => {
      active = false;
      controller.abort();
    };
  }, [evidenceIds]);

  // ESC 키 입력으로 모달을 닫을 수 있도록 키보드 접근성 보장
  useEffect(() => {
    if (!evidenceIds) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [evidenceIds, onClose]);

  if (!evidenceIds) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="evidence-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      onClick={onClose}
    >
      <div
        className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-lg bg-white p-6 shadow-xl text-slate-900"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-200 pb-3">
          <h2 id="evidence-modal-title" className="text-lg font-bold text-slate-900">
            원문 근거: {title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="근거 모달 닫기"
            className="rounded-md px-2.5 py-1 text-sm text-slate-500 hover:bg-slate-100"
          >
            닫기
          </button>
        </div>

        <p className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
          {UNVERIFIED_SCALE_NOTICE}
        </p>

        <div className="mt-4 space-y-3">
          {loading && (
            <p role="status" className="py-6 text-center text-sm text-slate-600">
              근거 {evidenceIds.length}건을 조회 중입니다...
            </p>
          )}

          {!loading &&
            items.map((item) =>
              item.ok ? (
                <div key={item.id} className="rounded-md border border-slate-200 bg-slate-50 p-4 text-sm space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      {item.data.company.corp_name} · {item.data.sj_div} · {item.data.account_nm}
                    </span>
                    <span className="rounded bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-800">
                      {formatPeriodLabel(item.data.period, item.data.period_label)}
                    </span>
                  </div>
                  <p className="font-mono text-base font-bold text-slate-900">
                    원문 금액: {item.data.raw_amount || '공란'} ({item.data.company.currency})
                  </p>
                  <div className="grid grid-cols-1 gap-1 text-xs text-slate-600 sm:grid-cols-2">
                    <span>계정 ID: {item.data.account_id}</span>
                    <span>공시번호: {item.data.company.rcept_no}</span>
                    <span>재무제표 구분: {item.data.company.fs_div}</span>
                    <span>원본 CSV 행 번호: {item.data.source_row_ids.join(', ')}</span>
                  </div>
                </div>
              ) : (
                <div key={item.id} className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                  근거 ID({item.id}) 조회 실패: {item.error}
                </div>
              )
            )}
        </div>
      </div>
    </div>
  );
}

/**
 * 복수 근거 독립 조회와 v7.3 단위 미검증 안내를 모달 내부에서 일관되게 제공하는 컴포넌트
 */