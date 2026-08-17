from dataclasses import dataclass

import requests

from app.models.system_api_config import SystemApiConfig


BAOHAN_BASE_URL = "https://v2.baohanscm.com"
BAOHAN_ORIGIN = "https://baohanscm.com"
BAOHAN_REFERER = "https://baohanscm.com/"


@dataclass
class BaohanLookupResult:
    matched: bool
    shipping_no: str | None = None
    estimated_departure: str | None = None
    departure_time: str | None = None
    estimated_arrival: str | None = None
    delivered_time: str | None = None


def lookup_baohan_tracking(config: SystemApiConfig, order_main_no: str) -> BaohanLookupResult:
    username = _normalize_text(config.api_key)
    password = _normalize_text(config.api_secret)
    keyword = _normalize_text(order_main_no)
    if not username or not password:
        raise ValueError("Baohan credentials are not configured")
    if not keyword:
        return BaohanLookupResult(matched=False)

    with requests.Session() as session:
        token = _login(session, username, password)
        detail = _get_order_detail(session, token, username, password, keyword)
    if not detail:
        return BaohanLookupResult(matched=False)

    logistics_items = detail.get("logisticsInfoList") or []
    return BaohanLookupResult(
        matched=True,
        shipping_no=_normalize_text(detail.get("orderMainNo")) or keyword,
        departure_time=_find_logistics_time(logistics_items, ("\u8fd0\u8f93\u4e2d",)),
        estimated_arrival=None,
        delivered_time=_find_logistics_time(logistics_items, ("\u5df2\u5230\u4ed3",)),
    )


def _base_headers() -> dict[str, str]:
    return {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,zh-TW;q=0.8",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/150.0.0.0 Safari/537.36"
        ),
        "Origin": BAOHAN_ORIGIN,
        "Referer": BAOHAN_REFERER,
        "X-Baohan-Mode": "website",
    }


def _auth_headers(token: str, username: str, password: str) -> dict[str, str]:
    return {
        **_base_headers(),
        "X-Baohan-Token": token,
        "Cookie": f"account={username}; pwd={password}",
    }


def _login(session: requests.Session, username: str, password: str) -> str:
    response = session.post(
        f"{BAOHAN_BASE_URL}/v1/auth/user/login",
        headers={
            **_base_headers(),
            "Content-Type": "application/json",
            "Cookie": f"account={username}; pwd={password}",
        },
        json={"type": "account", "account": username, "password": password},
        timeout=20,
    )
    data = response.json()
    if data.get("errorCode") != 0:
        raise RuntimeError(f"Baohan login failed: {data.get('errorMessage')}")
    token = ((data.get("data") or {}).get("accessToken") or "").strip()
    if not token:
        raise RuntimeError("Baohan login failed: access token is empty")
    return token


def _get_order_detail(
    session: requests.Session,
    token: str,
    username: str,
    password: str,
    order_main_no: str,
) -> dict | None:
    response = session.get(
        f"{BAOHAN_BASE_URL}/v1/website/orderMain/details/{order_main_no}",
        headers=_auth_headers(token, username, password),
        timeout=20,
    )
    data = response.json()
    if data.get("errorCode") != 0:
        raise RuntimeError(f"Baohan order detail query failed: {data.get('errorMessage')}")
    detail = data.get("data")
    return detail if isinstance(detail, dict) else None


def _find_logistics_time(items: list[dict], names: tuple[str, ...]) -> str | None:
    for name in names:
        matches = [
            _normalize_text(item.get("logisticsTime"))
            for item in items
            if _normalize_text(item.get("logisticsName")) == name
        ]
        if matches:
            return matches[-1]
    return None


def _normalize_text(value: str | None) -> str:
    return str(value or "").strip()
