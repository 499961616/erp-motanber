import request from "../utils/request";

export function getExpressConfigs(params) {
  return request({
    url: "/system-settings/express-configs",
    method: "get",
    params
  });
}

export function createExpressConfig(data) {
  return request({
    url: "/system-settings/express-configs",
    method: "post",
    data
  });
}

export function getCaptchaPlatformConfigs(params) {
  return request({
    url: "/system-settings/captcha-platform-configs",
    method: "get",
    params
  });
}

export function createCaptchaPlatformConfig(data) {
  return request({
    url: "/system-settings/captcha-platform-configs",
    method: "post",
    data
  });
}

export function updateCaptchaPlatformConfig(id, data) {
  return request({
    url: `/system-settings/captcha-platform-configs/${id}`,
    method: "put",
    data
  });
}

export function deleteCaptchaPlatformConfig(id) {
  return request({
    url: `/system-settings/captcha-platform-configs/${id}`,
    method: "delete"
  });
}

export function getTransitWarehouseConfigs(params) {
  return request({
    url: "/system-settings/transit-warehouse-configs",
    method: "get",
    params
  });
}

export function createTransitWarehouseConfig(data) {
  return request({
    url: "/system-settings/transit-warehouse-configs",
    method: "post",
    data
  });
}

export function updateTransitWarehouseConfig(id, data) {
  return request({
    url: `/system-settings/transit-warehouse-configs/${id}`,
    method: "put",
    data
  });
}

export function deleteTransitWarehouseConfig(id) {
  return request({
    url: `/system-settings/transit-warehouse-configs/${id}`,
    method: "delete"
  });
}

export function getTransitSyncLogs(params) {
  return request({
    url: "/system-settings/transit-sync-logs",
    method: "get",
    params
  });
}

export function updateExpressConfig(id, data) {
  return request({
    url: `/system-settings/express-configs/${id}`,
    method: "put",
    data
  });
}

export function deleteExpressConfig(id) {
  return request({
    url: `/system-settings/express-configs/${id}`,
    method: "delete"
  });
}

export function getErpStockSyncConfigs(params) {
  return request({
    url: "/system-settings/erp-stock-configs",
    method: "get",
    params
  });
}

export function createErpStockSyncConfig(data) {
  return request({
    url: "/system-settings/erp-stock-configs",
    method: "post",
    data
  });
}

export function updateErpStockSyncConfig(id, data) {
  return request({
    url: `/system-settings/erp-stock-configs/${id}`,
    method: "put",
    data
  });
}

export function deleteErpStockSyncConfig(id) {
  return request({
    url: `/system-settings/erp-stock-configs/${id}`,
    method: "delete"
  });
}

export function getErpStockSyncMappings(configId) {
  return request({
    url: `/system-settings/erp-stock-configs/${configId}/mappings`,
    method: "get"
  });
}

export function createErpStockSyncMapping(configId, data) {
  return request({
    url: `/system-settings/erp-stock-configs/${configId}/mappings`,
    method: "post",
    data
  });
}

export function updateErpStockSyncMapping(configId, mappingId, data) {
  return request({
    url: `/system-settings/erp-stock-configs/${configId}/mappings/${mappingId}`,
    method: "put",
    data
  });
}

export function deleteErpStockSyncMapping(configId, mappingId) {
  return request({
    url: `/system-settings/erp-stock-configs/${configId}/mappings/${mappingId}`,
    method: "delete"
  });
}

export function triggerErpStockSync(configId) {
  return request({
    url: `/system-settings/erp-stock-configs/${configId}/sync`,
    method: "post"
  });
}

export function getErpStockSyncJobs(params) {
  return request({
    url: "/system-settings/erp-stock-sync-jobs",
    method: "get",
    params
  });
}

export function getErpStockSyncJobDetails(jobId) {
  return request({
    url: `/system-settings/erp-stock-sync-jobs/${jobId}/details`,
    method: "get"
  });
}
