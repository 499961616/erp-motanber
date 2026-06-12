from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FileAttachmentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_type: str
    business_id: int
    file_type: str
    file_name: str
    file_url: str
    file_size: int | None = None
    content_type: str | None = None
    uploaded_by: int | None = None
    created_at: datetime


class FileAttachmentListResponse(BaseModel):
    items: list[FileAttachmentItem]
