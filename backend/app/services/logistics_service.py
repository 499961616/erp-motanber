import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

import requests
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.system_settings_service import KUAIDI100_QUERY_URL, get_active_express_api_config


TRACKING_STATUS_FLOW = {
    None: "待揽收",
    "": "待揽收",
    "待揽收": "运输中",
    "运输中": "已签收",
    "已签收": "已签收",
    "异常": "运输中",
}

STATE_TO_TRACKING_STATUS = {
    "2": "异常",
    "4": "异常",
    "6": "异常",
    "7": "异常",
    "13": "异常",
    "14": "异常",
}


@dataclass
class LogisticsSyncResult:
    tracking_status: str
    tracking_remark: str | None = None
    signed_at: datetime | None = None
    source_payload: str | None = None


def _build_kuaidi100_sign(param_str: str, key: str, customer: str) -> str:
    raw = f"{param_str}{key}{customer}".encode()
    return hashlib.md5(raw).hexdigest().upper()


def _parse_kuaidi100_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = str(value).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(normalized, fmt)
        except ValueError:
            continue
    return None


def _resolve_tracking_status(state: str | None, latest_item: dict | None) -> str:
    latest_status_code = str((latest_item or {}).get("statusCode") or "").strip()
    if latest_status_code in {"101", "102"}:
        return "待揽收"
    normalized_state = str(state or "").strip()
    if normalized_state == "3":
        return "已签收"
    if normalized_state in STATE_TO_TRACKING_STATUS:
        return STATE_TO_TRACKING_STATUS[normalized_state]
    return "运输中"


def _query_tracking_status_by_kuaidi100(
    *,
    customer: str,
    key: str,
    company_code: str,
    tracking_no: str,
    api_base_url: str | None,
) -> LogisticsSyncResult:
    payload = {
        "com": company_code,
        "num": tracking_no,
        "phone": "",
        "from": "",
        "to": "",
        "resultv2": "1",
        "show": "0",
        "order": "desc",
    }
    param_str = json.dumps(payload, ensure_ascii=False)
    sign = _build_kuaidi100_sign(param_str, key, customer)
    try:
        response = requests.post(
            api_base_url or KUAIDI100_QUERY_URL,
            data={
                "customer": customer,
                "param": param_str,
                "sign": sign,
            },
            timeout=15,
        )
        response.raise_for_status()
        body = response.json()
    except requests.RequestException as exc:
        raise ValueError("快递100请求失败，请检查网络或授权配置") from exc
    except ValueError as exc:
        raise ValueError("快递100返回内容解析失败") from exc
    status_code = str(body.get("status", "")).strip()
    if status_code != "200":
        message = body.get("message") or body.get("reason") or "快递100查询失败"
        raise ValueError(f"快递100查询失败：{message}")

    data_items = body.get("data") or []
    latest_item = data_items[0] if isinstance(data_items, list) and data_items else None
    tracking_status = _resolve_tracking_status(body.get("state"), latest_item)
    latest_context = (latest_item or {}).get("context") or body.get("message") or "快递100同步完成"
    signed_at = _parse_kuaidi100_datetime((latest_item or {}).get("ftime"))
    if tracking_status != "已签收":
        signed_at = None

    return LogisticsSyncResult(
        tracking_status=tracking_status,
        tracking_remark=str(latest_context).strip() or "快递100同步完成",
        signed_at=signed_at,
        source_payload=json.dumps(body, ensure_ascii=False),
    )


def query_tracking_status(
    db: Session,
    company_code: str | None,
    tracking_no: str,
    current_status: str | None = None,
) -> LogisticsSyncResult:
    active_config = get_active_express_api_config(db)
    if active_config is not None:
        if not active_config.api_key or not active_config.api_secret:
            raise ValueError("请先在系统设置中补全快递100的授权key和customer")
        if not company_code:
            raise ValueError("请先选择物流公司后再执行API同步")
        return _query_tracking_status_by_kuaidi100(
            customer=active_config.api_secret,
            key=active_config.api_key,
            company_code=company_code,
            tracking_no=tracking_no,
            api_base_url=active_config.api_base_url,
        )

    mode = (settings.logistics_query_mode or "mock").lower()
    if mode != "mock":
        raise ValueError("请先在系统设置中启用快递100配置")

    next_status = TRACKING_STATUS_FLOW.get(current_status, current_status or "待揽收")
    signed_at = datetime.now() if next_status == "已签收" else None
    payload = {
        "provider": "mock",
        "company_code": company_code,
        "tracking_no": tracking_no,
        "from_status": current_status,
        "to_status": next_status,
    }
    return LogisticsSyncResult(
        tracking_status=next_status,
        tracking_remark="物流API自动同步",
        signed_at=signed_at,
        source_payload=json.dumps(payload, ensure_ascii=False),
    )
