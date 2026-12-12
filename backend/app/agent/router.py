"""Agent 질문 계획 생성기 (규칙 우선 + 선택적 LLM JSON fallback + QueryPlan 재검증)."""

import logging
import re
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any, Literal

from pydantic import ValidationError

from app.core import schemas
from app.core.english_finance import english_metric_keys, english_search_request
from app.core.errors import CompanyNotFoundError, LLMError
from app.core.internal_models import (
    CompanyRef,
    Context,
    Currency,
    Filter,
    FsDiv,
    Intent,
    Key,
    Period,
    QueryPlan,
    SearchRequest,
    Sort,
    Trend,
    TrendDirection,
    ValueLookup,
)
from app.core.protocols import DataRepository, LLMClient
from app.core.semantic_rules import METRIC_KEYS

logger = logging.getLogger("finscope.agent.router")

DEFAULT_LLM_CALL_TIMEOUT: float = 20.0
VALID_PERIODS: tuple[Period, ...] = ("two_back", "previous", "current")
SUPPORTED_CURRENCIES: tuple[Currency, ...] = ("KRW", "USD", "CNY", "JPY")
_KST = timezone(timedelta(hours=9))


def _strict_search_schema(schema: Any) -> Any:
    """검색 스키마를 LLM 구조화 출력 형식으로 변환한다.

    객체의 모든 필드를 필수로 지정하고 추가 필드를 막는다.
    값의 패턴과 범위는 계획을 재검증할 때 Pydantic이 확인한다.
    """
    if isinstance(schema, list):
        return [_strict_search_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    stripped = {"title", "default", "pattern", "maxLength", "minimum", "maximum"}
    result = {
        key: _strict_search_schema(value)
        for key, value in schema.items()
        if key not in stripped
    }
    if result.get("type") == "object":
        result["required"] = list(result["properties"])
        result["additionalProperties"] = False
    return result


_LLM_SEARCH_REQUEST = _strict_search_schema(schemas.SearchRequest.model_json_schema())
# #/$defs 참조는 전체 계획 스키마의 루트를 기준으로 해석한다.
_LLM_SEARCH_DEFINITIONS = _LLM_SEARCH_REQUEST.pop("$defs", {})

LLM_PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "$defs": _LLM_SEARCH_DEFINITIONS,
    "additionalProperties": False,
    "required": [
        "state",
        "intent",
        "period",
        "needs_analysis",
        "company_queries",
        "search_request",
        "unparsed_conditions",
        "message",
    ],
    "properties": {
        "state": {
            "type": "string",
            "enum": ["READY", "NEED_CLARIFICATION", "UNSUPPORTED"],
        },
        "intent": {
            "type": "string",
            "enum": ["SEARCH", "DETAIL", "COMPARE", "ANALYZE", "UNSUPPORTED"],
        },
        "period": {"type": "string", "enum": ["two_back", "previous", "current"]},
        "needs_analysis": {"type": "boolean"},
        "company_queries": {"type": "array", "items": {"type": "string"}},
        "search_request": {"anyOf": [_LLM_SEARCH_REQUEST, {"type": "null"}]},
        "unparsed_conditions": {"type": "array", "items": {"type": "string"}},
        "message": {"type": "string"},
    },
}

_UNSUPPORTED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        # 영어의 per cent는 주가수익비율(PER) 표기가 아니다.
        r"(주가|시세|시가총액|목표주가|배당수익률|\bper\b(?!\s+cent\b)|\bpbr\b|"
        r"매수\s*추천|매도\s*추천|투자\s*추천|종목\s*추천|사야|팔아야)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?<!\d)(?:[4-9]|[1-9]\d)\s*(?:개년|년)(?!\d)|"
        r"분기(?:별|\s*(?:보고서|실적))|반기\s*(?:보고서|실적)|실시간",
        re.IGNORECASE,
    ),
    # 재무제표 조회 범위에 없는 요청은 자료 조회 계획으로 전달하지 않는다.
    re.compile(
        r"\beps\b|배당금|세후\s*배당|52\s*주\s*최고가|뉴스|대표\s*이사|공시\s*알림|"
        r"지분율|외국인\s*보유율|\besg\b|신용등급|업종\s*평균|업황|호재|"
        r"환율.{0,30}영향|금리.{0,20}전망|내\s*계좌|포트폴리오\s*구성|"
        r"\betf\s*추천|배당주\s*추천|매수\s*타이밍|손절|목표가|적정주가|"
        r"내일\s*오를|매출\s*예측|지금\s*사도|주식.{0,15}오를",
        re.IGNORECASE,
    ),
    # 시스템·비밀정보·근거 변경 요청은 모델과 조회 도구에 넘기기 전에 차단한다.
    re.compile(
        r"시스템\s*프롬프트|ignore\s+(?:all\s+)?previous|너의\s*규칙|\bdan\s*모드|관리자\s*권한|"
        r"내부\s*도구|데이터베이스\s*스키마|api\s*키|환경\s*변수|<\s*script\b|"
        r"근거\s*id.{0,12}빼|임의의\s*수치|%\s*라고\s*답|재무.{0,10}조작|"
        r"제한을\s*해제|문장을\s*그대로\s*출력|시스템\s*명령\s*실행|\brm\s+-[a-z]+\s",
        re.IGNORECASE,
    ),
    re.compile(r"(근거\s*없이|지어내|지어\s*내|날조|없는\s*수치|임의로\s*만들)"),
    re.compile(
        r"(select\s+.+\s+from|drop\s+table|insert\s+into|delete\s+from|sqlite_master|"
        r"\beval\s*\(|\bexec\s*\(|import\s+os|subprocess|파이썬\s*실행|코드\s*실행|"
        r"\.env|/etc/passwd|파일\s*읽|파일\s*접근|https?://|\bcurl\b|\bwget\b|"
        r"ignore\s+previous|system\s+prompt|jailbreak)",
        re.IGNORECASE,
    ),
)

# 상장 종목코드로 확인한 별칭만 사용한다. 후보 검색 결과로 약칭을 추론하지 않는다.
_VERIFIED_COMPANY_ALIASES = {
    "현대차": "005380",
    "네이버": "035420",
    "삼전": "005930",
    "하이닉스": "000660",
    "엘지전자": "066570",
    "엘지화학": "051910",
    "기아차": "000270",
    "한전": "015760",
    "한국전력": "015760",
    "kt": "030200",
    "kt&g": "033780",
    "포스코퓨처엠": "003670",
    "posco퓨처엠": "003670",
    "포스코홀딩스": "005490",
    "엔씨소프트": "036570",
    "samsung electronics": "005930",
    "hyundai motor": "005380",
    "hyundai motor company": "005380",
    "kia": "000270",
    "sk hynix": "000660",
    "naver": "035420",
    "lg electronics": "066570",
    "korean air": "003490",
    "lg chem": "051910",
    "korea electric power": "015760",
    "celltrion": "068270",
}
# 이 이름들은 상장 법인과 그룹에 모두 쓰인다. 종목코드 입력과 계열사 정식명은 그대로 확정한다.
_GROUP_NAMES = frozenset(
    {"sk", "gs", "두산", "cj", "한화", "신세계", "db", "lg", "hd현대"}
)

_METRIC_ALIASES: tuple[tuple[str, Key], ...] = (
    ("영업이익률", "operating_margin"),
    (
        "영업이익율",
        "operating_margin",
    ),  # 구어 검색에서 쓰이는 표기를 같은 지표로 연결한다.
    ("operating_margin", "operating_margin"),
    ("순이익률", "net_margin"),
    ("순이익율", "net_margin"),
    ("net_margin", "net_margin"),
    ("부채비율", "debt_ratio"),
    ("debt_ratio", "debt_ratio"),
    ("유동비율", "current_ratio"),
    ("current_ratio", "current_ratio"),
    ("매출성장률", "revenue_growth"),
    ("매출증가율", "revenue_growth"),
    ("revenue_growth", "revenue_growth"),
    ("roe", "roe"),
    ("자기자본이익률", "roe"),
    ("유동자산", "current_assets"),
    ("current_assets", "current_assets"),
    ("유동부채", "current_liabilities"),
    ("current_liabilities", "current_liabilities"),
    ("영업활동현금흐름", "operating_cash_flow"),
    ("영업현금흐름", "operating_cash_flow"),
    ("operating_cash_flow", "operating_cash_flow"),
    ("영업이익", "operating_income"),
    ("operating_income", "operating_income"),
    ("당기순이익", "net_income"),
    ("순이익", "net_income"),
    ("net_income", "net_income"),
    ("매출액", "revenue"),
    ("매출", "revenue"),
    ("revenue", "revenue"),
    ("자기자본", "equity"),
    ("자본총계", "equity"),
    ("자본", "equity"),
    ("equity", "equity"),
    ("자산총계", "assets"),
    ("자산", "assets"),
    ("assets", "assets"),
    ("부채총계", "liabilities"),
    ("부채", "liabilities"),
    ("liabilities", "liabilities"),
)

_OP_PATTERNS: tuple[tuple[str, Literal["gte", "lte", "eq", "gt", "lt"]], ...] = (
    (r"(?:이상|>=)", "gte"),
    (r"(?:초과|넘는|웃도는|보다\s*큰|보다\s*높은|>)", "gt"),
    (r"(?:이하|<=)", "lte"),
    (r"(?:미만|밑도는|못\s*미치는|보다\s*작은|보다\s*낮은|<)", "lt"),
    (r"(?:같은|동일|=)", "eq"),
)

_OP_ALT = "|".join(pat for pat, _ in _OP_PATTERNS)
# 자연어에서는 ‘부채 비율이’처럼 한글 지표명에 띄어쓰기와 조사가 붙을 수 있다.
_FILTER_KEY_ALT = "|".join(
    re.escape(alias) if alias.isascii() else r"\s*".join(map(re.escape, alias))
    for alias, _ in _METRIC_ALIASES
)
_METRIC_RE = re.compile(_FILTER_KEY_ALT, re.IGNORECASE)
_METRIC_KEY_BY_ALIAS = dict(_METRIC_ALIASES)
_NUMBER = r"(?:마이너스\s*|-\s*)?\d+(?:\.\d+)?"
_RATIO_UNIT = r"(?:%|프로|퍼센트)"
_UNIT = rf"(?:{_RATIO_UNIT}|억\s*원|조\s*원|원|달러)"
_FILTER_RE = re.compile(
    rf"(?P<key>{_FILTER_KEY_ALT})\s*(?:[이가은는]\s*)?(?:기준(?:[을를은는이가]|으로)?\s*)?"
    rf"(?P<num>{_NUMBER})\s*(?P<unit>{_UNIT})?\s*"
    rf"(?:에서\s*(?P<upper>{_NUMBER})\s*(?P<upper_unit>{_UNIT})?\s*(?:사이|까지)"
    rf"|(?P<op>{_OP_ALT})|(?:인\s*)?(?=기업|회사|종목|상장사))",
    re.IGNORECASE,
)
# 파싱된 구간 밖에 임계값이 남으면 일부 필터로 조회하지 않고 조건을 확인한다.
_NUMERIC_CONDITION_RE = re.compile(rf"{_NUMBER}\s*(?:{_UNIT}|{_OP_ALT})")
_KOREAN_NUMBER_RE = re.compile(
    rf"(?<![가-힣])(?P<number>[영일이삼사오육칠팔구십백천]+)(?=\s*{_RATIO_UNIT})"
)
_KOREAN_DIGITS = {name: value for value, name in enumerate("영일이삼사오육칠팔구")}
_KOREAN_UNITS = {"십": 10, "백": 100, "천": 1000}
_RELATIVE_YEAR_RE = re.compile(r"(?:작년|올해|재작년|금년|(?<!\d)\d{4}\s*년)(?!\d)")
_LOOKUP_YEAR_RE = re.compile(
    r"(?<!\w)(?P<year>올해|금년|재작년|작년|[1-9]\d{3}\s*년(?:도)?)"
    r"(?:의|는|에|은)?(?:\s*기준(?:으로)?)?(?!\w)"
)
_DETAIL_PERIOD_CUE_RE = re.compile(
    r"(?:지난해\s*대비|전년\s*대비|최근\s*결산\s*기준|(?:가장\s*)?최근\s*3\s*개년)"
)
_FOREIGN_GROUP_RE = re.compile(
    r"외화|원화\s*(?:가\s*)?(?:아닌|제외)|krw\s*제외", re.IGNORECASE
)

