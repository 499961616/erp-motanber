import { defineStore } from "pinia";
import { ref } from "vue";

export const useNotificationStore = defineStore("notification", () => {
  const unreadCount = ref(0);
  const popupPending = ref(false);

  function setUnreadCount(count) {
    unreadCount.value = count;
  }

  function setPopupPending(pending) {
    popupPending.value = pending;
  }

  return { unreadCount, popupPending, setUnreadCount, setPopupPending };
});
