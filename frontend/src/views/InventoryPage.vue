<template>
  <MainLayout>
    <div class="inventory-page">
      <section class="inventory-hero">
        <div class="inventory-hero__intro card">
          <p class="inventory-hero__eyebrow">Inventory Console</p>
          <h2>库存管理</h2>
          <p>库存按 SKU + 国家 + ERP 仓库地区 + 外部仓区维护，认领后进入我的库存管理。</p>
        </div>
        <div class="inventory-hero__stats">
          <article class="card stat-card">
            <span>库存记录</span>
            <strong>{{ stockPagination.total }}</strong>
          </article>
          <article class="card stat-card">
            <span>仓区数量</span>
            <strong>{{ warehouseRegionOptions.length }}</strong>
          </article>
          <article class="card stat-card">
            <span>启用仓区</span>
            <strong>{{ activeWarehouseRegionCount }}</strong>
          </article>
        </div>
      </section>

      <section class="card inventory-card">
        <div class="toolbar">
          <el-input
            v-model.trim="stockFilters.keyword"
            clearable
            class="toolbar__search"
            placeholder="搜索产品名称或 SKU"
            @keyup.enter="handleStockSearch"
          />
          <el-select
            v-model="stockFilters.sku_key"
            clearable
            filterable
            placeholder="SKU / 颜色"
            class="toolbar__field toolbar__field--sku"
          >
            <el-option
              v-for="item in skuOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-select v-model="stockFilters.country" clearable placeholder="国家" class="toolbar__field">
            <el-option
              v-for="item in filteredCountryOptions"
              :key="item.id"
              :label="item.config_value"
              :value="item.config_value"
            />
          </el-select>
          <el-select
            v-model="stockFilters.warehouse_region"
            clearable
            filterable
            placeholder="ERP 仓库地区"
            class="toolbar__field"
            :disabled="!stockFilters.country"
          >
            <el-option
              v-for="item in filteredWarehouseRegionOptions"
              :key="item.id"
              :label="item.config_value"
              :value="item.config_value"
            />
          </el-select>
          <el-select
            v-model="stockFilters.external_warehouse_name"
            clearable
            filterable
            class="toolbar__field"
            placeholder="外部仓区"
            :disabled="!stockFilters.country || !stockFilters.warehouse_region"
          >
            <el-option
              v-for="item in filteredExternalWarehouseOptions"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
          <el-input-number
            v-model="stockFilters.low_stock_threshold"
            :min="0"
            :step="1"
            controls-position="right"
            placeholder="低库存阈值"
            class="toolbar__field toolbar__field--threshold"
          />
          <div class="toolbar__actions">
            <el-button @click="resetStockFilters">重置</el-button>
            <el-button
              v-if="isTotalInventory && canClaimInventory"
              type="primary"
              plain
              :disabled="!claimableSelectedStockRows.length"
              :loading="loading.batchClaiming"
              @click="handleBatchClaimStocks"
            >
              批量认领
            </el-button>
            <el-button
              v-if="isMineInventory && canClaimInventory"
              type="warning"
              plain
              :disabled="!unclaimableSelectedStockRows.length"
              :loading="loading.batchUnclaiming"
              @click="handleBatchUnclaimStocks"
            >
              批量取消认领
            </el-button>
            <el-button
              v-if="canManageInventory"
              type="danger"
              plain
              :disabled="!selectedStockRows.length"
              :loading="loading.batchDeleting"
              @click="handleBatchDeleteStocks"
            >
              批量删除
            </el-button>
            <el-upload
              v-if="canManageInventory"
              :auto-upload="false"
              :show-file-list="false"
              accept=".xlsx,.csv"
              :on-change="handleInventoryImportChange"
            >
              <el-button plain :loading="loading.importing">导入 Excel</el-button>
            </el-upload>
            <el-button
              v-if="canManageInventory"
              plain
              :loading="loading.downloadingTemplate"
              @click="handleDownloadInventoryTemplate"
            >
              下载模板
            </el-button>
            <el-button v-if="canManageInventory" type="primary" @click="openStockDialog()">新建库存</el-button>
          </div>
        </div>

        <div class="inventory-tip">
          <span>{{ inventoryAccessTipText }}</span>
          <el-button v-if="canManageInventory" link type="primary" @click="goToWarehouseSettings">去基础设置维护</el-button>
        </div>

        <el-table
          :data="stockRows"
          v-loading="loading.stocks"
          class="inventory-table"
          @selection-change="handleStockSelectionChange"
          @sort-change="handleStockSortChange"
        >
          <el-table-column v-if="canManageInventory || canClaimInventory" type="selection" width="48" align="center" />
          <el-table-column label="产品图片" width="108" align="center">
            <template #default="{ row }">
              <el-popover
                v-if="getStockImageUrl(row)"
                placement="right"
                trigger="hover"
                :width="320"
                popper-class="inventory-image-popover"
              >
                <template #reference>
                  <el-image
                    :src="getStockImageUrl(row)"
                    :alt="row.product_name"
                    fit="cover"
                    class="inventory-product-thumb"
                  />
                </template>
                <img :src="getStockImageUrl(row)" :alt="row.product_name" class="inventory-product-preview" />
              </el-popover>
              <span v-else class="inventory-image-placeholder">-</span>
            </template>
          </el-table-column>
          <el-table-column label="产品名称" min-width="180">
            <template #default="{ row }">
              <span class="preserve-whitespace">{{ row.product_name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="SKU" min-width="220">
            <template #default="{ row }">
              <span class="preserve-whitespace">{{ row.product_code }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="color" label="颜色" min-width="110" />
          <el-table-column prop="country" label="国家" width="120" />
          <el-table-column prop="warehouse_region" label="ERP 仓库地区" min-width="220" />
          <el-table-column prop="external_warehouse_name" label="外部仓区" min-width="180" />
          <el-table-column
            prop="current_qty"
            label="当前库存"
            width="110"
            sortable="custom"
            :sort-orders="['ascending', 'descending']"
          />
          <el-table-column prop="in_transit_qty" label="在途库存" width="110" />
          <el-table-column label="负责人" min-width="130">
            <template #default="{ row }">
              <span>{{ formatClaimOwner(row) }}</span>
            </template>
          </el-table-column>
          <el-table-column v-if="isMineInventory" label="监控显示" width="118" align="center" fixed="right">
            <template #default="{ row }">
              <el-switch
                :model-value="row.dashboard_visible !== 0"
                :loading="dashboardVisibilityUpdatingId === row.id"
                @change="(value) => handleDashboardVisibilityChange(row, value)"
              />
            </template>
          </el-table-column>
          <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
          <el-table-column label="更新时间" min-width="170">
            <template #default="{ row }">
              {{ formatDateTime(row.updated_at) }}
            </template>
          </el-table-column>
          <el-table-column v-if="canClaimInventory" label="认领操作" width="150" fixed="right">
            <template #default="{ row }">
              <el-button
                v-if="canClaimStock(row)"
                link
                type="primary"
                :loading="claimingStockId === row.id"
                @click="handleClaimStock(row)"
              >
                认领
              </el-button>
              <el-button
                v-else-if="canUnclaimStock(row)"
                link
                type="warning"
                :loading="unclaimingStockId === row.id"
                @click="handleUnclaimStock(row)"
              >
                取消认领
              </el-button>
              <span v-else class="muted-text">-</span>
            </template>
          </el-table-column>
          <el-table-column v-if="canManageInventory" label="操作" width="440" fixed="right">
            <template #default="{ row }">
              <div class="table-actions">
                <el-button link type="primary" @click="openStockDialog(row)">编辑库存</el-button>
                <el-button link type="primary" @click="openAdjustDialog(row)">库存调整</el-button>
                <el-button link @click="openTransactionDrawer(row)">查看流水</el-button>
                <el-button link type="danger" :loading="deletingStockId === row.id" @click="handleDeleteStock(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>

        <div class="pager">
          <el-pagination
            v-model:current-page="stockPagination.page"
            v-model:page-size="stockPagination.page_size"
            layout="total, sizes, prev, pager, next"
            :page-sizes="[10, 20, 50, 100]"
            :total="stockPagination.total"
            @current-change="loadStocks"
            @size-change="handleStockPageSizeChange"
          />
        </div>
      </section>

      <el-dialog
        v-model="stockDialog.visible"
        :title="stockDialog.isEdit ? '编辑库存' : '新建库存'"
        width="560px"
      >
        <el-form :model="stockDialog.form" label-width="110px">
          <el-form-item label="SKU">
            <el-select
              v-model="stockDialog.form.sku_key"
              filterable
              class="full-width"
              placeholder="请选择 SKU"
              @change="handleStockSkuChange"
            >
              <el-option
                v-for="item in skuOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="国家">
            <el-select
              v-model="stockDialog.form.country"
              filterable
              class="full-width"
              placeholder="请选择国家"
            >
              <el-option
                v-for="item in filteredCountryOptions"
                :key="item.id"
                :label="item.config_value"
                :value="item.config_value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="ERP 仓库地区">
            <el-select
              v-model="stockDialog.form.warehouse_region"
              filterable
              class="full-width"
              placeholder="请选择 ERP 仓库地区"
              :disabled="!stockDialog.form.country"
            >
              <el-option
                v-for="item in dialogWarehouseRegionOptions"
                :key="item.id"
                :label="item.config_value"
                :value="item.config_value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="外部仓区">
            <el-select
              v-model="stockDialog.form.external_warehouse_name"
              filterable
              allow-create
              default-first-option
              clearable
              class="full-width"
              :disabled="!stockDialog.form.country || !stockDialog.form.warehouse_region || (stockDialog.isEdit && Boolean(stockDialog.form.external_warehouse_name))"
              placeholder="手工库存可留空，ERP 同步会自动填入"
            >
              <el-option
                v-for="item in dialogExternalWarehouseOptions"
                :key="item"
                :label="item"
                :value="item"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="产品名称">
            <el-input :model-value="stockDialog.form.product_name" disabled />
          </el-form-item>
          <el-form-item v-if="!stockDialog.isEdit" label="初始库存">
            <el-input-number v-model="stockDialog.form.initial_qty" :min="0" class="full-width" />
          </el-form-item>
          <el-form-item v-if="!stockDialog.isEdit" label="初始在途">
            <el-input-number v-model="stockDialog.form.initial_in_transit_qty" :min="0" class="full-width" />
          </el-form-item>
          <el-form-item v-else label="当前库存">
            <el-input :model-value="String(stockDialog.form.current_qty)" disabled />
          </el-form-item>
          <el-form-item v-if="stockDialog.isEdit" label="在途库存">
            <el-input :model-value="String(stockDialog.form.in_transit_qty)" disabled />
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model.trim="stockDialog.form.remark" type="textarea" :rows="3" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="stockDialog.visible = false">取消</el-button>
          <el-button type="primary" :loading="loading.savingStock" @click="submitStockDialog">保存</el-button>
        </template>
      </el-dialog>

      <el-dialog v-model="adjustDialog.visible" title="库存调整" width="520px">
        <el-form :model="adjustDialog.form" label-width="110px">
          <el-form-item label="SKU">
            <el-input :model-value="`${adjustDialog.stock.product_code || ''} / ${adjustDialog.stock.color || ''}`" disabled />
          </el-form-item>
          <el-form-item label="仓库地区">
            <el-input :model-value="adjustDialog.stock.warehouse_region || ''" disabled />
          </el-form-item>
          <el-form-item label="当前库存">
            <el-input :model-value="String(adjustDialog.stock.current_qty || 0)" disabled />
          </el-form-item>
          <el-form-item label="变动类型">
            <el-select v-model="adjustDialog.form.change_type" class="full-width">
              <el-option label="入库" value="IN" />
              <el-option label="出库" value="OUT" />
              <el-option label="盘点调整" value="ADJUST" />
            </el-select>
          </el-form-item>
          <el-form-item :label="adjustDialog.form.change_type === 'ADJUST' ? '变动数量' : '数量'">
            <el-input-number
              v-model="adjustDialog.form.change_qty"
              class="full-width"
              :step="1"
              :min="adjustQtyMin"
            />
          </el-form-item>
          <el-form-item label="调整后库存">
            <el-input :model-value="String(adjustAfterQty)" disabled />
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model.trim="adjustDialog.form.remark" type="textarea" :rows="3" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="adjustDialog.visible = false">取消</el-button>
          <el-button type="primary" :loading="loading.savingAdjust" @click="submitAdjustDialog">保存</el-button>
        </template>
      </el-dialog>

      <el-drawer
        v-model="transactionDrawer.visible"
        title="库存流水"
        size="min(980px, 88vw)"
        class="transaction-drawer"
      >
        <div class="drawer-head">
          <div>
            <strong class="preserve-whitespace">{{ transactionDrawer.stock.product_name || "-" }}</strong>
            <p class="preserve-whitespace">{{ transactionDrawer.stock.product_code || "-" }} / {{ transactionDrawer.stock.color || "-" }}</p>
          </div>
          <div class="drawer-head__meta">
            <span>{{ transactionDrawer.stock.warehouse_region || "-" }}</span>
            <span>当前库存 {{ transactionDrawer.stock.current_qty ?? 0 }}</span>
          </div>
        </div>
        <el-table :data="transactionDrawer.items" v-loading="loading.transactions" class="inventory-table">
          <el-table-column prop="change_type" label="类型" width="120">
            <template #default="{ row }">
              {{ formatChangeType(row.change_type) }}
            </template>
          </el-table-column>
          <el-table-column prop="change_qty" label="变动数量" width="100" />
          <el-table-column prop="before_qty" label="变动前" width="90" />
          <el-table-column prop="after_qty" label="变动后" width="90" />
          <el-table-column prop="biz_remark" label="备注" min-width="260" show-overflow-tooltip />
          <el-table-column prop="operator_name" label="操作人" width="110" />
          <el-table-column label="时间" width="165">
            <template #default="{ row }">
              {{ formatDateTime(row.created_at) }}
            </template>
          </el-table-column>
        </el-table>
      </el-drawer>
    </div>
  </MainLayout>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";

import MainLayout from "../layouts/MainLayout.vue";
import { getOrderFormOptions } from "../api/config";
import { getCurrentUser, hasAnyRole } from "../utils/auth";
import { buildSkuKey, downloadBlob, formatDateTime, getPublicFileUrl, normalizeSkuKeyPart, parseWarehouseAddresses } from "../utils/common";
import {
  adjustInventoryStock,
  batchClaimInventoryStocks,
  batchUnclaimInventoryStocks,
  claimInventoryStock,
  createInventoryStock,
  deleteInventoryStock,
  downloadInventoryImportTemplate,
  getInventoryStocks,
  getInventoryTransactions,
  importInventoryStocks,
  unclaimInventoryStock,
  updateInventoryDashboardVisibility,
  updateInventoryStock
} from "../api/inventory";

const route = useRoute();
const router = useRouter();
const currentUser = getCurrentUser();
const canManageInventory = hasAnyRole(["admin", "purchaser"]);
const canClaimInventory = hasAnyRole(["user"]);
const isMineInventory = computed(() => route.name === "my-inventory");
const isTotalInventory = computed(() => route.name === "inventory");
const inventoryScope = computed(() => (isMineInventory.value ? "mine" : "all"));
const loading = reactive({
  stocks: false,
  transactions: false,
  savingStock: false,
  savingAdjust: false,
  importing: false,
  downloadingTemplate: false,
  batchDeleting: false,
  batchClaiming: false,
  batchUnclaiming: false
});

const productTree = ref([]);
const countryOptions = ref([]);
const warehouseRegionOptions = ref([]);
const stockRows = ref([]);
const selectedStockRows = ref([]);
const claimableSelectedStockRows = computed(() =>
  selectedStockRows.value.filter((item) => canClaimStock(item))
);
const unclaimableSelectedStockRows = computed(() =>
  selectedStockRows.value.filter((item) => canUnclaimStock(item))
);

const stockFilters = reactive({
  keyword: "",
  sku_key: "",
  country: "",
  warehouse_region: "",
  external_warehouse_name: "",
  low_stock_threshold: null,
  sort_by: "",
  sort_order: ""
});

const stockPagination = reactive({
  page: 1,
  page_size: 50,
  total: 0
});
const deletingStockId = ref(null);
const claimingStockId = ref(null);
const unclaimingStockId = ref(null);
const dashboardVisibilityUpdatingId = ref(null);
let stockSearchDebounceTimer = null;
let stocksLoaded = false;

const stockDialog = reactive({
  visible: false,
  isEdit: false,
  id: null,
  form: {
    sku_key: "",
    product_name: "",
    product_code: "",
    color: "",
    country: "",
    warehouse_region: "",
    external_warehouse_name: "",
    initial_qty: 0,
    initial_in_transit_qty: 0,
    current_qty: 0,
    in_transit_qty: 0,
    remark: ""
  }
});

const adjustDialog = reactive({
  visible: false,
  stock: {},
  form: {
    change_type: "IN",
    change_qty: 1,
    remark: ""
  }
});

const transactionDrawer = reactive({
  visible: false,
  stock: {},
  items: []
});


const activeWarehouseRegionCount = computed(() => warehouseRegionOptions.value.filter((item) => item.status === 1).length);
const enabledWarehouseRegions = computed(() => warehouseRegionOptions.value.filter((item) => item.status === 1));
function normalizeOptionValue(value) {
  return String(value || "").trim();
}

function buildUniqueTextOptions(values) {
  return Array.from(new Set(values.map((item) => String(item || "").trim()).filter(Boolean)));
}

const filteredCountryOptions = computed(() => {
  const options = countryOptions.value || [];
  const configuredCountries = new Set(
    (warehouseRegionOptions.value || [])
      .filter((item) => item.status === 1)
      .map((item) => normalizeOptionValue(item.country_value))
      .filter(Boolean)
  );
  if (!configuredCountries.size) {
    return options;
  }
  return options.filter((item) => configuredCountries.has(normalizeOptionValue(item.config_value)));
});

const filteredWarehouseRegionOptions = computed(() => {
  const selectedCountry = normalizeOptionValue(stockFilters.country);
  return enabledWarehouseRegions.value.filter((item) => {
    if (!selectedCountry) {
      return false;
    }
    return normalizeOptionValue(item.country_value) === selectedCountry;
  });
});

const filteredExternalWarehouseOptions = computed(() => {
  const selectedCountry = normalizeOptionValue(stockFilters.country);
  const selectedWarehouseRegion = normalizeOptionValue(stockFilters.warehouse_region);
  if (!selectedCountry || !selectedWarehouseRegion) {
    return [];
  }
  const configuredAddresses = enabledWarehouseRegions.value
    .filter(
      (item) =>
        normalizeOptionValue(item.country_value) === selectedCountry &&
        normalizeOptionValue(item.config_value) === selectedWarehouseRegion
    )
    .flatMap((item) => parseWarehouseAddresses(item.warehouse_address));
  const inventoryAddresses = (stockRows.value || [])
    .filter(
      (item) =>
        normalizeOptionValue(item.country) === selectedCountry &&
        normalizeOptionValue(item.warehouse_region) === selectedWarehouseRegion
    )
    .map((item) => item.external_warehouse_name);
  return buildUniqueTextOptions([...configuredAddresses, ...inventoryAddresses]);
});

const dialogWarehouseRegionOptions = computed(() => {
  const selectedCountry = normalizeOptionValue(stockDialog.form.country);
  return enabledWarehouseRegions.value.filter((item) => {
    if (!selectedCountry) {
      return false;
    }
    return normalizeOptionValue(item.country_value) === selectedCountry;
  });
});

const dialogExternalWarehouseOptions = computed(() => {
  const selectedCountry = normalizeOptionValue(stockDialog.form.country);
  const selectedWarehouseRegion = normalizeOptionValue(stockDialog.form.warehouse_region);
  if (!selectedCountry || !selectedWarehouseRegion) {
    return [];
  }
  const configuredAddresses = enabledWarehouseRegions.value
    .filter(
      (item) =>
        normalizeOptionValue(item.country_value) === selectedCountry &&
        normalizeOptionValue(item.config_value) === selectedWarehouseRegion
    )
    .flatMap((item) => parseWarehouseAddresses(item.warehouse_address));
  const inventoryAddresses = (stockRows.value || [])
    .filter(
      (item) =>
        normalizeOptionValue(item.country) === selectedCountry &&
        normalizeOptionValue(item.warehouse_region) === selectedWarehouseRegion
    )
    .map((item) => item.external_warehouse_name);
  return buildUniqueTextOptions([...configuredAddresses, ...inventoryAddresses]);
});
const inventoryTipText = computed(() =>
  canManageInventory
    ? "库存直接按 SKU + 国家 + ERP 仓库地区维护，仓区主数据复用基础设置里的 ERP 仓库地区。"
    : isMineInventory.value
    ? "这里显示你已经认领的库存，字段和总库存管理保持一致。"
    : "总库存管理展示全部库存，运营可以认领未认领库存。"
);

const inventoryAccessTipText = computed(() => inventoryTipText.value);

function parseSkuKey(value) {
  const [productCode, color] = String(value || "").split("::");
  return [normalizeSkuKeyPart(productCode), normalizeSkuKeyPart(color)];
}

const skuOptions = computed(() =>
  (productTree.value || []).flatMap((product) =>
    (product.sku_items || []).map((sku) => ({
      value: buildSkuKey(sku.product_code, sku.color),
      label: `${product.product_name} / ${sku.product_code} / ${sku.color}`,
      product_name: product.product_name,
      product_code: sku.product_code,
      color: sku.color
    }))
  )
);

const productImageBySku = computed(() => {
  const imageMap = new Map();
  for (const product of productTree.value || []) {
    for (const sku of product.sku_items || []) {
      const key = buildSkuKey(sku.product_code, sku.color);
      if (sku.image_url && !imageMap.has(key)) {
        imageMap.set(key, sku.image_url);
      }
    }
  }
  return imageMap;
});

const adjustQtyMin = computed(() => (adjustDialog.form.change_type === "ADJUST" ? undefined : 1));
const adjustAfterQty = computed(() => {
  const currentQty = Number(adjustDialog.stock.current_qty || 0);
  const changeQty = Number(adjustDialog.form.change_qty || 0);
  if (adjustDialog.form.change_type === "IN") {
    return currentQty + changeQty;
  }
  if (adjustDialog.form.change_type === "OUT") {
    return currentQty - changeQty;
  }
  return currentQty + changeQty;
});

function formatChangeType(value) {
  if (value === "INITIAL") return "初始化";
  if (value === "IN") return "入库";
  if (value === "OUT") return "出库";
  if (value === "ADJUST") return "盘点调整";
  return value || "-";
}

function getStockImageUrl(row) {
  const exactSkuImage = productImageBySku.value.get(buildSkuKey(row.product_code, row.color));
  if (exactSkuImage) {
    return getPublicFileUrl(exactSkuImage);
  }

  const matchedProduct = (productTree.value || []).find((product) => product.product_name === row.product_name);
  return matchedProduct?.image_url ? getPublicFileUrl(matchedProduct.image_url) : "";
}

function isClaimedByCurrentUser(row) {
  if (typeof row?.is_claimed_by_current_user === "boolean") {
    return row.is_claimed_by_current_user;
  }
  return (row?.claimed_users || []).some((item) => Number(item.operator_id) === Number(currentUser?.id));
}

function canClaimStock(row) {
  return canClaimInventory && isTotalInventory.value && row?.id && !isClaimedByCurrentUser(row);
}

function canUnclaimStock(row) {
  return row?.id && isClaimedByCurrentUser(row);
}

function formatClaimOwner(row) {
  const users = row?.claimed_users || [];
  if (users.length) {
    return users.map((item) => item.operator_name || `用户 ${item.operator_id}`).join("、");
  }
  if (!row?.claimed_by_id) {
    return "未认领";
  }
  return row.claimed_by_name || `用户 ${row.claimed_by_id}`;
}

function resetStockDialog() {
  stockDialog.id = null;
  stockDialog.isEdit = false;
  stockDialog.form = {
    sku_key: "",
    product_name: "",
    product_code: "",
    color: "",
    country: "",
    warehouse_region: "",
    external_warehouse_name: "",
    initial_qty: 0,
    initial_in_transit_qty: 0,
    current_qty: 0,
    in_transit_qty: 0,
    remark: ""
  };
}

async function loadBaseOptions() {
  const response = await getOrderFormOptions({ include_shipping: false });
  productTree.value = response.product_tree || [];
  countryOptions.value = response.local_countries || [];
  warehouseRegionOptions.value = response.warehouse_regions || [];
}

async function loadStocks() {
  clearTimeout(stockSearchDebounceTimer);
  const [productCode, color] = parseSkuKey(stockFilters.sku_key);
  loading.stocks = true;
  try {
    const normalizedKeyword = String(stockFilters.keyword || "").trim();
    const response = await getInventoryStocks({
      page: stockPagination.page,
      page_size: stockPagination.page_size,
      keyword: normalizedKeyword || undefined,
      product_code: productCode || undefined,
      color: color || undefined,
      country: stockFilters.country || undefined,
      warehouse_region: stockFilters.warehouse_region || undefined,
      external_warehouse_name: stockFilters.external_warehouse_name || undefined,
      scope: inventoryScope.value,
      sort_by: stockFilters.sort_by || undefined,
      sort_order: stockFilters.sort_order || undefined,
      low_stock_threshold: stockFilters.low_stock_threshold !== null && stockFilters.low_stock_threshold !== ""
        ? Number(stockFilters.low_stock_threshold)
        : undefined
    });
    stocksLoaded = true;
    stockRows.value = response.items || [];
    selectedStockRows.value = [];
    stockPagination.total = response.total || 0;
  } finally {
    loading.stocks = false;
  }
}

async function handleInventoryImportChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }

  loading.importing = true;
  try {
    const response = await importInventoryStocks(raw);
    ElMessage.success(
      "导入完成：新增 " + response.created_count + " 条，跳过 " + response.skipped_count + " 条"
    );
    await loadStocks();
  } finally {
    loading.importing = false;
  }
}

async function handleDownloadInventoryTemplate() {
  loading.downloadingTemplate = true;
  try {
    const blob = await downloadInventoryImportTemplate();
    downloadBlob(blob, "inventory-import-template.xlsx");
    ElMessage.success("模板下载成功");
  } finally {
    loading.downloadingTemplate = false;
  }
}

function handleStockSearch() {
  stockPagination.page = 1;
  loadStocks();
}

function handleStockPageSizeChange() {
  stockPagination.page = 1;
  loadStocks();
}

async function resetStockFilters() {
  stockFilters.keyword = "";
  stockFilters.sku_key = "";
  stockFilters.country = "";
  stockFilters.warehouse_region = "";
  stockFilters.external_warehouse_name = "";
  stockFilters.low_stock_threshold = null;
  stockFilters.sort_by = "";
  stockFilters.sort_order = "";
  await nextTick();
  handleStockSearch();
}

function applyFiltersFromRouteQuery() {
  stockFilters.keyword = String(route.query.keyword || "").trim();
  stockFilters.sku_key = buildSkuKey(...parseSkuKey(route.query.sku_key));
  stockFilters.country = String(route.query.country || "").trim();
  stockFilters.warehouse_region = String(route.query.warehouse_region || "").trim();
  stockFilters.external_warehouse_name = String(route.query.external_warehouse_name || "").trim();
  stockFilters.sort_by = String(route.query.sort_by || "").trim();
  stockFilters.sort_order = String(route.query.sort_order || "").trim();
  const threshold = Number.parseInt(String(route.query.low_stock_threshold || "").trim(), 10);
  stockFilters.low_stock_threshold = Number.isInteger(threshold) && threshold >= 0 ? threshold : null;
}

function goToWarehouseSettings() {
  router.push("/settings/basic");
}

function handleStockSelectionChange(rows) {
  selectedStockRows.value = rows || [];
}

async function handleClaimStock(row) {
  if (!canClaimStock(row)) {
    return;
  }

  claimingStockId.value = row.id;
  try {
    await claimInventoryStock(row.id);
    ElMessage.success("认领成功");
    await loadStocks();
  } finally {
    claimingStockId.value = null;
  }
}

async function handleBatchClaimStocks() {
  const rows = claimableSelectedStockRows.value;
  if (!rows.length) {
    ElMessage.warning("请先选择未认领库存");
    return;
  }

  loading.batchClaiming = true;
  try {
    const response = await batchClaimInventoryStocks(rows.map((row) => row.id));
    ElMessage.success(
      "已认领 " + (response.claimed_count || 0) + " 条，跳过 " + (response.skipped_count || 0) + " 条"
    );
    selectedStockRows.value = [];
    await loadStocks();
  } finally {
    loading.batchClaiming = false;
  }
}

async function handleBatchUnclaimStocks() {
  const rows = unclaimableSelectedStockRows.value;
  if (!rows.length) {
    ElMessage.warning("请先选择已认领库存");
    return;
  }

  try {
    await ElMessageBox.confirm(
      "确认取消选中的 " + rows.length + " 条库存认领？取消后这些库存会从我的库存管理中移除。",
      "批量取消认领",
      {
        confirmButtonText: "批量取消认领",
        cancelButtonText: "返回",
        type: "warning"
      }
    );
  } catch {
    return;
  }

  loading.batchUnclaiming = true;
  try {
    const response = await batchUnclaimInventoryStocks(rows.map((row) => row.id));
    ElMessage.success(
      "已取消认领 " + (response.unclaimed_count || 0) + " 条，跳过 " + (response.skipped_count || 0) + " 条"
    );
    selectedStockRows.value = [];
    if (stockRows.value.length === rows.length && stockPagination.page > 1) {
      stockPagination.page -= 1;
    }
    await loadStocks();
  } finally {
    loading.batchUnclaiming = false;
  }
}

async function handleUnclaimStock(row) {
  if (!canUnclaimStock(row)) {
    return;
  }

  try {
    await ElMessageBox.confirm(
      "取消认领后，这条库存会回到总库存未认领状态。",
      "取消认领",
      {
        confirmButtonText: "取消认领",
        cancelButtonText: "返回",
        type: "warning"
      }
    );
  } catch {
    return;
  }

  unclaimingStockId.value = row.id;
  try {
    await unclaimInventoryStock(row.id);
    ElMessage.success("已取消认领");
    if (stockRows.value.length === 1 && stockPagination.page > 1) {
      stockPagination.page -= 1;
    }
    await loadStocks();
  } finally {
    unclaimingStockId.value = null;
  }
}

async function handleDashboardVisibilityChange(row, value) {
  if (!row?.id || !isClaimedByCurrentUser(row)) {
    return;
  }

  const previousValue = row.dashboard_visible !== 0;
  row.dashboard_visible = value ? 1 : 0;
  dashboardVisibilityUpdatingId.value = row.id;
  try {
    const updated = await updateInventoryDashboardVisibility(row.id, Boolean(value));
    Object.assign(row, updated);
    ElMessage.success(value ? "已显示在监控面板" : "已从监控面板隐藏");
  } catch (error) {
    row.dashboard_visible = previousValue ? 1 : 0;
    throw error;
  } finally {
    dashboardVisibilityUpdatingId.value = null;
  }
}

function handleStockSortChange({ prop, order }) {
  if (prop !== "current_qty") {
    stockFilters.sort_by = "";
    stockFilters.sort_order = "";
    return;
  }
  stockFilters.sort_by = "current_qty";
  stockFilters.sort_order = order === "ascending" ? "asc" : "desc";
}

watch(
  () => stockFilters.country,
  () => {
    if (!filteredWarehouseRegionOptions.value.some((item) => item.config_value === stockFilters.warehouse_region)) {
      stockFilters.warehouse_region = "";
    }
    if (!filteredExternalWarehouseOptions.value.includes(stockFilters.external_warehouse_name)) {
      stockFilters.external_warehouse_name = "";
    }
  }
);

watch(
  () => stockFilters.warehouse_region,
  () => {
    if (!filteredExternalWarehouseOptions.value.includes(stockFilters.external_warehouse_name)) {
      stockFilters.external_warehouse_name = "";
    }
  }
);

watch(
  () => stockDialog.form.country,
  () => {
    if (!dialogWarehouseRegionOptions.value.some((item) => item.config_value === stockDialog.form.warehouse_region)) {
      stockDialog.form.warehouse_region = "";
    }
    if (!dialogExternalWarehouseOptions.value.includes(stockDialog.form.external_warehouse_name)) {
      stockDialog.form.external_warehouse_name = "";
    }
  }
);

watch(
  () => stockDialog.form.warehouse_region,
  () => {
    if (!dialogExternalWarehouseOptions.value.includes(stockDialog.form.external_warehouse_name)) {
      stockDialog.form.external_warehouse_name = "";
    }
  }
);

watch(
  () => [
    stockFilters.keyword,
    stockFilters.sku_key,
    stockFilters.country,
    stockFilters.warehouse_region,
    stockFilters.external_warehouse_name,
    stockFilters.low_stock_threshold,
    stockFilters.sort_by,
    stockFilters.sort_order
  ],
  () => {
    stockPagination.page = 1;
    if (stockSearchDebounceTimer) {
      clearTimeout(stockSearchDebounceTimer);
    }
    stockSearchDebounceTimer = setTimeout(() => {
      loadStocks();
    }, 300);
  }
);

watch(
  () => route.name,
  () => {
    selectedStockRows.value = [];
    stockPagination.page = 1;
    loadStocks();
  }
);

function handleStockSkuChange(value) {
  const matched = skuOptions.value.find((item) => item.value === value);
  stockDialog.form.product_name = matched?.product_name || "";
  stockDialog.form.product_code = matched?.product_code || "";
  stockDialog.form.color = matched?.color || "";
}

function openStockDialog(row = null) {
  resetStockDialog();
  if (row) {
    stockDialog.isEdit = true;
    stockDialog.id = row.id;
    stockDialog.form = {
      sku_key: buildSkuKey(row.product_code, row.color),
      product_name: row.product_name,
      product_code: row.product_code,
      color: row.color,
      country: row.country,
      warehouse_region: row.warehouse_region,
      external_warehouse_name: row.external_warehouse_name || "",
      initial_qty: 0,
      initial_in_transit_qty: 0,
      current_qty: row.current_qty,
      in_transit_qty: row.in_transit_qty ?? 0,
      remark: row.remark || ""
    };
  }
  stockDialog.visible = true;
}

async function submitStockDialog() {
  if (!stockDialog.form.product_code || !stockDialog.form.color || !stockDialog.form.country || !stockDialog.form.warehouse_region) {
    ElMessage.warning("请选择 SKU、国家和 ERP 仓库地区");
    return;
  }

  loading.savingStock = true;
  try {
    if (stockDialog.isEdit) {
      await updateInventoryStock(stockDialog.id, {
        product_code: stockDialog.form.product_code,
        color: stockDialog.form.color,
        country: stockDialog.form.country,
        warehouse_region: stockDialog.form.warehouse_region,
        external_warehouse_name: stockDialog.form.external_warehouse_name,
        remark: stockDialog.form.remark
      });
    } else {
      await createInventoryStock({
        product_code: stockDialog.form.product_code,
        color: stockDialog.form.color,
        country: stockDialog.form.country,
        warehouse_region: stockDialog.form.warehouse_region,
        external_warehouse_name: stockDialog.form.external_warehouse_name,
        initial_qty: stockDialog.form.initial_qty,
        initial_in_transit_qty: stockDialog.form.initial_in_transit_qty,
        remark: stockDialog.form.remark
      });
    }
    ElMessage.success(stockDialog.isEdit ? "库存已更新" : "库存已创建");
    stockDialog.visible = false;
    await loadStocks();
  } finally {
    loading.savingStock = false;
  }
}

async function handleDeleteStock(row) {
  if (!row?.id) {
    return;
  }

  const warningMessage =
    "确定删除“" +
    (row.product_name || row.product_code) +
    " / " +
    row.country +
    " / " +
    row.warehouse_region +
    "”吗？" +
    (row.external_warehouse_name ? " 外部仓区：" + row.external_warehouse_name + "。" : " ") +
    "这会同时删除该库存的流水记录。";

  try {
    await ElMessageBox.confirm(warningMessage, "删除库存", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning"
    });
  } catch {
    return;
  }

  deletingStockId.value = row.id;
  try {
    await deleteInventoryStock(row.id);
    ElMessage.success("库存已删除");
    if (stockRows.value.length === 1 && stockPagination.page > 1) {
      stockPagination.page -= 1;
    }
    await loadStocks();
  } finally {
    deletingStockId.value = null;
  }
}