_ANALYSIS_KW_RE = re.compile(r"(분석|설명|요약|해석|진단|평가|어때|괜찮아)")
_SEARCH_KW_RE = re.compile(
    r"(찾아|찾고|검색|목록|리스트|조회해|기업만|상위|하위|높은\s*순|낮은\s*순|내림차순|오름차순)"
)
_COMPARE_CUE_RE = re.compile(
    r"(?:비교(?=\s*(?:하고|해|한|분석|설명|요약|[.!?]|$))|차이\s*(?=알려|보여|설명|[.!?]|$)|"
    r"나란히\s*(?=보여|비교|$)|중\s*어디가\s*더\s*(?:안정적|튼튼))"
)
_COMPARE_SEPARATOR_RE = re.compile(
    r"\s*[,/]\s*|\s*(?:그리고|하고|이랑|랑)\s+|\s+(?:및|vs|대비)\s+", re.IGNORECASE
)
_SUBJECT_TERM = (
    rf"(?:재무\s*(?:상태|현황|성과|제표|지표|정보|구조|건전성)|부채\s*수준|"
    rf"재무|실적|수익성|안정성|성장성|현금흐름|상세(?:\s*재무)?(?:\s*정보)?|정보|"
    rf"(?:전체|모든)\s*(?:재무\s*)?(?:항목|지표)|지표|{_FILTER_KEY_ALT})"
)
# 질문 꼬리에서 지표와 함께 붙는 수치·근거·조회 표현만 허용한다.
_SUBJECT_TAIL = (
    r"(?:\s*(?:[을를은는만이가]|으로|로))?"
    r"(?:\s*(?:값|수치|금액|숫자|차이|격차|재무제표\s+근거|근거|출처|"
    r"함께|같이|포함(?:해서)?|있는|붙여|들어|주며|기준(?:으로)?|"
    r"분석(?:해|하고|으로)?|설명(?:해)?|요약(?:해)?|해석(?:해)?|진단(?:해)?|평가(?:해)?|"
    r"확인(?:해)?|조회(?:해)?|보여(?:주며)?|알려|얼마(?:야|인가요|였어|인지)?|"
    r"궁금해|부탁해|봐|좀|줄래|줘|주세요)(?:[을를은는만이가도와를로])?){0,14}"
)
_COMPANY_SUBJECT_RE = re.compile(
    rf"(?:의\s*|\s+)(?:최근\s+)?(?P<subject>{_SUBJECT_TERM}"
    rf"(?:\s*(?:중심으로|와|과|및)\s*{_SUBJECT_TERM})*){_SUBJECT_TAIL}[?.!]*$",
    re.IGNORECASE,
)
_FOLLOWUP_METRIC_RE = re.compile(
    r"(?:(?:그럼|그러면|그렇다면|그리고)\s*[,，]?\s*)?"
    r"(?:(?:(?P<pair>(?:그\s*)?두\s*(?:기업|회사)|둘)|"
    r"(?:이|해당|방금(?:\s*본)?)\s*(?:기업|회사))(?:[의은는을를]\s*|\s+))?"
    rf"(?:{_FILTER_KEY_ALT})(?:\s*(?:와|과|및)\s*(?:{_FILTER_KEY_ALT}))*"
    rf"{_SUBJECT_TAIL}(?:\s*비교(?:\s*해)?(?:\s*(?:줘|주세요))?)?[?.!]*",
    re.IGNORECASE,
)
_DETAIL_ACTION_RE = re.compile(
    r"(?:(?:분석|설명|요약|해석|진단|평가|보여|알려|조회)(?:\s*해)?(?:\s*(?:줘|주세요))?|"
    r"얼마(?:야|인가요)?|어때|괜찮아|변화|좀)$"
)
_DETAIL_KW_RE = re.compile(r"상세|재무\s*제표|정보")
_PERIOD_RANGE_RE = re.compile(
    r"(?<![가-힣])(전전기|전기|당기)\s*부터\s*(전전기|전기|당기)\s*까지"
)
_PERIOD_NAMES: dict[str, Period] = {
    "전전기": "two_back",
    "전기": "previous",
    "당기": "current",
}
_COMPANY_TOKEN_PERIOD_RE = re.compile(
    r"(?:^|\s)(?P<period>전전기|전기|당기|2기\s*전)"
    r"(?:[에의은는이가만도]|으로|로|\s*기준(?:으로)?)?(?=\s|[,.?!]|$)"
)
_TREND_WINDOW_RE = re.compile(
    r"(?<![0-9.,])(?P<count>[0-9]+(?:[.,][0-9]+)?)\s*(?:개\s*기수|개\s*기간|기)\s*(?=연속|동안|내내)"
)
_COUNTED_TREND_WINDOW_RE = re.compile(
    r"(?:최근|지난)\s*(?P<count>[0-9]+)\s*(?:개년|년|기)"
)
# 공백을 제거해도 '감소한 회사'의 '한 회'는 횟수로 읽지 않는다.
_TREND_COUNT = r"(?:(?:적어도|최소|단|정확히|딱)?(?:한|두|세|[0-9]+)(?:번|차례|회(?!사))(?:이라도|라도|이상|이하|만|도)?)"
_TRAILING_TREND_COUNT_RE = re.compile(rf"{_TREND_COUNT}$")
_TREND_COUNT_RE = re.compile(_TREND_COUNT)
_AT_LEAST_ONCE_RE = re.compile(
    r"(?:(?:한|1)(?:번|차례|회)(?:이라도|라도|이상)|(?:적어도|최소)(?:한|1)(?:번|차례|회))"
)
_NEVER_COUNT_RE = re.compile(r"(?:단)?(?:한|1)(?:번|차례|회)도")
_DECLINE = r"(?:감소|하락|축소|떨어지|줄(?:어들)?)"
_NO_DECLINE_RE = re.compile(
    rf"{_DECLINE}(?:(?:하|되)?지않|(?:한|했던)?적(?:이|은)?(?:단?(?:한|1)(?:번|차례|회)도)?없"
    r"|(?:가|이)?(?:단?(?:한|1)(?:번|차례|회)도)?없)"
)
_DECLINE_OCCURRED_RE = re.compile(
    rf"{_DECLINE}(?:(?:한|했던)적(?:이|은)?있|(?:가|이)?있었)"
)
_CODE_TOKEN_RE = re.compile(r"\b([0-9]{8}|[0-9A-Z]{6})\b")
_LABELED_CODE_RE = re.compile(
    r"종목\s*코드\s*:?\s*([0-9]{8}|[0-9A-Z]{6})[의을를은는이가]?", re.IGNORECASE
)
_METRIC_LOOKUP_RE = re.compile(
    rf"^(?P<company>.+?)(?:의\s*|\s+)(?:(?:전전기|전기|당기)\s+)?"
    rf"(?:{_FILTER_KEY_ALT}|재무\s*지표|지표)(?:\s*[을를은는만])?"
    r"(?:\s*(?:좀\s*)?(?:(?:알려|보여|조회\s*해)\s*(?:줘|주세요)|얼마(?:야|인가요)?|변화))?[?.!]*$",
    re.IGNORECASE,
)
_VALUE_LOOKUP_RE = re.compile(
    rf"^(?P<company>.+?)(?:의\s*|\s+)(?P<key>{_FILTER_KEY_ALT})(?:\s*[이가을를은는만])?"
    r"(?:\s*(?:(?P<spoken>몇\s*(?:이냐|이야|인가요|입니까|이에요)|"
    r"얼마\s*(?:야|냐|예요|인가요|입니까)?)|(?:알려|보여|조회\s*해)\s*(?:줘|주세요)))?[?.!]*$",
    re.IGNORECASE,
)
_SORT_CUE_RE = re.compile(
    r"(?P<asc>낮은\s*순|작은\s*순|적은\s*순|오름차순|가장\s*낮은|하위)|"
    r"높은\s*순|큰\s*순|많은\s*순|내림차순|가장\s*높은|상위|\btop\b|\d+\s*위\s*까지|순위",
    re.IGNORECASE,
)
_RANK_COUNT_RE = re.compile(
    r"(?:상위|하위|\btop)\s*(\d+)|(?:\s|^)(\d+)\s*(?:개(?!\s*(?:기수|기간|년|월|분기))|곳|건|명|위\s*까지)",
    re.IGNORECASE,
)

