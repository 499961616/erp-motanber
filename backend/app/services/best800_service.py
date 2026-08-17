import asyncio
import base64
import json
import random
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import requests
from playwright.async_api import BrowserContext, Page, TimeoutError as PlaywrightTimeoutError, async_playwright
from sqlalchemy.orm import Session

from app.models.system_api_config import SystemApiConfig
from app.services.system_settings_service import get_active_captcha_platform_config


BEST800_LOGIN_URL = "https://kj.800best.com/member/login?logout=true"
BEST800_CARGO_URL = "https://kj.800best.com/member/console/cargo/list"
BEST800_WAYBILL_URL = "https://kj.800best.com/member/console/lclWaybillList"
BEST800_AUTH_STATE_DIR = Path(tempfile.gettempdir()) / "logistics-system"
BEST800_MAX_LOGIN_RETRY = 5


@dataclass
class Best800LookupResult:
    matched: bool
    shipping_no: str | None = None
    estimated_departure: str | None = None
    departure_time: str | None = None
    estimated_arrival: str | None = None
    delivered_time: str | None = None


def lookup_best800_tracking(
    db: Session,
    config: SystemApiConfig,
    tracking_no: str,
) -> Best800LookupResult:
    captcha_config = get_active_captcha_platform_config(db)
    captcha_account = _normalize_text(captcha_config.api_key) if captcha_config else ""
    captcha_password = _normalize_text(captcha_config.api_secret) if captcha_config else ""
    return asyncio.run(
        _lookup_best800_tracking(
            config=config,
            tracking_no=tracking_no,
            captcha_account=captcha_account,
            captcha_password=captcha_password,
        )
    )


def _build_auth_state_path(config: SystemApiConfig) -> Path:
    BEST800_AUTH_STATE_DIR.mkdir(parents=True, exist_ok=True)
    return BEST800_AUTH_STATE_DIR / f"best800-auth-{config.id}.json"


def _normalize_text(value: str | None) -> str:
    return str(value or "").strip()


def _normalize_no(value: str | None) -> str:
    return re.sub(r"\s+", "", _normalize_text(value))


def _is_execution_context_destroyed(exc: Exception) -> bool:
    return "Execution context was destroyed" in str(exc)


async def _safe_locator_count(locator) -> int:
    try:
        return await locator.count()
    except Exception:
        return 0


async def _safe_locator_visible(locator) -> bool:
    try:
        return await locator.is_visible()
    except Exception:
        return False


async def _lookup_best800_tracking(
    *,
    config: SystemApiConfig,
    tracking_no: str,
    captcha_account: str,
    captcha_password: str,
) -> Best800LookupResult:
    username = _normalize_text(config.api_key)
    password = _normalize_text(config.api_secret)
    keyword = _normalize_text(tracking_no)
    if not username or not password:
        raise ValueError("800Best credentials are not configured")
    if not keyword:
        return Best800LookupResult(matched=False)

    auth_state_path = _build_auth_state_path(config)
    browser_args = ["--disable-blink-features=AutomationControlled", "--no-sandbox"]

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True, args=browser_args)
        try:
            context = await _create_context(browser=browser, auth_state_path=auth_state_path)
            page = await context.new_page()
            modal_task = asyncio.create_task(_auto_close_modal_loop(page))
            await _ensure_best800_session(
                page=page,
                context=context,
                username=username,
                password=password,
                auth_state_path=auth_state_path,
                captcha_account=captcha_account,
                captcha_password=captcha_password,
            )

            shipping_no = await _search_shipping_no(page, keyword)
            if not shipping_no:
                return Best800LookupResult(matched=False)

            trace_info = await _fetch_trace_info(page, shipping_no)
            return Best800LookupResult(
                matched=True,
                shipping_no=shipping_no,
                estimated_departure=None,
                departure_time=_normalize_text(trace_info.get("departure_time")) or None,
                estimated_arrival=_normalize_text(trace_info.get("arrival_time")) or None,
                delivered_time=_normalize_text(trace_info.get("signed_time")) or None,
            )
        finally:
            if "modal_task" in locals():
                modal_task.cancel()
            await browser.close()


async def _create_context(*, browser, auth_state_path: Path) -> BrowserContext:
    context_kwargs = {
        "viewport": {"width": 1440, "height": 900},
        "user_agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
    }
    if auth_state_path.exists():
        context_kwargs["storage_state"] = str(auth_state_path)
    return await browser.new_context(**context_kwargs)