async function handleBatchDeleteStocks() {
  const rows = selectedStockRows.value.filter((item) => item?.id);
  if (!rows.length) {
    ElMessage.warning("请先选择要删除的库存");
    return;
  }

  const previewRows = rows.slice(0, 3).map(
    (row) =>
      (row.product_name || row.product_code) +
      " / " +
      row.country +
      " / " +
      row.warehouse_region +
      (row.external_warehouse_name ? " / " + row.external_warehouse_name : "")
  );
  const warningMessage =
    "确定批量删除选中的 " +
    rows.length +
    " 条库存吗？\n" +
    previewRows.join("\n") +
    (rows.length > 3 ? "\n..." : "") +
    "\n这会同时删除对应的库存流水记录。";

  try {
    await ElMessageBox.confirm(warningMessage, "批量删除库存", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning"
    });
  } catch {
    return;
  }

  loading.batchDeleting = true;
  try {
    const results = await Promise.allSettled(
      rows.map((row) => deleteInventoryStock(row.id))
    );
    const successCount = results.filter((result) => result.status === "fulfilled").length;
    const failureCount = results.length - successCount;

    if (failureCount > 0) {
      ElMessage.warning("成功 " + successCount + " 条，失败 " + failureCount + " 条");
    } else {
      ElMessage.success("成功 " + successCount + " 条，失败 " + failureCount + " 条");
    }

    if (successCount >= stockRows.value.length && stockPagination.page > 1) {
      stockPagination.page -= 1;
    }
    selectedStockRows.value = [];
    await loadStocks();
  } finally {
    loading.batchDeleting = false;
  }
}
function openAdjustDialog(row) {
  adjustDialog.stock = { ...row };
  adjustDialog.form = {
    change_type: "IN",
    change_qty: 1,
    remark: ""
  };
  adjustDialog.visible = true;
}

