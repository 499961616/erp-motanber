import request from "../utils/request";

export function getOrderFormOptions(params) {
  return request({
    url: "/configs/order-form-options",
    params,
    method: "get"
  });
}

export function getOrderAvailableProducts(params) {
  return request({
    url: "/configs/order-available-products",
    method: "get",
    params
  });
}
