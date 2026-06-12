<template>
  <MainLayout>
    <el-card shadow="never" class="notification-card">
      <div class="section-head">
        <div>
          <h3>站内消息</h3>
          <p>按消息来源拆分展示，左侧为用户消息，右侧为系统消息，点击消息可直接处理对应订单。</p>
        </div>
        <div class="header-actions">
          <el-button :disabled="loading || !hasUnread" @click="handleReadAll">一键已读所有消息</el-button>
          <el-button @click="fetchNotifications">刷新</el-button>
        </div>
      </div>

      <div v-loading="loading" class="notification-columns">
        <section class="message-column">
          <div class="message-column__head">
            <div>
              <strong>用户消息</strong>
              <span>{{ userNotifications.length }} 条</span>
            </div>
            <el-tag type="success" effect="light">{{ userUnreadCount }} 条未读</el-tag>
          </div>

          <div v-if="userNotifications.length" class="message-list">
            <article
              v-for="row in userNotifications"
              :key="row.id"
              class="message-item"
              :class="{ 'is-unread': row.is_read !== 1 }"
              @click="openNotification(row)"
            >
              <div class="message-item__head">
                <div class="message-item__meta">
                  <el-tag :type="row.is_read === 1 ? 'info' : 'danger'" size="small">
                    {{ row.is_read === 1 ? "已读" : "未读" }}
                  </el-tag>
                  <span class="message-item__type">{{ row.notify_title || "用户消息" }}</span>
                </div>
                <time>{{ formatDateTime(row.created_at) }}</time>
              </div>

              <p class="message-item__content">{{ row.notify_content || "-" }}</p>

              <div class="message-item__footer">
                <span class="order-no-cell">{{ row.order_no || "无关联订单" }}</span>
                <el-button link type="primary" @click.stop="openNotification(row)">
                  {{ row.order_id ? "查看订单" : "标记已读" }}
                </el-button>
              </div>
            </article>
          </div>
          <el-empty v-else description="暂无用户消息" />
        </section>

        <section class="message-column">
          <div class="message-column__head">
            <div>
              <strong>系统消息</strong>
              <span>{{ systemNotifications.length }} 条</span>
            </div>
            <el-tag type="warning" effect="light">{{ systemUnreadCount }} 条未读</el-tag>
          </div>

          <div v-if="systemNotifications.length" class="message-list">
            <article
              v-for="row in systemNotifications"
              :key="row.id"
              class="message-item is-system"
              :class="{ 'is-unread': row.is_read !== 1 }"
              @click="openNotification(row)"
            >
              <div class="message-item__head">
                <div class="message-item__meta">
                  <el-tag :type="row.is_read === 1 ? 'info' : 'warning'" size="small">
                    {{ row.is_read === 1 ? "已读" : "未读" }}
                  </el-tag>
                  <span class="message-item__type">{{ row.notify_title || "系统消息" }}</span>
                </div>
                <time>{{ formatDateTime(row.created_at) }}</time>
              </div>

              <p class="message-item__content">{{ row.notify_content || "-" }}</p>

              <div class="message-item__footer">
                <span class="order-no-cell">{{ row.order_no || "系统通知" }}</span>
                <el-button link type="primary" @click.stop="openNotification(row)">
                  {{ row.order_id ? "查看订单" : "标记已读" }}
                </el-button>
              </div>
            </article>
          </div>
          <el-empty v-else description="暂无系统消息" />
        </section>
      </div>

      <div class="pager">
        <el-pagination
          v-model:current-page="query.page"
          v-model:page-size="query.page_size"
          layout="total, sizes, prev, pager, next"
          :page-sizes="[20, 50, 100]"
          :total="total"
          @current-change="fetchNotifications"
          @size-change="handlePageSizeChange"
        />
      </div>
    </el-card>
  </MainLayout>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";

import {
  emitNotificationChanged,
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead
} from "../api/notification";
import MainLayout from "../layouts/MainLayout.vue";

