import request from "../utils/request";

export const NOTIFICATION_CHANGED_EVENT = "notifications:changed";

export function getNotifications(params) {
  return request({
    url: "/notifications",
    method: "get",
    params
  });
}

export function markNotificationRead(id) {
  return request({
    url: `/notifications/${id}/read`,
    method: "put"
  });
}

export function markAllNotificationsRead() {
  return request({
    url: "/notifications/read-all",
    method: "put"
  });
}

export function emitNotificationChanged() {
  window.dispatchEvent(new Event(NOTIFICATION_CHANGED_EVENT));
}