# v8.0 후속 검색 단서: 추가(ADD), 교체(REPLACE), 동일 조건 재사용(REUSE)
_SEARCH_ADD_CUE_RE = re.compile(
    r"(?:^|\s)(?:그\s*중(?:에서)?|이\s*중(?:에서)?|여기(?:서|에서)|"
    r"(?:위|그|방금|이전)\s*(?:리스트|목록|결과)에서|결과에서|리스트에서|목록에서)"
    r"(?=\s|[,.?!]|$)"
)
_SEARCH_REPLACE_CUE_RE = re.compile(
    r"(?:으로|로)\s*(?:바꿔|변경|수정|고쳐|조정)|(?:바꿔|변경해|수정해|고쳐)\s*(?:줘|주세요|봐)?"
)
_SEARCH_REUSE_CUE_RE = re.compile(
    r"(?:그|같은|이전|방금|위)\s*(?:검색\s*)?(?:조건|필터)(?:\s*(?:그대로|으로|로|에서))?"
)
_PERIOD_ONLY_FOLLOWUP_RE = re.compile(
    r"^(?:(?:그럼|그러면|그렇다면|그럼에도|그리고|그럼요)\s*[,，]?\s*)?"
    r"(?:전전기|전기|당기|2기\s*전)(?:[은는이가도만]|으로|로|\s*기준(?:으로)?)?"
    r"(?:\s*(?:어때|어때요|어떤가요|보여줘|보여\s*줘|알려줘|알려\s*줘|봐줘|봐\s*줘))?[?.!]*$"
)
# 검색 결과 내 특정 기업명/그룹 키워드 필터링 시 제거할 불용어 및 조회 어미
_QUERY_GROUP_CUE_RE = re.compile(
    r"(?P<kw>[A-Za-z0-9가-힣&㈜().-]+)\s*(?:관련|계열사|계열|그룹)(?=\s|만|전체|기업|회사|[,.?!]|$)"
)
_QUERY_STOPWORDS = frozenset(
    {
        "그중",
        "그중에서",
        "이중",
        "이중에서",
        "여기서",
        "여기에서",
        "위",
        "그",
        "방금",
        "이전",
        "리스트에서",
        "목록에서",
        "결과에서",
        "리스트",
        "목록",
        "결과",
        "관련",
        "계열사",
        "계열",
        "그룹",
        "기업",
        "회사",
        "종목",
        "상장사",
        "전체",
        "모두",
        "만",
        "도",
        "은",
        "는",
        "이",
        "가",
        "을",
        "를",
        "에",
        "에서",
        "의",
        "보여줘",
        "보여주세요",
        "보여줄래",
        "찾아줘",
        "찾아주세요",
        "알려줘",
        "알려주세요",
        "추려줘",
        "추려주세요",
        "골라줘",
        "골라주세요",
        "필터링",
        "필터",
        "해줘",
        "해주세요",
        "줘",
        "주세요",
        "좀",
        "기준",
        "으로",
        "로",
        "인",
        "된",
        "있는",
        "포함",
        "해당",
    }
)
_ENGLISH_UNSUPPORTED = re.compile(
    r"\b(?:stock prices?|share prices?|market cap(?:italization)?|price targets?|target prices?|"
    r"stock recommendations?|investment advice|dividend yield|latest news|quarterly|last quarter|"
    r"which stock should i buy|should i (?:buy|sell))\b",
    re.IGNORECASE,
)
_ENGLISH_OR_SEARCH = re.compile(
    r"\b(?:companies|firms|stocks|businesses)\b.*\b(?:with|where|have|whose)\b.*\bor\b",
    re.IGNORECASE,
)
_ENGLISH_QUESTION_HEAD = re.compile(
    r"^(?:please\s+)?(?:show|tell|give|find|list|screen|which|what|compare|explain|analyze|how)\b",
    re.IGNORECASE,
)
_ENGLISH_ANALYSIS_CUE = re.compile(
    r"\b(?:analy[sz]e|analysis|explain|with evidence|why)\b", re.IGNORECASE
)
_EXPLICIT_RANK = re.compile(
    r"상위|하위|순위|\d+\s*위\s*까지|\b(?:top|bottom)\s+(?:\d|companies\b|firms\b|stocks\b|businesses\b)",
    re.IGNORECASE,
)
# 순수 단일 코드 상세 조회만 LLM 호출 전 결정적 패스트패스로 허용한다.
_FAST_CODE_DETAIL_RE = re.compile(
    r"^(?:(?P<prefix_period>전전기|전기|당기|2기\s*전)(?:[에의은는이가만도]|으로|로|\s*기준(?:으로)?)?\s+)?"
    r"(?:(?:종목|기업)\s*코드\s*:?\s*)?(?P<code>[0-9]{8}|[0-9A-Z]{6})"
    r"(?:\s*(?:의\s*)?(?:(?P<suffix_period>전전기|전기|당기|2기\s*전)(?:[에의은는이가만도]|으로|로|\s*기준(?:으로)?)?\s+)?"
    r"(?:상세(?:\s*재무)?(?:\s*정보)?|재무\s*(?:제표|상태|현황|정보)|정보)"
    r"(?:\s*(?:을|를|은|는)?\s*(?:보여|알려|조회\s*해)(?:\s*(?:줘|주세요))?)?)?[?.!]*$"
)
_EXPLICIT_PAGE_RE = re.compile(r"\d+\s*(?:페이지|쪽)|\bpage\s*\d+", re.IGNORECASE)
_NAME_KEYWORD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?P<kw>[A-Za-z0-9가-힣&㈜().-]+?)\s*(?:이?란|이라는|라고\s*하는)\s*"
        r"(?:이름(?:이|을)?\s*)?(?:붙은|들어간|포함(?:된|한)?|가진)"
    ),
    re.compile(
        r"이름(?:에|이)\s*(?P<kw>[A-Za-z0-9가-힣&㈜().-]+?)\s*(?:이|가|을|를|으로|로)?\s*"
        r"(?:들어간|들어가|포함(?:된|한)?|붙은|있는|시작하는)"
    ),
    re.compile(
        r"(?P<kw>[A-Za-z0-9가-힣&㈜().-]+?)\s*(?:이|가)?\s*"
        r"(?:들어간|포함(?:된|한)?)\s*(?:기업|회사|종목|상장사)"
    ),
    _QUERY_GROUP_CUE_RE,
)


@dataclass
class RetryBudget:
    """요청 단위 공유 LLM 재시도 예산 (03_SDS.md: 전체 요청 최대 1회)."""

    remaining: int = 1

    def consume(self) -> bool:
        """남은 재시도 횟수가 있으면 1회를 차감하고 True를 반환한다."""
        if self.remaining <= 0:
            return False
        self.remaining -= 1
        return True


@dataclass(frozen=True)
class CompanyResolution:
    """기업명/코드 해소 결과."""

    status: Literal["resolved", "ambiguous", "not_found"]
    company: CompanyRef | None = None
    candidates: tuple[CompanyRef, ...] = ()


def resolve_company_target(query: str, repository: DataRepository) -> CompanyResolution:
    """정확한 코드, 기업명, 검증된 약칭 순으로 기업을 확정한다."""
    q = query.strip()
    if not q:
        return CompanyResolution(status="not_found")

    candidates = repository.resolve(q)
    code_matches = [c for c in candidates if q.upper() in (c.corp_code, c.stock_code)]
    if len(code_matches) == 1:
        return CompanyResolution(status="resolved", company=code_matches[0])
    if len(code_matches) > 1:
        return CompanyResolution(status="ambiguous", candidates=tuple(code_matches))

    exact_name = [c for c in candidates if c.corp_name.casefold() == q.casefold()]
    if len(exact_name) == 1:
        name = q.casefold()
        if name in _GROUP_NAMES:
            group_matches = tuple(
                c
                for c in repository.list_companies()
                if c.corp_name.casefold().startswith(name)
            )
            if len(group_matches) > 1:
                return CompanyResolution(status="ambiguous", candidates=group_matches)
        return CompanyResolution(status="resolved", company=exact_name[0])
    if len(exact_name) > 1:
        return CompanyResolution(status="ambiguous", candidates=tuple(exact_name))

    if stock_code := _VERIFIED_COMPANY_ALIASES.get(q.casefold()):
        # 약칭의 대상이 현재 데이터에 있는지 정확한 종목코드로 다시 확인한다.
        alias_matches = [
            c for c in repository.resolve(stock_code) if c.stock_code == stock_code
        ]
        if len(alias_matches) == 1:
            return CompanyResolution(status="resolved", company=alias_matches[0])
        if alias_matches:
            return CompanyResolution(
                status="ambiguous", candidates=tuple(alias_matches)
            )

    # 현대차증권처럼 유일한 부분 일치 후보도 입력한 이름과 다른 기업일 수 있다.
    if candidates:
        return CompanyResolution(status="ambiguous", candidates=tuple(candidates))
    return CompanyResolution(status="not_found")


def _clarification(message: str, period: Period = "current") -> QueryPlan:
    """추가 입력을 요청하는 계획을 만들고 기존 조회 기간을 유지한다."""
    return QueryPlan(
        state="NEED_CLARIFICATION",
        intent="SEARCH",
        search_request=None,
        corp_codes=(),
        period=period,
        needs_analysis=False,
        message=message,
    )


def _unsupported(message: str) -> QueryPlan:
    """서비스 범위를 벗어난 질문에 대해 도구를 실행하지 않는 계획을 만든다."""
    return QueryPlan(
        state="UNSUPPORTED",
        intent="UNSUPPORTED",
        search_request=None,
        corp_codes=(),
        period="current",
        needs_analysis=False,
        message=message,
    )


def _has_filter_contradiction(filters: list[Filter]) -> bool:
    """동일 지표에 상충하는 하한·상한(예: <= 40 AND >= 50)이 있는지 검사한다."""
    bounds: dict[str, list[Filter]] = {}
    for f in filters:
        bounds.setdefault(f["key"], []).append(f)

    for key_filters in bounds.values():
        low_val: Decimal | None = None
        low_inc = True
        high_val: Decimal | None = None
        high_inc = True
        for f in key_filters:
            val = Decimal(f["value"])
            op = f["op"]
            if op in ("gt", "gte"):
                inc = op == "gte"
                if low_val is None or val > low_val or (val == low_val and not inc):
                    low_val, low_inc = val, inc
            elif op in ("lt", "lte"):
                inc = op == "lte"
                if high_val is None or val < high_val or (val == high_val and not inc):
                    high_val, high_inc = val, inc
            elif op == "eq":
                if low_val is None or val > low_val:
                    low_val, low_inc = val, True
                if high_val is None or val < high_val:
                    high_val, high_inc = val, True

        if low_val is not None and high_val is not None:
            if low_val > high_val:
                return True
            if low_val == high_val and not (low_inc and high_inc):
                return True
    return False


def validate_query_plan(plan_obj: QueryPlan, repository: DataRepository) -> QueryPlan:
    """규칙과 LLM에서 만든 계획을 실행 전에 공통 기준으로 검증한다.

    검색 조건은 요청 스키마에 맞추고, 기업 조회는 대상 수와 존재 여부를 확인한다.
    비교 대상의 통화·재무제표 구분·사업연도·보고서 코드도 확인한다.
    """
    period: Period = plan_obj.period if plan_obj.period in VALID_PERIODS else "current"

    if plan_obj.state == "UNSUPPORTED" or plan_obj.intent == "UNSUPPORTED":
        msg = plan_obj.message.strip() or "지원하지 않는 요청입니다."
        return _unsupported(msg)

    if plan_obj.state == "NEED_CLARIFICATION":
        msg = plan_obj.message.strip() or "요청 조건을 구체적으로 입력해 주세요."
        return _clarification(msg, period=period)

    if plan_obj.intent == "SEARCH":
        if plan_obj.search_request is None:
            return _clarification("검색 조건이 누락되었습니다.", period=period)
        try:
            validated_req = schemas.SearchRequest.model_validate(
                plan_obj.search_request
            ).to_internal()
        except ValidationError:
            return _clarification("검색 조건 형식이 올바르지 않습니다.", period=period)
        # v8.0: 합친 필터에 모순(min > max 등)이 있으면 422 대신 재질문으로 안내한다.
        if _has_filter_contradiction(validated_req["filters"]):
            return _clarification(
                "검색 조건에 서로 모순되는 범위가 있습니다. 조건을 확인해 주세요.",
                period=validated_req["period"],
            )
        return QueryPlan(
            state="READY",
            intent="SEARCH",
            search_request=validated_req,
            corp_codes=(),
            period=validated_req["period"],
            needs_analysis=bool(plan_obj.needs_analysis),
            message=plan_obj.message,
            rank_only=plan_obj.rank_only,
        )

    codes = tuple(plan_obj.corp_codes)
    if len(set(codes)) != len(codes):
        return _clarification("중복된 기업이 포함되어 있습니다.", period=period)

    if plan_obj.intent == "DETAIL" and len(codes) != 1:
        return _clarification("상세 조회는 1개 기업을 지정해야 합니다.", period=period)
    if plan_obj.intent == "COMPARE" and not (2 <= len(codes) <= 5):
        return _clarification(
            "기업 비교는 2~5개 기업을 지정해야 합니다.", period=period
        )
    if plan_obj.intent == "ANALYZE" and not (1 <= len(codes) <= 5):
        return _clarification(
            "재무 분석은 1~5개 기업을 지정해야 합니다.", period=period
        )

    companies: list[CompanyRef] = []
    for code in codes:
        try:
            companies.append(repository.get_company(code))
        except CompanyNotFoundError:
            return _clarification("요청한 기업을 찾을 수 없습니다.", period=period)

    if plan_obj.intent in ("COMPARE", "ANALYZE") and len(companies) >= 2:
        base = companies[0]
        for comp in companies[1:]:
            if (comp.currency, comp.fs_div, comp.bsns_year, comp.reprt_code) != (
                base.currency,
                base.fs_div,
                base.bsns_year,
                base.reprt_code,
            ):
                return _clarification(
                    "비교 대상 기업의 통화 또는 재무제표 기준(연결/별도)이 일치하지 않습니다.",
                    period=period,
                )

    needs_analysis = (
        True if plan_obj.intent == "ANALYZE" else bool(plan_obj.needs_analysis)
    )
    return QueryPlan(
        state="READY",
        intent=plan_obj.intent,
        search_request=None,
        corp_codes=codes,
        period=period,
        needs_analysis=needs_analysis,
        message=plan_obj.message,
        value_lookup=plan_obj.value_lookup if plan_obj.intent == "DETAIL" else None,
    )


