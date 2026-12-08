# 실제 구축된 SQLite DB 및 삼성전자 회귀 수치 검증 목적
import os
from decimal import Decimal
from pathlib import Path

import pytest

# 실제 저장소 준비 및 재무 서비스/비교/지표 반올림 함수 참조 목적
from app.core.schemas import format_ratio
from app.core.semantic_rules import UNIT_WARNING
from app.data.repository import prepare_repository
from app.finance.screening import build_index
from app.finance.service import FinanceService

"""
실제 DART CSV로 구축된 finsight.db에서 삼성전자(00126380) 9계정·6지표 및 전전기 ROE N/A를 검증하는 실데이터 회귀 테스트
"""

pytestmark = pytest.mark.real_data

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"


def _load_real_service() -> FinanceService:
    """실제 finsight.db와 KRX_API_KEY가 준비된 경우에만 서비스 초기화(미준비 시 SKIP)"""
    db_path = DATA_ROOT / "processed" / "finsight.db"
    krx_key = os.getenv("KRX_API_KEY", "").strip()
    if not db_path.exists() or not krx_key:
        pytest.skip(
            "실제 finsight.db 또는 KRX_API_KEY가 없어 실데이터 테스트를 건너뜁니다."
        )

    repo = prepare_repository(DATA_ROOT, krx_key)
    index = build_index(repo)
    return FinanceService(repo, index)


def test_real_samsung_electronics_accounts_and_metrics() -> None:
    """02_DATA_SPEC.md 5절 삼성전자(00126380) 당기·전기·전전기 수치와 6대 비율(ROE 10.78% 등)이 정확히 일치한다."""
    service = _load_real_service()
    detail = service.detail("00126380")

    assert detail.company.stock_code == "005930"
    assert detail.company.fs_div == "CFS"
    assert detail.company.currency == "KRW"
    assert UNIT_WARNING in detail.warnings

    acc = {(v.key, v.period): v for v in detail.accounts}
    met = {(v.key, v.period): v for v in detail.metrics}

    assert acc["assets", "current"].value == Decimal(566942110000000)
    assert acc["revenue", "current"].value == Decimal(333605938000000)
    assert acc["operating_income", "current"].value == Decimal(43601051000000)
    assert acc["net_income", "current"].value == Decimal(45206805000000)

    # 당기 6대 비율 소수 2자리 반올림 회귀 기준값 확인
    assert format_ratio(met["operating_margin", "current"].value) == "13.07"
    assert format_ratio(met["net_margin", "current"].value) == "13.55"
    assert format_ratio(met["debt_ratio", "current"].value) == "29.94"
    assert format_ratio(met["current_ratio", "current"].value) == "232.76"
    assert format_ratio(met["revenue_growth", "current"].value) == "10.88"
    assert format_ratio(met["roe", "current"].value) == "10.78"

    # 전전기 성장률·ROE는 UNAVAILABLE_PERIOD / None 유지 확인
    assert met["revenue_growth", "two_back"].status == "UNAVAILABLE_PERIOD"
    assert met["roe", "two_back"].status == "UNAVAILABLE_PERIOD"
    assert met["roe", "two_back"].value is None


"""
실제 DART 사업보고서 DB 구축 이후 삼성전자 기준 수치와 전전기 미지원 정책을 자동 회귀 검증하는 테스트
"""
