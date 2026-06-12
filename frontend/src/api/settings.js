import request from "../utils/request";

export function getSettingConfigOptions(configType) {
  return request({
    url: `/settings/config-options/${configType}`,
    method: "get"
  });
}

export function createSettingConfigOption(configType, data) {
  return request({
    url: `/settings/config-options/${configType}`,
    method: "post",
    data
  });
}

export function updateSettingConfigOption(configType, id, data) {
  return request({
    url: `/settings/config-options/${configType}/${id}`,
    method: "put",
    data
  });
}

export function deleteSettingConfigOption(configType, id) {
  return request({
    url: `/settings/config-options/${configType}/${id}`,
    method: "delete"
  });
}

export function getShippingCompanyList(params) {
  return request({
    url: "/settings/shipping-companies",
    method: "get",
    params
  });
}

export function createShippingCompany(data) {
  return request({
    url: "/settings/shipping-companies",
    method: "post",
    data
  });
}

export function updateShippingCompany(id, data) {
  return request({
    url: `/settings/shipping-companies/${id}`,
    method: "put",
    data
  });
}

export function deleteShippingCompany(id) {
  return request({
    url: `/settings/shipping-companies/${id}`,
    method: "delete"
  });
}

export function importShippingCompanies(file, overwriteExisting = true) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("overwrite_existing", String(overwriteExisting));
  return request({
    url: "/settings/shipping-companies/import",
    method: "post",
    data: formData,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  });
}

export function getProductCatalogList() {
  return request({
    url: "/settings/product-catalog",
    method: "get"
  });
}

export function createProductCatalogItem(data) {
  return request({
    url: "/settings/product-catalog",
    method: "post",
    data
  });
}

export function updateProductCatalogItem(id, data) {
  return request({
    url: `/settings/product-catalog/${id}`,
    method: "put",
    data
  });
}

export function deleteProductCatalogItem(id) {
  return request({
    url: `/settings/product-catalog/${id}`,
    method: "delete"
  });
}

export function uploadProductCatalogImage(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request({
    url: "/settings/product-catalog/upload-image",
    method: "post",
    data: formData,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  });
}

export function importProductCatalog(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request({
    url: "/settings/product-catalog/import",
    method: "post",
    data: formData,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  });
}

export function downloadProductCatalogImportTemplate() {
  return request({
    url: "/settings/product-catalog/import-template",
    method: "get",
    responseType: "blob"
  });
}