const router = useRouter();
const loading = ref(false);
const total = ref(0);
const notifications = ref([]);
const hasUnread = computed(() => notifications.value.some((item) => item.is_read !== 1));
const userNotifications = computed(() => notifications.value.filter((item) => !isSystemNotification(item)));
const systemNotifications = computed(() => notifications.value.filter((item) => isSystemNotification(item)));
const userUnreadCount = computed(() => userNotifications.value.filter((item) => item.is_read !== 1).length);
const systemUnreadCount = computed(() => systemNotifications.value.filter((item) => item.is_read !== 1).length);
const query = reactive({
  page: 1,
  page_size: 50
});

function formatDateTime(value) {
  if (!value) {
    return "-";
  }
  return String(value).replace("T", " ").slice(0, 19);
}

function isSystemNotification(item) {
  if (!item) {
    return false;
  }
  if (item.notify_type === "CAPTCHA_BALANCE_LOW") {
    return true;
  }

  const title = String(item.notify_title || "").trim();
  const content = String(item.notify_content || "").trim();
  return /^(系统|系统定时任务)/.test(content) || /^(系统|系统告警|冰拓)/.test(title);
}

async function fetchNotifications() {
  loading.value = true;
  try {
    const response = await getNotifications(query);
    notifications.value = response.items;
    total.value = response.total;
    emitNotificationChanged();
  } finally {
    loading.value = false;
  }
}

function handlePageSizeChange() {
  query.page = 1;
  fetchNotifications();
}

async function handleReadAll() {
  if (!hasUnread.value) {
    return;
  }
  loading.value = true;
  try {
    await markAllNotificationsRead();
    await fetchNotifications();
    emitNotificationChanged();
  } finally {
    loading.value = false;
  }
}

async function openNotification(row) {
  if (row.is_read !== 1) {
    const response = await markNotificationRead(row.id);
    const updated = response.item;
    notifications.value = notifications.value.map((item) => (item.id === updated.id ? updated : item));
    emitNotificationChanged();
    row = updated;
  }

  if (row.order_id) {
    router.push({
      path: "/orders",
      query: {
        orderId: String(row.order_id),
        notificationId: String(row.id)
      }
    });
  }
}

onMounted(fetchNotifications);
</script>

<style scoped>
.notification-card {
  border-radius: 22px;
  border: 1px solid #e7dccd;
  background: rgba(255, 255, 255, 0.92);
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.section-head h3 {
  margin: 0 0 6px;
  font-size: 20px;
  color: #2b3e4e;
}

.section-head p {
  margin: 0;
  color: #7a8795;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.notification-columns {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.message-column {
  min-width: 0;
  padding: 14px;
  border: 1px solid #ecf1f8;
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(248, 250, 254, 0.94), rgba(255, 255, 255, 0.98));
}

.message-column__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.message-column__head strong {
  display: block;
  color: #24364a;
  font-size: 16px;
}

.message-column__head span {
  color: #8190a6;
  font-size: 13px;
}

.message-list {
  display: grid;
  gap: 12px;
}

.message-item {
  padding: 14px 15px;
  border: 1px solid #e8eef7;
  border-radius: 16px;
  background: #fff;
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.message-item:hover {
  transform: translateY(-1px);
  border-color: #cfdcf0;
  box-shadow: 0 12px 24px rgba(71, 103, 153, 0.08);
}

.message-item.is-unread {
  border-color: #cfe0ff;
  box-shadow: 0 0 0 1px rgba(89, 146, 255, 0.08);
}

.message-item.is-system.is-unread {
  border-color: #f4d7ad;
  box-shadow: 0 0 0 1px rgba(234, 148, 27, 0.08);
}

.message-item__head,
.message-item__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.message-item__meta {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.message-item__type {
  color: #30445e;
  font-size: 14px;
  font-weight: 700;
}

.message-item__head time {
  color: #8292a8;
  font-size: 12px;
  white-space: nowrap;
}

.message-item__content {
  margin: 12px 0;
  color: #5e6d81;
  font-size: 13px;
  line-height: 1.7;
}

.order-no-cell {
  white-space: nowrap;
  color: #6c7d92;
  font-size: 12px;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

@media (max-width: 1200px) {
  .notification-columns {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .section-head,
  .header-actions,
  .message-item__head,
  .message-item__footer {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
