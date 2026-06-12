import asyncio
import tempfile
from dataclasses import dataclass
from pathlib import Path

from playwright.async_api import BrowserContext, Page, async_playwright

from app.models.system_api_config import SystemApiConfig


MULUPOST_LOGIN_URL = "https://www.mulupost.com/signin"
MULUPOST_MY_URL = "https://www.mulupost.com/my"
MULUPOST_TRACKING_URL = "https://www.mulupost.com/tracking/{shipping_no}"
AUTH_STATE_DIR = Path(tempfile.gettempdir()) / "logistics-system"


@dataclass
class MulupostLookupResult:
    matched: bool
    shipping_no: str | None = None
    estimated_departure: str | None = None
    departure_time: str | None = None
    estimated_arrival: str | None = None
    delivered_time: str | None = None


def lookup_mulupost_tracking(config: SystemApiConfig, tracking_no: str) -> MulupostLookupResult:
    return asyncio.run(_lookup_mulupost_tracking(config, tracking_no))


def _build_auth_state_path(config: SystemApiConfig) -> Path:
    AUTH_STATE_DIR.mkdir(parents=True, exist_ok=True)
    return AUTH_STATE_DIR / f"mulupost-auth-{config.id}.json"


async def _lookup_mulupost_tracking(config: SystemApiConfig, tracking_no: str) -> MulupostLookupResult:
    username = str(config.api_key or "").strip()
    password = str(config.api_secret or "").strip()
    if not username or not password:
        raise ValueError("Mulupost credentials are not configured")

    auth_state_path = _build_auth_state_path(config)
    browser_args = ["--disable-blink-features=AutomationControlled", "--no-sandbox"]

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True, args=browser_args)
        try:
            context = await _create_context(browser=browser, auth_state_path=auth_state_path)
            page = await context.new_page()
            await _ensure_mulupost_session(
                page=page,
                context=context,
                username=username,
                password=password,
                auth_state_path=auth_state_path,
            )
            shipping_no = await _search_shipping_no(page, tracking_no)
            if not shipping_no:
                return MulupostLookupResult(matched=False)
            tracking_data = await _fetch_tracking_page(page, shipping_no)
            return MulupostLookupResult(
                matched=True,
                shipping_no=shipping_no,
                estimated_departure=_clean_text(tracking_data.get("estimated_departure")),
                departure_time=_clean_text(tracking_data.get("departure_time")),
                estimated_arrival=_clean_text(tracking_data.get("estimated_arrival")),
                delivered_time=_clean_text(tracking_data.get("delivered_time")),
            )
        finally:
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


async def _ensure_mulupost_session(
    *,
    page: Page,
    context: BrowserContext,
    username: str,
    password: str,
    auth_state_path: Path,
) -> None:
    await page.goto(MULUPOST_MY_URL, wait_until="domcontentloaded")
    await page.wait_for_timeout(2000)
    if await _needs_login(page):
        if auth_state_path.exists():
            auth_state_path.unlink(missing_ok=True)
        await _perform_login(
            page=page,
            context=context,
            username=username,
            password=password,
            auth_state_path=auth_state_path,
        )
        await page.goto(MULUPOST_MY_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)


async def _needs_login(page: Page) -> bool:
    current_url = page.url.lower()
    return "signin" in current_url or "login" in current_url


async def _perform_login(
    *,
    page: Page,
    context: BrowserContext,
    username: str,
    password: str,
    auth_state_path: Path,
) -> None:
    await page.goto(MULUPOST_LOGIN_URL, wait_until="domcontentloaded")
    await page.wait_for_timeout(2000)
    await page.wait_for_selector(
        'input[type="text"], input[type="email"], input[name*="user"], input[name*="mail"]',
        timeout=15000,
    )

    for selector in (
        'input[type="email"]',
        'input[name="email"]',
        'input[placeholder*="邮箱"]',
        'input[placeholder*="账号"]',
        'input[placeholder*="手机"]',
        'input[type="text"]',
    ):
        locator = page.locator(selector).first
        if await locator.count() > 0:
            await locator.fill(username)
            break

    await page.locator('input[type="password"]').first.fill(password)

    for selector in (
        'button:has-text("登录")',
        'button:has-text("Login")',
        'button:has-text("Sign in")',
        'button[type="submit"]',
        'input[type="submit"]',
    ):
        locator = page.locator(selector).first
        if await locator.count() > 0:
            await locator.click()
            break

    await page.wait_for_timeout(2000)
    if await _needs_login(page):
        try:
            await page.wait_for_url(lambda url: "signin" not in url and "login" not in url, timeout=15000)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("Mulupost login failed") from exc
    await context.storage_state(path=str(auth_state_path))