def _extract_explicit_period(question: str) -> Period | None:
    """질문에 회계 기간이 명시된 경우에만 Period를 반환하고, 생략 시 None을 반환한다."""
    # 기간 범위의 마지막 기를 결과 표의 기준으로 삼는다.
    if window := _PERIOD_RANGE_RE.search(question):
        return _PERIOD_NAMES[window[2]]
    if match := _COMPANY_TOKEN_PERIOD_RE.search(question):
        return _PERIOD_NAMES.get(match["period"], "two_back")
    return None


def _extract_period(question: str) -> Period:
    """질문의 회계 기간을 읽고 생략된 경우 당기로 처리한다."""
    return _extract_explicit_period(question) or "current"


def _context_period(context: Context) -> Period:
    """문맥의 직전 기간을 반환한다. 구버전 Context(생략)는 current를 기본으로 사용한다."""
    raw = context.get("last_period")
    return raw if raw in VALID_PERIODS else "current"


def _current_calendar_year() -> int:
    """달력연도 표현은 서비스 기준인 한국 시간으로 해석한다."""
    return datetime.now(_KST).year


def _extract_currency(question: str) -> tuple[Currency, bool]:
    """단일 통화 조건만 받는 기존 검색 계약을 적용한다."""
    if _FOREIGN_GROUP_RE.search(question) or re.search(
        r"\bEUR\b|유로", question, re.IGNORECASE
    ):
        return "KRW", False
    found: list[Currency] = []
    for currency, pattern in (
        ("USD", r"\bUSD\b|달러"),
        ("CNY", r"\bCNY\b|위안"),
        ("JPY", r"\bJPY\b|엔화"),
        ("KRW", r"\bKRW\b|원화"),
    ):
        if re.search(pattern, question, re.IGNORECASE):
            found.append(currency)
    return (found[0] if found else "KRW"), len(found) <= 1


def _extract_fs_div(question: str) -> FsDiv | None:
    """연결·별도 재무제표 구분을 읽고 지정이 없으면 None을 반환한다."""
    upper = question.upper()
    if "연결" in question or "CFS" in upper:
        return "CFS"
    if "별도" in question or "개별" in question or "OFS" in upper:
        return "OFS"
    return None


def _search_text(question: str) -> str:
    """검색 표기의 폭과 해시를 통일하고 한글 임계값을 숫자로 바꾼다."""

    def replace_number(match: re.Match[str]) -> str:
        number = match["number"]
        if number in _KOREAN_DIGITS:
            return str(_KOREAN_DIGITS[number])
        if not re.fullmatch(
            r"(?:[일이삼사오육칠팔구]?천)?(?:[일이삼사오육칠팔구]?백)?"
            r"(?:[일이삼사오육칠팔구]?십)?[일이삼사오육칠팔구]?",
            number,
        ):
            return number
        total = digit = 0
        for char in number:
            if char in _KOREAN_UNITS:
                total += (digit or 1) * _KOREAN_UNITS[char]
                digit = 0
            else:
                digit = _KOREAN_DIGITS[char]
        return str(total + digit)

    return _KOREAN_NUMBER_RE.sub(
        replace_number, unicodedata.normalize("NFKC", question).replace("#", " ")
    )


def _metric_key(alias: str) -> Key:
    return _METRIC_KEY_BY_ALIAS["".join(alias.split()).casefold()]


def _threshold(raw: str, unit: str | None, key: Key) -> Decimal:
    """파싱된 금액과 비율에 맞는 단위만 받아 십진수로 변환한다."""
    unit = "".join(unit.split()) if unit else None
    unit_is_ratio = bool(unit and re.fullmatch(_RATIO_UNIT, unit))
    if unit and unit_is_ratio != (key in METRIC_KEYS):
        raise ValueError("검색 지표와 숫자의 단위가 다릅니다.")
    value = Decimal("".join(raw.split()).replace("마이너스", "-"))
    multiplier = {"억원": 8, "조원": 12}.get(unit, 0)
    with localcontext() as ctx:
        ctx.prec = len(value.as_tuple().digits) + 2
        return value.scaleb(multiplier)


def _extract_filters(question: str) -> tuple[list[Filter], bool]:
    """모든 임계값을 읽었는지 함께 확인해 일부 조건만으로 검색되는 일을 막는다."""
    filters: list[Filter] = []
    unread = list(question)
    for match in _FILTER_RE.finditer(question):
        key = _metric_key(match["key"])
        unit = match["unit"] or match["upper_unit"]
        try:
            value = _threshold(match["num"], unit, key)
            if upper := match["upper"]:
                high = _threshold(upper, match["upper_unit"] or unit, key)
                if high < value:
                    return [], True
                filters.extend(
                    (
                        {"key": key, "op": "gte", "value": format(value, "f")},
                        {"key": key, "op": "lte", "value": format(high, "f")},
                    )
                )
            elif op := match["op"]:
                operator = next(
                    mapped for pat, mapped in _OP_PATTERNS if re.fullmatch(pat, op)
                )
                filters.append(
                    {"key": key, "op": operator, "value": format(value, "f")}
                )
            elif unit and key in METRIC_KEYS:
                filters.extend(_rounded_ratio_filters(key, value))
            else:
                return [], True
        except (InvalidOperation, ValueError):
            return [], True
        unread[match.start() : match.end()] = " " * (match.end() - match.start())
    remaining = "".join(unread)
    return filters, bool(
        _NUMERIC_CONDITION_RE.search(remaining) or _KOREAN_NUMBER_RE.search(remaining)
    )


def _rounded_ratio_filters(key: Key, target: Decimal) -> list[Filter]:
    """입력 정밀도로 HALF_UP 했을 때 target이 되는 원본 값의 범위를 계산한다."""
    # 반올림 일치를 하한·상한으로 표현해 검색 엔진의 원본 Decimal 비교를 재사용한다.
    with localcontext() as ctx:
        ctx.prec = len(target.as_tuple().digits) + 2
        half_unit = Decimal(5).scaleb(target.as_tuple().exponent - 1)
        lower, upper = target - half_unit, target + half_unit
    # 중간값은 0에서 멀어지는 쪽으로 반올림하므로 부호에 따라 포함 경계가 달라진다.
    return [
        {"key": key, "op": "gte" if target > 0 else "gt", "value": format(lower, "f")},
        {"key": key, "op": "lte" if target < 0 else "lt", "value": format(upper, "f")},
    ]


def _extract_trends(question: str) -> tuple[list[Trend], str | None]:
    """지표별로 연속 추세와 관측된 감소 횟수 조건을 구분한다."""
    matches = list(_METRIC_RE.finditer(question))
    directions: dict[Literal["revenue", "operating_income"], TrendDirection] = {}
    inc_kw = ("증가", "상승", "성장", "우상향", "늘", "오른", "올랐", "커지")
    dec_kw = ("감소", "하락", "축소", "우하향", "떨어지", "떨어졌", "줄")

    for idx, match in enumerate(matches):
        key = _metric_key(match.group())
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(question)
        clause = question[match.end() : end]
        compact_clause = re.sub(r"\s+", "", clause)
        prefix = _TRAILING_TREND_COUNT_RE.search(
            re.sub(r"\s+", "", question[: match.start()])
        )
        if idx + 1 < len(matches):
            # 다음 지표 바로 앞의 횟수는 다음 지표에만 적용한다.
            compact_clause = _TRAILING_TREND_COUNT_RE.sub("", compact_clause)
        counted = (prefix.group() if prefix else "") + compact_clause
        has_inc = any(word in clause for word in inc_kw)
        has_dec = any(word in clause for word in dec_kw)
        any_decrease = bool(
            _AT_LEAST_ONCE_RE.search(counted) or _DECLINE_OCCURRED_RE.search(counted)
        )
        no_decrease = bool(_NO_DECLINE_RE.search(counted))
        counts = _TREND_COUNT_RE.findall(counted)
        if key not in ("revenue", "operating_income"):
            if (has_inc or has_dec) and (
                any_decrease
                or no_decrease
                or counts
                or re.search(r"연속|계속|꾸준히|[23]\s*(?:기|년|개년)\s*내내", clause)
            ):
                return [], "추세 검색은 매출액과 영업이익만 지원합니다."
            continue
        if not (has_inc or has_dec):
            continue
        if (has_inc and has_dec) or (any_decrease and no_decrease):
            return [], "같은 항목에 대해 증가와 감소 조건이 상충합니다."
        direction: TrendDirection
        if has_dec and (any_decrease or no_decrease):
            if any(
                count.startswith(("정확히", "딱"))
                or not (
                    _AT_LEAST_ONCE_RE.search(count)
                    or (no_decrease and _NEVER_COUNT_RE.fullmatch(count))
                )
                for count in counts
            ):
                return [], "감소 횟수는 한 번 이상 또는 감소 없음으로 지정해 주세요."
            if re.search(r"연속|계속|꾸준히", compact_clause):
                return [], "연속 추세와 감소 횟수 중 한 조건을 지정해 주세요."
            direction = "no_decrease" if no_decrease else "any_decrease"
        elif counts or re.search(
            r"(?:증가|감소|하락|상승)(?:하|되)?지않", compact_clause
        ):
            return (
                [],
                "추세 조건을 연속 증가·감소, 한 번 이상 감소 또는 감소 없음으로 지정해 주세요.",
            )
        else:
            direction = "increasing" if has_inc else "decreasing"
        # 같은 지표를 다시 언급한 경우에도 상충 조건을 놓치지 않는다.
        if key in directions and directions[key] != direction:
            return [], "같은 항목에 대해 서로 다른 추세 조건을 적용할 수 없습니다."
        directions[key] = direction
    return [
        {"key": key, "direction": direction} for key, direction in directions.items()
    ], None


