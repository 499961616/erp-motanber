import request from "../utils/request";

export function getUserList() {
  return request({
    url: "/users",
    method: "get"
  });
}

export function createUser(data) {
  return request({
    url: "/users",
    method: "post",
    data
  });
}

export function updateUser(id, data) {
  return request({
    url: `/users/${id}`,
    method: "put",
    data
  });
}

export function resetUserPassword(id, data) {
  return request({
    url: `/users/${id}/reset-password`,
    method: "put",
    data
  });
}

export function deleteUser(id) {
  return request({
    url: `/users/${id}`,
    method: "delete"
  });
}

export function changeCurrentUserPassword(data) {
  return request({
    url: "/users/me/change-password",
    method: "put",
    data
  });
}

export function getUserDataPermissionTree() {
  return request({
    url: "/users/data-permission-tree",
    method: "get"
  });
}

export function getUserDataPermissions(id) {
  return request({
    url: `/users/${id}/data-permissions`,
    method: "get"
  });
}

export function updateUserDataPermissions(id, data) {
  return request({
    url: `/users/${id}/data-permissions`,
    method: "put",
    data
  });
}
