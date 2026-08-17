import request from "../utils/request";

export function getOrderList(params) {
  return request({
    url: "/orders",
    method: "get",
    params
  });
}

export function getOrderDetail(id) {
  return request({
    url: `/orders/${id}`,
    method: "get"
  });
}

export function getOrderLogs(id, params) {
  return request({
    url: `/orders/${id}/logs`,
    method: "get",
    params
  });
}

export function getOrderTrackingNumbers(id) {
  return request({
    url: `/orders/${id}/tracking-numbers`,
    method: "get"
  });
}

export function createOrderTrackingNumber(id, data) {
  return request({
    url: `/orders/${id}/tracking-numbers`,
    method: "post",
    data
  });
}

export function updateOrderTrackingNumber(orderId, trackingId, data) {
  return request({
    url: `/orders/${orderId}/tracking-numbers/${trackingId}`,
    method: "put",
    data
  });
}

export function syncOrderTrackingNumber(orderId, trackingId) {
  return request({
    url: `/orders/${orderId}/tracking-numbers/${trackingId}/sync`,
    method: "post"
  });
}

export function createOrder(data) {
  return request({
    url: "/orders",
    method: "post",
    data
  });
}

export function createOrderBatch(data) {
  return request({
    url: "/orders/batch",
    method: "post",
    data
  });
}

export function downloadOrderImportTemplate(params) {
  return request({
    url: "/orders/import-template",
    method: "get",
    params,
    responseType: "blob"
  });
}

export function importOrderItems(file, data) {
  const formData = new FormData();
  formData.append("file", file);
  Object.entries(data || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null) {
      formData.append(key, String(value));
    }
  });

  return request({
    url: "/orders/import",
    method: "post",
    data: formData,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  });
}

export function updateOrder(id, data) {
  return request({
    url: `/orders/${id}`,
    method: "put",
    data
  });
}

export function syncOrderErpFields(id, data) {
  return request({
    url: `/orders/${id}/erp-sync`,
    method: "post",
    data
  });
}

export function checkDuplicateOrder(params) {
  return request({
    url: "/orders/duplicate-check",
    method: "get",
    params
  });
}

export function getOrderAttachments(id) {
  return request({
    url: `/orders/${id}/attachments`,
    method: "get"
  });
}

export function uploadOrderAttachment(id, file, uploadedBy) {
  const formData = new FormData();
  formData.append("file", file);
  if (uploadedBy) {
    formData.append("uploaded_by", String(uploadedBy));
  }

  return request({
    url: `/orders/${id}/attachments`,
    method: "post",
    data: formData,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  });
}

export function deleteOrderAttachment(orderId, attachmentId) {
  return request({
    url: `/orders/${orderId}/attachments/${attachmentId}`,
    method: "delete"
  });
}

export function getOrderTransferScreenshots(id) {
  return request({
    url: `/orders/${id}/transfer-screenshots`,
    method: "get"
  });
}

export function uploadOrderTransferScreenshot(id, file) {
  const formData = new FormData();
  formData.append("file", file);

  return request({
    url: `/orders/${id}/transfer-screenshots`,
    method: "post",
    data: formData,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  });
}

export function deleteOrderTransferScreenshot(id, attachmentId) {
  return request({
    url: `/orders/${id}/transfer-screenshots/${attachmentId}`,
    method: "delete"
  });
}

export function getOrderActions(id) {
  return request({
    url: `/orders/${id}/actions`,
    method: "get"
  });
}

export function applyOrderAction(id, actionCode, data) {
  return request({
    url: `/orders/${id}/actions/${actionCode}`,
    method: "post",
    data
  });
}
