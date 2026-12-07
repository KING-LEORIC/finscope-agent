// 비동기 요청 상태, 최신 요청 추적 및 언마운트 시 요청 취소 제어 목적
// - useCallback, useEffect, useRef, useState : React 훅 기반 생명주기·상태 관리
import { useCallback, useEffect, useRef, useState } from 'react';
// API 오류 유형별 사용자 안내 메시지 분기 목적
// - ContractError, HttpError : HTTP 상태·request_id와 계약 불일치 오류 구분
import { ContractError, HttpError } from '../api/client';

/**
 * AbortController 기반 요청 취소, stale 응답 폐기 및 로딩/오류 상태 전환을 표준화하는 공용 API 훅
 */

export type ApiState<T> =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; message: string };

/**
 * 비동기 요청 함수를 감싸 취소·중복·오류 상태를 일관되게 관리
 */
export function useApi<TArgs extends unknown[], TData>(
  fn: (...args: [...TArgs, AbortSignal]) => Promise<TData>
) {
  const [state, setState] = useState<ApiState<TData>>({ kind: 'idle' });
  // 진행 중인 직전 요청을 즉시 중단하기 위한 AbortController 참조
  const controllerRef = useRef<AbortController | null>(null);
  // StrictMode 이중 실행 및 연속 요청 시 오래된 응답(stale) 폐기용 순번
  const requestIdRef = useRef(0);
  // 최신 fn 참조 유지로 불필요한 execute 재생성 방지
  const fnRef = useRef(fn);
  fnRef.current = fn;

  // 컴포넌트 언마운트 시 진행 중인 네트워크 요청 정리
  useEffect(() => {
    return () => {
      controllerRef.current?.abort();
    };
  }, []);

  /**
   * 이전 미완료 요청을 취소한 뒤 새 API 호출 실행
   */
  const execute = useCallback(async (...args: TArgs): Promise<TData | null> => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const currentId = ++requestIdRef.current;

    setState({ kind: 'loading' });

    try {
      const data = await fnRef.current(...args, controller.signal);
      // 이미 새 요청이 시작됐거나 취소된 경우 늦게 도착한 응답 무시
      if (controller.signal.aborted || currentId !== requestIdRef.current) {
        return null;
      }
      setState({ kind: 'success', data });
      return data;
    } catch (e: unknown) {
      // 정상 취소(AbortError)는 오류 화면으로 전환하지 않음
      if (controller.signal.aborted || (e instanceof Error && e.name === 'AbortError')) {
        return null;
      }
      if (currentId !== requestIdRef.current) {
        return null;
      }

      const message =
        e instanceof HttpError
          ? `${e.message}${e.body ? ` (요청 ID: ${e.body.error.request_id})` : ''}`
          : e instanceof ContractError
            ? `응답 형식 오류: ${e.message}`
            : '서버 연결 또는 응답 형식을 확인해 주세요.';
      setState({ kind: 'error', message });
      return null;
    }
  }, []);

  /**
   * 현재 진행 중인 요청을 중단하고 초기(idle) 상태로 복원
   */
  const reset = useCallback(() => {
    controllerRef.current?.abort();
    requestIdRef.current += 1;
    setState({ kind: 'idle' });
  }, []);

  return { state, execute, reset };
}

/**
 * 요청 취소와 순번 기반 stale 방어를 훅 내부에 캡슐화해 페이지 컴포넌트의 비동기 race condition을 원천 차단하는 구조
 */