async def _ensure_best800_session(
    *,
    page: Page,
    context: BrowserContext,
    username: str,
    password: str,
    auth_state_path: Path,
    captcha_account: str,
    captcha_password: str,
) -> None:
    await page.goto(BEST800_CARGO_URL, wait_until="domcontentloaded")
    await _wait_for_loading(page)
    await page.wait_for_timeout(2000)
    if await _cargo_session_ready(page, timeout_ms=5000):
        await page.wait_for_timeout(3000)
        if await _cargo_session_ready(page, timeout_ms=3000):
            return

    if auth_state_path.exists():
        auth_state_path.unlink(missing_ok=True)

    for attempt in range(BEST800_MAX_LOGIN_RETRY):
        await _perform_login_verbose(
            page=page,
            context=context,
            username=username,
            password=password,
            auth_state_path=auth_state_path,
            captcha_account=captcha_account,
            captcha_password=captcha_password,
        )
        await page.wait_for_timeout(3000)
        await page.goto(BEST800_CARGO_URL, wait_until="domcontentloaded")
        await _wait_for_loading(page)
        await page.wait_for_timeout(1500)
        if await _cargo_session_ready(page, timeout_ms=8000):
            await page.wait_for_timeout(5000)
            if await _cargo_session_ready(page, timeout_ms=4000):
                await context.storage_state(path=str(auth_state_path))
                return
        if auth_state_path.exists():
            auth_state_path.unlink(missing_ok=True)
        if attempt < BEST800_MAX_LOGIN_RETRY - 1:
            await page.wait_for_timeout(1200)
    debug_info = await _collect_page_debug_info(page, "best800_login_session_failed.png")
    raise RuntimeError(f"800Best login did not create a usable cargo session: {debug_info}")


async def _needs_login(page: Page) -> bool:
    for _ in range(3):
        try:
            if "login" in page.url.lower():
                return True
            login_inputs = page.locator("input[type='password'], input[name='username'], input[name='mobile']")
            if await _safe_locator_count(login_inputs) == 0:
                return False
            await login_inputs.first.wait_for(state="visible", timeout=1200)
            return True
        except Exception as exc:
            if _is_execution_context_destroyed(exc):
                await page.wait_for_timeout(150)
                continue
            try:
                return "login" in page.url.lower()
            except Exception:
                return False
    try:
        return "login" in page.url.lower()
    except Exception:
        return False


def _is_logged_out_feedback(message: str) -> bool:
    text = _normalize_text(message)
    return any(
        token in text
        for token in (
            "您还未登录",
            "请登录之后操作",
            "未登录",
            "not logged",
            "login required",
        )
    )


async def _cargo_session_ready(page: Page, timeout_ms: int = 6000) -> bool:
    end_time = asyncio.get_running_loop().time() + timeout_ms / 1000
    stable_count = 0
    while asyncio.get_running_loop().time() < end_time:
        try:
            if await _needs_login(page):
                stable_count = 0
            else:
                feedback = await _read_login_feedback_verbose(page)
                if _is_logged_out_feedback(feedback):
                    stable_count = 0
                elif await _inventory_page_ready(page):
                    stable_count += 1
                    if stable_count >= 3:
                        return True
                else:
                    stable_count = 0
        except Exception:
            stable_count = 0
        await page.wait_for_timeout(800)
    return False


async def _wait_for_login_session_ready(page: Page, timeout_ms: int = 5000) -> bool:
    end_time = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < end_time:
        try:
            if not await _needs_login(page):
                return True
        except Exception:
            pass
        await asyncio.sleep(0.08)
    return False


