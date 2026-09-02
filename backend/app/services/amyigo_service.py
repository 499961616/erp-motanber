import base64
import hashlib
import re
import threading
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin

import requests
from sqlalchemy.orm import Session

from app.models.system_api_config import SystemApiConfig
from app.services.system_settings_service import BINGTOP_API_URL, get_active_captcha_platform_config


AMYIGO_BASE_URL = "http://amyigo.com/"
AMYIGO_USER_URL = urljoin(AMYIGO_BASE_URL, "user.html")
AMYIGO_CAPTCHA_URL = urljoin(AMYIGO_BASE_URL, "tools/VerifyCodeImage.ashx")
AMYIGO_LOGIN_URL = urljoin(AMYIGO_BASE_URL, "login.html")
AMYIGO_TRACKING_URL = urljoin(AMYIGO_BASE_URL, "Opengjexinfo.html")
AMYIGO_MAX_LOGIN_ATTEMPTS = 3


@dataclass
class AmyigoLookupResult:
    matched: bool
    shipping_no: str | None = None
    estimated_departure: str | None = None
    departure_time: str | None = None
    estimated_arrival: str | None = None
    delivered_time: str | None = None
    tracking_events: list[dict[str, str]] | None = None
    shipping_channel: str | None = None
    freight_fee: float | None = None


@dataclass(frozen=True)
class _OrderListMatch:
    shipping_no: str
    detail_url: str


@dataclass
class _HtmlCell:
    text: str
    hrefs: list[str]


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows: list[list[_HtmlCell]] = []
        self._row: list[_HtmlCell] | None = None
        self._cell_parts: list[str] | None = None
        self._cell_hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        tag = tag.lower()
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell_parts = []
            self._cell_hrefs = []
        elif tag == "a" and self._cell_parts is not None:
            href = dict(attrs).get("href")
            if href:
                self._cell_hrefs.append(href)
        elif tag == "br" and self._cell_parts is not None:
            self._cell_parts.append(" ")

    def handle_data(self, data: str):
        if self._cell_parts is not None:
            self._cell_parts.append(data)

    def handle_endtag(self, tag: str):
        tag = tag.lower()
        if tag in {"td", "th"} and self._row is not None and self._cell_parts is not None:
            self._row.append(
                _HtmlCell(
                    text=_normalize_text("".join(self._cell_parts)),
                    hrefs=list(self._cell_hrefs),
                )
            )
            self._cell_parts = None
            self._cell_hrefs = []
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None


@dataclass
class _CachedSession:
    credential_fingerprint: str
    session: requests.Session


_session_cache: dict[int, _CachedSession] = {}
_session_lock = threading.RLock()


def lookup_amyigo_tracking(
    db: Session,
    config: SystemApiConfig,
    tracking_no: str,
) -> AmyigoLookupResult:
    username = _normalize_text(config.api_key)
    password = _normalize_text(config.api_secret)
    keyword = _normalize_no(tracking_no)
    if not username or not password:
        raise ValueError("鲲运物流账号或密码未配置")
    if not keyword:
        return AmyigoLookupResult(matched=False)

    captcha_config = get_active_captcha_platform_config(db)
    captcha_account = _normalize_text(captcha_config.api_key) if captcha_config else ""
    captcha_password = _normalize_text(captcha_config.api_secret) if captcha_config else ""
    if not captcha_account or not captcha_password:
        raise ValueError("鲲运物流登录需要可用的冰拓打码平台账号")

    with _session_lock:
        session = _get_cached_session(config.id, username, password)
        _ensure_authenticated(
            session,
            username=username,
            password=password,
            captcha_account=captcha_account,
            captcha_password=captcha_password,
        )
        response = _query_order_list(session, keyword)
        html = _response_text(response)
        if _looks_like_login_page(html):
            session = _replace_cached_session(config.id, username, password)
            _login(
                session,
                username=username,
                password=password,
                captcha_account=captcha_account,
                captcha_password=captcha_password,
            )
            response = _query_order_list(session, keyword)
            html = _response_text(response)

        match = _parse_order_list(html)
        if match is None:
            return AmyigoLookupResult(matched=False)

        detail_response = session.get(urljoin(AMYIGO_BASE_URL, match.detail_url), timeout=30)
        detail_response.raise_for_status()
        detail_html = _response_text(detail_response)
        if _looks_like_login_page(detail_html):
            raise RuntimeError("鲲运物流登录状态已失效")
        if not _detail_contains_tracking(detail_html, keyword):
            return AmyigoLookupResult(matched=False)
        shipping_channel, freight_fee = _parse_detail_freight(detail_html)

        tracking_response = session.get(
            AMYIGO_TRACKING_URL,
            params={"knum": match.shipping_no},
            timeout=30,
        )
        tracking_response.raise_for_status()
        tracking_html = _response_text(tracking_response)
        if _looks_like_login_page(tracking_html):
            raise RuntimeError("鲲运物流登录状态已失效")
        events = _parse_tracking_events(tracking_html)

        return AmyigoLookupResult(
            matched=True,
            shipping_no=match.shipping_no,
            departure_time=_find_event_time(events, ("已放行",)),
            estimated_arrival=_find_event_time(events, ("已到达目的港", "到达目的港")),
            delivered_time=_find_event_time(events, ("运单已完成", "已签收", "已到仓")),
            tracking_events=events,
            shipping_channel=shipping_channel,
            freight_fee=freight_fee,
        )


