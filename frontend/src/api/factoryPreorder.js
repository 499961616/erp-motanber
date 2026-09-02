import request from "../utils/request";

export function getFactoryPreorders(params) {
  return request({ url: "/factory-preorders", method: "get", params });
}

export function getFactoryPreorder(id) {
  return request({ url: `/factory-preorders/${id}`, method: "get" });
}

export function getFactoryPreorderWarehouseOptions(id) {
  return request({ url: `/factory-preorders/${id}/warehouse-options`, method: "get" });
}

export function createFactoryPreorder(data) {
  return request({ url: "/factory-preorders", method: "post", data });
}

export function updateFactoryPreorder(id, data) {
  return request({ url: `/factory-preorders/${id}`, method: "put", data });
}

export function deleteFactoryPreorder(id) {
  return request({ url: `/factory-preorders/${id}`, method: "delete" });
}

export function addFactoryPreorderProduction(id, data) {
  return request({ url: `/factory-preorders/${id}/productions`, method: "post", data });
}

export function releaseFactoryPreorderItem(preorderId, itemId, data) {
  return request({ url: `/factory-preorders/${preorderId}/items/${itemId}/release`, method: "patch", data });
}

export function stopFactoryPreorderItem(preorderId, itemId, data) {
  return request({ url: `/factory-preorders/${preorderId}/items/${itemId}/stops`, method: "post", data });
}

export function addFactoryPreorderPayment(id, data) {
  return request({ url: `/factory-preorders/${id}/payments`, method: "post", data });
}

export function addFactoryPreorderShipment(id, data) {
  return request({ url: `/factory-preorders/${id}/shipments`, method: "post", data });
}

export function getFactoryPreorderAvailability(orderId) {
  return request({ url: `/factory-preorders/available-for-order/${orderId}`, method: "get" });
}
