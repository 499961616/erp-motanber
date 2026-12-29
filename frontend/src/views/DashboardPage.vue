<template>
  <MainLayout>
    <div class="dashboard-page">
      <section class="page-header">
        <div class="page-header__copy">
          <h1>业务监控总览</h1>
          <p>订单、库存、同步与通知统一汇总，优先展示团队最需要关注的异常和节奏变化。</p>
        </div>

        <div class="page-header__actions">
          <el-button class="page-header__refresh" :loading="dashboardLoading || notificationLoading" @click="refreshAll">
            <el-icon><RefreshRight /></el-icon>
            刷新
          </el-button>
          <span class="page-header__timestamp">最后更新时间：{{ lastUpdatedText }}</span>
        </div>
      </section>

      <el-alert
        v-if="dashboardError"
        :title="dashboardError"
        type="error"
        show-icon
        :closable="false"
      />

      <section class="kpi-grid">
        <article v-for="item in dashboardSummaryCards" :key="item.label" class="kpi-card" :class="item.tone">
          <div class="kpi-card__main">
            <div class="kpi-card__label">
              <span>{{ item.label }}</span>
            </div>
            <strong
              :class="{ 'kpi-card__value--link': !!item.onClick }"
              @click="item.onClick?.()"
            >
              {{ item.value }}
            </strong>
            <div class="kpi-card__meta">
              <span>{{ item.metaLeft }}</span>
              <button
                v-if="item.metaAction"
                class="kpi-card__meta-action"
                type="button"
                :class="item.metaTone"
                @click.stop="item.metaAction"
              >
                {{ item.metaRight }}
              </button>
              <em v-else :class="item.metaTone">{{ item.metaRight }}</em>
            </div>
          </div>

          <div class="kpi-card__icon">
            <el-icon><component :is="item.icon" /></el-icon>
          </div>
        </article>
      </section>

      <section class="content-grid" :class="{ 'content-grid--ops-hidden': !canViewOpsPages }">
        <div class="dashboard-column dashboard-column--left">
        <el-card shadow="never" class="panel-card order-panel">
          <template #header>
            <div class="panel-head">
              <div>
                <strong>订单状态总览</strong>
                <p>快速识别当前订单主要堆积在哪一环。</p>
              </div>
              <div class="panel-head__actions">
                <div class="panel-head__quick-ranges">
                  <el-button
                    v-for="item in orderStatusQuickRanges"
                    :key="item.value"
                    size="small"
                    :type="orderStatusActivePreset === item.value ? 'primary' : 'default'"
                    :plain="orderStatusActivePreset !== item.value"
                    @click="applyOrderStatusPreset(item.value)"
                  >
                    {{ item.label }}
                  </el-button>
                </div>
                <el-date-picker
                  v-model="orderStatusDateRange"
                  type="daterange"
                  unlink-panels
                  range-separator="至"
                  start-placeholder="开始日期"
                  end-placeholder="结束日期"
                  value-format="YYYY-MM-DD"
                  clearable
                  class="panel-head__daterange"
                  @change="handleOrderStatusDateChange"
                />
                <el-button link type="primary" @click="goToOrders">
                查看全部订单
                <el-icon><ArrowRight /></el-icon>
                </el-button>
              </div>
            </div>
          </template>

          <el-skeleton v-if="dashboardLoading && !hasDashboardData" :rows="6" animated />
          <el-empty v-else-if="!statusPanels.length" description="暂无订单状态数据" />
          <template v-else>
            <div class="status-overview-shell">
              <div class="status-overview" :style="{ '--status-count': statusPanels.length }">
                <article
                  v-for="item in statusPanels"
                  :key="item.status"
                  class="status-stage status-stage--link"
                  @click="goToOrdersByStatuses(item)"
                >
                  <span class="status-stage__label">{{ item.label }}</span>
                  <div class="status-stage__badge" :class="item.tone">
                    <svg
                      v-if="item.iconDef"
                      viewBox="0 0 24 24"
                      class="status-stage__icon"
                      aria-hidden="true"
                    >
                      <rect
                        v-for="(shape, index) in item.iconDef.rects"
                        :key="`rect-${item.status}-${index}`"
                        v-bind="shape"
                      />
                      <path
                        v-for="(shape, index) in item.iconDef.paths"
                        :key="`path-${item.status}-${index}`"
                        :d="shape.d"
                      />
                      <line
                        v-for="(shape, index) in item.iconDef.lines"
                        :key="`line-${item.status}-${index}`"
                        v-bind="shape"
                      />
                      <polyline
                        v-for="(shape, index) in item.iconDef.polylines"
                        :key="`poly-${item.status}-${index}`"
                        :points="shape.points"
                      />
                      <circle
                        v-for="(shape, index) in item.iconDef.circles"
                        :key="`circle-${item.status}-${index}`"
                        v-bind="shape"
                      />
                    </svg>
                  </div>
                  <strong>{{ formatNumber(item.count) }}</strong>
                  <span class="status-stage__percent">{{ formatPercent(item.percentage) }}</span>
                </article>
              </div>

              <div class="status-track" :style="{ '--status-count': statusPanels.length }">
                <div class="status-track__line"></div>
                <div v-for="item in statusPanels" :key="`${item.status}-track`" class="status-track__stop">
                  <span class="status-track__dot" :class="item.tone"></span>
                </div>
              </div>
            </div>
          </template>
        </el-card>

        <el-card shadow="never" class="panel-card inventory-panel">
          <template #header>
            <div class="panel-head">
              <div>
                <strong>库存健康度</strong>
                <p>关注现货、在途以及低库存 SKU 明细。</p>
              </div>
              <el-button v-if="canViewOpsPages" link type="primary" @click="goToInventory">
                更多库存分析
                <el-icon><ArrowRight /></el-icon>
              </el-button>
            </div>
          </template>

          <el-skeleton v-if="dashboardLoading && !hasDashboardData" :rows="7" animated />
          <template v-else>
            <div class="inventory-summary">
              <article class="inventory-stat-card">
                <div class="inventory-stat-card__copy">
                  <span>现货库存总量</span>
                  <strong>{{ formatNumber(inventoryHealth.total_current_qty) }}</strong>
                  <em>全局现货快照</em>
                </div>
                <svg viewBox="0 0 120 42" class="sparkline" aria-hidden="true">
                  <polyline :points="sparklinePoints(currentStockSparkline)" class="sparkline__line sparkline__line--green" />
                </svg>
              </article>

              <article class="inventory-stat-card">
                <div class="inventory-stat-card__copy">
                  <span>在途库存总量</span>
                  <strong>{{ formatNumber(inventoryHealth.total_in_transit_qty) }}</strong>
                  <em>待入仓数量汇总</em>
                </div>
                <svg viewBox="0 0 120 42" class="sparkline" aria-hidden="true">
                  <polyline :points="sparklinePoints(transitStockSparkline)" class="sparkline__line sparkline__line--blue" />
                </svg>
              </article>
            </div>

            <div class="table-card">
              <div class="table-card__title">低库存 SKU（现货不足安全库存）</div>
              <el-empty v-if="!inventoryHealth.low_stock_items.length" description="暂无低库存 SKU" />
              <template v-else>
                <div class="inventory-table-wrap">
                  <table class="inventory-table">
                    <thead>
                      <tr>
                        <th>产品</th>
                        <th>SKU</th>
                        <th>颜色</th>
                        <th>国家</th>
                        <th>仓区</th>
                        <th>现货</th>
                        <th>在途</th>
                        <th>安全库存</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="item in inventoryHealth.low_stock_items" :key="`${item.product_code}-${item.color}-${item.country}-${item.warehouse_region}`">
                        <td class="inventory-table__product">
                          <span class="inventory-table__warn" :class="{ 'is-critical': item.current_qty <= 3 }"></span>
                          <el-popover
                            v-if="getLowStockImageUrl(item)"
                            placement="right"
                            trigger="hover"
                            :width="320"
                            popper-class="dashboard-image-popover"
                          >
                            <template #reference>
                              <span class="inventory-table__thumb-wrap">
                                <el-image
                                  :src="getLowStockImageUrl(item)"
                                  :alt="item.product_name"
                                  fit="cover"
                                  class="inventory-table__thumb"
                                />
                              </span>
                            </template>
                            <img
                              :src="getLowStockImageUrl(item)"
                              :alt="item.product_name"
                              class="inventory-table__preview"
                            />
                          </el-popover>
                          <span class="inventory-table__name">{{ item.product_name }}</span>
                        </td>
                        <td>{{ item.product_code }}</td>
                        <td>{{ item.color }}</td>
                        <td>{{ item.country }}</td>
                        <td>{{ item.warehouse_region }}</td>
                        <td class="inventory-table__qty" :class="{ 'is-critical': item.current_qty <= 3 }">{{ formatNumber(item.current_qty) }}</td>
                        <td class="inventory-table__qty">{{ formatNumber(item.in_transit_qty) }}</td>
                        <td class="inventory-table__qty">{{ lowStockThreshold }}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <div class="table-card__footer">
                  <span>共 {{ inventoryHealth.low_stock_total }} 条</span>
                  <el-pagination
                    size="small"
                    layout="prev, pager, next"
                    :current-page="inventoryHealth.low_stock_page || lowStockPage"
                    :page-size="inventoryHealth.low_stock_page_size || 10"
                    :total="inventoryHealth.low_stock_total || 0"
                    @current-change="handleLowStockPageChange"
                  />
                </div>
              </template>
            </div>
          </template>
        </el-card>
        </div>

        <div class="dashboard-column dashboard-column--right">
        <el-card v-if="canViewOpsPages" shadow="never" class="panel-card payment-panel">
          <template #header>
            <div class="panel-head">
              <div>
                <strong>付款状态总览</strong>
                <p>快速查看订单付款进度，聚焦未付款与部分付款订单。</p>
              </div>
              <el-button link type="primary" @click="goToOrdersByPaymentStatus()">
                查看全部订单
                <el-icon><ArrowRight /></el-icon>
              </el-button>
            </div>
          </template>

          <el-skeleton v-if="dashboardLoading && !hasDashboardData" :rows="4" animated />
          <el-empty v-else-if="!paymentStatusPanels.length" description="暂无付款状态数据" />
          <div v-else class="payment-overview">
            <article
              v-for="item in paymentStatusPanels"
              :key="item.status"
              class="payment-card"
              :class="item.tone"
              @click="goToOrdersByPaymentStatus(item.status)"
            >
              <div class="payment-card__head">
                <span>{{ item.label }}</span>
                <em>{{ formatPercent(item.percentage) }}</em>
              </div>
              <strong>{{ formatNumber(item.count) }}</strong>
              <p>{{ item.helper }}</p>
            </article>
          </div>
        </el-card>

        <el-card v-if="canViewOpsPages" shadow="never" class="panel-card sync-panel">
          <template #header>
            <div class="panel-head">
              <div>
                <strong>同步健康度</strong>
                <p>同步总状态与近期异常集中查看。</p>
              </div>
              <el-button v-if="canViewOpsPages" link type="primary" @click="goToSystemSettings">
                更多
                <el-icon><ArrowRight /></el-icon>
              </el-button>
            </div>
          </template>

          <el-skeleton v-if="dashboardLoading && !hasDashboardData" :rows="8" animated />
          <template v-else>
            <div class="sync-layout">
              <div class="sync-systems">
                <article v-for="item in syncCards" :key="item.key" class="sync-system-card">
                  <div class="sync-system-card__head">
                    <div>
                      <strong>{{ item.title }}</strong>
                      <p>总体状态 <span :class="item.isHealthy ? 'text-success' : 'text-danger'">{{ item.isHealthy ? "正常" : "关注" }}</span></p>
                    </div>
                    <el-icon class="sync-system-card__icon"><Connection /></el-icon>
                  </div>

                  <div class="sync-system-card__grid">
                    <div v-for="metric in item.metrics" :key="metric.label" class="sync-system-card__metric">
                      <span>{{ metric.label }}</span>
                      <strong :class="metric.tone">{{ formatNumber(metric.value) }}</strong>
                    </div>
                  </div>
                </article>
              </div>

              <div class="sync-events">
                <div class="sync-events__head">
                  <strong>近期同步异常</strong>
                  <span>{{ syncAnomalies.length }} 条</span>
                </div>

                <div v-if="syncAnomalies.length" class="sync-events__table">
                  <div class="sync-events__row sync-events__row--head">
                    <span>时间</span>
                    <span>系统</span>
                    <span>消息</span>
                    <span>结果</span>
                  </div>
                  <div v-for="item in syncAnomalies" :key="item.id" class="sync-events__row">
                    <span>{{ item.time }}</span>
                    <span>{{ item.system }}</span>
                    <span class="sync-events__message">{{ item.message }}</span>
                    <span class="sync-result-tag" :class="item.tagTone">{{ item.result }}</span>
                  </div>
                </div>
                <el-empty v-else description="近期暂无同步异常" />
              </div>
            </div>
          </template>
        </el-card>

        <el-card shadow="never" class="panel-card notification-panel">
          <template #header>
            <div class="panel-head">
              <div>
                <strong>我的通知</strong>
                <p>保留个人口径，显示当前账号未读与最近提醒。</p>
              </div>
              <div class="panel-head__actions">
                <span class="notification-total">{{ formatNumber(notificationUnreadTotal) }}</span>
                <el-button
                  v-if="notificationUnreadTotal > 0"
                  link
                  type="primary"
                  :loading="markingAllRead"
                  @click="handleReadAllNotifications"
                >
                  全部已读
                </el-button>
                <el-button link type="primary" @click="goToNotifications">
                  更多
                  <el-icon><ArrowRight /></el-icon>
                </el-button>
              </div>
            </div>
          </template>

          <el-alert
            v-if="notificationsError"
            :title="notificationsError"
            type="warning"
            show-icon
            :closable="false"
            class="notification-panel__alert"
          />
          <el-skeleton v-if="notificationLoading && !visibleNotifications.length" :rows="5" animated />
          <el-empty v-else-if="!visibleNotifications.length" description="暂无站内提醒" />
          <div v-else class="notification-list">
            <article
              v-for="item in visibleNotifications"
              :key="item.id"
              class="notification-row notification-row--clickable"
              @click="openNotificationOrder(item)"
            >
              <div class="notification-row__icon" :class="notificationMeta(item).tone">
                {{ notificationMeta(item).symbol }}
              </div>

              <div class="notification-row__content">
                <div class="notification-row__title">
                  <span class="notification-row__type" :class="notificationMeta(item).tone">{{ notificationMeta(item).label }}</span>
                  <strong>{{ item.notify_title || "系统提醒" }}</strong>
                </div>
                <p>{{ item.notify_content || "-" }}</p>
              </div>

              <div class="notification-row__side">
                <span>{{ formatClock(item.created_at) }}</span>
                <i v-if="item.is_read !== 1" class="notification-row__dot"></i>
              </div>
            </article>
          </div>
        </el-card>
        </div>
      </section>
      <el-dialog
        v-model="thresholdDialog.visible"
        title="修改阈值"
        width="420px"
        class="threshold-dialog"
        destroy-on-close
      >
        <div class="threshold-dialog__intro">
          请输入低库存 SKU 阈值，系统会筛选出现货小于等于该值的商品。
        </div>
        <el-form label-position="top">
          <el-form-item label="低库存阈值">
            <el-input-number
              v-model="thresholdDialog.value"
              :min="1"
              :step="1"
              :precision="0"
              controls-position="right"
              class="threshold-dialog__input"
            />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="closeThresholdDialog">取消</el-button>
          <el-button type="primary" :loading="thresholdDialog.submitting" @click="submitThresholdDialog">
            确认
          </el-button>
        </template>
      </el-dialog>
    </div>
  </MainLayout>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  ArrowRight,
  Bell,
  Box,
  Connection,
  DataAnalysis,
  DocumentAdd,
  RefreshRight,
  WarningFilled
} from "@element-plus/icons-vue";
import { useRouter } from "vue-router";

