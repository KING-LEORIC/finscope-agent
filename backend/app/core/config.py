"""애플리케이션 환경 설정 (03_SDS.md 기준 허용 환경변수 4종)."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_DATA_ROOT = REPO_ROOT / "data"


class Settings(BaseSettings):
    """백엔드 런타임 설정."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_root: Path = Field(default=DEFAULT_DATA_ROOT)
    llm_api_key: str = Field(default="", repr=False)
    llm_model: str = Field(default="")
    frontend_origin: str = Field(default="http://localhost:5173")

    @field_validator("data_root", mode="before")
    @classmethod
    def _default_data_root_if_empty(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return DEFAULT_DATA_ROOT
        return value

    @property
    def resolved_data_root(self) -> Path:
        if self.data_root.is_absolute():
            return self.data_root.resolve()
        return (BACKEND_DIR / self.data_root).resolve()

    @property
    def raw_csv_path(self) -> Path:
        return self.resolved_data_root / "raw" / "dart_financials_2025_all.csv"

    @property
    def processed_dir(self) -> Path:
        return self.resolved_data_root / "processed"

    @property
    def parquet_path(self) -> Path:
        return self.processed_dir / "financials.parquet"

    @property
    def quality_report_path(self) -> Path:
        return self.processed_dir / "quality_report.json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """캐시된 Settings 인스턴스를 반환한다."""
    return Settings()
