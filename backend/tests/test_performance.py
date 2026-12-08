# warm p95 응답 시간 측정 목적
import math
import os
from pathlib import Path
from time import perf_counter

import pytest

"""
실제 finsight.db 환경에서 warm 검색/상세 조회 각 20회의 p95 지연시간이 N02 목표(2.0초 이하)를 충족하는지 측정하는 테스트
"""

pytestmark = pytest.mark.performance

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"


def _p95(samples: list[float]) -> float:
    """측정된 초 단위 지연시간 리스트의 95번째 백분위수 계산"""
    ordered = sorted(samples)
    idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[idx]


def test_warm_search_and_detail_p95_under_2_seconds() -> None:
    """warm 상태 검색(POST {}) 및 상세 조회 각 20회의 p95가 2.0초 이하인지 측정·검증한다."""
    db_path = DATA_ROOT / "processed" / "finsight.db"
    krx_key = os.getenv("KRX_API_KEY", "").strip()
    if not db_path.exists() or not krx_key:
        pytest.skip("실제 finsight.db 또는 KRX_API_KEY가 없어 성능 측정을 건너뜁니다.")

    # repository 구현 전 pytest 수집 단계에서 ImportError가 나지 않도록 지연 import 적용
    from app.data.repository import prepare_repository
    from app.finance.screening import build_index
    from app.finance.service import FinanceService

    repo = prepare_repository(DATA_ROOT, krx_key)
    index = build_index(repo)
    service = FinanceService(repo, index)

    service.screen(
        {
            "query": "",
            "currency": "KRW",
            "fs_div": None,
            "period": "current",
            "filters": [],
            "trends": [],
            "sort": {"key": "revenue", "direction": "desc"},
            "page": 1,
            "page_size": 20,
        }
    )
    service.detail("00126380")

    search_times: list[float] = []
    detail_times: list[float] = []
    for _ in range(20):
        t0 = perf_counter()
        service.screen(
            {
                "query": "",
                "currency": "KRW",
                "fs_div": None,
                "period": "current",
                "filters": [],
                "trends": [],
                "sort": {"key": "revenue", "direction": "desc"},
                "page": 1,
                "page_size": 20,
            }
        )
        search_times.append(perf_counter() - t0)

        t1 = perf_counter()
        service.detail("00126380")
        detail_times.append(perf_counter() - t1)

    search_p95 = _p95(search_times)
    detail_p95 = _p95(detail_times)
    assert search_p95 <= 2.0, f"검색 p95 초과: {search_p95:.4f}s"
    assert detail_p95 <= 2.0, f"상세 p95 초과: {detail_p95:.4f}s"


"""
N02 비기능 요구사항(warm 검색·상세 20회 p95 <= 2초)을 실데이터 기준으로 정량 측정·기록하는 벤치마크 테스트
"""