import { getOrderFormOptions } from "../api/config";
import { getDashboardOverview } from "../api/dashboard";
import {
  emitNotificationChanged,
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead
} from "../api/notification";
import MainLayout from "../layouts/MainLayout.vue";
import { hasAnyRole } from "../utils/auth";
import { formatDateTime, getPublicFileUrl } from "../utils/common";

const router = useRouter();
const dashboardLoading = ref(false);
const notificationLoading = ref(false);
const markingAllRead = ref(false);
const dashboardError = ref("");
const notificationsError = ref("");
const lastUpdatedAt = ref("");
const overview = ref(null);
const notifications = ref([]);
const notificationUnreadTotal = ref(0);
const orderStatusDateRange = ref([]);
const orderStatusActivePreset = ref("");
const lowStockPage = ref(1);
const lowStockThreshold = ref(10);
const productTree = ref([]);
const thresholdDialog = reactive({
  visible: false,
  value: 10,
  submitting: false
});

const orderStatusQuickRanges = [
  { label: "今天", value: "today" },
  { label: "昨天", value: "yesterday" },
  { label: "7天", value: "7d" },
  { label: "30天", value: "30d" },
  { label: "90天", value: "90d" }
];

const canViewOpsPages = hasAnyRole(["admin", "purchaser"]);

