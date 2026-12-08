"""기업 계정과 파생 지표를 공통 재무 상세 결과로 조립한다."""

from app.core.internal_models import DetailResult
from app.core.protocols import DataRepository
from app.finance.metrics import calculate_metrics
from app.finance.trends import build_series


class FinanceService:
    """주입받은 저장소의 데이터로 기업 재무 상세를 조회한다."""

    def __init__(self, repository: DataRepository) -> None:
        self._repository = repository

    def detail(self, corp_code: str) -> DetailResult:
        """기업의 계정 27개, 지표 18개, 시계열 15개를 반환한다."""
        bundle = self._repository.get_accounts(corp_code)
        metrics = calculate_metrics(bundle)

        # 상세 표와 차트가 결측 상태·근거 ID까지 같은 Value를 사용하도록 묶는다.
        series = build_series(bundle.company.corp_code, bundle.accounts + metrics)
        return DetailResult(
            company=bundle.company,
            accounts=bundle.accounts,
            metrics=metrics,
            series=series,
            warnings=bundle.warnings,
        )
