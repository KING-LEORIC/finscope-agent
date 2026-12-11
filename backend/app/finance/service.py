"""기업 재무 상세, 탐색, 비교를 제공하는 내부 서비스."""

from threading import Lock

from app.core.internal_models import (
    CompareRequest,
    CompareResult,
    DetailResult,
    ScreenIndex,
    SearchRequest,
    SearchResult,
)
from app.core.protocols import DataRepository
from app.finance.comparison import compare_financials
from app.finance.screening import build_detail, build_index, search


class FinanceService:
    """주입받은 저장소와 불변 검색 인덱스로 기업 재무 데이터를 조회한다."""

    def __init__(
        self, repository: DataRepository, screen_index: ScreenIndex | None = None
    ) -> None:
        """데이터 저장소와 기동 시 미리 계산한 검색 인덱스를 받는다."""
        self._repository = repository
        self._screen_index = screen_index
        self._index_lock = Lock()

    def detail(self, corp_code: str) -> DetailResult:
        """기업의 계정 27개, 지표 18개, 시계열 15개를 반환한다."""
        return build_detail(self._repository.get_accounts(corp_code))

    def screen(self, request: SearchRequest, *, rank_only: bool = False) -> SearchResult:
        """기동 시 주입된 인덱스 또는 최초 요청에서 만든 인덱스로 기업을 검색한다."""
        # 초기화 요청이 겹쳐도 스냅샷을 한 번만 생성하며 검색 자체는 잠금 밖에서 수행한다.
        with self._index_lock:
            if self._screen_index is None:
                self._screen_index = build_index(self._repository)
            index = self._screen_index
        return search(index, request, rank_only=rank_only)

    def compare(self, request: CompareRequest) -> CompareResult:
        """기업 상세 조회를 재사용해 동일 기준 기업들의 재무 차이를 반환한다."""
        return compare_financials(request, self.detail)