async function submitAdjustDialog() {
  if (!adjustDialog.stock.id) return;
  if (adjustDialog.form.change_type !== "ADJUST" && Number(adjustDialog.form.change_qty) <= 0) {
    ElMessage.warning("数量必须大于 0");
    return;
  }
  if (adjustDialog.form.change_type === "ADJUST" && Number(adjustDialog.form.change_qty) === 0) {
    ElMessage.warning("盘点调整数量不能为 0");
    return;
  }

  loading.savingAdjust = true;
  try {
    await adjustInventoryStock(adjustDialog.stock.id, adjustDialog.form);
    ElMessage.success("库存调整已保存");
    adjustDialog.visible = false;
    await loadStocks();
  } finally {
    loading.savingAdjust = false;
  }
}

async function openTransactionDrawer(row) {
  transactionDrawer.visible = true;
  transactionDrawer.stock = { ...row };
  transactionDrawer.items = [];
  loading.transactions = true;
  try {
    const response = await getInventoryTransactions(row.id);
    transactionDrawer.items = response.items || [];
  } finally {
    loading.transactions = false;
  }
}

onMounted(async () => {
  applyFiltersFromRouteQuery();
  await loadBaseOptions();
  if (!stocksLoaded && !loading.stocks) await loadStocks();
});
</script>