const currentStockSparkline = [28, 46, 34, 55, 41, 50, 44, 64, 58, 72, 90, 74, 68, 76, 94];
const transitStockSparkline = [20, 30, 24, 38, 26, 34, 28, 42, 36, 48, 66, 54, 58, 62, 80];

let refreshTimer = null;
let unmounted = false;

const fallbackOverview = {
  summary: {
    today_order_count: 0,
    in_progress_order_count: 0,
    low_stock_count: 0,
    pending_admin_confirm_order_count: 0
  },
  payment_status_overview: [],
  order_status_breakdown: [],
  inventory_health: {
    total_current_qty: 0,
    total_in_transit_qty: 0,
    low_stock_total: 0,
    low_stock_page: 1,
    low_stock_page_size: 10,
    low_stock_items: []
  },
  sync_health: {
    erp: { status_counts: {} },
    transit: { status_counts: {} }
  },
  exception_lists: {
    erp_recent_failed_jobs: [],
    transit_recent_failed_logs: []
  }
};

const statusBadgeIconMap = {
  order: {
    rects: [{ x: 6, y: 4.5, width: 10, height: 13, rx: 2 }],
    paths: [],
    lines: [
      { x1: 9, y1: 8, x2: 13, y2: 8 },
      { x1: 9, y1: 11, x2: 13, y2: 11 },
      { x1: 17, y1: 14.5, x2: 17, y2: 17.5 },
      { x1: 15.5, y1: 16, x2: 18.5, y2: 16 }
    ],
    polylines: [],
    circles: [{ cx: 17, cy: 16, r: 3 }]
  },
  schedule: {
    rects: [{ x: 7, y: 6, width: 10, height: 11, rx: 2 }],
    paths: [{ d: "M9 6V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v1" }],
    lines: [
      { x1: 9.5, y1: 10, x2: 14.5, y2: 10 },
      { x1: 9.5, y1: 13, x2: 14.5, y2: 13 }
    ],
    polylines: [],
    circles: []
  },
  production: {
    rects: [
      { x: 4.5, y: 11, width: 4.5, height: 5.5, rx: 1 },
      { x: 9.75, y: 8.5, width: 4.5, height: 8, rx: 1 },
      { x: 15, y: 10.5, width: 4.5, height: 6, rx: 1 }
    ],
    paths: [],
    lines: [
      { x1: 6.75, y1: 11, x2: 6.75, y2: 8.8 },
      { x1: 12, y1: 8.5, x2: 12, y2: 6.3 },
      { x1: 17.25, y1: 10.5, x2: 17.25, y2: 8.3 }
    ],
    polylines: [],
    circles: []
  },
  truck: {
    rects: [{ x: 5, y: 9, width: 8, height: 6, rx: 1.5 }],
    paths: [{ d: "M13 11h3l2 2v2h-5Z" }],
    lines: [],
    polylines: [],
    circles: [{ cx: 8, cy: 17, r: 1.5 }, { cx: 16, cy: 17, r: 1.5 }]
  },
  warehouse: {
    rects: [{ x: 8.5, y: 12, width: 7, height: 5, rx: 1 }],
    paths: [
      { d: "M4.5 10.5 12 5l7.5 5.5" },
      { d: "M6.5 10.5V18h11v-7.5" }
    ],
    lines: [{ x1: 12, y1: 12, x2: 12, y2: 17 }],
    polylines: [],
    circles: []
  },
  shipment: {
    rects: [{ x: 8, y: 8, width: 8, height: 8, rx: 1.5 }],
    paths: [],
    lines: [
      { x1: 8, y1: 12, x2: 16, y2: 12 },
      { x1: 12, y1: 8, x2: 12, y2: 16 },
      { x1: 4.5, y1: 10, x2: 7, y2: 10 },
      { x1: 4, y1: 13, x2: 7, y2: 13 }
    ],
    polylines: [],
    circles: []
  },
  depot: {
    rects: [{ x: 6.5, y: 10.5, width: 11, height: 7, rx: 1.5 }],
    paths: [{ d: "M6.5 10.5 12 7l5.5 3.5" }],
    lines: [
      { x1: 12, y1: 7, x2: 12, y2: 17.5 },
      { x1: 9.5, y1: 13.5, x2: 14.5, y2: 13.5 }
    ],
    polylines: [],
    circles: []
  },
  success: {
    rects: [],
    paths: [],
    lines: [],
    polylines: [{ points: "9.2,12.4 11.3,14.5 15.6,10.2" }],
    circles: [{ cx: 12, cy: 12, r: 6.5 }]
  },
  cancel: {
    rects: [],
    paths: [],
    lines: [
      { x1: 9.3, y1: 9.3, x2: 14.7, y2: 14.7 },
      { x1: 14.7, y1: 9.3, x2: 9.3, y2: 14.7 }
    ],
    polylines: [],
    circles: [{ cx: 12, cy: 12, r: 6.5 }]
  }
};