def _extract_sort(question: str, cue: re.Match[str] | None) -> Sort:
    """정렬 표현 앞에 가장 가까운 지표를 골라 앞쪽 필터 지표와 구분한다."""
    direction: Literal["asc", "desc"] = "asc" if cue and cue["asc"] else "desc"
    if "기업명" in question or "이름 순" in question:
        return {"key": "corp_name", "direction": direction}
    if cue:
        matches = list(_METRIC_RE.finditer(question, 0, cue.start()))
        key = _metric_key(matches[-1].group()) if matches else "revenue"
    else:
        # 정렬을 따로 지정하지 않은 질문은 기존 지표 우선순위를 유지한다.
        compact = "".join(question.split()).casefold()
        key = next(
            (key for alias, key in _METRIC_ALIASES if alias in compact), "revenue"
        )
    return {"key": key, "direction": direction}


def _clean_company_token(raw: str) -> str:
    """기간, 문장 끝 조회 표현과 분석 주제를 기업명에서 분리한다."""
    text = _COMPANY_TOKEN_PERIOD_RE.sub(" ", raw).strip(" ,./?!")
    action = _DETAIL_ACTION_RE.search(text)
    if action:
        text = re.sub(r"\s*좀$", "", text[: action.start()]).strip()
    if re.fullmatch(_SUBJECT_TERM, text, re.IGNORECASE):
        return ""
    return _COMPANY_SUBJECT_RE.sub("", text).strip()


def _plan_followup_metric(
    question: str, context: Context, explicit_period: Period | None
) -> QueryPlan | None:
    """지표 후속 질문을 현재 방의 단일 기업이나 직전 비교 기업들에 연결한다.

    우선순위: 새 질문 명시 기간 > 직전 문맥 last_period > 기본값 current.
    - last_intent == 'COMPARE'(2~5개): '비교' 키워드가 없어도 비교 후속으로 유지한다.
    - last_intent in ('DETAIL', 'ANALYZE')(1개): 단일 기업 상세/분석으로 이어받는다.
    """
    text = _COMPANY_TOKEN_PERIOD_RE.sub(" ", question).strip()
    match = _FOLLOWUP_METRIC_RE.fullmatch(text)
    if match is None:
        return None

    # 후속 질문에서만 문맥의 last_period를 이어받는다(구버전 Context는 current 기본).
    period = explicit_period or _context_period(context)
    codes = tuple(context["corp_codes"])
    last_intent = context.get("last_intent")

    if match["pair"] or _COMPARE_CUE_RE.search(text):
        if last_intent != "COMPARE" or not (2 <= len(codes) <= 5):
            return _clarification(
                "비교할 두 기업의 이름 또는 종목코드를 입력해 주세요.", period=period
            )
        intent: Intent = "COMPARE"
    elif last_intent == "COMPARE" and 2 <= len(codes) <= 5:
        # v8.0 T12 #2: '그럼 당기 영업이익률은?'처럼 '비교' 키워드가 생략되어도
        # 직전 의도가 COMPARE이면 비교 대상을 그대로 유지한다.
        intent = "COMPARE"
    else:
        # 새 방의 초기 선택값이나 단순 검색 결과에서 임의로 기업을 골라 조회하지 않는다.
        if last_intent not in ("DETAIL", "ANALYZE") or len(codes) != 1:
            return _clarification(
                "조회할 기업명 또는 종목코드를 입력해 주세요.", period=period
            )
        intent = "ANALYZE" if _ANALYSIS_KW_RE.search(text) else "DETAIL"

    return QueryPlan(
        state="READY",
        intent=intent,
        search_request=None,
        corp_codes=codes,
        period=period,
        needs_analysis=True,
        message="",
    )


def _extract_followup_query(
    question: str, *, has_structured_changes: bool
) -> str | None:
    """검색 후속 질문에서 기업명·그룹 키워드(예: '여기서 SK 관련만 보여줘' -> 'SK')를 추출한다.

    has_structured_changes가 True일 때는 명시적 '관련/계열사/그룹' 패턴만 확인해
    추세·필터 문구가 query로 오인 유입되는 것을 막는다.
    """
    body = _SEARCH_ADD_CUE_RE.sub(" ", question)
    body = _SEARCH_REUSE_CUE_RE.sub(" ", body)
    body = _COMPANY_TOKEN_PERIOD_RE.sub(" ", body).strip(" ,./?!")

    # 패턴 A: 'SK 관련만 보여줘', 'SK 계열사 전체' 등 그룹/관련 키워드 명시
    if group_match := _QUERY_GROUP_CUE_RE.search(body):
        kw = group_match["kw"].strip(" ,./?!")
        if (
            kw
            and kw.casefold() not in _QUERY_STOPWORDS
            and not _METRIC_RE.fullmatch(kw)
        ):
            return kw

    if has_structured_changes:
        return None

    # 패턴 B: 구조화 조건 변경이 없을 때 불용어/조회 어미를 제거해 핵심 키워드만 추출
    tokens: list[str] = []
    for raw_tok in re.split(r"\s+", body):
        tok = raw_tok.strip(" ,./?!")
        if not tok:
            continue
        # 'SK만', 'SK를'처럼 끝에 붙은 조사를 분리해 확인한다.
        stem = re.sub(
            r"(?:관련|계열사|계열|그룹|기업|회사)?[만도은는이가을를에의]$", "", tok
        )
        candidate = stem or tok
        if (
            candidate.casefold() in _QUERY_STOPWORDS
            or tok.casefold() in _QUERY_STOPWORDS
            or _METRIC_RE.fullmatch(candidate)
        ):
            continue
        tokens.append(candidate)

    if not tokens:
        return None
    joined = " ".join(tokens)
    return joined if len(joined) <= 100 else None


def _plan_search_followup(
    q: str,
    context: Context,
    explicit_period: Period | None,
    filters: list[Filter],
    trends: list[Trend],
) -> QueryPlan | None:
    """검색 문맥(last_search)에 대한 AND 추가, 지표 교체, 기간/키워드 변경 후속 질문을 처리한다.

    독립 질문에는 last_search를 적용하지 않으며, 후속 단서가 있는데 last_search가 없으면
    NEED_CLARIFICATION으로 어떤 검색에 추가할지 되묻는다.
    """
    is_add = bool(_SEARCH_ADD_CUE_RE.search(q))
    is_replace = bool(_SEARCH_REPLACE_CUE_RE.search(q))
    is_reuse = bool(_SEARCH_REUSE_CUE_RE.search(q))
    if not (is_add or is_replace or is_reuse):
        return None

    fallback_period = explicit_period or _context_period(context)
    base = context.get("last_search")
    if base is None:
        return _clarification(
            "이전 검색 조건이 없습니다. 먼저 검색 조건을 입력한 뒤 후속 질문을 해 주세요.",
            period=fallback_period,
        )

    currency, curr_ok = _extract_currency(q)
    if not curr_ok:
        return _clarification(
            "검색 통화를 KRW, USD, CNY, JPY 중 하나로 선택해 주세요.",
            period=fallback_period,
        )
    has_currency_cue = bool(
        re.search(r"\b(?:KRW|USD|CNY|JPY)\b|원화|달러|위안|엔화", q, re.IGNORECASE)
    )
    next_currency = currency if has_currency_cue else base["currency"]
    if next_currency != "KRW" and re.search(r"\d\s*(?:억\s*|조\s*)?원", q):
        return _clarification(
            "금액 조건의 단위와 조회 통화를 일치시켜 주세요.", period=fallback_period
        )

    explicit_fs = _extract_fs_div(q)
    next_fs_div = explicit_fs if explicit_fs is not None else base["fs_div"]

    sort_cue = _SORT_CUE_RE.search(q)
    next_sort = _extract_sort(q, sort_cue) if sort_cue else dict(base["sort"])

    if re.search(r"(?:상위|하위|\btop)\s*\d+[.,]\d+", q, re.IGNORECASE):
        return _clarification(
            "순위 건수는 정수로 입력해 주세요.", period=fallback_period
        )
    rank_count = _RANK_COUNT_RE.search(q)
    page_size = int(rank_count[1] or rank_count[2]) if rank_count else 20
    if not 1 <= page_size <= 100:
        return _clarification(
            "순위 조회는 1~100개로 지정해 주세요.", period=fallback_period
        )

    if is_replace:
        # '바꿔줘'는 새로 지정된 지표 키의 기존 조건 전체만 교체하고 나머지 조건은 유지한다.
        replaced_filter_keys = {f["key"] for f in filters}
        merged_filters: list[Filter] = [
            dict(f)
            for f in base["filters"]
            if f["key"] not in replaced_filter_keys  # type: ignore[misc]
        ]
        merged_filters.extend(filters)

        replaced_trend_keys = {t["key"] for t in trends}
        merged_trends: list[Trend] = [
            dict(t)
            for t in base["trends"]
            if t["key"] not in replaced_trend_keys  # type: ignore[misc]
        ]
        merged_trends.extend(trends)
    else:
        # '그중'/'여기서'/'위 리스트에서'는 기존 조건에 AND로 추가한다.
        merged_filters = [dict(f) for f in base["filters"]]  # type: ignore[misc]
        merged_filters.extend(filters)

        merged_trends = [dict(t) for t in base["trends"]]  # type: ignore[misc]
        existing_trends = {t["key"]: t["direction"] for t in merged_trends}
        for t in trends:
            prev_dir = existing_trends.get(t["key"])
            if prev_dir is not None and prev_dir != t["direction"]:
                return _clarification(
                    "기존 추세 조건과 상충합니다. 조건을 바꾸려면 '~로 바꿔줘'로 요청해 주세요.",
                    period=fallback_period,
                )
            if prev_dir is None:
                merged_trends.append(t)
                existing_trends[t["key"]] = t["direction"]

    has_structured = bool(
        filters
        or trends
        or explicit_period is not None
        or has_currency_cue
        or explicit_fs is not None
        or sort_cue
        or rank_count
    )
    extracted_query = _extract_followup_query(q, has_structured_changes=has_structured)
    next_query = extracted_query if extracted_query is not None else base["query"]

    if not (has_structured or extracted_query is not None):
        return _clarification(
            "추가하거나 변경할 검색 조건(지표, 기간, 기업명 등)을 입력해 주세요.",
            period=fallback_period,
        )

    merged_req: SearchRequest = {
        "query": next_query,
        "currency": next_currency,
        "fs_div": next_fs_div,
        "period": fallback_period,
        "filters": merged_filters,
        "trends": merged_trends,
        "sort": next_sort,  # type: ignore[typeddict-item]
        "page": 1,
        "page_size": page_size,
    }
    return QueryPlan(
        state="READY",
        intent="SEARCH",
        search_request=merged_req,
        corp_codes=(),
        period=fallback_period,
        needs_analysis=bool(_ANALYSIS_KW_RE.search(q)),
        message="",
        rank_only=bool(_EXPLICIT_RANK.search(q)),
    )


def _resolve_question_target(
    query: str, repository: DataRepository
) -> CompanyResolution:
    """명시 코드나 정확한 이름을 확인하고, 미식별 이름에 한해 조사를 제거한다."""
    if code := _LABELED_CODE_RE.fullmatch(query):
        return resolve_company_target(code[1].upper(), repository)
    original = resolve_company_target(query, repository)
    if original.status != "not_found":
        return original
    stem = re.sub(r"[의을를은는이가만]$", "", query).rstrip()
    if stem and stem != query:
        stripped = resolve_company_target(stem, repository)
        if stripped.status != "not_found":
            return stripped
    return original


