"""HTTP JSON 구조 검증 후 실행하는 공통 의미 검증.

런타임에 docs/contracts/api_contract.json을 직접 읽지 않도록 상수를 코드 내부에 정의한다.
"""
from collections.abc import Mapping
from typing import Any

ACCOUNT_KEYS: tuple[str, ...] = (
    "assets",
    "liabilities",
    "equity",
    "current_assets",
    "current_liabilities",
    "revenue",
    "operating_income",
    "net_income",
    "operating_cash_flow",
)
METRIC_KEYS: tuple[str, ...] = (
    "operating_margin",
    "net_margin",
    "debt_ratio",
    "current_ratio",
    "revenue_growth",
    "roe",
)
ALL_KEYS: tuple[str, ...] = ACCOUNT_KEYS + METRIC_KEYS
PERIODS: tuple[str, ...] = ("two_back", "previous", "current")
UNIT_WARNING: str = "UNIT_SCALE_UNVERIFIED"
CONTEXT_SEARCH_KEYS: tuple[str, ...] = (
    "query",
    "currency",
    "fs_div",
    "filters",
    "trends",
    "sort",
)

A: list[str] = list(ACCOUNT_KEYS)
M: list[str] = list(METRIC_KEYS)
K: list[str] = list(ALL_KEYS)
P: list[str] = list(PERIODS)


def require(ok: bool, reason: str) -> None:
    """조건이 거짓이면 ValueError를 발생시킨다."""
    if not ok:
        raise ValueError(reason)


def require_unit_warning(r: Mapping[str, Any]) -> None:
    """단위 규모 미검증 경고가 포함되었는지 확인한다."""
    require(UNIT_WARNING in r["warnings"], "unit scale warning missing")