<style scoped>
.inventory-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.inventory-hero {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(280px, 1fr);
  gap: 20px;
}

.inventory-hero__intro h2 {
  margin: 8px 0 10px;
  font-size: 28px;
  color: #182230;
}

.inventory-hero__intro p:last-child {
  margin: 0;
  color: #526071;
  line-height: 1.6;
}

.inventory-hero__eyebrow {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: #0f766e;
}

.inventory-hero__stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.card {
  padding: 20px 22px;
  border-radius: 20px;
  background: linear-gradient(180deg, #ffffff 0%, #f5f8fb 100%);
  box-shadow: 0 16px 32px rgba(15, 23, 42, 0.08);
}

.stat-card {
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 126px;
}

.stat-card span {
  color: #526071;
  font-size: 13px;
}

.stat-card strong {
  margin-top: 10px;
  font-size: 34px;
  color: #0f172a;
}

.inventory-card {
  padding: 22px;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-bottom: 16px;
}

.toolbar__search {
  flex: 1 1 260px;
  min-width: 220px;
}

.toolbar__field {
  width: 180px;
}

.toolbar__field--sku {
  width: 260px;
}

.toolbar__field--threshold {
  width: 150px;
}

.toolbar__actions {
  display: flex;
  gap: 12px;
  margin-left: auto;
}

.inventory-tip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #f0fdfa;
  color: #0f766e;
}

