<template>
  <MainLayout>
    <el-card shadow="never" class="notification-card">
      <div class="section-head">
        <div>
          <h3>站内消息</h3>
          <p>查看用户消息和系统消息</p>
        </div>
        <div class="header-actions">
          <el-button v-if="isAdmin" type="primary" @click="openSendDialog">
            <el-icon><Plus /></el-icon>
            <span>发送通知</span>
          </el-button>
          <el-button :disabled="loading || !hasUnread" @click="handleReadAll">一键已读普通消息</el-button>
          <el-button @click="fetchNotifications">刷新</el-button>
        </div>
      </div>
      <el-alert
        v-if="isAdmin && lastAdminSendCount !== null"
        class="send-result-alert"
        type="success"
        :closable="false"
        show-icon
        :title="'最近一次发布了 ' + lastAdminSendCount + ' 条通知'"
      />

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
            <article v-for="row in userNotifications" :key="row.id" class="message-item" :class="{ 'is-unread': !isNotificationRead(row) }" @click="openNotification(row)">
              <div class="message-item__head">
                <div class="message-item__meta">
                  <el-tag :type="isNotificationRead(row) ? 'info' : 'danger'" size="small">
                    {{ isNotificationRead(row) ? '已读' : '未读' }}
                  </el-tag>
                  <span class="message-item__type">{{ row.notify_title || '用户消息' }}</span>
                </div>
                <time>{{ formatDateTime(row.created_at) }}</time>
              </div>

              <p class="message-item__content">{{ row.notify_content || '-' }}</p>

              <div class="message-item__footer">
                <span class="order-no-cell">{{ row.order_no || '无关联订单' }}</span>
                <el-button v-if="shouldShowNotificationAction(row)" link type="primary" @click.stop="openNotification(row)">
                  {{ getNotificationActionText(row) }}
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
            <article v-for="row in systemNotifications" :key="row.id" class="message-item is-system" :class="{ 'is-unread': !isNotificationRead(row) }" @click="openNotification(row)">
              <div class="message-item__head">
                <div class="message-item__meta">
                  <el-tag :type="isNotificationRead(row) ? 'info' : 'warning'" size="small">
                    {{ isNotificationRead(row) ? '已读' : '未读' }}
                  </el-tag>
                  <el-tag v-if="row.popup_required === 1 && !isNotificationRead(row)" type="warning" size="small">需确认</el-tag>
                  <span class="message-item__type">{{ row.notify_title || '系统消息' }}</span>
                </div>
                <time>{{ formatDateTime(row.created_at) }}</time>
              </div>

              <p class="message-item__content">{{ row.notify_content || '-' }}</p>

              <div class="message-item__footer">
                <span class="order-no-cell">{{ row.order_no || '系统通知' }}</span>
                <el-button v-if="shouldShowNotificationAction(row)" link type="primary" @click.stop="openNotification(row)">
                  {{ getNotificationActionText(row) }}
                </el-button>
              </div>
            </article>
          </div>
          <el-empty v-else description="暂无系统消息" />
        </section>
      </div>

      <div class="pager">
        <el-pagination v-model:current-page="query.page" v-model:page-size="query.page_size" layout="total, sizes, prev, pager, next" :page-sizes="[20, 50, 100]" :total="total" @current-change="fetchNotifications" @size-change="handlePageSizeChange" />
      </div>
    </el-card>

    <el-dialog v-model="sendDialog.visible" title="发送通知" width="560px">
      <el-form :model="sendDialog" label-width="96px">
        <el-form-item label="标题">
          <el-input v-model.trim="sendDialog.title" maxlength="255" show-word-limit placeholder="请输入消息标题" />
        </el-form-item>
        <el-form-item label="内容">
          <el-input v-model.trim="sendDialog.content" type="textarea" :rows="5" maxlength="2000" show-word-limit placeholder="请输入通知内容" />
        </el-form-item>
        <el-form-item label="目标对象">
          <el-select v-model="sendDialog.target_scope" placeholder="请选择接收人类型">
            <el-option v-for="option in targetScopeOptions" :key="option.value" :label="option.label" :value="option.value" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="sendDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="sendLoading" @click="submitSendDialog">发送</el-button>
      </template>
    </el-dialog>
  </MainLayout>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { Plus } from '@element-plus/icons-vue';

import { emitNotificationChanged, getNotifications, markAllNotificationsRead, markNotificationRead, sendAdminNotification } from '../api/notification';
import MainLayout from '../layouts/MainLayout.vue';
import { hasAnyRole } from '../utils/auth';
import { formatDateTime } from '../utils/common';

const router = useRouter();
const loading = ref(false);
const total = ref(0);
const notifications = ref([]);
const isAdmin = hasAnyRole(['admin']);
const sendLoading = ref(false);
const sendDialog = reactive({ visible: false, title: '', content: '', target_scope: 'OPERATIONS' });
const lastAdminSendCount = ref(null);
const targetScopeOptions = [
  { label: '运营可读', value: 'OPERATIONS' },
  { label: '采购员可读', value: 'PURCHASER' },
  { label: '运营+采购员可读', value: 'BOTH' }
];
const hasUnread = computed(() => notifications.value.some((item) => !isNotificationRead(item) && item.popup_required !== 1));
const userNotifications = computed(() => notifications.value.filter((item) => !isSystemNotification(item)));
const systemNotifications = computed(() => notifications.value.filter((item) => isSystemNotification(item)));
const userUnreadCount = computed(() => userNotifications.value.filter((item) => !isNotificationRead(item)).length);
const systemUnreadCount = computed(() => systemNotifications.value.filter((item) => !isNotificationRead(item)).length);
const query = reactive({ page: 1, page_size: 50 });