def check_semantics(model: str, r: Mapping[str, Any]) -> None:
    """구조 검증이 성공한 객체만 입력. 실패 시 ValueError, 성공 시 None."""
    if model in ("SearchRequest", "AppliedSearch", "ContextSearch"):
        trends = r.get("trends", [])
        require(len({x["key"] for x in trends}) == len(trends), "duplicate trend key")
    elif model == "Series":
        require([v["period"] for v in r["points"]] == P, "series period order")
        require(all(v["key"] == r["key"] for v in r["points"]), "series key")
    elif model == "DetailResult":
        require_unit_warning(r)
        for field, keys in [("accounts", A), ("metrics", M)]:
            require(
                [(v["key"], v["period"]) for v in r[field]] == [(k, p) for k in keys for p in P],
                field + " order/coverage",
            )
        vals = {(v["key"], v["period"]): v for v in r["accounts"] + r["metrics"]}
        require([s["key"] for s in r["series"]] == K, "detail series coverage")
        for s in r["series"]:
            check_semantics("Series", s)
            require(
                s["corp_code"] == r["company"]["corp_code"]
                and s["points"] == [vals[s["key"], p] for p in P],
                "detail series mismatch",
            )
        require(
            all(v["unit"] == r["company"]["currency"] for v in r["accounts"])
            and all(v["unit"] == "%" for v in r["metrics"]),
            "detail unit",
        )
    elif model == "SearchResult":
        require_unit_warning(r)
        a = r["applied"]
        check_semantics("AppliedSearch", a)
        require((r["page"], r["page_size"]) == (a["page"], a["page_size"]), "pagination applied")
        require(
            0 <= r["total"] <= r["universe_count"]
            and 0 <= r["excluded_missing"] <= r["universe_count"] - r["total"],
            "search counts",
        )
        require(
            len(r["rows"]) == max(0, min(r["page_size"], r["total"] - (r["page"] - 1) * r["page_size"])),
            "page size",
        )
        require(
            len({row["company"]["corp_code"] for row in r["rows"]}) == len(r["rows"]),
            "duplicate company",
        )
        require({avg["key"] for avg in r["averages"]} == set(M), "average keys")
        for avg in r["averages"]:
            require(
                0 <= avg["count"] <= r["total"]
                and (avg["value"] is None) == (avg["count"] == 0),
                "average count",
            )
        if "medians" in r:
            # medians는 하위 호환을 위해 키 생략을 허용하지만, 존재하면 null 불가 및 6개 지표·표본 정합성을 강제한다.
            medians = r["medians"]
            require(isinstance(medians, list) and len(medians) == len(M), "median list")
            require({med["key"] for med in medians} == set(M), "median keys")
            for med in medians:
                require(
                    0 <= med["count"] <= r["total"]
                    and (med["value"] is None) == (med["count"] == 0),
                    "median count",
                )
        for row in r["rows"]:
            require(
                row["company"]["currency"] == a["currency"]
                and (a["fs_div"] is None or row["company"]["fs_div"] == a["fs_div"]),
                "search basis",
            )
            require(
                {(v["key"], v["period"]) for v in row["values"]} == {(k, a["period"]) for k in K},
                "search slots",
            )
            vals = {v["key"]: v for v in row["values"]}
            require(
                all(
                    v["unit"] == ("%" if k in M else row["company"]["currency"])
                    for k, v in vals.items()
                ),
                "search units",
            )
            require(
                {s["key"] for s in row["series"]} == {"revenue", "operating_income"},
                "search series keys",
            )
            for s in row["series"]:
                check_semantics("Series", s)
                require(
                    all(v["unit"] == row["company"]["currency"] for v in s["points"]),
                    "search series units",
                )
                require(
                    s["corp_code"] == row["company"]["corp_code"]
                    and next(v for v in s["points"] if v["period"] == a["period"]) == vals[s["key"]],
                    "search series mismatch",
                )
    elif model == "CompareResult":
        require_unit_warning(r)
        cs = r["companies"]
        base = cs[0]["company"]
        codes = [d["company"]["corp_code"] for d in cs]
        require(len(set(codes)) == len(codes), "duplicate compare company")
        for d in cs:
            check_semantics("DetailResult", d)
            require(
                all(d["company"][f] == base[f] for f in ("currency", "fs_div", "bsns_year", "reprt_code")),
                "compare basis",
            )
        ds = r["differences"]
        require(len(ds) == (len(cs) - 1) * len(K), "difference count")
        require(
            {(x["target_corp_code"], x["key"]) for x in ds}
            == {(code, k) for code in codes[1:] for k in K},
            "difference coverage",
        )
        lookup = {
            (d["company"]["corp_code"], v["key"]): v
            for d in cs
            for v in d["accounts"] + d["metrics"]
            if v["period"] == r["period"]
        }
        for x in ds:
            require(
                x["base_corp_code"] == codes[0]
                and x["period"] == r["period"]
                and x["unit"] == ("pp" if x["key"] in M else base["currency"]),
                "difference identity/unit",
            )
            a, b = lookup[codes[0], x["key"]], lookup[x["target_corp_code"], x["key"]]
            require(
                (x["delta"] is None) == (a["value"] is None or b["value"] is None),
                "difference null",
            )
    elif model == "AnalysisResult":
        if r["mode"] != "unavailable":
            require_unit_warning(r)
        require(r["mode"] != "unavailable" or r["sections"] == [], "unavailable sections")
    elif model == "AgentResponse":
        # v8.0 후속 질문 문맥 일관성 검증:
        # OK/PARTIAL에서는 실제 실행된 결과의 기간·검색 조건과 응답 context가 일치해야 하며,
        # 비-SEARCH 응답에는 직전 검색 조건(last_search)이 남아 있으면 안 된다.
        ctx = r["context"]
        if r["status"] in ("OK", "PARTIAL"):
            if r["search"] is not None:
                applied = r["search"]["applied"]
                if "last_period" in ctx:
                    require(ctx["last_period"] == applied["period"], "context search period")
                if "last_search" in ctx:
                    require(
                        ctx["last_search"] == {k: applied[k] for k in CONTEXT_SEARCH_KEYS},
                        "context applied search",
                    )
            else:
                # 비-SEARCH 응답에 이전 검색 조건이 남으면 후속 질문이 잘못된 검색을 이어받는다.
                require("last_search" not in ctx, "context stale search")
                for key in ("comparison", "analysis"):
                    if r[key] is not None and "last_period" in ctx:
                        require(ctx["last_period"] == r[key]["period"], "context period mismatch")
        panels = {
            "search": "SearchResult",
            "detail": "DetailResult",
            "comparison": "CompareResult",
            "analysis": "AnalysisResult",
        }
        present = {k for k in panels if r[k] is not None}
        if r["status"] in ("NEED_CLARIFICATION", "UNSUPPORTED"):
            require(
                not present and (r["intent"] == "UNSUPPORTED") == (r["status"] == "UNSUPPORTED"),
                "agent empty panels",
            )
            return
        primary = {
            "SEARCH": "search",
            "DETAIL": "detail",
            "COMPARE": "comparison",
            "ANALYZE": "analysis",
        }.get(r["intent"])
        require(primary in present, "agent primary panel")
        require(
            present
            <= ({"analysis", "detail", "comparison"} if primary == "analysis" else {primary, "analysis"}),
            "agent allowed panels",
        )
        require(not {"detail", "comparison"} <= present, "agent secondary panels")
        for k in present:
            check_semantics(panels[k], r[k])
        if present & {"search", "detail", "comparison"} or (
            r["analysis"] is not None and r["analysis"]["mode"] != "unavailable"
        ):
            require_unit_warning(r)
        if r["analysis"] is not None:
            codes = r["analysis"]["corp_codes"]
            if r["detail"] is not None:
                require(codes == [r["detail"]["company"]["corp_code"]], "analysis detail target")
            if r["comparison"] is not None:
                require(
                    codes == [d["company"]["corp_code"] for d in r["comparison"]["companies"]]
                    and r["analysis"]["period"] == r["comparison"]["period"],
                    "analysis compare target",
                )
            if r["search"] is not None:
                require(
                    set(codes) <= {row["company"]["corp_code"] for row in r["search"]["rows"][:5]}
                    and r["analysis"]["period"] == r["search"]["applied"]["period"],
                    "search analysis target",
                )