const orderStatusPresentation = [
  { status: "CREATED", statuses: ["CREATED"], label: "已下单", tone: "is-blue", icon: "order" },
  { status: "SCHEDULING", statuses: ["SCHEDULING"], label: "排产中", tone: "is-orange", icon: "schedule" },
  { status: "IN_PRODUCTION", statuses: ["IN_PRODUCTION"], label: "生产中", tone: "is-amber", icon: "production" },
  { status: "WAIT_FACTORY_SHIPMENT", statuses: ["WAIT_FACTORY_SHIPMENT"], label: "待工厂发货", tone: "is-cyan", icon: "truck" },
  { status: "FACTORY_SHIPPED", statuses: ["FACTORY_SHIPPED"], label: "工厂已发货", tone: "is-violet", icon: "truck" },
  { status: "ARRIVED_DOMESTIC_WAREHOUSE", statuses: ["ARRIVED_DOMESTIC_WAREHOUSE"], label: "已到国内仓", tone: "is-cyan", icon: "warehouse" },
  { status: "OVERSEAS_SHIPPED", statuses: ["OVERSEAS_SHIPPED"], label: "海外已发货", tone: "is-blue-soft", icon: "shipment" },
  { status: "OVERSEAS_ARRIVED", statuses: ["OVERSEAS_ARRIVED"], label: "海外已到仓", tone: "is-pink", icon: "depot" },
  { status: "OVERSEAS_WAREHOUSE_CONFIRMED", statuses: ["OVERSEAS_WAREHOUSE_CONFIRMED"], label: "海外仓入仓已确认", tone: "is-pink", icon: "depot" },
  { status: "DOMESTIC_FINISHED", statuses: ["DOMESTIC_FINISHED", "READY_STOCK_DIRECT"], label: "已完成", tone: "is-green", icon: "success" },
  { status: "CANCELLED", statuses: ["CANCELLED"], label: "已取消", tone: "is-slate", icon: "cancel" }
];

const hasDashboardData = computed(() => overview.value !== null);
const dashboardData = computed(() => overview.value || fallbackOverview);
const summary = computed(() => dashboardData.value.summary || fallbackOverview.summary);
const paymentStatusOverview = computed(() => dashboardData.value.payment_status_overview || fallbackOverview.payment_status_overview);
const inventoryHealth = computed(() => dashboardData.value.inventory_health || fallbackOverview.inventory_health);
const syncHealth = computed(() => dashboardData.value.sync_health || fallbackOverview.sync_health);
const erpFailedJobs = computed(() => dashboardData.value.exception_lists?.erp_recent_failed_jobs || []);
const transitFailedLogs = computed(() => dashboardData.value.exception_lists?.transit_recent_failed_logs || []);
const visibleNotifications = computed(() => notifications.value.slice(0, 5));
const lastUpdatedText = computed(() => lastUpdatedAt.value || "尚未更新");

const productImageBySku = computed(() => {
  const imageMap = new Map();
  for (const product of productTree.value || []) {
    for (const sku of product.sku_items || []) {
      const key = `${sku.product_code}::${sku.color}`;
      if (sku.image_url && !imageMap.has(key)) {
        imageMap.set(key, sku.image_url);
      }
    }
  }
  return imageMap;
});

const rawOrderStatusMap = computed(() =>
  new Map((dashboardData.value.order_status_breakdown || []).map((item) => [item.status, item]))
);

const totalOrderCount = computed(() =>
  (dashboardData.value.order_status_breakdown || []).reduce(
    (total, item) => total + Number(item.count || 0),
    0
  )
);

const statusPanels = computed(() =>
  orderStatusPresentation.map((item) => {
    const count = (item.statuses || [item.status]).reduce((total, status) => {
      const matched = rawOrderStatusMap.value.get(status);
      return total + Number(matched?.count || 0);
    }, 0);
    return {
      ...item,
      iconDef: statusBadgeIconMap[item.icon] || statusBadgeIconMap.order,
      count,
      percentage: totalOrderCount.value ? (count / totalOrderCount.value) * 100 : 0
    };
  })
);

const summaryCards = computed(() => [
  {
    label: "今日新建订单",
    value: formatNumber(summary.value.today_order_count),
    metaLeft: "按日快照",
    metaRight: "全局统计",
    metaTone: "is-neutral",
    icon: DocumentAdd,
    tone: "is-blue",
    onClick: goToTodayOrders
  },
  {
    label: "进行中订单",
    value: formatNumber(summary.value.in_progress_order_count),
    metaLeft: "实时统计",
    metaRight: "处理中",
    metaTone: "is-success",
    icon: Box,
    tone: "is-green"
  },
  {
    label: "低库存SKU",
    value: formatNumber(summary.value.low_stock_count),
    metaLeft: `阈值 ≤ ${formatNumber(lowStockThreshold.value)}`,
    metaRight: "修改阈值",
    metaTone: "is-warning",
    icon: Box,
    tone: "is-orange",
    onClick: goToInventory,
    metaAction: openThresholdDialog
  },
  {
    label: "24小时同步异常",
    value: formatNumber(summary.value.sync_issue_count_24h),
    metaLeft: "近24小时",
    metaRight: "失败与部分失败",
    metaTone: "is-danger",
    icon: WarningFilled,
    tone: "is-red"
  }
]);

const dashboardSummaryCards = computed(() => {
  const cards = summaryCards.value.slice();
  if (!cards[3]) {
    return cards;
  }
  const pendingConfirmCard = {
    ...cards[3],
    label: "\u5f85\u7ba1\u7406\u5458\u786e\u8ba4",
    value: formatNumber(summary.value.pending_admin_confirm_order_count),
    metaLeft: "\u5df2\u4e0b\u5355\u5f85\u786e\u8ba4",
    metaRight: "\u7b49\u5f85\u7ba1\u7406\u5458\u5904\u7406",
    icon: DocumentAdd,
    onClick: goToPendingAdminConfirmOrders
  };
  return [cards[0], pendingConfirmCard, cards[1], cards[2]].filter(Boolean);
});

const paymentStatusToneMap = {
  UNPAID: "is-danger",
  PARTIAL_PAID: "is-warning",
  PAID: "is-success"
};

const paymentStatusHelperMap = {
  UNPAID: "待财务跟进",
  PARTIAL_PAID: "待补齐尾款",
  PAID: "已完成付款"
};

const paymentStatusPanels = computed(() =>
  paymentStatusOverview.value.map((item) => ({
    ...item,
    tone: paymentStatusToneMap[item.status] || "is-primary",
    helper: paymentStatusHelperMap[item.status] || "付款状态汇总"
  }))
);

const syncCards = computed(() => {
  const erpCounts = syncHealth.value.erp?.status_counts || {};
  const transitCounts = syncHealth.value.transit?.status_counts || {};
  const erpAlerts = Number(erpCounts.FAILED || 0) + Number(erpCounts.PARTIAL_FAILED || 0);
  const transitAlerts = Number(transitCounts.FAILED || 0);

  return [
    {
      key: "erp",
      title: "ERP同步",
      isHealthy: erpAlerts === 0,
      metrics: [
        { label: "成功", value: erpCounts.SUCCESS || 0, tone: "text-success" },
        { label: "运行中", value: erpCounts.RUNNING || 0, tone: "text-primary" },
        { label: "部分失败", value: erpCounts.PARTIAL_FAILED || 0, tone: "text-warning" },
        { label: "失败", value: erpCounts.FAILED || 0, tone: "text-danger" }
      ]
    },
    {
      key: "transit",
      title: "中转仓同步",
      isHealthy: transitAlerts === 0,
      metrics: [
        { label: "成功", value: transitCounts.SUCCESS || 0, tone: "text-success" },
        { label: "未匹配", value: transitCounts.NO_MATCH || 0, tone: "text-warning" },
        { label: "已跳过", value: Number(transitCounts.SKIPPED || 0) + Number(transitCounts.IGNORED || 0), tone: "text-primary" },
        { label: "失败", value: transitCounts.FAILED || 0, tone: "text-danger" }
      ]
    }
  ];
});