const systemContentPrefixes = ['系统', '系统定时任务'];
const systemTitlePrefixes = ['系统', '系统告警', '冰拓'];

function isSystemNotification(item) {
  if (!item) {
    return false;
  }
  if (item.popup_required === 1 || item.notify_type === 'ADMIN_MANUAL_NOTICE' || item.notify_type === 'CAPTCHA_BALANCE_LOW') {
    return true;
  }
  const title = String(item.notify_title || '').trim();
  const content = String(item.notify_content || '').trim();
  return systemContentPrefixes.some((prefix) => content.startsWith(prefix)) || systemTitlePrefixes.some((prefix) => title.startsWith(prefix));
}

function isNotificationRead(item) {
  return Number(item?.is_read) === 1;
}

function shouldShowNotificationAction(row) {
  return Boolean(row?.order_id || !isNotificationRead(row));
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

function getNotificationActionText(row) {
  if (row.order_id) {
    return '\u67e5\u770b\u8ba2\u5355';
  }
  if (row.popup_required === 1 && !isNotificationRead(row)) {
    return '\u6211\u5df2\u77e5\u6653';
  }
  if (!isNotificationRead(row)) {
    return '\u6807\u8bb0\u5df2\u8bfb';
  }
  return '';
}

function openSendDialog() {
  sendDialog.visible = true;
  sendDialog.title = '';
  sendDialog.content = '';
  sendDialog.target_scope = 'OPERATIONS';
}

async function submitSendDialog() {
  const title = String(sendDialog.title || '').trim();
  const content = String(sendDialog.content || '').trim();
  if (!title) {
    ElMessage.warning('请输入标题');
    return;
  }
  if (!content) {
    ElMessage.warning('请输入内容');
    return;
  }
  sendLoading.value = true;
  try {
    const response = await sendAdminNotification({ title, content, target_scope: sendDialog.target_scope });
    lastAdminSendCount.value = Number(response.created_count || 0);
    ElMessage.success('本次发布了 ' + lastAdminSendCount.value + ' 条通知');
    sendDialog.visible = false;
    sendDialog.title = '';
    sendDialog.content = '';
    sendDialog.target_scope = 'OPERATIONS';
    await fetchNotifications();
    emitNotificationChanged();
  } finally {
    sendLoading.value = false;
  }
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
  if (!isNotificationRead(row)) {
    const response = await markNotificationRead(row.id);
    const updated = response.item;
    notifications.value = notifications.value.map((item) => (item.id === updated.id ? updated : item));
    emitNotificationChanged();
    row = updated;
  }
  if (row.order_id) {
    router.push({ path: '/orders', query: { orderId: String(row.order_id), notificationId: String(row.id) } });
  }
}

onMounted(fetchNotifications);
</script>

<style scoped>
.notification-card { border-radius: 22px; border: 1px solid #e7dccd; background: rgba(255, 255, 255, 0.92); }
.section-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 18px; }
.section-head h3 { margin: 0 0 6px; font-size: 20px; color: #2b3e4e; }
.section-head p { margin: 0; color: #7a8795; }
.header-actions { display: flex; align-items: center; gap: 12px; }
.notification-columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.message-column { min-width: 0; padding: 14px; border: 1px solid #ecf1f8; border-radius: 18px; background: linear-gradient(180deg, rgba(248, 250, 254, 0.94), rgba(255, 255, 255, 0.98)); }
.message-column__head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.message-column__head strong { display: block; color: #24364a; font-size: 16px; }
.message-column__head span { color: #8190a6; font-size: 13px; }
.message-list { display: grid; gap: 12px; }
.message-item { padding: 14px 15px; border: 1px solid #e8eef7; border-radius: 16px; background: #fff; cursor: pointer; transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease; }
.message-item:hover { transform: translateY(-1px); border-color: #cfdcf0; box-shadow: 0 12px 24px rgba(71, 103, 153, 0.08); }
.message-item.is-unread { border-color: #cfe0ff; box-shadow: 0 0 0 1px rgba(89, 146, 255, 0.08); }
.message-item.is-system.is-unread { border-color: #f4d7ad; box-shadow: 0 0 0 1px rgba(234, 148, 27, 0.08); }
.message-item__head, .message-item__footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.message-item__meta { display: flex; align-items: center; gap: 10px; min-width: 0; }
.message-item__type { min-width: 0; overflow: hidden; color: #26384f; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.message-item time { flex: 0 0 auto; color: #9aa6b5; font-size: 12px; }
.message-item__content { margin: 12px 0; color: #596a80; line-height: 1.65; word-break: break-word; }
.order-no-cell { color: #8a98a9; font-size: 13px; }
.pager { display: flex; justify-content: flex-end; margin-top: 18px; }
@media (max-width: 920px) { .section-head, .message-item__head, .message-item__footer { align-items: flex-start; flex-direction: column; } .notification-columns { grid-template-columns: 1fr; } }
</style>
