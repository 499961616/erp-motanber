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

export function claimInventoryStock(id) {
  return request({
    url: `/inventory/stocks/${id}/claim`,
    method: "post"
  });
}

export function batchClaimInventoryStocks(stockIds) {
  return request({
    url: "/inventory/stocks/batch-claim",
    method: "post",
    data: {
      stock_ids: stockIds
    }
  });
}

export function batchUnclaimInventoryStocks(stockIds) {
  return request({
    url: "/inventory/stocks/batch-unclaim",
    method: "post",
    data: {
      stock_ids: stockIds
    }
  });
}

export function unclaimInventoryStock(id) {
  return request({
    url: `/inventory/stocks/${id}/unclaim`,
    method: "post"
  });
}

export function updateInventoryDashboardVisibility(id, dashboardVisible) {
  return request({
    url: `/inventory/stocks/${id}/dashboard-visibility`,
    method: "patch",
    data: {
      dashboard_visible: dashboardVisible
    }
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