def _new_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "Accept": "text/html,application/xhtml+xml,application/json,*/*",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": AMYIGO_USER_URL,
        }
    )
    return session


def _credential_fingerprint(username: str, password: str) -> str:
    return hashlib.sha256(f"{username}\0{password}".encode("utf-8")).hexdigest()


def _get_cached_session(config_id: int, username: str, password: str) -> requests.Session:
    fingerprint = _credential_fingerprint(username, password)
    cached = _session_cache.get(config_id)
    if cached is None or cached.credential_fingerprint != fingerprint:
        return _replace_cached_session(config_id, username, password)
    return cached.session


def _replace_cached_session(config_id: int, username: str, password: str) -> requests.Session:
    old = _session_cache.pop(config_id, None)
    if old is not None:
        old.session.close()
    session = _new_session()
    _session_cache[config_id] = _CachedSession(
        credential_fingerprint=_credential_fingerprint(username, password),
        session=session,
    )
    return session


def _ensure_authenticated(
    session: requests.Session,
    *,
    username: str,
    password: str,
    captcha_account: str,
    captcha_password: str,
) -> None:
    response = session.get(AMYIGO_USER_URL, timeout=30)
    response.raise_for_status()
    if _is_authenticated_page(_response_text(response)):
        return
    _login(
        session,
        username=username,
        password=password,
        captcha_account=captcha_account,
        captcha_password=captcha_password,
    )


def _login(
    session: requests.Session,
    *,
    username: str,
    password: str,
    captcha_account: str,
    captcha_password: str,
) -> None:
    last_error = "验证码识别或登录失败"
    for _attempt in range(AMYIGO_MAX_LOGIN_ATTEMPTS):
        captcha_response = session.get(AMYIGO_CAPTCHA_URL, timeout=30)
        captcha_response.raise_for_status()
        captcha_text = _recognize_captcha(
            captcha_response.content,
            account=captcha_account,
            password=captcha_password,
        )
        if not captcha_text:
            last_error = "冰拓未返回验证码识别结果"
            continue

        response = session.post(
            AMYIGO_LOGIN_URL,
            data={
                "username": username,
                "password": password,
                "VerifyCode": captcha_text,
                "remember": "1",
                "act": "act_login",
                "back_act": "/user.html",
            },
            timeout=30,
        )
        response.raise_for_status()
        verify_response = session.get(AMYIGO_USER_URL, timeout=30)
        verify_response.raise_for_status()
        if _is_authenticated_page(_response_text(verify_response)):
            return

        last_error = _extract_login_error(_response_text(response)) or last_error
        if any(token in last_error.lower() for token in ("密码", "账号", "用户", "password", "username")):
            break

    raise RuntimeError(f"鲲运物流登录失败: {last_error}")


def _extract_login_error(html: str) -> str:
    match = re.search(r"alert\s*\(\s*['\"]([^'\"]+)", html, re.IGNORECASE)
    return _normalize_text(match.group(1)) if match else ""