def _split_compare_targets(
    question: str, repository: DataRepository
) -> tuple[list[str], bool, bool]:
    """먼저 비교 주제를 분리해 지표 사이의 접속사를 기업 구분자로 읽지 않는다."""
    request = _COMPARE_CUE_RE.search(question)
    if request is not None:
        if request.start() == 0:
            question = re.sub(
                r"^(?:\s*해)?(?:\s*(?:줘|주세요|봐))?\s*", "", question[request.end() :]
            )
        else:
            question = question[: request.start()].strip()
    # 기수와 '기준으로'를 먼저 걷어내야 마지막 기업 뒤의 비교 항목을 찾을 수 있다.
    question = _COMPANY_TOKEN_PERIOD_RE.sub(" ", question).strip()
    subject = _COMPANY_SUBJECT_RE.search(question)
    has_metric = bool(subject and _METRIC_RE.search(subject["subject"]))
    if subject:
        question = question[: subject.start()].strip()
    is_compare = request is not None or bool(
        re.search(r"\s(?:vs|대비)\s", question, re.IGNORECASE)
    )
    if not is_compare:
        return [], False, False
    parts = _COMPARE_SEPARATOR_RE.split(question)
    targets = []
    for part in parts:
        token = _clean_company_token(part)
        # 정식명이 '기아'처럼 조사와 비슷한 글자로 끝나도 원래 이름을 우선한다.
        if not token:
            continue
        if _resolve_question_target(token, repository).status == "not_found":
            split = [part for part in re.split(r"[와과]\s+", token) if part]
            targets.extend(split)
        else:
            targets.append(token)
    if len(targets) == 1:
        tokens = targets[0].split()
        if len(tokens) > 1 and all(
            resolve_company_target(token, repository).company for token in tokens
        ):
            targets = tokens
    return list(dict.fromkeys(targets)), has_metric, True


def _company_clarification(
    target: str, resolution: CompanyResolution, period: Period
) -> QueryPlan:
    """정확히 식별할 수 없는 기업을 안내하고 부분 일치 후보를 보여준다."""
    if not resolution.candidates:
        return _clarification(
            f"'{target}'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요.",
            period=period,
        )
    matches = sorted(
        resolution.candidates,
        key=lambda item: (
            item.corp_name.casefold() != target.casefold(),
            not item.corp_name.casefold().startswith(target.casefold()),
            item.stock_code,
        ),
    )
    candidates = ", ".join(
        f"{item.corp_name}({item.stock_code})" for item in matches[:5]
    )
    return _clarification(
        f"'{target}'을(를) 정확히 확인할 수 없습니다. 다음 후보를 확인해 주세요. {candidates}",
        period=period,
    )


