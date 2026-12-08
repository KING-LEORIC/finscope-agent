"""N02 비기능 요구사항(warm 검색·상세 20회 p95 <= 2.0초) 실데이터 성능 벤치마크 테스트."""

import math
import os
import platform
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.performance

WARMUP_CALLS = 2
MEASURE_ITERATIONS = 20
P95_LIMIT_MS = 2000.0


@dataclass(frozen=True)
class _LatencyStats:
    min_ms: float
    median_ms: float
    p95_ms: float
    max_ms: float


def _summarize_ms(samples_seconds: list[float]) -> _LatencyStats:
    ordered_ms = sorted(s * 1000.0 for s in samples_seconds)
    idx = max(0, math.ceil(0.95 * len(ordered_ms)) - 1)
    return _LatencyStats(
        min_ms=ordered_ms[0],
        median_ms=statistics.median(ordered_ms),
        p95_ms=ordered_ms[idx],
        max_ms=ordered_ms[-1],
    )


def _benchmark_http(
    fn: Callable[[], httpx.Response],
    *,
    warmup: int = WARMUP_CALLS,
    iterations: int = MEASURE_ITERATIONS,
) -> _LatencyStats:
    for _ in range(warmup):
        res = fn()
        assert res.status_code == 200

    samples: list[float] = []
    for _ in range(iterations):
        t0 = perf_counter()
        res = fn()
        elapsed = perf_counter() - t0
        assert res.status_code == 200
        samples.append(elapsed)
    return _summarize_ms(samples)


@pytest.mark.performance
def test_warm_search_and_detail_p95_under_2_seconds() -> None:
    """실제 lifespan 로드 후 warm 검색(초기/필터)·상세 각 20회 p95 <= 2000ms를 검증한다."""
    settings = Settings()
    if not settings.db_path.exists() or not settings.quality_report_path.exists():
        pytest.skip(
            "실제 SQLite DB(finsight.db) 또는 quality_report.json이 없어 성능 측정을 건너뜁니다."
        )
    if not settings.krx_api_key.strip():
        pytest.skip(
            "KRX_API_KEY가 설정되지 않아 v7.4 실제 lifespan 성능 측정을 건너뜁니다."
        )

    app = create_app(settings=settings, run_startup=True)
    with TestClient(app) as client:
        health_res = client.get("/health")
        assert health_res.status_code == 200
        health = health_res.json()
        assert health["status"] == "ready"
        dataset_hash = health["dataset_hash"]
        company_count = health["company_count"]
        assert len(dataset_hash) == 64
        assert company_count > 0

        initial_stats = _benchmark_http(
            lambda: client.post("/api/v1/companies/search", json={})
        )
        filtered_payload = {
            "currency": "KRW",
            "filters": [
                {"key": "operating_margin", "op": "gte", "value": "10"},
                {"key": "debt_ratio", "op": "lte", "value": "100"},
            ],
        }
        filtered_stats = _benchmark_http(
            lambda: client.post("/api/v1/companies/search", json=filtered_payload)
        )
        detail_stats = _benchmark_http(
            lambda: client.get("/api/v1/companies/00126380")
        )

    print("\n=== T10 Performance Summary (docs/TEST_RESULTS.md) ===")
    print(f"OS: {platform.platform()}")
    print(f"Python: {platform.python_version()}")
    print(f"CPU Cores: {os.cpu_count()}")
    print(f"Dataset Hash (prefix): {dataset_hash[:12]}")
    print(f"Company Count: {company_count}")
    print(
        f"search_initial ({{}}): min={initial_stats.min_ms:.2f}ms "
        f"median={initial_stats.median_ms:.2f}ms "
        f"p95={initial_stats.p95_ms:.2f}ms "
        f"max={initial_stats.max_ms:.2f}ms"
    )
    print(
        f"search_filtered: min={filtered_stats.min_ms:.2f}ms "
        f"median={filtered_stats.median_ms:.2f}ms "
        f"p95={filtered_stats.p95_ms:.2f}ms "
        f"max={filtered_stats.max_ms:.2f}ms"
    )
    print(
        f"detail (00126380): min={detail_stats.min_ms:.2f}ms "
        f"median={detail_stats.median_ms:.2f}ms "
        f"p95={detail_stats.p95_ms:.2f}ms "
        f"max={detail_stats.max_ms:.2f}ms"
    )

    assert initial_stats.p95_ms <= P95_LIMIT_MS, (
        f"초기 검색 p95 초과: {initial_stats.p95_ms:.2f}ms"
    )
    assert filtered_stats.p95_ms <= P95_LIMIT_MS, (
        f"필터 검색 p95 초과: {filtered_stats.p95_ms:.2f}ms"
    )
    assert detail_stats.p95_ms <= P95_LIMIT_MS, (
        f"상세 조회 p95 초과: {detail_stats.p95_ms:.2f}ms"
    )