def _recognize_captcha(image_bytes: bytes, *, account: str, password: str) -> str:
    response = requests.post(
        BINGTOP_API_URL,
        data={
            "username": account,
            "password": password,
            "captchaData": base64.b64encode(image_bytes).decode("utf-8"),
            "captchaType": 1001,
        },
        timeout=60,
    )
    response.raise_for_status()
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError("冰拓打码平台返回的响应无法解析为 JSON") from exc
    if data.get("code") not in (0, "0"):
        message = _normalize_text(data.get("message") or data.get("msg"))
        raise RuntimeError(f"冰拓验证码识别失败: {message or data.get('code')}")
    recognition = (data.get("data") or {}).get("recognition")
    return _normalize_text(recognition)


def _query_order_list(session: requests.Session, tracking_no: str) -> requests.Response:
    response = session.post(
        AMYIGO_USER_URL,
        data={
            "status": "-1",
            "strorderid": "",
            "orderexpressno": "",
            "keyword": tracking_no,
            "postway": "0",
            "strordertime": "",
            "customername": "",
            "usercno": "",
            "submit": "查询",
            "act": "order_list",
        },
        timeout=30,
    )
    response.raise_for_status()
    return response


def _parse_order_list(html: str) -> _OrderListMatch | None:
    rows = _parse_rows(html)
    for index, row in enumerate(rows):
        headers = [cell.text for cell in row]
        if "物流单号" not in headers or "操作" not in headers:
            continue
        shipping_index = headers.index("物流单号")
        for candidate in rows[index + 1:]:
            if len(candidate) <= shipping_index:
                continue
            detail_url = next(
                (
                    href
                    for cell in candidate
                    for href in cell.hrefs
                    if "act=order_detail" in href
                ),
                "",
            )
            shipping_no = _normalize_no(candidate[shipping_index].text)
            if detail_url and shipping_no:
                return _OrderListMatch(shipping_no=shipping_no, detail_url=detail_url)
        return None
    return None


def _detail_contains_tracking(html: str, tracking_no: str) -> bool:
    expected = _normalize_no(tracking_no)
    return any(
        _normalize_no(cell.text) == expected
        for row in _parse_rows(html)
        for cell in row
    )


def _parse_detail_freight(html: str) -> tuple[str | None, float | None]:
    channel = None
    total = None
    for row in _parse_rows(html):
        if len(row) < 2:
            continue
        label = _normalize_no(row[0].text).rstrip(":：")
        if label == "渠道":
            channel = row[1].text
        elif label == "总计":
            amount = row[-1].text.replace(",", "")
            if re.fullmatch(r"\d+(?:\.\d{1,2})?", amount):
                total = float(amount)
    if not channel or not any(token in channel for token in ("海运", "空运")):
        return channel, None
    return channel, total


def _parse_tracking_events(html: str) -> list[dict[str, str]]:
    events = []
    for row in _parse_rows(html):
        if len(row) < 4 or not re.match(r"^20\d{2}[/.-]\d{1,2}[/.-]\d{1,2}\s+\d{1,2}:\d{2}:\d{2}$", row[0].text):
            continue
        events.append(
            {
                "time": row[0].text,
                "status": row[-2].text,
                "location": row[-1].text,
            }
        )
    return events


def _find_event_time(events: list[dict[str, str]], status_tokens: tuple[str, ...]) -> str | None:
    return next(
        (event["time"] for event in events if any(token in event["status"] for token in status_tokens)),
        None,
    )


def _parse_rows(html: str) -> list[list[_HtmlCell]]:
    parser = _TableParser()
    parser.feed(html)
    parser.close()
    return parser.rows


def _response_text(response: requests.Response) -> str:
    if not response.encoding or response.encoding.lower() in {"iso-8859-1", "ascii"}:
        response.encoding = response.apparent_encoding or "utf-8"
    return response.text


def _is_authenticated_page(html: str) -> bool:
    return "用户中心" in html and "退出" in html and "act=order_list" in html


def _looks_like_login_page(html: str) -> bool:
    lowered = html.lower()
    return "verifycode" in lowered or ('name="password"' in lowered and "用户中心" not in html)


def _normalize_text(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _normalize_no(value) -> str:
    return re.sub(r"\s+", "", str(value or "")).strip()