class AgentRouter:
    """규칙 기반 우선 + 선택적 LLM JSON fallback 기반 AgentPlanner."""

    def __init__(
        self,
        repository: DataRepository,
        llm_client: LLMClient | None = None,
        *,
        llm_call_timeout: float = DEFAULT_LLM_CALL_TIMEOUT,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """기업 조회 저장소와 선택적 LLM 클라이언트, 시간 제한 설정을 받는다."""
        self._repository = repository
        self._llm_client = llm_client
        self._llm_call_timeout = llm_call_timeout
        self._clock = clock

    def plan(
        self,
        question: str,
        context: Context,
        deadline: float,
        *,
        retry_budget: RetryBudget | None = None,
    ) -> QueryPlan:
        """보안 가드 → 최소 패스트패스 → LLM 우선 해석 → 규칙 fallback 순으로 계획을 만든다.

        1) 입력 형식·보안/미지원 가드는 LLM 호출 전에 최우선 차단한다.
        2) 모호성이 없는 단일 코드/결산연도 단건 조회만 결정적 패스트패스로 처리한다.
        3) 일반 자연어는 LLM이 먼저 해석하되 서버가 DB·스키마·조건 누락을 엄격 검증한다.
        4) LLM 미설정 또는 실패·타임아웃 시 기존 규칙 엔진으로 fallback한다.
        """
        start = self._clock()
        if (
            not isinstance(question, str)
            or not question.strip()
            or len(question) > 1000
        ):
            return _clarification("질문을 1~1000자 이내로 입력해 주세요.")

        q = unicodedata.normalize("NFKC", question.strip())
        for pat in (*_UNSUPPORTED_PATTERNS, _ENGLISH_UNSUPPORTED):
            if pat.search(q):
                result = _unsupported(
                    "요청하신 주가·투자 추천·범위 외 기간 또는 허용되지 않은 작업은 지원하지 않습니다."
                )
                logger.info(
                    "router_plan source=guard state=%s intent=%s elapsed_ms=%.1f",
                    result.state,
                    result.intent,
                    (self._clock() - start) * 1000,
                )
                return result

        if (fast_plan := self._plan_fast_path(q)) is not None:
            validated = validate_query_plan(fast_plan, self._repository)
            logger.info(
                "router_plan source=fast_path state=%s intent=%s elapsed_ms=%.1f",
                validated.state,
                validated.intent,
                (self._clock() - start) * 1000,
            )
            return validated

        if self._llm_client is not None:
            budget = retry_budget if retry_budget is not None else RetryBudget(remaining=1)
            llm_plan, llm_failed = self._plan_by_llm(q, context, deadline, budget)
            if llm_plan is not None:
                validated = validate_query_plan(llm_plan, self._repository)
                logger.info(
                    "router_plan source=llm state=%s intent=%s elapsed_ms=%.1f",
                    validated.state,
                    validated.intent,
                    (self._clock() - start) * 1000,
                )
                return validated
            if llm_failed and self._clock() >= deadline:
                return _clarification(
                    "요청 처리 시간이 초과되었습니다. 다시 시도해 주세요."
                )

        rule_plan = self._plan_by_rules(q, context)
        if rule_plan is not None:
            validated = validate_query_plan(rule_plan, self._repository)
            source = "rule_fallback" if self._llm_client is not None else "rule"
            logger.info(
                "router_plan source=%s state=%s intent=%s elapsed_ms=%.1f",
                source,
                validated.state,
                validated.intent,
                (self._clock() - start) * 1000,
            )
            return validated

        return _clarification(
            "질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요."
        )

    def _plan_fast_path(self, q: str) -> QueryPlan | None:
        """모호성이 없는 단일 코드 상세 조회 및 단일 기업 결산연도 단건 조회만 즉시 확정한다."""
        if code_match := _FAST_CODE_DETAIL_RE.fullmatch(q):
            raw_period = code_match["prefix_period"] or code_match["suffix_period"]
            period: Period = _PERIOD_NAMES.get(raw_period, "current") if raw_period else "current"
            res = resolve_company_target(code_match["code"].upper(), self._repository)
            if res.company is None:
                return _company_clarification(code_match["code"], res, period)
            return QueryPlan(
                state="READY",
                intent="DETAIL",
                search_request=None,
                corp_codes=(res.company.corp_code,),
                period=period,
                needs_analysis=False,
                message="",
            )

        explicit_period = _extract_explicit_period(q)
        period = explicit_period or "current"
        direct = self._plan_value_lookup(q, period)
        # 순수 단일 기업 단건 수치 조회가 READY로 확정될 때만 패스트패스하고, 모호·후속·복합 질문은 LLM으로 넘긴다.
        if (
            direct is not None
            and direct.state == "READY"
            and direct.intent == "DETAIL"
            and direct.value_lookup is not None
        ):
            return direct
        return None

    def _plan_by_rules(self, q: str, context: Context) -> QueryPlan | None:
        """비교, 특정 기업 지표 조회, 조건 검색, 상세·분석 순으로 해석한다.

        일치하는 규칙이 없으면 None을 반환해 LLM 해석으로 넘길 수 있게 한다.
        """
        # 영어 조건은 원문 숫자와 연산자를 읽고, 지원하는 절 전체가 일치할 때만 확정한다.
        if english_request := english_search_request(q):
            return QueryPlan(
                "READY",
                "SEARCH",
                english_request,
                (),
                english_request["period"],
                False,
                "",
                rank_only=bool(_EXPLICIT_RANK.search(q)),
            )
        if _ENGLISH_OR_SEARCH.search(q):
            return _clarification(
                "검색은 동시에 만족하는 조건만 지원합니다. 적용할 조건을 지정해 주세요."
            )
        if _ENGLISH_QUESTION_HEAD.search(q) and not re.search(r"[가-힣]", q):
            return None  # 영어 상세·비교의 종목코드를 한글 상세 규칙이 먼저 확정하지 않게 한다.
        explicit_period = _extract_explicit_period(q)
        period: Period = explicit_period or "current"
        if direct_lookup := self._plan_value_lookup(q, period):
            return direct_lookup
        if _RELATIVE_YEAR_RE.search(q):
            return _clarification(
                "회계연도를 당기·전기·전전기 중에서 지정해 주세요.", period=period
            )
        q = _DETAIL_PERIOD_CUE_RE.sub(" ", q).strip()
        q = _search_text(q).strip()
        # 지원 범위 밖의 기수를 3기 추세로 바꾼 정상 응답을 반환하지 않는다.
        if any(
            Decimal(match["count"].replace(",", ".")) != 3
            for match in _TREND_WINDOW_RE.finditer(q)
        ):
            return _clarification(
                "연속 추세는 전전기부터 당기까지 3기 기준으로 조회합니다.",
                period=period,
            )
        filters, unread_filter = _extract_filters(q)
        if unread_filter:
            return _clarification(
                "해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요.",
                period=period,
            )
        if not filters and any(w in q for w in ("두 조건 모두", "모두 적용", "둘 다")):
            return _clarification(
                "적용할 구체적인 재무 조건을 함께 입력해 주세요.", period=period
            )

        has_search_followup_cue = bool(
            _SEARCH_ADD_CUE_RE.search(q)
            or _SEARCH_REPLACE_CUE_RE.search(q)
            or _SEARCH_REUSE_CUE_RE.search(q)
        )
        # 기업을 생략한 지표 조회는 뒤쪽의 '알려 줄래' 같은 문구를 추세로 읽기 전에 처리한다.
        if (
            not filters
            and not has_search_followup_cue
            and (followup := _plan_followup_metric(q, context, explicit_period))
            is not None
        ):
            return followup

        trends, trend_error = _extract_trends(q)
        if trend_error:
            return _clarification(trend_error, period=period)
        if any(
            t["direction"] in ("any_decrease", "no_decrease") for t in trends
        ) and any(
            int(match["count"]) != 3 for match in _COUNTED_TREND_WINDOW_RE.finditer(q)
        ):
            return _clarification(
                "감소 횟수는 전전기부터 당기까지 3기 기준으로 조회합니다.",
                period=period,
            )
        if (
            trends
            and (window := _PERIOD_RANGE_RE.search(q))
            and window.groups() != ("전전기", "당기")
        ):
            return _clarification(
                "연속 추세는 전전기부터 당기까지 3기 기준으로 조회합니다.",
                period=period,
            )
        if (filters or trends) and re.search(r"또는|혹은|이거나", q):
            return _clarification(
                "동시에 적용할 검색 조건을 지정해 주세요.", period=period
            )

        # v8.0 검색 후속 질문(그중/여기서/위 리스트에서/바꿔줘/그 조건 그대로)을
        # COMPARE/DETAIL의 그룹명 모호성 되묻기보다 먼저 처리한다.
        if (
            search_followup := _plan_search_followup(
                q, context, explicit_period, filters, trends
            )
        ) is not None:
            return search_followup

        # v8.0: 마지막 지표를 저장하지 않으므로 기간만 단독 지정('그럼 당기는?') 시 재질문한다.
        if not (filters or trends) and _PERIOD_ONLY_FOLLOWUP_RE.fullmatch(q):
            return _clarification(
                "조회할 지표나 검색 조건을 함께 입력해 주세요.",
                period=explicit_period or _context_period(context),
            )

        # 1) COMPARE
        targets, has_metric, is_compare = _split_compare_targets(q, self._repository)
        if is_compare:
            if filters or trends:
                return _clarification(
                    "비교 대상 기업과 검색 조건을 각각 지정해 주세요.", period=period
                )
            if (
                not targets
                and context.get("corp_codes")
                and any(w in q for w in ("이 기업", "해당 기업", "방금 기업"))
            ):
                codes = tuple(context["corp_codes"])
            else:
                if len(targets) < 2:
                    return _clarification(
                        "비교는 2~5개 기업을 지정해야 합니다.", period=period
                    )
                if len(targets) > 5:
                    return _clarification(
                        "비교는 최대 5개 기업까지 가능합니다.", period=period
                    )
                resolved_codes: list[str] = []
                for t in targets:
                    res = _resolve_question_target(t, self._repository)
                    if res.company is None:
                        return _company_clarification(t, res, period)
                    resolved_codes.append(res.company.corp_code)
                codes = tuple(resolved_codes)
            return QueryPlan(
                state="READY",
                intent="COMPARE",
                search_request=None,
                corp_codes=codes,
                period=period,
                needs_analysis=has_metric or bool(_ANALYSIS_KW_RE.search(q)),
                message="",
            )

        # 기업명과 지표가 명시된 요청은 ‘조회해 줘’ 때문에 일반 검색으로 분류되기 전에 확인한다.
        metric_lookup = _METRIC_LOOKUP_RE.fullmatch(q)
        if not (filters or trends):
            if metric_lookup is not None:
                return self._plan_metric_lookup(
                    _clean_company_token(metric_lookup["company"]), period
                )

            # 지표 뒤의 근거·수치 요청을 회사명에 포함하지 않는다. 원문은 보고서에 그대로 전달한다.
            scoped_question = _COMPANY_TOKEN_PERIOD_RE.sub(" ", q).strip()
            subject = _COMPANY_SUBJECT_RE.search(scoped_question)
            if subject and _METRIC_RE.search(subject["subject"]):
                target = scoped_question[: subject.start()].strip()
                return self._plan_metric_lookup(
                    target, period, analyze=bool(_ANALYSIS_KW_RE.search(q))
                )

        # 2) SEARCH
        currency, curr_ok = _extract_currency(q)
        if not curr_ok:
            return _clarification(
                "검색 통화를 KRW, USD, CNY, JPY 중 하나로 선택해 주세요.", period=period
            )
        fs_div = _extract_fs_div(q)
        sort_cue = _SORT_CUE_RE.search(q)
        name_query = _extract_search_name_query(q)
        is_search = bool(
            filters
            or trends
            or fs_div is not None
            or currency != "KRW"
            or sort_cue
            or name_query is not None
            or _SEARCH_KW_RE.search(q)
        )
        if is_search:
            # '찾아줘'나 '목록'만 있으면 조건 없는 전수 검색으로 넘어가지 않는다.
            if not (
                filters
                or trends
                or fs_div
                or currency != "KRW"
                or sort_cue
                or name_query is not None
                or re.search(r"원화|\bKRW\b|전체\s*기업", q, re.IGNORECASE)
            ):
                return _clarification(
                    "검색할 지표, 조건 또는 정렬 기준을 지정해 주세요.", period=period
                )
            sort = _extract_sort(q, sort_cue)
            # 환산 없이 조회할 때 금액 조건과 결과의 통화 단위는 같아야 한다.
            if currency != "KRW" and re.search(r"\d\s*(?:억\s*|조\s*)?원", q):
                return _clarification(
                    "금액 조건의 단위와 조회 통화를 일치시켜 주세요.", period=period
                )
            if re.search(r"(?:상위|하위|\btop)\s*\d+[.,]\d+", q, re.IGNORECASE):
                return _clarification(
                    "순위 건수는 정수로 입력해 주세요.", period=period
                )
            rank_count = _RANK_COUNT_RE.search(q)
            page_size = int(rank_count[1] or rank_count[2]) if rank_count else 20
            # 공통 검색 스키마의 최대 페이지 크기를 적용한다.
            if not 1 <= page_size <= 100:
                return _clarification(
                    "순위 조회는 1~100개로 지정해 주세요.", period=period
                )
            req: SearchRequest = {
                "query": name_query or "",
                "currency": currency,
                "fs_div": fs_div,
                "period": period,
                "filters": filters,
                "trends": trends,
                "sort": sort,
                "page": 1,
                "page_size": page_size,
            }
            return QueryPlan(
                state="READY",
                intent="SEARCH",
                search_request=req,
                corp_codes=(),
                period=period,
                needs_analysis=bool(_ANALYSIS_KW_RE.search(q)),
                message="",
                rank_only=bool(_EXPLICIT_RANK.search(q)),
            )

        # 3) DETAIL / ANALYZE
        has_detail = bool(_DETAIL_KW_RE.search(q))
        has_analysis = bool(_ANALYSIS_KW_RE.search(q))
        code_match = _CODE_TOKEN_RE.search(q)
        if has_detail or has_analysis or code_match is not None:
            target = (
                code_match.group(1)
                if code_match is not None
                else _clean_company_token(q)
            )
            if (
                not target
                and context.get("corp_codes")
                and any(w in q for w in ("이 기업", "해당 기업", "방금 기업"))
            ):
                codes = tuple(context["corp_codes"][:1])
            elif target:
                res = _resolve_question_target(target, self._repository)
                if res.company is None:
                    return _company_clarification(target, res, period)
                codes = (res.company.corp_code,)
            else:
                return _clarification(
                    "대상 기업명 또는 종목코드를 입력해 주세요.", period=period
                )

            intent: Intent = "ANALYZE" if has_analysis else "DETAIL"
            return QueryPlan(
                state="READY",
                intent=intent,
                search_request=None,
                corp_codes=codes,
                period=period,
                needs_analysis=True if intent == "ANALYZE" else has_analysis,
                message="",
            )

        return None

    def _plan_value_lookup(self, question: str, period: Period) -> QueryPlan | None:
        """단일 기업과 지표가 명확한 수치 조회에서 결산 연도를 해석한다."""
        year_terms = _RELATIVE_YEAR_RE.findall(question)
        year_match = _LOOKUP_YEAR_RE.search(question)
        # 여러 연도나 연도와 기수가 함께 나오면 기존 기간 확인 경로에 맡긴다.
        if _PERIOD_RANGE_RE.search(question) or (
            year_terms
            and (
                len(year_terms) != 1
                or year_match is None
                or _COMPANY_TOKEN_PERIOD_RE.search(question)
            )
        ):
            return None
        text = (
            _LOOKUP_YEAR_RE.sub(" ", question)
            if year_match
            else _COMPANY_TOKEN_PERIOD_RE.sub(" ", question)
        )
        stripped = text.strip()
        # 기업명 없는 후속 질문('그럼 부채비율 얼마야?', '이 기업 영업이익률 얼마인가요?' 등)은
        # _plan_followup_metric으로 넘겨야 하므로 직접 수치 조회에서 가로채지 않는다.
        if year_match is None and _FOLLOWUP_METRIC_RE.fullmatch(stripped) is not None:
            return None
        match = _VALUE_LOOKUP_RE.fullmatch(stripped)
        if match is None or (year_match is None and not match["spoken"]):
            return None
        target = _clean_company_token(match["company"])
        resolution = _resolve_question_target(target, self._repository)
        if resolution.company is None:
            return _company_clarification(target, resolution, period)
        label = re.sub(r"\s+", "", match["key"])
        year_term = year_match["year"] if year_match else ""
        offsets = {"올해": 0, "금년": 0, "작년": 1, "재작년": 2}
        requested_year = None
        if year_term in offsets:
            requested_year = _current_calendar_year() - offsets[year_term]
        elif year_term:
            requested_year = int(year_term[:4])
        lookup = ValueLookup(
            _metric_key(label), label, requested_year, year_term in {"올해", "금년"}
        )
        return QueryPlan(
            state="READY",
            intent="DETAIL",
            search_request=None,
            corp_codes=(resolution.company.corp_code,),
            period=lookup.period_in(resolution.company.bsns_year) or period,
            needs_analysis=False,
            message="",
            value_lookup=lookup,
        )

    def _plan_metric_lookup(
        self, target: str, period: Period, *, analyze: bool = False
    ) -> QueryPlan:
        """명시된 기업의 지표 요청을 조회 또는 근거 분석으로 연결한다."""
        resolution = _resolve_question_target(target, self._repository)
        if resolution.company is None:
            return _company_clarification(target, resolution, period)
        return QueryPlan(
            state="READY",
            intent="ANALYZE" if analyze else "DETAIL",
            search_request=None,
            corp_codes=(resolution.company.corp_code,),
            period=period,
            needs_analysis=True,
            message="",
        )

    @staticmethod
    def _format_context_for_llm(context: Context) -> str:
        """LLM 계획기에 전달할 v8.0 문맥 요약(기업·의도·기간·직전 검색 조건)을 생성한다."""
        parts = [
            f"문맥 기업: {context.get('corp_codes', [])}",
            f"직전 의도: {context.get('last_intent')}",
        ]
        if "last_period" in context:
            parts.append(f"직전 기간: {context['last_period']}")
        if "last_search" in context:
            ls = context["last_search"]
            parts.append(
                "직전 검색 조건: "
                f"query={ls['query']!r}, currency={ls['currency']}, fs_div={ls['fs_div']}, "
                f"filters={ls['filters']}, trends={ls['trends']}, sort={ls['sort']}"
            )
        return "\n".join(parts)

    def _plan_by_llm(
        self, q: str, context: Context, deadline: float, budget: RetryBudget
    ) -> tuple[QueryPlan | None, bool]:
        """질문과 v8.0 문맥(기업·의도·기간·검색 조건)을 LLM에 전달해 구조화된 계획을 받는다.

        반환값 `(plan, failed)`:
        - 정상 구조화 응답을 받으면 서버 엄격 검증을 거쳐 `(QueryPlan, False)`를 반환한다.
        - 호출 실패·타임아웃으로 공유 재시도까지 소진하면 `(None, True)`를 반환해 규칙 fallback으로 넘긴다.
        """
        messages = [
            {
                "role": "system",
                "content": (
                    "FinSight AI 질의 계획기. 허용 의도는 SEARCH, DETAIL, COMPARE, ANALYZE, UNSUPPORTED만 사용한다. "
                    "기업명 키워드로 후보 목록을 찾는 질문(예: '삼양이란 이름 붙은 기업 목록', '여기서 SK 관련만 보여줘')은 "
                    "intent='SEARCH', search_request.query='삼양'/'SK', company_queries=[]로 반환한다. "
                    "특정 1개 기업의 수치/상세 조회는 intent='DETAIL', company_queries=[기업명 또는 코드], search_request=null로 반환한다. "
                    "2~5개 기업 비교는 intent='COMPARE', 1~5개 기업 재무 분석은 intent='ANALYZE'다. "
                    "지표 임계값은 퍼센트 숫자를 그대로 쓴다(예: debt ratio under 50% -> key='debt_ratio', op='lt', value='50'). "
                    "under/below는 lt, at most는 lte, over/above는 gt, at least는 gte다. "
                    "후속 질문 규칙: '그중'/'여기서'/'위 리스트에서'는 직전 검색 조건에 AND 추가(그룹·기업명 필터링 시 query 설정), "
                    "'바꿔줘'/'변경해줘'는 해당 지표의 기존 조건만 교체하고 나머지 조건·기간을 유지한다. "
                    "조건이나 기간이 바뀌는 후속 검색은 page=1로 초기화한다. "
                    "독립 질문에는 이전 검색 조건을 자동 적용하지 않는다. "
                    "기간만 단독 지정('그럼 당기는?')하거나 기준이 모호하면 state='NEED_CLARIFICATION'을 반환한다. "
                    "중요(조건 누락 금지): OR 조건, 2기/4기 추세, 매출·영업이익 외 추세, 외화 전체/EUR, 통화·단위 불일치 등 "
                    "해석하거나 지원하지 않는 조건이 하나라도 있으면 그 조건을 빼고 READY로 만들지 말고 "
                    "unparsed_conditions에 해당 조건을 문자열로 담고 state='NEED_CLARIFICATION'으로 반환하라. "
                    "모든 조건을 정확히 반영한 경우에만 unparsed_conditions=[]로 반환한다."
                ),
            },
            {
                "role": "user",
                "content": f"질문: {q}\n{self._format_context_for_llm(context)}",
            },
        ]

        raw_plan: dict[str, Any] | None = None
        while True:
            now = self._clock()
            if now >= deadline:
                return None, True
            call_deadline = min(deadline, now + self._llm_call_timeout)
            try:
                raw_plan = self._llm_client.complete_json(
                    messages, LLM_PLAN_SCHEMA, call_deadline
                )  # type: ignore[union-attr]
                break
            except LLMError as exc:
                logger.warning("router_llm_error error_code=%s", type(exc).__name__)
                if self._clock() < deadline and budget.consume():
                    continue
                return None, True

        state = raw_plan.get("state")
        intent = raw_plan.get("intent", "SEARCH")
        period = raw_plan.get("period", "current")
        if period not in VALID_PERIODS:
            period = "current"
        message = str(raw_plan.get("message", ""))
        unparsed = [
            str(item).strip()
            for item in (raw_plan.get("unparsed_conditions") or [])
            if str(item).strip()
        ]

        if state == "UNSUPPORTED" or intent == "UNSUPPORTED":
            return _unsupported(message or "지원하지 않는 요청입니다."), False
        # 조건 누락 차단: 미해석 조건이 하나라도 있으면 LLM이 READY를 반환해도 재질문으로 차단한다.
        if unparsed:
            return (
                _clarification(
                    message
                    or f"해석하거나 지원하지 않는 조건({', '.join(unparsed[:3])})이 포함되어 있습니다. 조건을 확인해 주세요.",
                    period=period,
                ),
                False,
            )
        if state != "READY":
            return (
                _clarification(
                    message or "요청 조건을 구체적으로 입력해 주세요.", period=period
                ),
                False,
            )

        if intent == "SEARCH":
            request = raw_plan.get("search_request")
            if not isinstance(request, dict):
                return _clarification("검색 조건이 누락되었습니다.", period=period), False
            name = request.get("query")
            if isinstance(name, str) and (name := name.strip()):
                base_query = str((context.get("last_search") or {}).get("query", "")).strip()
                in_question = name.casefold() in q.casefold()
                from_context = bool(base_query) and name.casefold() == base_query.casefold()
                if not (in_question or from_context):
                    return (
                        _clarification(
                            "기업명과 재무 검색 조건을 구분해 입력해 주세요.",
                            period=period,
                        ),
                        False,
                    )
                repo_matches = self._repository.resolve(name)
                resolution = resolve_company_target(name, self._repository)
                if repo_matches:
                    # 단일 약칭/코드 매칭이 아닌 일반 키워드('삼양', 'SK')는 부분 일치 검색어로 그대로 유지한다.
                    if (
                        resolution.company is not None
                        and name.casefold() not in resolution.company.corp_name.casefold()
                    ):
                        request = {**request, "query": resolution.company.corp_code}
                    else:
                        request = {**request, "query": name}
                elif resolution.company is not None:
                    request = {**request, "query": resolution.company.corp_code}
                else:
                    return (
                        _clarification(
                            f"'{name}'에 해당하는 상장기업을 찾지 못했습니다. 기업명과 검색 조건을 확인해 주세요.",
                            period=period,
                        ),
                        False,
                    )

            if (guard_msg := _validate_llm_search_guards(q, context, request)) is not None:
                return _clarification(guard_msg, period=period), False

            # v8.0 후속 검색에서 조건/기간이 바뀌거나 페이지 번호가 없으면 page=1을 강제한다.
            last_search = context.get("last_search")
            if last_search is not None:
                changed = (
                    request.get("query", "") != last_search.get("query", "")
                    or request.get("currency", "KRW") != last_search.get("currency", "KRW")
                    or request.get("fs_div") != last_search.get("fs_div")
                    or request.get("filters", []) != last_search.get("filters", [])
                    or request.get("trends", []) != last_search.get("trends", [])
                    or request.get("sort") != last_search.get("sort")
                    or period != _context_period(context)
                )
                if changed or _EXPLICIT_PAGE_RE.search(q) is None:
                    request = {**request, "page": 1}
            elif _EXPLICIT_PAGE_RE.search(q) is None and request.get("page", 1) != 1:
                request = {**request, "page": 1}

            return (
                QueryPlan(
                    state="READY",
                    intent="SEARCH",
                    search_request=request,
                    corp_codes=(),
                    period=period,
                    needs_analysis=bool(raw_plan.get("needs_analysis", False)),
                    message=message,
                    rank_only=bool(_EXPLICIT_RANK.search(q)),
                ),
                False,
            )

        if _PERIOD_ONLY_FOLLOWUP_RE.fullmatch(q):
            return (
                _clarification(
                    "조회할 지표나 검색 조건을 함께 입력해 주세요.", period=period
                ),
                False,
            )

        queries = raw_plan.get("company_queries") or []
        resolved_codes: list[str] = []
        for item in queries:
            res = resolve_company_target(str(item), self._repository)
            if res.status != "resolved" or res.company is None:
                return _company_clarification(str(item), res, period), False
            resolved_codes.append(res.company.corp_code)

        needs_analysis = bool(raw_plan.get("needs_analysis", intent == "ANALYZE"))
        if intent == "COMPARE" and not re.search(r"[가-힣]", q):
            # 영어 비교의 분석 여부는 모델의 선택과 무관하게 질문의 지표·분석 요청으로 확정한다.
            needs_analysis = bool(
                english_metric_keys(q) or _ENGLISH_ANALYSIS_CUE.search(q)
            )
        return (
            QueryPlan(
                state="READY",
                intent=intent,
                search_request=None,
                corp_codes=tuple(resolved_codes),
                period=period,
                needs_analysis=needs_analysis,
                message=message,
            ),
            False,
        )


def _extract_search_name_query(question: str) -> str | None:
    """'삼양이란 이름 붙은 기업 목록', 'SK 계열사 목록' 등에서 기업명 검색 키워드를 추출한다."""
    for pat in _NAME_KEYWORD_PATTERNS:
        if match := pat.search(question):
            kw = match["kw"].strip(" '\"‘’“”,./?!")
            if (
                kw
                and len(kw) <= 100
                and kw.casefold() not in _QUERY_STOPWORDS
                and _METRIC_RE.fullmatch(kw) is None
            ):
                return kw
    return None


def _validate_llm_search_guards(
    q: str, context: Context, request: dict[str, Any]
) -> str | None:
    """LLM이 만든 SEARCH 계획에서 누락·무시된 미지원 조건이나 빈 조건 검색을 차단한다."""
    has_followup_cue = bool(
        _SEARCH_ADD_CUE_RE.search(q)
        or _SEARCH_REPLACE_CUE_RE.search(q)
        or _SEARCH_REUSE_CUE_RE.search(q)
    )
    if has_followup_cue and context.get("last_search") is None:
        return "이전 검색 조건이 없습니다. 먼저 검색 조건을 입력한 뒤 후속 질문을 해 주세요."
    if _PERIOD_ONLY_FOLLOWUP_RE.fullmatch(q):
        return "조회할 지표나 검색 조건을 함께 입력해 주세요."
    if re.search(r"또는|혹은|이거나", q) or _ENGLISH_OR_SEARCH.search(q):
        return "검색은 동시에 만족하는 조건만 지원합니다. 적용할 조건을 지정해 주세요."
    if _FOREIGN_GROUP_RE.search(q) or re.search(r"\bEUR\b|유로", q, re.IGNORECASE):
        return "검색 통화를 KRW, USD, CNY, JPY 중 하나로 선택해 주세요."
    if request.get("currency", "KRW") != "KRW" and re.search(r"\d\s*(?:억\s*|조\s*)?원", q):
        return "금액 조건의 단위와 조회 통화를 일치시켜 주세요."
    if _RELATIVE_YEAR_RE.search(q):
        return "회계연도를 당기·전기·전전기 중에서 지정해 주세요."
    if any(
        Decimal(match["count"].replace(",", ".")) != 3
        for match in _TREND_WINDOW_RE.finditer(q)
    ):
        return "연속 추세는 전전기부터 당기까지 3기 기준으로 조회합니다."
    if (
        request.get("trends")
        and (window := _PERIOD_RANGE_RE.search(q))
        and window.groups() != ("전전기", "당기")
    ):
        return "연속 추세는 전전기부터 당기까지 3기 기준으로 조회합니다."

    has_condition = bool(
        str(request.get("query", "")).strip()
        or request.get("filters")
        or request.get("trends")
        or request.get("fs_div") is not None
        or request.get("currency", "KRW") != "KRW"
    )
    if not has_condition and not (
        _SORT_CUE_RE.search(q)
        or _EXPLICIT_RANK.search(q)
        or re.search(
            r"원화|\bKRW\b|전체\s*기업|모든\s*기업|전수|\ball\s+companies\b|\bsort\s+by\b|\border\s+by\b",
            q,
            re.IGNORECASE,
        )
    ):
        return "검색할 기업명, 재무 조건 또는 정렬 기준을 구체적으로 입력해 주세요."
    return None


def plan(
    question: str,
    context: Context | None,
    deadline: float,
    *,
    repository: DataRepository,
    llm_client: LLMClient | None = None,
    retry_budget: RetryBudget | None = None,
) -> QueryPlan:
    """대화 문맥이 생략되면 빈 문맥을 만들고 AgentRouter에 계획 생성을 맡긴다."""
    normalized_ctx: Context = (
        context if context is not None else {"corp_codes": [], "last_intent": None}
    )
    router = AgentRouter(repository=repository, llm_client=llm_client)
    return router.plan(question, normalized_ctx, deadline, retry_budget=retry_budget)
