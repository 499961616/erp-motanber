import request from '../utils/request';

export const NOTIFICATION_CHANGED_EVENT = 'notifications:changed';

export function getNotifications(params) {
  return request({
    url: '/notifications',
    method: 'get',
    params
  });
}

export function getUnreadCount() {
  return request({
    url: '/notifications/unread-count',
    method: 'get'
  });
}

export function getPopupNotifications() {
  return request({
    url: '/notifications/popup-pending',
    method: 'get'
  });
}

export function sendAdminNotification(data) {
  return request({
    url: '/notifications/admin-send',
    method: 'post',
    data
  });
}

export function markNotificationRead(id) {
  return request({
    url: '/notifications/' + id + '/read',
    method: 'put'
  });
}

export function markAllNotificationsRead() {
  return request({
    url: '/notifications/read-all',
    method: 'put'
  });
}

export function emitNotificationChanged() {
  window.dispatchEvent(new Event(NOTIFICATION_CHANGED_EVENT));
}
