import request from "../utils/request";

export function getInventoryWarehouseRegions() {
  return request({
    url: "/inventory/warehouse-regions",
    method: "get"
  });
}

export function getInventoryStocks(params) {
  return request({
    url: "/inventory/stocks",
    method: "get",
    params
  });
}

export function createInventoryStock(data) {
  return request({
    url: "/inventory/stocks",
    method: "post",
    data
  });
}

export function updateInventoryStock(id, data) {
  return request({
    url: `/inventory/stocks/${id}`,
    method: "put",
    data
  });
}

export function deleteInventoryStock(id) {
  return request({
    url: `/inventory/stocks/${id}`,
    method: "delete"
  });
}

export function adjustInventoryStock(id, data) {
  return request({
    url: `/inventory/stocks/${id}/adjustments`,
    method: "post",
    data
  });
}

export function getInventoryTransactions(id) {
  return request({
    url: `/inventory/stocks/${id}/transactions`,
    method: "get"
  });
}

export function importInventoryStocks(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request({
    url: "/inventory/import",
    method: "post",
    data: formData,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  });
}

export function downloadInventoryImportTemplate() {
  return request({
    url: "/inventory/import-template",
    method: "get",
    responseType: "blob"
  });
}
