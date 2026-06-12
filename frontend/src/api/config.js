import request from "../utils/request";

export function getOrderFormOptions() {
  return request({
    url: "/configs/order-form-options",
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
