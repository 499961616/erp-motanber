from pydantic import BaseModel, ConfigDict


class ProductCatalogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_name: str
    product_code: str
    color: str
    sort_no: int


class ProductColorOption(BaseModel):
    color: str


class ProductSkuOption(BaseModel):
    product_code: str
    color: str
    image_url: str | None = None


class ProductTreeNode(BaseModel):
    product_name: str
    image_url: str | None = None
    sku_items: list[ProductSkuOption]
