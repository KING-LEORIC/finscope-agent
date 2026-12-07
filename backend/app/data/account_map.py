"""표준 재무 계정의 정확한 ID 및 재무제표 매핑 (DATA_SPEC 7절)."""

# 내부 계정 키 -> (허용 재무제표, 표준 account_id)
ACCOUNT_MAP = {
    "assets": (("BS",), "ifrs-full_Assets"),
    "liabilities": (("BS",), "ifrs-full_Liabilities"),
    "equity": (("BS",), "ifrs-full_Equity"),
    "current_assets": (("BS",), "ifrs-full_CurrentAssets"),
    "current_liabilities": (("BS",), "ifrs-full_CurrentLiabilities"),
    "revenue": (("IS", "CIS"), "ifrs-full_Revenue"),
    "operating_income": (("IS", "CIS"), "dart_OperatingIncomeLoss"),
    "net_income": (("IS", "CIS"), "ifrs-full_ProfitLoss"),
    "operating_cash_flow": (("CF",), "ifrs-full_CashFlowsFromUsedInOperatingActivities"),
}

# Repository에서 원본 행을 정확히 매칭하기 위한 역방향 allowlist.
ACCOUNT_LOOKUP = {
    (sj_div, account_id): key
    for key, (statements, account_id) in ACCOUNT_MAP.items()
    for sj_div in statements
}


def match_account(sj_div: str, account_id: str, account_detail: str) -> str | None:
    """허용된 표준 계정의 내부 키를 반환한다. 그 외에는 None."""
    if account_detail != "-":
        return None
    return ACCOUNT_LOOKUP.get((sj_div, account_id))
