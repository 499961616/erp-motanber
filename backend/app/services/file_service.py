from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.file_attachment import FileAttachment


ORDER_SCREENSHOT_TYPE = "ORDER_SCREENSHOT"
ORDER_TRANSFER_SCREENSHOT_TYPE = "ORDER_TRANSFER_SCREENSHOT"
PRODUCT_CATALOG_IMAGE_MAX_SIZE = 5 * 1024 * 1024
ORDER_IMAGE_MAX_SIZE = 10 * 1024 * 1024

ALLOWED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
# Map PIL-detected format to a safe storage suffix. Anything not listed
# (e.g. SVG/HTML/BMP) is rejected to avoid unsafe stored file types.
IMAGE_FORMAT_SUFFIX = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "WEBP": ".webp",
    "GIF": ".gif",
}


def _get_upload_root() -> Path:
    root = Path(settings.upload_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _validate_image_content(content: bytes, *, max_size: int, size_error: str, invalid_error: str) -> str:
    """Validate uploaded bytes are a real image and return a safe storage suffix.

    Raises ValueError with a friendly code on oversize or invalid/unsafe content.
    """
    if len(content) > max_size:
        raise ValueError(size_error)

    try:
        image = Image.open(BytesIO(content))
        image.verify()
        image_format = image.format
    except Exception as exc:  # noqa: BLE001
        raise ValueError(invalid_error) from exc

    suffix = IMAGE_FORMAT_SUFFIX.get((image_format or "").upper())
    if suffix is None:
        raise ValueError(invalid_error)
    return suffix


def _build_storage_name(suffix: str) -> str:
    return f"{uuid4().hex}{suffix}"


def _save_order_file(
    db: Session,
    *,
    order_id: int,
    file: UploadFile,
    uploaded_by: int | None,
    file_type: str,
) -> FileAttachment:
    upload_root = _get_upload_root()
    order_dir = upload_root / "orders" / str(order_id)
    order_dir.mkdir(parents=True, exist_ok=True)

    original_name = file.filename or "upload.png"
    if Path(original_name).suffix.lower() not in ALLOWED_IMAGE_SUFFIXES:
        raise ValueError("ORDER_IMAGE_INVALID")

    content = file.file.read()
    suffix = _validate_image_content(
        content,
        max_size=ORDER_IMAGE_MAX_SIZE,
        size_error="ORDER_IMAGE_SIZE_EXCEEDED",
        invalid_error="ORDER_IMAGE_INVALID",
    )
    storage_name = _build_storage_name(suffix)
    target_path = order_dir / storage_name
    target_path.write_bytes(content)

    attachment = FileAttachment(
        business_type="ORDER",
        business_id=order_id,
        file_type=file_type,
        file_name=original_name,
        file_url=f"/uploads/orders/{order_id}/{storage_name}",
        file_size=len(content),
        content_type=file.content_type,
        uploaded_by=uploaded_by,
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return attachment


def save_order_attachment(
    db: Session,
    *,
    order_id: int,
    file: UploadFile,
    uploaded_by: int | None,
) -> FileAttachment:
    return _save_order_file(
        db,
        order_id=order_id,
        file=file,
        uploaded_by=uploaded_by,
        file_type=ORDER_SCREENSHOT_TYPE,
    )


def save_order_transfer_screenshot(
    db: Session,
    *,
    order_id: int,
    file: UploadFile,
    uploaded_by: int | None,
) -> FileAttachment:
    return _save_order_file(
        db,
        order_id=order_id,
        file=file,
        uploaded_by=uploaded_by,
        file_type=ORDER_TRANSFER_SCREENSHOT_TYPE,
    )


def save_product_catalog_image(file: UploadFile) -> str:
    upload_root = _get_upload_root()
    product_dir = upload_root / "product-catalog"
    product_dir.mkdir(parents=True, exist_ok=True)

    content = file.file.read()
    suffix = _validate_image_content(
        content,
        max_size=PRODUCT_CATALOG_IMAGE_MAX_SIZE,
        size_error="PRODUCT_IMAGE_SIZE_EXCEEDED",
        invalid_error="PRODUCT_IMAGE_INVALID",
    )

    storage_name = _build_storage_name(suffix)
    target_path = product_dir / storage_name
    target_path.write_bytes(content)
    return f"/uploads/product-catalog/{storage_name}"


def list_order_attachments(db: Session, order_id: int) -> list[FileAttachment]:
    return (
        db.query(FileAttachment)
        .filter(
            FileAttachment.business_type == "ORDER",
            FileAttachment.business_id == order_id,
            FileAttachment.file_type == ORDER_SCREENSHOT_TYPE,
        )
        .order_by(FileAttachment.created_at.desc(), FileAttachment.id.desc())
        .all()
    )


def list_order_files(db: Session, order_id: int) -> list[FileAttachment]:
    return (
        db.query(FileAttachment)
        .filter(
            FileAttachment.business_type == "ORDER",
            FileAttachment.business_id == order_id,
            FileAttachment.file_type.in_((ORDER_SCREENSHOT_TYPE, ORDER_TRANSFER_SCREENSHOT_TYPE)),
        )
        .order_by(FileAttachment.created_at.desc(), FileAttachment.id.desc())
        .all()
    )


def get_order_attachment(db: Session, order_id: int, attachment_id: int) -> FileAttachment | None:
    return (
        db.query(FileAttachment)
        .filter(
            FileAttachment.id == attachment_id,
            FileAttachment.business_type == "ORDER",
            FileAttachment.business_id == order_id,
            FileAttachment.file_type == ORDER_SCREENSHOT_TYPE,
        )
        .first()
    )


def list_order_transfer_screenshots(db: Session, order_id: int) -> list[FileAttachment]:
    return (
        db.query(FileAttachment)
        .filter(
            FileAttachment.business_type == "ORDER",
            FileAttachment.business_id == order_id,
            FileAttachment.file_type == ORDER_TRANSFER_SCREENSHOT_TYPE,
        )
        .order_by(FileAttachment.created_at.desc(), FileAttachment.id.desc())
        .all()
    )


def get_order_transfer_screenshot(db: Session, order_id: int, attachment_id: int) -> FileAttachment | None:
    return (
        db.query(FileAttachment)
        .filter(
            FileAttachment.id == attachment_id,
            FileAttachment.business_type == "ORDER",
            FileAttachment.business_id == order_id,
            FileAttachment.file_type == ORDER_TRANSFER_SCREENSHOT_TYPE,
        )
        .first()
    )


def delete_order_attachment(db: Session, attachment: FileAttachment) -> None:
    upload_root = _get_upload_root()
    file_url = attachment.file_url.lstrip("/")
    file_path = Path(file_url)
    if not file_path.is_absolute():
        file_path = upload_root.parent / file_path

    resolved_path = file_path.resolve()
    upload_root_resolved = str(upload_root.resolve())
    # Guard against path traversal: only remove files inside the upload root.
    if str(resolved_path).startswith(upload_root_resolved) and resolved_path.exists():
        resolved_path.unlink()

    db.delete(attachment)
    db.commit()