const syncAnomalies = computed(() => {
  const erpItems = erpFailedJobs.value.map((item) => ({
    id: `erp-${item.id}`,
    time: item.started_at || "-",
    system: "ERP同步",
    message: item.error_message || `失败行数 ${formatNumber(item.failed_rows)} / ${formatNumber(item.total_rows)}`,
    result: item.status === "PARTIAL_FAILED" ? "部分失败" : "失败",
    tagTone: item.status === "PARTIAL_FAILED" ? "is-warning" : "is-danger"
  }));
  const transitItems = transitFailedLogs.value.map((item) => ({
    id: `transit-${item.id}`,
    time: item.started_at || "-",
    system: "中转仓同步",
    message: item.message || "未返回异常说明",
    result: "失败",
    tagTone: "is-danger"
  }));
  return [...erpItems, ...transitItems]
    .sort((left, right) => parseDateValue(right.time) - parseDateValue(left.time))
    .slice(0, 5);
});

function parseDateValue(value) {
  return value ? new Date(String(value).replace(" ", "T")).getTime() || 0 : 0;
}

function formatRangeDate(date) {
  const year = date.getFullYear();
  const month = `${date.getMonth() + 1}`.padStart(2, "0");
  const day = `${date.getDate()}`.padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function shiftDate(baseDate, days) {
  const date = new Date(baseDate);
  date.setDate(date.getDate() + days);
  return date;
}

function buildPresetRange(value) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  if (value === "today") {
    const formatted = formatRangeDate(today);
    return [formatted, formatted];
  }

  if (value === "yesterday") {
    const yesterday = shiftDate(today, -1);
    const formatted = formatRangeDate(yesterday);
    return [formatted, formatted];
  }

  const daysMap = {
    "7d": 6,
    "30d": 29,
    "90d": 89
  };
  const offset = daysMap[value];
  if (offset == null) {
    return [];
  }

  return [formatRangeDate(shiftDate(today, -offset)), formatRangeDate(today)];
}

function syncOrderStatusActivePreset() {
  const currentRange = orderStatusDateRange.value || [];
  const matched = orderStatusQuickRanges.find((item) => {
    const presetRange = buildPresetRange(item.value);
    return presetRange[0] === currentRange[0] && presetRange[1] === currentRange[1];
  });
  orderStatusActivePreset.value = matched?.value || "";
}

function sparklinePoints(values) {
  if (!values.length) {
    return "";
  }
  const maxValue = Math.max(...values);
  const minValue = Math.min(...values);
  const span = maxValue - minValue || 1;
  return values
    .map((value, index) => {
      const x = (index / (values.length - 1 || 1)) * 120;
      const y = 38 - ((value - minValue) / span) * 28;
      return `${x},${y}`;
    })
    .join(" ");
}

function formatNumber(value) {
  return Number(value || 0).toLocaleString("zh-CN");
}

function formatPercent(value) {
  return `${Number(value || 0).toFixed(2)}%`;
}

function formatClock(value) {
  if (!value) {
    return "--:--";
  }
  return String(value).replace("T", " ").slice(11, 16);
}

function getLowStockImageUrl(item) {
  const exactSkuImage = productImageBySku.value.get(`${item.product_code}::${item.color}`);
  if (exactSkuImage) {
    return getPublicFileUrl(exactSkuImage);
  }

  const matchedProduct = (productTree.value || []).find((product) => {
    if (product.product_name === item.product_name) {
      return true;
    }
    return product.sku_items?.some((sku) => sku.product_code === item.product_code);
  });
  return matchedProduct?.image_url ? getPublicFileUrl(matchedProduct.image_url) : "";
}

function notificationMeta(item) {
  const map = {
    ORDER_STATUS_CHANGED: { label: "订单更新", symbol: "订", tone: "is-blue" },
    ORDER_PURCHASE_CONFIRMED: { label: "订单跟进", symbol: "单", tone: "is-cyan" },
    CAPTCHA_BALANCE_LOW: { label: "余额提醒", symbol: "余", tone: "is-orange" }
  };
  return map[item.notify_type] || { label: "系统通知", symbol: "系", tone: "is-slate" };
}

async function fetchOverview() {
  dashboardLoading.value = true;
  dashboardError.value = "";
  try {
    const [orderStartDate, orderEndDate] = orderStatusDateRange.value || [];
    overview.value = await getDashboardOverview({
      order_start_date: orderStartDate || undefined,
      order_end_date: orderEndDate || undefined,
      low_stock_threshold: lowStockThreshold.value,
      low_stock_page: lowStockPage.value
    });
    lastUpdatedAt.value = new Date().toLocaleString("zh-CN", { hour12: false });
  } catch {
    dashboardError.value = hasDashboardData.value
      ? "监控总览刷新失败，当前保留上一次成功加载的数据。"
      : "监控总览加载失败，请稍后重试。";
  } finally {
    dashboardLoading.value = false;
  }
}

function openThresholdDialog() {
  thresholdDialog.value = lowStockThreshold.value;
  thresholdDialog.visible = true;
}

function closeThresholdDialog() {
  thresholdDialog.visible = false;
  thresholdDialog.submitting = false;
}

async function submitThresholdDialog() {
  const nextThreshold = Number.parseInt(String(thresholdDialog.value || "").trim(), 10);
  if (!Number.isInteger(nextThreshold) || nextThreshold <= 0) {
    ElMessage.warning("请输入大于 0 的整数");
    return;
  }

  thresholdDialog.submitting = true;
  try {
    lowStockThreshold.value = nextThreshold;
    lowStockPage.value = 1;
    window.localStorage.setItem("dashboard-low-stock-threshold", String(nextThreshold));
    await fetchOverview();
    thresholdDialog.visible = false;
    ElMessage.success(`低库存阈值已更新为 ${nextThreshold}`);
  } finally {
    thresholdDialog.submitting = false;
  }
}

async function handleLowStockThresholdClick() {
  try {
    const { value } = await ElMessageBox.prompt(
      "请输入低库存 SKU 阈值，系统会筛选出现货小于等于该值的商品。",
      "修改阈值",
      {
        inputValue: String(lowStockThreshold.value),
        inputPlaceholder: "请输入大于 0 的整数，例如 200",
        confirmButtonText: "确认",
        cancelButtonText: "取消",
        inputPattern: /^[1-9]\d*$/,
        inputErrorMessage: "请输入大于 0 的整数"
      }
    );

    const nextThreshold = Number.parseInt(String(value || "").trim(), 10);
    if (!Number.isInteger(nextThreshold) || nextThreshold <= 0) {
      ElMessage.warning("请输入大于 0 的整数");
      return;
    }

    lowStockThreshold.value = nextThreshold;
    lowStockPage.value = 1;
    window.localStorage.setItem("dashboard-low-stock-threshold", String(nextThreshold));
    await fetchOverview();
    ElMessage.success(`低库存阈值已更新为 ${nextThreshold}`);
  } catch (error) {
    if (error !== "cancel" && error !== "close") {
      throw error;
    }
  }
}