async def _search_shipping_no(page: Page, tracking_no: str) -> str | None:
    if "/my" not in page.url:
        await page.goto(MULUPOST_MY_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)

    search_input = page.locator('input[name="mysearch"]').first
    await search_input.wait_for(timeout=10000)
    await search_input.click()
    await search_input.fill("")
    await search_input.fill(tracking_no)

    search_button = page.locator('button.bt.bt-ct0 span.t-500:has-text("搜索")').first
    if await search_button.count() == 0:
        search_button = page.locator('button[type="submit"]:has-text("搜索")').first
    if await search_button.count() == 0:
        search_button = page.locator('button[type="submit"]').first
    await search_button.click()
    await page.wait_for_timeout(2000)

    no_result_locator = page.locator('div:has-text("未查询到"), p:has-text("未查询到"), span:has-text("未查询到")').first
    if await no_result_locator.count() > 0:
        return None

    detail_button = page.locator('text=查看详情').first
    if await detail_button.count() == 0:
        detail_button = page.locator("div.fl.fl-ac.lk.lk-ac").first
    await detail_button.wait_for(timeout=10000)
    await detail_button.click()
    await page.wait_for_timeout(1500)

    waybill_button = page.locator("text=查看运单").first
    await waybill_button.wait_for(timeout=10000)
    await waybill_button.click()
    await page.wait_for_timeout(1500)

    ship_number_tags = await page.locator("div.t-s3.fl b").all()
    if len(ship_number_tags) >= 2:
        return _clean_text(await ship_number_tags[1].inner_text())
    if len(ship_number_tags) == 1:
        return _clean_text(await ship_number_tags[0].inner_text())
    return None


async def _fetch_tracking_page(page: Page, shipping_no: str) -> dict:
    await page.goto(MULUPOST_TRACKING_URL.format(shipping_no=shipping_no), wait_until="domcontentloaded")
    await page.wait_for_timeout(3000)
    return await page.evaluate(
        """
        () => {
          const bodyText = document.body.innerText || "";
          const hasPredicted = bodyText.includes("预计开船") || bodyText.includes("Estimated Time Of Departure");
          if (hasPredicted) {
            const blocks = Array.from(document.querySelectorAll('div[style*="font-weight:700"]'));
            let estimatedDeparture = "";
            let estimatedArrival = "";
            for (const block of blocks) {
              const text = (block.innerText || "").trim();
              const timeNode = block.querySelector("time.datetime");
              const timeText = timeNode ? (timeNode.innerText || "").trim() : "";
              if (!estimatedDeparture && (text.includes("预计开船") || text.includes("Estimated Time Of Departure"))) {
                estimatedDeparture = timeText;
              }
              if (!estimatedArrival && (text.includes("预计到港") || text.includes("Estimated Time Of Arrival"))) {
                estimatedArrival = timeText;
              }
            }
            return {
              estimated_departure: estimatedDeparture,
              estimated_arrival: estimatedArrival,
              departure_time: "",
              delivered_time: ""
            };
          }

          const rows = Array.from(document.querySelectorAll("tr"));
          let departureTime = "";
          let deliveredTime = "";
          for (const row of rows) {
            const rowText = (row.innerText || "").toLowerCase();
            const cells = row.querySelectorAll("td");
            if (!departureTime && rowText.includes("departed origin port") && cells.length >= 1) {
              departureTime = (cells[0].innerText || "").trim().replace(/\\n/g, " ");
            }
            const labelNodes = row.querySelectorAll('div[style*="font-weight"]');
            for (const labelNode of labelNodes) {
              if ((labelNode.innerText || "").trim().toLowerCase() === "delivered" && cells.length >= 1) {
                deliveredTime = (cells[0].innerText || "").trim().replace(/\\n/g, " ");
              }
            }
          }
          return {
            estimated_departure: "",
            estimated_arrival: "",
            departure_time: departureTime,
            delivered_time: deliveredTime
          };
        }
        """
    )


def _clean_text(value: str | None) -> str | None:
    normalized = str(value or "").strip()
    return normalized or None