.inventory-table {
  width: 100%;
}

.inventory-product-thumb {
  width: 56px;
  height: 56px;
  border-radius: 14px;
  border: 1px solid #dbe4ee;
  background: #f8fafc;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
}

.inventory-product-preview {
  display: block;
  width: 100%;
  max-width: 280px;
  border-radius: 18px;
  background: #ffffff;
  object-fit: contain;
}

.inventory-image-placeholder {
  color: #94a3b8;
}

.muted-text {
  color: #94a3b8;
}

.table-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: nowrap;
  white-space: nowrap;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 18px;
}

.full-width {
  width: 100%;
}

.preserve-whitespace {
  white-space: pre-wrap;
  word-break: break-word;
}

.drawer-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
  padding-bottom: 16px;
  border-bottom: 1px solid #e5e7eb;
}

.drawer-head p {
  margin: 6px 0 0;
  color: #526071;
}

.drawer-head__meta {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
  color: #526071;
}

@media (max-width: 960px) {
  .inventory-hero {
    grid-template-columns: 1fr;
  }

  .inventory-hero__stats {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  :deep(.transaction-drawer) {
    width: 94vw !important;
  }

  .inventory-hero__stats {
    grid-template-columns: 1fr;
  }

  .toolbar__actions {
    width: 100%;
    margin-left: 0;
    justify-content: flex-end;
  }

  .toolbar__field {
    width: 100%;
  }

  .inventory-tip {
    flex-direction: column;
    align-items: flex-start;
  }

  .drawer-head {
    flex-direction: column;
  }

  .drawer-head__meta {
    align-items: flex-start;
  }
}
</style>