function applyOrderStatusPreset(value) {
  orderStatusDateRange.value = buildPresetRange(value);
  orderStatusActivePreset.value = value;
  fetchOverview();
}

function handleOrderStatusDateChange() {
  syncOrderStatusActivePreset();
  fetchOverview();
}

function handleLowStockPageChange(page) {
  lowStockPage.value = page;
  fetchOverview();
}

async function fetchNotificationsList() {
  notificationLoading.value = true;
  notificationsError.value = "";
  try {
    const response = await getNotifications({
      page: 1,
      page_size: 8
    });
    notifications.value = response.items || [];
    notificationUnreadTotal.value = Number(response.unread_total || 0);
  } catch {
    notificationsError.value = notifications.value.length
      ? "提醒刷新失败，当前保留上一次成功加载的消息。"
      : "提醒加载失败，请稍后重试。";
  } finally {
    notificationLoading.value = false;
  }
}

async function fetchProductTree() {
  try {
    const response = await getOrderFormOptions({ include_shipping: false });
    productTree.value = response.product_tree || [];
  } catch {
    productTree.value = [];
  }
}

async function refreshAll() {
  await Promise.all([fetchOverview(), fetchNotificationsList()]);
}

async function handleReadAllNotifications() {
  if (!notificationUnreadTotal.value) {
    return;
  }
  markingAllRead.value = true;
  try {
    await markAllNotificationsRead();
    await fetchNotificationsList();
    emitNotificationChanged();
    ElMessage.success("站内消息已全部标记为已读");
  } finally {
    markingAllRead.value = false;
  }
}

async function openNotificationOrder(item) {
  if (!item?.order_id) {
    goToNotifications();
    return;
  }

  let targetItem = item;
  if (item.is_read !== 1) {
    try {
      const response = await markNotificationRead(item.id);
      const updatedItem = response?.item;
      if (updatedItem) {
        notifications.value = notifications.value.map((notification) =>
          notification.id === updatedItem.id ? updatedItem : notification
        );
        notificationUnreadTotal.value = Math.max(0, notificationUnreadTotal.value - 1);
        emitNotificationChanged();
        targetItem = updatedItem;
      }
    } catch {
      // keep the navigation responsive even if marking read fails
    }
  }

  router.push({
    path: "/orders",
    query: {
      orderId: String(targetItem.order_id),
      notificationId: String(targetItem.id)
    }
  });
}

function goToOrders() {
  router.push("/orders");
}

function goToTodayOrders() {
  const [orderStartDate, orderEndDate] = buildPresetRange("today");
  router.push({
    path: "/orders",
    query: {
      order_start_date: orderStartDate,
      order_end_date: orderEndDate
    }
  });
}

function goToPendingAdminConfirmOrders() {
  router.push({
    path: "/orders",
    query: {
      current_status: "CREATED",
      purchase_confirm_status: "0"
    }
  });
}

function goToOrdersByStatuses(item) {
  const query = {};
  const statuses = item?.statuses || [];

  if (statuses.length === 1) {
    query.current_status = statuses[0];
  } else if (statuses.length > 1) {
    query.current_statuses = statuses.join(",");
  }

  const [orderStartDate, orderEndDate] = orderStatusDateRange.value || [];
  if (orderStartDate && orderEndDate) {
    query.order_start_date = orderStartDate;
    query.order_end_date = orderEndDate;
  }

  router.push({
    path: "/orders",
    query
  });
}

function goToOrdersByPaymentStatus(paymentStatus) {
  const query = {};

  if (paymentStatus) {
    query.payment_status = paymentStatus;
  }

  router.push({
    path: "/orders",
    query
  });
}

function goToInventory() {
  router.push({
    path: "/inventory",
    query: {
      low_stock_threshold: String(lowStockThreshold.value)
    }
  });
}

function goToSystemSettings() {
  router.push("/settings/system");
}

function goToNotifications() {
  router.push("/notifications");
}

onMounted(async () => {
  const savedThreshold = Number.parseInt(window.localStorage.getItem("dashboard-low-stock-threshold") || "", 10);
  if (Number.isInteger(savedThreshold) && savedThreshold > 0) {
    lowStockThreshold.value = savedThreshold;
  }
  await Promise.all([refreshAll(), fetchProductTree()]);
  if (unmounted) return;
  refreshTimer = window.setInterval(() => {
    refreshAll();
  }, 60 * 1000);
});

onBeforeUnmount(() => {
  unmounted = true;
  if (refreshTimer) {
    window.clearInterval(refreshTimer);
  }
});
</script>

<style scoped>
.dashboard-page {
  display: grid;
  gap: 18px;
}

.page-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px;
  padding: 6px 4px 0;
}

.page-header__copy h1 {
  margin: 0;
  color: #11233d;
  font-size: 42px;
  line-height: 1.08;
  letter-spacing: -0.02em;
}

.page-header__copy p {
  margin: 10px 0 0;
  color: #71839d;
  font-size: 14px;
}

.page-header__actions {
  display: flex;
  align-items: center;
  gap: 16px;
}

.page-header__refresh {
  min-width: 102px;
  height: 44px;
  border-radius: 14px;
  border-color: #dde7f5;
  background: rgba(255, 255, 255, 0.9);
}

.page-header__timestamp {
  color: #72839d;
  font-size: 14px;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}

.kpi-card,
.panel-card {
  border: 1px solid rgba(224, 233, 245, 0.96);
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 14px 36px rgba(70, 103, 153, 0.08);
}

.kpi-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  min-height: 156px;
  padding: 22px 26px;
}

.kpi-card__label {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #243448;
  font-size: 16px;
  font-weight: 700;
}

.kpi-card strong {
  display: block;
  margin: 14px 0 12px;
  font-size: 56px;
  line-height: 0.95;
  letter-spacing: -0.04em;
}

.kpi-card__meta {
  display: flex;
  align-items: center;
  gap: 12px;
  color: #74849c;
  font-size: 14px;
}

.kpi-card__meta em {
  font-style: normal;
  font-weight: 700;
}

.kpi-card__meta-action {
  padding: 0;
  border: 0;
  background: transparent;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

.kpi-card__meta-action:hover {
  opacity: 0.85;
}

.kpi-card__meta .is-neutral {
  color: #8594aa;
}

.kpi-card__meta .is-success {
  color: #18a36a;
}

.kpi-card__meta .is-warning {
  color: #eb7f1d;
}

.kpi-card__meta .is-danger {
  color: #f04d4d;
}

.kpi-card__icon {
  width: 84px;
  height: 84px;
  display: grid;
  place-items: center;
  border-radius: 24px;
  font-size: 42px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7), 0 14px 28px rgba(79, 134, 224, 0.08);
}

.kpi-card.is-blue strong,
.kpi-card.is-blue .kpi-card__icon {
  color: #2f83ff;
}

.kpi-card.is-blue .kpi-card__icon {
  background: linear-gradient(180deg, rgba(88, 158, 255, 0.16), rgba(47, 131, 255, 0.08));
}

.kpi-card.is-green strong,
.kpi-card.is-green .kpi-card__icon {
  color: #17a565;
}

.kpi-card.is-green .kpi-card__icon {
  background: linear-gradient(180deg, rgba(59, 192, 123, 0.18), rgba(30, 165, 101, 0.08));
}

.kpi-card.is-orange strong,
.kpi-card.is-orange .kpi-card__icon {
  color: #f27c18;
}

.kpi-card.is-orange .kpi-card__icon {
  background: linear-gradient(180deg, rgba(255, 181, 88, 0.2), rgba(242, 124, 24, 0.08));
}