async def _perform_login(
    *,
    page: Page,
    context: BrowserContext,
    username: str,
    password: str,
    auth_state_path: Path,
    captcha_account: str,
    captcha_password: str,
) -> None:
    for _ in range(BEST800_MAX_LOGIN_RETRY):
        await page.goto(BEST800_LOGIN_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        await page.wait_for_selector(
            "input[type='text'], input[type='tel'], input[name*='user'], input[placeholder*='账号'], input[placeholder*='手机']",
            timeout=15000,
        )
        await _fill_first_visible(
            page,
            [
                "input[placeholder*='手机']",
                "input[placeholder*='账号']",
                "input[placeholder*='用户名']",
                "input[name='username']",
                "input[name='mobile']",
                "input[type='tel']",
                "input[type='text']",
            ],
            username,
        )
        await _fill_first_visible(page, ["input[type='password']", "input[placeholder*='密码']"], password)
        await _click_first_visible(
            page,
            [
                "button:has-text('登录')",
                "button[type='submit']",
                "input[type='submit']",
                ".login-btn",
                ".btn-login",
                "a:has-text('登录')",
            ],
        )

        outcome = await _wait_login_outcome(page)
        if outcome == "success":
            await context.storage_state(path=str(auth_state_path))
            return
        if outcome != "slider":
            continue

        if not captcha_account or not captcha_password:
            raise RuntimeError("800Best 登录需要可用的冰拓打码平台账号")

        slider_ok = await _solve_slider(page, captcha_account=captcha_account, captcha_password=captcha_password)
        if not slider_ok:
            continue

        outcome = await _wait_login_outcome(page)
        if outcome == "success":
            await context.storage_state(path=str(auth_state_path))
            return

    raise RuntimeError("800Best login failed")


async def _fill_first_visible(page: Page, selectors: list[str], value: str) -> None:
    for selector in selectors:
        locator = page.locator(selector).first
        if await _safe_locator_count(locator) == 0:
            continue
        try:
            if await locator.is_visible():
                await locator.click()
                await locator.fill(value)
                return
        except Exception:
            continue
    raise RuntimeError("800Best login input not found")


async def _click_first_visible(page: Page, selectors: list[str]) -> None:
    for selector in selectors:
        locator = page.locator(selector).first
        if await _safe_locator_count(locator) == 0:
            continue
        try:
            if await locator.is_visible():
                await locator.click()
                return
        except Exception:
            continue
    raise RuntimeError("800Best login button not found")


async def _wait_login_outcome(page: Page, timeout_ms: int = 12000) -> str:
    end_time = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < end_time:
        try:
            slider = page.locator(".bestcaptcha-body").first
            if await _safe_locator_count(slider) > 0 and await slider.is_visible():
                return "slider"
        except Exception:
            pass
        if "login" not in page.url.lower():
            return "success"
        await asyncio.sleep(0.08)
    return "timeout"


async def _perform_login_detailed(
    *,
    page: Page,
    context: BrowserContext,
    username: str,
    password: str,
    auth_state_path: Path,
    captcha_account: str,
    captcha_password: str,
) -> None:
    last_error = ""
    for _ in range(BEST800_MAX_LOGIN_RETRY):
        await page.goto(BEST800_LOGIN_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        try:
            await page.wait_for_selector(
                "input[type='text'], input[type='tel'], input[name*='user'], input[placeholder*='璐﹀彿'], input[placeholder*='鎵嬫満']",
                timeout=15000,
            )
            await _fill_first_visible(
                page,
                [
                    "input[placeholder*='鎵嬫満']",
                    "input[placeholder*='璐﹀彿']",
                    "input[placeholder*='鐢ㄦ埛鍚?]",
                    "input[name='username']",
                    "input[name='mobile']",
                    "input[type='tel']",
                    "input[type='text']",
                ],
                username,
            )
            await _fill_first_visible(page, ["input[type='password']", "input[placeholder*='瀵嗙爜']"], password)
            await _click_first_visible(
                page,
                [
                    "button:has-text('鐧诲綍')",
                    "button[type='submit']",
                    "input[type='submit']",
                    ".login-btn",
                    ".btn-login",
                    "a:has-text('鐧诲綍')",
                ],
            )
        except PlaywrightTimeoutError as exc:
            raise RuntimeError("800Best login page changed: login form did not finish loading") from exc
        except RuntimeError as exc:
            raise RuntimeError(f"800Best login page changed: {exc}") from exc

        outcome, message = await _wait_login_outcome_detailed(page)
        if outcome == "success":
            await context.storage_state(path=str(auth_state_path))
            return
        if outcome == "credential_error":
            raise RuntimeError(f"800Best username/password invalid: {message or 'login rejected by server'}")
        if outcome == "captcha_error":
            last_error = message or "captcha validation failed before slider challenge"
            continue
        if outcome != "slider":
            last_error = message or "login timed out after submit"
            continue

        if not captcha_account or not captcha_password:
            raise RuntimeError("800Best login requires active captcha platform credentials")

        slider_ok, slider_error = await _solve_slider_verbose(
            page,
            captcha_account=captcha_account,
            captcha_password=captcha_password,
        )
        if not slider_ok:
            last_error = slider_error or "slider captcha solve failed"
            continue

        outcome, message = await _wait_login_outcome_detailed(page)
        if outcome == "success":
            await context.storage_state(path=str(auth_state_path))
            return
        if outcome == "credential_error":
            raise RuntimeError(f"800Best username/password invalid: {message or 'login rejected by server'}")
        if outcome == "captcha_error":
            last_error = message or "captcha validation failed after slider challenge"
            continue
        last_error = message or "login did not complete after slider challenge"

    raise RuntimeError(f"800Best login failed: {last_error or 'login timed out or page did not leave login screen'}")


async def _read_login_feedback(page: Page) -> str:
    selectors = [
        ".el-message__content",
        "p.el-message__content",
        ".ant-message-notice-content",
        ".ant-notification-notice-message",
        ".bestcaptcha-error-message",
        ".ant-form-item-explain-error",
        ".error",
    ]
    for selector in selectors:
        locator = page.locator(selector)
        try:
            count = await _safe_locator_count(locator)
        except Exception:
            continue
        for index in range(count):
            try:
                text = _normalize_text(await locator.nth(index).inner_text(timeout=300))
            except Exception:
                continue
            if text:
                return text
    return ""


def _classify_login_feedback(message: str) -> str | None:
    text = _normalize_text(message).lower()
    if not text:
        return None
    if any(token in text for token in ("验证码", "captcha", "图形码", "滑块", "校验")):
        return "captcha_error"
    if any(token in text for token in ("账号", "密码", "用户名", "登录失败", "invalid", "incorrect", "wrong password")):
        return "credential_error"
    return None


async def _wait_login_outcome_detailed(page: Page, timeout_ms: int = 12000) -> tuple[str, str]:
    end_time = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < end_time:
        message = await _read_login_feedback(page)
        feedback_type = _classify_login_feedback(message)
        if feedback_type:
            return feedback_type, message
        try:
            slider = page.locator(".bestcaptcha-body").first
            if await _safe_locator_count(slider) > 0 and await slider.is_visible():
                return "slider", message
        except Exception:
            pass
        if "login" not in page.url.lower():
            return "success", message
        await asyncio.sleep(0.08)
    return "timeout", await _read_login_feedback(page)


async def _perform_login_verbose(
    *,
    page: Page,
    context: BrowserContext,
    username: str,
    password: str,
    auth_state_path: Path,
    captcha_account: str,
    captcha_password: str,
) -> None:
    last_error = ""
    for _ in range(BEST800_MAX_LOGIN_RETRY):
        await page.goto(BEST800_LOGIN_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        try:
            await page.wait_for_selector(
                "input[type='text'], input[type='tel'], input[name*='user'], input[name='username'], input[name='mobile']",
                timeout=15000,
            )
            await _fill_first_visible(
                page,
                [
                    "input[name='username']",
                    "input[name='mobile']",
                    "input[type='tel']",
                    "input[type='text']",
                ],
                username,
            )
            await _fill_first_visible(page, ["input[type='password']", "input[name='password']"], password)
            await _click_first_visible(
                page,
                [
                    "button[type='submit']",
                    "input[type='submit']",
                    ".login-btn",
                    ".btn-login",
                    "button",
                    "a[role='button']",
                ],
            )
        except PlaywrightTimeoutError as exc:
            raise RuntimeError("800Best login page changed: login form did not finish loading") from exc
        except RuntimeError as exc:
            raise RuntimeError(f"800Best login page changed: {exc}") from exc

        outcome, message = await _wait_login_outcome_verbose(page)
        if outcome == "success":
            await context.storage_state(path=str(auth_state_path))
            return
        if outcome == "credential_error":
            raise RuntimeError(f"800Best username/password invalid: {message or 'login rejected by server'}")
        if outcome == "captcha_error":
            last_error = message or "captcha validation failed before slider challenge"
            continue
        if outcome != "slider":
            last_error = message or "login timed out after submit"
            continue

        if not captcha_account or not captcha_password:
            raise RuntimeError("800Best login requires active captcha platform credentials")

        slider_ok, slider_error = await _solve_slider_verbose(
            page,
            captcha_account=captcha_account,
            captcha_password=captcha_password,
        )
        if not slider_ok:
            last_error = slider_error or "slider captcha solve failed"
            continue

        outcome, message = await _wait_login_outcome_verbose(page)
        if outcome == "success":
            await context.storage_state(path=str(auth_state_path))
            return
        if outcome == "credential_error":
            raise RuntimeError(f"800Best username/password invalid: {message or 'login rejected by server'}")
        if outcome == "captcha_error":
            last_error = message or "captcha validation failed after slider challenge"
            continue
        last_error = message or "login did not complete after slider challenge"

    raise RuntimeError(f"800Best login failed: {last_error or 'login timed out or page did not leave login screen'}")


async def _read_login_feedback_verbose(page: Page) -> str:
    selectors = [
        ".el-message__content",
        "p.el-message__content",
        ".ant-message-notice-content",
        ".ant-notification-notice-message",
        ".bestcaptcha-error-message",
        ".ant-form-item-explain-error",
        ".error",
    ]
    for selector in selectors:
        locator = page.locator(selector)
        try:
            count = await _safe_locator_count(locator)
        except Exception:
            continue
        for index in range(count):
            try:
                text = _normalize_text(await locator.nth(index).inner_text(timeout=300))
            except Exception:
                continue
            if text:
                return text
    return ""


def _classify_login_feedback_verbose(message: str) -> str | None:
    text = _normalize_text(message).lower()
    if not text:
        return None
    if any(token in text for token in ("\u767b\u5f55\u6210\u529f", "login success", "successfully logged")):
        return "success"
    if any(
        token in text
        for token in (
            "\u9a8c\u8bc1\u7801",
            "captcha",
            "\u56fe\u5f62\u7801",
            "\u6ed1\u5757",
            "\u6821\u9a8c",
        )
    ):
        return "captcha_error"
    if any(
        token in text
        for token in (
            "\u8d26\u53f7",
            "\u5bc6\u7801",
            "\u7528\u6237\u540d",
            "\u767b\u5f55\u5931\u8d25",
            "invalid",
            "incorrect",
            "wrong password",
        )
    ):
        return "credential_error"
    return None


async def _wait_login_outcome_verbose(page: Page, timeout_ms: int = 12000) -> tuple[str, str]:
    end_time = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < end_time:
        message = await _read_login_feedback_verbose(page)
        feedback_type = _classify_login_feedback_verbose(message)
        if feedback_type:
            if feedback_type == "success":
                if await _wait_for_login_session_ready(page, timeout_ms=3000):
                    return "success", message
            else:
                return feedback_type, message
        try:
            slider = page.locator(".bestcaptcha-body").first
            if await _safe_locator_count(slider) > 0 and await slider.is_visible():
                return "slider", message
        except Exception:
            pass
        if "login" not in page.url.lower():
            return "success", message
        await asyncio.sleep(0.08)
    return "timeout", await _read_login_feedback_verbose(page)


def _recognize_slider_distance_verbose(img_path: str, account: str, password: str) -> tuple[int, str]:
    with open(img_path, "rb") as file_handle:
        img64 = base64.b64encode(file_handle.read()).decode("utf-8")
    try:
        response = requests.post(
            "http://www.bingtop.com/ocr/upload/",
            data={
                "username": account,
                "password": password,
                "captchaData": img64,
                "captchaType": 1318,
            },
            timeout=60,
        )
    except requests.RequestException as exc:
        return -1, f"captcha service request failed: {exc}"
    try:
        data = response.json()
    except ValueError:
        text = _normalize_text(response.text)
        return -1, f"captcha service returned non-json response: {text[:120] or 'empty response'}"

    if data.get("code") != 0:
        message = _normalize_text(
            data.get("message")
            or data.get("msg")
            or data.get("data", {}).get("message")
        )
        normalized_message = message.lower()
        if any(token in normalized_message for token in ("password", "username", "auth", "余额", "禁用", "不存在")):
            return -1, f"captcha service auth failed: {message or 'bingtop rejected credentials'}"
        return -1, f"captcha service rejected request: {message or data.get('code')}"

    raw_value = data.get("data", {}).get("recognition")
    distance = _parse_distance(raw_value)
    if distance <= 0:
        message = _normalize_text(str(raw_value))
        return -1, f"captcha service returned invalid distance: {message or 'empty recognition result'}"
    return distance, ""


async def _solve_slider_verbose(
    page: Page,
    *,
    captcha_account: str,
    captcha_password: str,
) -> tuple[bool, str]:
    container = page.locator(".bestcaptcha-body").first
    try:
        await container.wait_for(state="visible", timeout=5000)
        await page.wait_for_timeout(2000)
    except Exception:
        return False, "slider challenge not visible"

    bg_path, scale = await _extract_slider_bg(page, container=container)
    if not bg_path:
        return False, "slider background capture failed"

    raw_distance, recognize_error = _recognize_slider_distance_verbose(bg_path, captcha_account, captcha_password)
    if raw_distance <= 0:
        return False, recognize_error or "captcha service returned invalid distance"

    distance = int(raw_distance * scale)
    drag_ok, drag_error = await _drag_slider_verbose(page, distance, container=container)
    if not drag_ok:
        return False, drag_error or "slider drag action failed"

    # Match the desktop script: only fail fast on explicit captcha errors.
    error_feedback = await _detect_transient_captcha_error(page, timeout_ms=2500)
    if error_feedback:
        return False, f"slider verification rejected by 800Best: {error_feedback}"

    try:
        await container.wait_for(state="hidden", timeout=3000)
        return True, ""
    except Exception:
        pass

    try:
        error_el = page.locator(".bestcaptcha-error-message").first
        if await _safe_locator_count(error_el) > 0:
            text = _normalize_text(await error_el.inner_text())
            if text:
                feedback_type = _classify_login_feedback_verbose(text)
                if feedback_type == "success":
                    return True, ""
                return False, f"slider verification rejected by 800Best: {text}"
    except Exception:
        pass

    feedback = await _read_login_feedback_verbose(page)
    feedback_type = _classify_login_feedback_verbose(feedback)
    if feedback_type == "success":
        return True, ""
    if feedback_type == "captcha_error":
        return False, f"slider verification rejected by 800Best: {feedback}"

    # Leave uncertain cases to the follow-up login outcome check, same as test.py.
    return True, ""


async def _detect_transient_captcha_error(page: Page, timeout_ms: int = 2500, interval_ms: int = 80) -> str:
    end_time = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < end_time:
        message = await _read_login_feedback_verbose(page)
        if _classify_login_feedback_verbose(message) == "captcha_error":
            return message
        await asyncio.sleep(interval_ms / 1000)
    return ""


def _parse_distance(value) -> int:
    if value is None:
        return -1
    if isinstance(value, (int, float)):
        return int(value)
    text = _normalize_text(str(value))
    if not text:
        return -1
    try:
        return int(float(text))
    except ValueError:
        pass
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            for key in ("x", "left", "distance", "offset"):
                if key in obj:
                    return int(float(obj[key]))
    except Exception:
        pass
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return int(float(match.group(0))) if match else -1


def _recognize_slider_distance(img_path: str, account: str, password: str) -> int:
    with open(img_path, "rb") as file_handle:
        img64 = base64.b64encode(file_handle.read()).decode("utf-8")
    response = requests.post(
        "http://www.bingtop.com/ocr/upload/",
        data={
            "username": account,
            "password": password,
            "captchaData": img64,
            "captchaType": 1318,
        },
        timeout=60,
    )
    data = response.json()
    if data.get("code") != 0:
        return -1
    return _parse_distance(data.get("data", {}).get("recognition"))


async def _solve_slider(page: Page, *, captcha_account: str, captcha_password: str) -> bool:
    container = page.locator(".bestcaptcha-body").first
    await container.wait_for(state="visible", timeout=5000)
    bg_path, scale = await _extract_slider_bg(page, container=container)
    if not bg_path:
        return False
    raw_distance = _recognize_slider_distance(bg_path, captcha_account, captcha_password)
    if raw_distance <= 0:
        return False
    distance = int(raw_distance * scale)
    return await _drag_slider(page, distance, container=container)


async def _extract_slider_bg(page: Page, *, container=None) -> tuple[str | None, float]:
    save_path = str(BEST800_AUTH_STATE_DIR / "best800_slider_bg.png")
    scope = container or page
    bg_img = scope.locator(
        ".bestcaptcha-spin-wrap.bestcaptcha-slide_pic-wrap img.bestcaptcha-spin-bg-img.bestcaptcha-slide_pic-bg-img"
    ).first
    if await _safe_locator_count(bg_img) == 0:
        bg_img = scope.locator("img.bestcaptcha-slide_pic-bg-img").first
    await bg_img.wait_for(state="visible", timeout=5000)
    box = await bg_img.bounding_box()
    render_width = box["width"] if box else 0
    natural_width = await bg_img.evaluate("el => el.naturalWidth")
    scale = render_width / natural_width if natural_width and render_width else 1.0
    src = await bg_img.get_attribute("src")
    if src and src.startswith("data:image") and "," in src:
        Path(save_path).write_bytes(base64.b64decode(src.split(",", 1)[1]))
        return save_path, scale
    await bg_img.screenshot(path=save_path)
    return save_path, 1.0


async def _drag_slider(page: Page, distance: int, *, container=None) -> bool:
    scope = container or page
    slider_track = scope.locator(".bestcaptcha-spin-control.bestcaptcha-slide_pic-control").first
    slider_btn = scope.locator(".bestcaptcha-spin-button").first
    await slider_track.wait_for(state="visible", timeout=5000)
    await slider_btn.wait_for(state="visible", timeout=5000)
    box = await slider_btn.bounding_box()
    if not box:
        return False
    start_x = box["x"] + box["width"] / 2
    start_y = box["y"] + box["height"] / 2
    await page.mouse.move(start_x, start_y)
    await page.mouse.down()
    await page.wait_for_timeout(random.randint(300, 500))
    steps = random.randint(40, 55)
    for step in range(steps):
        ratio = (step + 1) / steps
        if ratio < 0.6:
            eased = (ratio / 0.6) * 0.85
        else:
            eased = 0.85 + ((ratio - 0.6) / 0.4) * 0.15
        if 0.88 < ratio < 0.95:
            eased -= 0.012
        x = start_x + distance * eased
        y = start_y + random.uniform(-2.0, 2.0)
        await page.mouse.move(x, y)
        await page.wait_for_timeout(random.randint(5, 18))
    await page.wait_for_timeout(random.randint(200, 400))
    await page.mouse.up()
    await page.wait_for_timeout(1500)
    try:
        await page.locator(".bestcaptcha-body").first.wait_for(state="hidden", timeout=3000)
    except Exception:
        pass
    return "login" not in page.url.lower() or not await _needs_login(page)


async def _drag_slider_verbose(page: Page, distance: int, *, container=None) -> tuple[bool, str]:
    scope = container or page
    slider_track = scope.locator(".bestcaptcha-spin-control.bestcaptcha-slide_pic-control").first
    slider_btn = scope.locator(".bestcaptcha-spin-button").first
    try:
        await slider_track.wait_for(state="visible", timeout=5000)
    except PlaywrightTimeoutError:
        return False, "slider control track not visible"
    except Exception as exc:
        return False, f"slider control track wait failed: {exc}"
    try:
        await slider_btn.wait_for(state="visible", timeout=5000)
    except PlaywrightTimeoutError:
        return False, "slider button not visible"
    except Exception as exc:
        return False, f"slider button wait failed: {exc}"

    try:
        box = await slider_btn.bounding_box()
    except Exception as exc:
        return False, f"slider bounding box unavailable: {exc}"
    if not box:
        return False, "slider bounding box unavailable"

    start_x = box["x"] + box["width"] / 2
    start_y = box["y"] + box["height"] / 2
    try:
        await page.mouse.move(start_x, start_y)
        await page.mouse.down()
        await page.wait_for_timeout(random.randint(300, 500))
        steps = random.randint(40, 55)
        for step in range(steps):
            ratio = (step + 1) / steps
            if ratio < 0.6:
                eased = (ratio / 0.6) * 0.85
            else:
                eased = 0.85 + ((ratio - 0.6) / 0.4) * 0.15
            if 0.88 < ratio < 0.95:
                eased -= 0.012
            x = start_x + distance * eased
            y = start_y + random.uniform(-2.0, 2.0)
            await page.mouse.move(x, y)
            await page.wait_for_timeout(random.randint(5, 18))
        await page.wait_for_timeout(random.randint(200, 400))
        await page.mouse.up()
        await page.wait_for_timeout(1500)
    except Exception as exc:
        message = str(exc)
        if "Execution context was destroyed" in message:
            return False, "page navigated during slider drag"
        return False, f"slider drag interrupted: {message}"

    return True, ""


async def _wait_for_loading(page: Page, timeout_ms: int = 15000) -> None:
    try:
        loading = page.locator(".ant-spin-spinning, .ant-spin-dot, .el-loading-mask, [class*='loading']").first
        if await _safe_locator_count(loading) > 0:
            try:
                await loading.wait_for(state="hidden", timeout=timeout_ms)
            except Exception:
                pass
        await page.wait_for_selector(".ant-table-tbody tr, .ant-empty, .ant-table-placeholder, table", timeout=timeout_ms)
    except Exception:
        pass
    await page.wait_for_timeout(500)


async def _auto_close_modal_loop(page: Page) -> None:
    close_selectors = [
        "button.ant-modal-close",
        "button[aria-label='Close']",
        ".ant-modal-close",
        ".ant-modal-footer button:has-text('关闭')",
        ".ant-modal-footer button:has-text('取消')",
        ".ant-modal-footer button:has-text('确定')",
        ".ant-modal-footer button:has-text('知道了')",
    ]
    while True:
        try:
            mask = page.locator(".ant-modal-mask").first
            if await _safe_locator_count(mask) > 0 and await _safe_locator_visible(mask):
                for selector in close_selectors:
                    button = page.locator(selector).first
                    if await _safe_locator_count(button) == 0:
                        continue
                    try:
                        if await _safe_locator_visible(button):
                            await button.click()
                            await page.wait_for_timeout(600)
                            break
                    except Exception:
                        continue
        except Exception:
            pass
        await asyncio.sleep(0.5)


async def _goto_inventory(page: Page) -> bool:
    for _ in range(3):
        try:
            await page.goto(BEST800_CARGO_URL, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(2000)
            await _wait_for_loading(page, 20000)
            if await _needs_login(page):
                return False
            if await _cargo_session_ready(page, timeout_ms=10000):
                await page.wait_for_timeout(5000)
                if await _cargo_session_ready(page, timeout_ms=4000):
                    return True
        except Exception:
            try:
                if await _needs_login(page):
                    return False
            except Exception:
                pass
            await page.wait_for_timeout(2000)
            try:
                await _wait_for_loading(page, 10000)
                if not await _needs_login(page):
                    ready = await _inventory_page_ready(page)
                    if ready:
                        return True
            except Exception:
                pass
    return False


async def _inventory_page_ready(page: Page) -> bool:
    selectors = [
        "#keywords",
        "textarea#keywords",
        "input#keywords",
        "table",
        ".ant-table",
        ".ant-table-tbody tr",
        ".ant-empty",
        ".ant-table-placeholder",
    ]
    for selector in selectors:
        locator = page.locator(selector).first
        if await _safe_locator_count(locator) > 0 and await _safe_locator_visible(locator):
            return True
    return False


async def _collect_page_debug_info(page: Page, screenshot_name: str) -> str:
    details: list[str] = []
    try:
        details.append(f"url={page.url}")
    except Exception:
        details.append("url=<unavailable>")
    try:
        details.append(f"title={_normalize_text(await page.title()) or '<empty>'}")
    except Exception:
        details.append("title=<unavailable>")
    try:
        details.append(f"needs_login={await _needs_login(page)}")
    except Exception:
        details.append("needs_login=<unknown>")
    screenshot_path = str(BEST800_AUTH_STATE_DIR / screenshot_name)
    try:
        BEST800_AUTH_STATE_DIR.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=screenshot_path, full_page=True)
        details.append(f"screenshot={screenshot_path}")
    except Exception:
        details.append("screenshot=<failed>")
    return ", ".join(details)


async def _get_inventory_keyword_locator(page: Page):
    selectors = [
        "#keywords",
        "textarea#keywords",
        "input#keywords",
        "textarea[id='keywords']",
        "input[id='keywords']",
        "textarea[placeholder*='搜索']",
        "input[placeholder*='搜索']",
        "textarea[name='keywords']",
        "input[name='keywords']",
    ]
    for selector in selectors:
        locator = page.locator(selector).first
        if await _safe_locator_count(locator) == 0:
            continue
        try:
            await locator.wait_for(state="visible", timeout=1200)
            return locator
        except Exception:
            continue
    raise RuntimeError("800Best cargo keyword input not found")


async def _search_shipping_no(page: Page, tracking_no: str) -> str | None:
    if not await _goto_inventory(page):
        debug_info = await _collect_page_debug_info(page, "best800_inventory_failed.png")
        raise RuntimeError(f"800Best cargo page failed to load: {debug_info}")
    await _click_inventory_all_before_search(page)

    keywords_input = await _get_inventory_keyword_locator(page)
    await keywords_input.click()
    await keywords_input.fill("")
    await keywords_input.fill(tracking_no)

    search_btn = page.locator("button[type='submit'].ant-btn-primary").first
    if await _safe_locator_count(search_btn) == 0:
        search_btn = page.locator("button:has-text('查询')").first
    await _click_and_wait_result(page, search_btn, timeout_ms=15000)

    rows = await page.locator(".ant-table-tbody tr.ant-table-row").all()
    if not rows:
        return None
    cells = await rows[0].locator("td").all()
    if len(cells) < 17:
        return None
    return _normalize_text(await cells[16].inner_text()) or None


async def _click_inventory_all_before_search(page: Page) -> None:
    all_radio = page.locator("input.ant-radio-button-input[value='10']").first
    if await _safe_locator_count(all_radio) == 0:
        return
    try:
        if await all_radio.is_checked():
            return
    except Exception:
        pass
    for selector in (
        ".ant-radio-button-wrapper:has(input.ant-radio-button-input[value='10'])",
        "label:has(input.ant-radio-button-input[value='10'])",
        "span.ant-radio-button:has(input.ant-radio-button-input[value='10'])",
    ):
        target = page.locator(selector).first
        if await _safe_locator_count(target) == 0:
            continue
        try:
            await _click_and_wait_result(page, target, timeout_ms=15000)
            return
        except Exception:
            continue
    await page.evaluate(
        """
        () => {
            const el = document.querySelector("input.ant-radio-button-input[value='10']");
            if (!el) return;
            const target = el.closest('.ant-radio-button-wrapper')
                || el.closest('label')
                || el.closest('.ant-radio-button')
                || el;
            target.click();
        }
        """
    )
    await _wait_for_loading(page, 15000)


async def _click_and_wait_result(page: Page, button, *, timeout_ms: int) -> None:
    try:
        async with page.expect_response(
            lambda r: ("cargo/list" in r.url or "/cargo/" in r.url or "lclWaybillList" in r.url or "lcl" in r.url) and r.status < 500,
            timeout=timeout_ms,
        ):
            await button.click()
    except PlaywrightTimeoutError:
        await button.click()
    await _wait_for_loading(page, timeout_ms)


async def _fetch_trace_info(page: Page, shipping_no: str) -> dict[str, str | None]:
    if not await _goto_waybill_page(page):
        return {
            "departure_time": None,
            "arrival_time": None,
            "signed_time": None,
        }
    if not await _fill_waybill_keyword(page, shipping_no):
        return {
            "departure_time": None,
            "arrival_time": None,
            "signed_time": None,
        }
    if not await _click_waybill_search(page):
        return {
            "departure_time": None,
            "arrival_time": None,
            "signed_time": None,
        }
    row = await _get_first_waybill_row(page)
    if row is None or not await _first_waybill_row_matches(row, shipping_no):
        return {
            "departure_time": None,
            "arrival_time": None,
            "signed_time": None,
        }
    trace_page = await _open_full_trace_page(page, row)
    if trace_page is None:
        return {
            "departure_time": None,
            "arrival_time": None,
            "signed_time": None,
        }
    try:
        return await _parse_trace_details(trace_page)
    finally:
        await trace_page.close()


async def _goto_waybill_page(page: Page) -> bool:
    await page.goto(BEST800_WAYBILL_URL, wait_until="domcontentloaded")
    await page.wait_for_timeout(2000)
    await _wait_for_loading(page)
    if await _needs_login(page):
        return False
    await page.wait_for_selector("textarea#keyword, #keyword", timeout=20000)
    return True


async def _fill_waybill_keyword(page: Page, shipping_no: str) -> bool:
    try:
        keyword = page.locator("textarea#keyword, #keyword").first
        await keyword.wait_for(state="visible", timeout=15000)
        await keyword.click()
        await keyword.fill("")
        await keyword.fill(shipping_no)
        await page.evaluate(
            """
            (value) => {
                const el = document.querySelector('textarea#keyword, #keyword');
                if (!el) return;
                el.value = value;
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }
            """,
            shipping_no,
        )
        return True
    except Exception:
        return False


async def _click_waybill_search(page: Page) -> bool:
    selectors = [
        "button.ant-btn-primary:has-text('搜索')",
        "button:has-text('搜索')",
        ".ant-btn-primary.ant-btn-two-chinese-chars",
    ]
    for selector in selectors:
        button = page.locator(selector).first
        if await _safe_locator_count(button) == 0:
            continue
        try:
            async with page.expect_response(
                lambda r: ("lclWaybillList" in r.url or "lcl" in r.url or "waybill" in r.url.lower()) and r.status < 500,
                timeout=18000,
            ):
                await button.click()
        except PlaywrightTimeoutError:
            await button.click()
        await _wait_for_loading(page, 18000)
        return True
    return False


async def _get_first_waybill_row(page: Page):
    try:
        await page.wait_for_selector(
            ".ant-table-tbody tr.ant-table-row, .ant-empty, .ant-table-placeholder",
            timeout=15000,
        )
    except Exception:
        return None
    rows = await page.locator(".ant-table-tbody tr.ant-table-row").all()
    return rows[0] if rows else None


async def _first_waybill_row_matches(row, shipping_no: str) -> bool:
    try:
        row_text = _normalize_no(await row.inner_text())
        return _normalize_no(shipping_no) in row_text
    except Exception:
        return False


async def _open_full_trace_page(page: Page, row):
    trace_btn = row.locator("button:has-text('查看完整轨迹'), a:has-text('查看完整轨迹')").first
    if await _safe_locator_count(trace_btn) == 0:
        trace_btn = row.locator("text=查看完整轨迹").first
    if await _safe_locator_count(trace_btn) == 0:
        return None
    async with page.context.expect_page() as new_page_info:
        await trace_btn.click()
    new_page = await new_page_info.value
    await new_page.bring_to_front()
    await new_page.wait_for_timeout(1500)
    return new_page


async def _parse_trace_details(trace_page) -> dict[str, str | None]:
    info = {
        "departure_time": None,
        "arrival_time": None,
        "signed_time": None,
    }
    try:
        year_str = "2026"
        popup_locator = trace_page.locator(".leaflet-popup-content").first
        if await _safe_locator_count(popup_locator) > 0:
            popup_text = await popup_locator.inner_text(timeout=3000)
            match = re.search(r"\b(20\d{2})[-/]\d{2}[-/]\d{2}", popup_text)
            if match:
                year_str = match.group(1)

        await trace_page.wait_for_selector(".ant-steps-item-content", timeout=15000)
        nodes = await trace_page.locator(".ant-steps-item-content").all()
        for node in nodes:
            text = _normalize_text(await node.inner_text())
            time_spans = await node.locator(".ant-steps-item-title span").all()
            node_time = ""
            if len(time_spans) >= 2:
                date_part = _normalize_text(await time_spans[0].inner_text())
                time_part = _normalize_text(await time_spans[1].inner_text())
                node_time = f"{year_str}-{date_part} {time_part}" if date_part and time_part else ""

            if "已放行" in text and not info["departure_time"]:
                info["departure_time"] = node_time or None
            if "已到达目的港" in text and not info["arrival_time"]:
                info["arrival_time"] = node_time or None
            if "运单已完成" in text and not info["signed_time"]:
                info["signed_time"] = node_time or None
    except Exception:
        return info
    return info