.kpi-card.is-red strong,
.kpi-card.is-red .kpi-card__icon {
  color: #f04d4d;
}

.kpi-card.is-red .kpi-card__icon {
  background: linear-gradient(180deg, rgba(255, 139, 139, 0.2), rgba(240, 77, 77, 0.08));
}

.content-grid {
  --dashboard-panel-gap: 18px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--dashboard-panel-gap);
  align-items: start;
}

.dashboard-column {
  display: flex;
  flex-direction: column;
  gap: var(--dashboard-panel-gap);
  min-width: 0;
}

.order-panel {
  grid-column: 1;
  grid-row: 1;
}

.payment-panel {
  grid-column: 2;
  grid-row: 1;
}

.inventory-panel {
  grid-column: 1;
  grid-row: 2 / span 2;
}

.sync-panel {
  grid-column: 2;
  grid-row: 3;
  order: 3;
}

.notification-panel {
  grid-column: 2;
  grid-row: 2;
  order: 2;
}

.content-grid--ops-hidden {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.content-grid--ops-hidden .order-panel {
  grid-column: 1;
  grid-row: 1;
}

.content-grid--ops-hidden .inventory-panel {
  grid-column: 2;
  grid-row: 1 / span 2;
}

.content-grid--ops-hidden .notification-panel {
  grid-column: 1;
  grid-row: 2;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.panel-head strong {
  color: #16253d;
  font-size: 17px;
}

.kpi-card__value--link {
  cursor: pointer;
  text-decoration: underline;
  text-decoration-color: transparent;
  transition: text-decoration-color 0.2s ease, opacity 0.2s ease;
}

.kpi-card__value--link:hover {
  text-decoration-color: currentColor;
  opacity: 0.9;
}

.panel-head p {
  margin: 6px 0 0;
  color: #75859b;
  font-size: 13px;
}

.threshold-dialog__intro {
  margin-bottom: 10px;
  color: #6e809a;
  font-size: 14px;
  line-height: 1.6;
}

.threshold-dialog__input {
  width: 100%;
}

.threshold-dialog :deep(.el-input-number),
.threshold-dialog :deep(.el-input-number .el-input__wrapper) {
  width: 100%;
}

.payment-overview {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.payment-card {
  min-height: 132px;
  padding: 18px 18px 16px;
  border-radius: 20px;
  cursor: pointer;
  border: 1px solid rgba(224, 233, 245, 0.96);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.payment-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 28px rgba(70, 103, 153, 0.12);
}

.payment-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.payment-card__head span {
  color: #30445e;
  font-size: 15px;
  font-weight: 700;
}

.payment-card__head em {
  font-style: normal;
  font-size: 12px;
  font-weight: 700;
}

.payment-card strong {
  display: block;
  margin: 14px 0 10px;
  color: #16253d;
  font-size: 36px;
  line-height: 1;
  letter-spacing: -0.03em;
}

.payment-card p {
  margin: 0;
  color: #75859b;
  font-size: 13px;
}

.payment-card.is-danger {
  background: linear-gradient(180deg, rgba(255, 110, 110, 0.12), rgba(255, 110, 110, 0.04));
}

.payment-card.is-danger strong,
.payment-card.is-danger em {
  color: #ef4c4c;
}

.payment-card.is-warning {
  background: linear-gradient(180deg, rgba(255, 185, 85, 0.14), rgba(255, 185, 85, 0.05));
}

.payment-card.is-warning strong,
.payment-card.is-warning em {
  color: #ea8b1d;
}

.payment-card.is-success {
  background: linear-gradient(180deg, rgba(71, 189, 130, 0.14), rgba(71, 189, 130, 0.05));
}

.payment-card.is-success strong,
.payment-card.is-success em {
  color: #17a565;
}

.payment-card.is-primary {
  background: linear-gradient(180deg, rgba(88, 158, 255, 0.14), rgba(88, 158, 255, 0.05));
}

.payment-card.is-primary strong,
.payment-card.is-primary em {
  color: #2f83ff;
}

.panel-head__actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.panel-head__quick-ranges {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.panel-head__daterange {
  width: 260px;
}

.order-panel,
.payment-panel {
  min-height: 352px;
}

.order-panel :deep(.el-card__body) {
  padding-top: 26px;
  padding-bottom: 30px;
}

.status-overview-shell {
  overflow-x: auto;
  padding: 8px 4px 8px;
}

.status-stage--link {
  cursor: pointer;
}

.status-overview {
  display: grid;
  grid-template-columns: repeat(var(--status-count, 9), minmax(92px, 1fr));
  gap: 8px;
  min-width: 100%;
}

.status-stage {
  display: grid;
  justify-items: center;
  gap: 12px;
  min-width: 92px;
  padding: 10px 2px 8px;
  text-align: center;
}

.status-stage__label {
  color: #657892;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.status-stage__badge {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: 14px;
  font-size: 17px;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
}

.status-stage__icon {
  width: 21px;
  height: 21px;
  stroke: currentColor;
  fill: none;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.status-stage strong {
  color: #1d2d45;
  font-size: 18px;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

.status-stage__percent {
  color: #8696ac;
  font-size: 12px;
}

.is-blue {
  color: #2e84ff;
  background: rgba(46, 132, 255, 0.12);
}

.is-orange {
  color: #f58a16;
  background: rgba(245, 138, 22, 0.12);
}

.is-amber {
  color: #e7a32c;
  background: rgba(231, 163, 44, 0.14);
}

.is-violet {
  color: #8160eb;
  background: rgba(129, 96, 235, 0.12);
}

.is-cyan {
  color: #2497d8;
  background: rgba(36, 151, 216, 0.12);
}

.is-blue-soft {
  color: #4a8cff;
  background: rgba(74, 140, 255, 0.12);
}

.is-pink {
  color: #ea6d92;
  background: rgba(234, 109, 146, 0.12);
}

.is-green {
  color: #1aa669;
  background: rgba(26, 166, 105, 0.12);
}

.is-teal {
  color: #15948a;
  background: rgba(21, 148, 138, 0.12);
}

.is-slate {
  color: #72829a;
  background: rgba(114, 130, 154, 0.12);
}

.status-track {
  position: relative;
  display: grid;
  grid-template-columns: repeat(var(--status-count, 9), minmax(92px, 1fr));
  align-items: center;
  gap: 0;
  margin-top: 24px;
  padding: 0 10px 10px;
}

.status-track__line {
  position: absolute;
  left: 10px;
  right: 10px;
  height: 4px;
  border-radius: 999px;
  background: linear-gradient(90deg, #2f83ff 0%, #f39c12 14%, #f4b942 28%, #8264ee 42%, #2a9fd8 56%, #4a8cff 70%, #ea6d92 82%, #1ea566 92%, #8694a9 100%);
}

.status-track__stop {
  position: relative;
  display: flex;
  justify-content: center;
}

.status-track__dot {
  width: 12px;
  height: 12px;
  display: block;
  border-radius: 50%;
  border: 3px solid #ffffff;
  box-shadow: 0 0 0 1px rgba(126, 146, 175, 0.18);
}

.inventory-panel,
.notification-panel {
  min-height: 330px;
}

.inventory-summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.inventory-stat-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 18px 18px 16px;
  border-radius: 18px;
  border: 1px solid #e9eff8;
  background: linear-gradient(180deg, #fcfdff 0%, #f7fbff 100%);
}

.inventory-stat-card__copy span {
  color: #435468;
  font-size: 15px;
  font-weight: 700;
}

.inventory-stat-card__copy strong {
  display: block;
  margin: 8px 0 6px;
  color: #17263d;
  font-size: 34px;
  line-height: 1;
  letter-spacing: -0.03em;
}

.inventory-stat-card__copy em {
  color: #7890ab;
  font-size: 13px;
  font-style: normal;
}

.sparkline {
  width: 120px;
  height: 42px;
}

.sparkline__line {
  fill: none;
  stroke-width: 3;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.sparkline__line--green {
  stroke: #29b273;
}

.sparkline__line--blue {
  stroke: #4a86ff;
}

.table-card {
  border: 1px solid #e8eef8;
  border-radius: 18px;
  overflow: hidden;
  background: #ffffff;
}

.table-card__title {
  padding: 16px 18px 12px;
  color: #3f5167;
  font-size: 14px;
  font-weight: 700;
}

.inventory-table-wrap {
  overflow-x: auto;
}

.inventory-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 760px;
}

.inventory-table th,
.inventory-table td {
  padding: 12px 18px;
  border-top: 1px solid #eef3fb;
  color: #44556c;
  font-size: 14px;
  text-align: left;
  white-space: nowrap;
}

.inventory-table th {
  color: #7a8aa1;
  font-size: 13px;
  font-weight: 700;
}

.inventory-table__product {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: default;
  overflow: visible;
}

.inventory-table__thumb-wrap {
  position: relative;
  display: inline-flex;
  width: 44px;
  height: 44px;
  flex: 0 0 44px;
  align-items: center;
  justify-content: center;
  overflow: visible;
}

.inventory-table__thumb {
  display: block;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  border: 1px solid #dbe4ee;
  background: #f8fafc;
  object-fit: cover;
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.08);
  transition: width 0.18s ease, height 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease;
  transform-origin: center;
  will-change: transform;
  cursor: zoom-in;
  position: relative;
  z-index: 1;
}

.inventory-table__name {
  min-width: 0;
}

.inventory-table__preview {
  display: block;
  width: 100%;
  max-width: 280px;
  max-height: 320px;
  object-fit: contain;
  border-radius: 16px;
  background: #ffffff;
}

.inventory-table__warn {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #f6ad2f;
  flex-shrink: 0;
}

.inventory-table__warn.is-critical {
  background: #f04d4d;
}

.inventory-table__qty {
  font-variant-numeric: tabular-nums;
}

.inventory-table__qty.is-critical {
  color: #eb5454;
  font-weight: 700;
}

:deep(.dashboard-image-popover.el-popover) {
  padding: 10px;
  border-radius: 18px;
  border: 1px solid #dbe4ee;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.18);
}

.table-card__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 18px 16px;
  color: #7f8ea5;
  font-size: 13px;
}

.sync-panel {
  min-height: 336px;
}

.sync-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 16px;
}

.sync-systems {
  display: grid;
  gap: 14px;
}

.sync-system-card {
  padding: 16px;
  border-radius: 18px;
  border: 1px solid #e8eef8;
  background: linear-gradient(180deg, #fcfdff 0%, #f8fbff 100%);
}

.sync-system-card__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.sync-system-card__head strong {
  color: #1d2d45;
}

.sync-system-card__head p {
  margin: 8px 0 0;
  color: #70829c;
  font-size: 13px;
}

.sync-system-card__icon {
  color: #7b8ca7;
  font-size: 18px;
}

.sync-system-card__grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-top: 16px;
}

.sync-system-card__metric {
  text-align: center;
}

.sync-system-card__metric span {
  display: block;
  color: #7b8ba1;
  font-size: 12px;
}

.sync-system-card__metric strong {
  display: block;
  margin-top: 6px;
  font-size: 26px;
  line-height: 1;
}

.sync-events {
  border: 1px solid #e8eef8;
  border-radius: 18px;
  background: linear-gradient(180deg, #fcfdff 0%, #f8fbff 100%);
  overflow: hidden;
}

.sync-events__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 18px 12px;
  color: #1d2d45;
}

.sync-events__table {
  display: grid;
}

.sync-events__row {
  display: grid;
  grid-template-columns: 144px 108px minmax(0, 1fr) 96px;
  gap: 14px;
  align-items: center;
  padding: 12px 18px;
  border-top: 1px solid #eef3fb;
  color: #4a5d75;
  font-size: 14px;
}

.sync-events__row--head {
  color: #7c8ca2;
  font-size: 13px;
  font-weight: 700;
  background: rgba(247, 250, 255, 0.92);
}

.sync-events__message {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sync-result-tag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 28px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
}

.sync-result-tag.is-warning {
  color: #df861f;
  background: rgba(241, 167, 70, 0.16);
}

.sync-result-tag.is-danger {
  color: #f04d4d;
  background: rgba(240, 77, 77, 0.14);
}

.notification-panel__alert {
  margin-bottom: 14px;
}

.notification-total {
  min-width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: rgba(240, 77, 77, 0.12);
  color: #f04d4d;
  font-weight: 700;
}

.notification-list {
  display: grid;
  gap: 12px;
}

.notification-row {
  display: grid;
  grid-template-columns: 44px minmax(0, 1fr) 58px;
  gap: 14px;
  align-items: center;
  padding: 14px 4px 14px 2px;
  border-bottom: 1px solid #edf2fb;
}

.notification-row--clickable {
  cursor: pointer;
  border-radius: 16px;
  transition: background-color 0.2s ease, transform 0.2s ease;
}

.notification-row--clickable:hover {
  background: rgba(240, 246, 255, 0.88);
  transform: translateY(-1px);
}

.notification-row:last-child {
  border-bottom: none;
}

.notification-row__icon {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  font-size: 14px;
  font-weight: 800;
}

.notification-row__content {
  min-width: 0;
}

.notification-row__title {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.notification-row__type {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 26px;
  padding: 0 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}

.notification-row__title strong {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #1b2d45;
  font-size: 15px;
}

.notification-row__content p {
  margin: 8px 0 0;
  color: #61738c;
  font-size: 14px;
  line-height: 1.55;
}

.notification-row__side {
  display: grid;
  justify-items: end;
  gap: 8px;
  color: #7d8da4;
  font-size: 13px;
}

.notification-row__dot {
  width: 8px;
  height: 8px;
  display: block;
  border-radius: 50%;
  background: #f04d4d;
}

.text-primary {
  color: #2f83ff;
}

.text-success {
  color: #18a36a;
}

.text-warning {
  color: #e48a1a;
}

.text-danger {
  color: #f04d4d;
}

@media (max-width: 1440px) {
  .status-overview {
    gap: 6px;
  }
}

@media (max-width: 1280px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .content-grid {
    grid-template-columns: 1fr;
  }

  .order-panel,
  .payment-panel,
  .inventory-panel,
  .sync-panel,
  .notification-panel {
    grid-column: auto;
    grid-row: auto;
  }

  .sync-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .page-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .page-header__actions {
    width: 100%;
    flex-wrap: wrap;
  }

  .kpi-grid,
  .payment-overview,
  .inventory-summary {
    grid-template-columns: 1fr;
  }

  .status-stage {
    min-width: 84px;
  }

  .status-stage__label {
    font-size: 12px;
  }

  .sync-system-card__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .sync-events__row {
    grid-template-columns: 1fr;
  }

  .notification-row {
    grid-template-columns: 36px minmax(0, 1fr);
  }

  .notification-row__side {
    justify-items: start;
    grid-column: 2;
  }
}
</style>
