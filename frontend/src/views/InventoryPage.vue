<template>
  <MainLayout>
    <div class="inventory-page">
      <section class="inventory-hero">
        <div class="inventory-hero__intro card">
          <p class="inventory-hero__eyebrow">Inventory Console</p>
          <h2>库存管理</h2>
          <p>库存直接按 SKU + 国家 + ERP 仓库地区维护，仓区主数据复用基础设置里的 ERP 仓库地区。</p>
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
              v-for="item in countryOptions"
              :key="item.id"
              :label="item.config_value"
              :value="item.config_value"
            />
          </el-select>
          <el-select v-model="stockFilters.warehouse_region" clearable placeholder="ERP 仓库地区" class="toolbar__field">
            <el-option
              v-for="item in warehouseRegionOptions"
              :key="item.id"
              :label="item.config_value"
              :value="item.config_value"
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

        <el-table :data="stockRows" v-loading="loading.stocks" class="inventory-table">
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
          <el-table-column prop="product_name" label="产品名称" min-width="180" />
          <el-table-column prop="product_code" label="SKU" min-width="140" />
          <el-table-column prop="color" label="颜色" min-width="110" />
          <el-table-column prop="country" label="国家" width="120" />
          <el-table-column prop="warehouse_region" label="ERP 仓库地区" min-width="220" />
          <el-table-column prop="current_qty" label="当前库存" width="110" />
          <el-table-column prop="in_transit_qty" label="在途库存" width="110" />
          <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
          <el-table-column label="更新时间" min-width="170">
            <template #default="{ row }">
              {{ formatDateTime(row.updated_at) }}
            </template>
          </el-table-column>
          <el-table-column v-if="canManageInventory" label="操作" width="340" fixed="right">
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
                v-for="item in countryOptions"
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
            >
              <el-option
                v-for="item in enabledWarehouseRegions"
                :key="item.id"
                :label="item.config_value"
                :value="item.config_value"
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

      <el-drawer v-model="transactionDrawer.visible" title="库存流水" size="720px">
        <div class="drawer-head">
          <div>
            <strong>{{ transactionDrawer.stock.product_name || "-" }}</strong>
            <p>{{ transactionDrawer.stock.product_code || "-" }} / {{ transactionDrawer.stock.color || "-" }}</p>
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
          <el-table-column prop="change_qty" label="变动数量" width="110" />
          <el-table-column prop="before_qty" label="变动前" width="100" />
          <el-table-column prop="after_qty" label="变动后" width="100" />
          <el-table-column prop="biz_remark" label="备注" min-width="180" show-overflow-tooltip />
          <el-table-column prop="operator_name" label="操作人" width="120" />
          <el-table-column label="时间" min-width="170">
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
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";

import MainLayout from "../layouts/MainLayout.vue";
import { getOrderFormOptions } from "../api/config";
import { hasAnyRole } from "../utils/auth";
import {
  adjustInventoryStock,
  createInventoryStock,
  deleteInventoryStock,
  downloadInventoryImportTemplate,
  getInventoryStocks,
  getInventoryTransactions,
  importInventoryStocks,
  updateInventoryStock
} from "../api/inventory";

const route = useRoute();
const router = useRouter();
const canManageInventory = hasAnyRole(["admin", "purchaser"]);
const loading = reactive({
  stocks: false,
  transactions: false,
  savingStock: false,
  savingAdjust: false,
  importing: false,
  downloadingTemplate: false
});

const productTree = ref([]);
const countryOptions = ref([]);
const warehouseRegionOptions = ref([]);
const stockRows = ref([]);

const stockFilters = reactive({
  keyword: "",
  sku_key: "",
  country: "",
  warehouse_region: "",
  low_stock_threshold: null
});

const stockPagination = reactive({
  page: 1,
  page_size: 50,
  total: 0
});
const deletingStockId = ref(null);
let stockSearchDebounceTimer = null;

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
const inventoryTipText = computed(() =>
  canManageInventory
    ? "ERP 仓库地区由基础设置统一维护，库存模块只负责使用。"
    : "普通用户可查看库存；请先选择 SKU / 颜色 和国家后再查询。"
);

const inventoryAccessTipText = computed(() =>
  canManageInventory
    ? "ERP 仓库地区由基础设置统一维护，库存模块只负责使用。"
    : "普通用户可直接查看全部库存，也可以按 SKU、国家和仓库地区筛选。"
);

function normalizeSkuKeyPart(value) {
  return String(value || "").trim().replace(/\s+/g, " ");
}

function buildSkuKey(productCode, color = "") {
  const normalizedProductCode = normalizeSkuKeyPart(productCode);
  const normalizedColor = normalizeSkuKeyPart(color);
  if (!normalizedProductCode && !normalizedColor) {
    return "";
  }
  return `${normalizedProductCode}::${normalizedColor}`;
}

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

function formatDateTime(value) {
  if (!value) return "-";
  return String(value).replace("T", " ").slice(0, 19);
}

function formatChangeType(value) {
  if (value === "INITIAL") return "初始化";
  if (value === "IN") return "入库";
  if (value === "OUT") return "出库";
  if (value === "ADJUST") return "盘点调整";
  return value || "-";
}

function getPublicFileUrl(fileUrl) {
  if (!fileUrl) {
    return "";
  }
  if (/^https?:\/\//.test(fileUrl)) {
    return fileUrl;
  }
  const apiBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
  const root = apiBase.replace(/\/api\/v1\/?$/, "");
  return `${root}${fileUrl}`;
}

function downloadBlob(blob, fileName) {
  const link = document.createElement("a");
  const objectUrl = URL.createObjectURL(blob);
  link.href = objectUrl;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(objectUrl);
}

function getStockImageUrl(row) {
  const exactSkuImage = productImageBySku.value.get(buildSkuKey(row.product_code, row.color));
  if (exactSkuImage) {
    return getPublicFileUrl(exactSkuImage);
  }

  const matchedProduct = (productTree.value || []).find((product) => product.product_name === row.product_name);
  return matchedProduct?.image_url ? getPublicFileUrl(matchedProduct.image_url) : "";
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
    initial_qty: 0,
    initial_in_transit_qty: 0,
    current_qty: 0,
    in_transit_qty: 0,
    remark: ""
  };
}

async function loadBaseOptions() {
  const response = await getOrderFormOptions();
  productTree.value = response.product_tree || [];
  countryOptions.value = response.local_countries || [];
  warehouseRegionOptions.value = response.warehouse_regions || [];
}

async function loadStocks() {
  const [productCode, color] = parseSkuKey(stockFilters.sku_key);
  loading.stocks = true;
  try {
    const normalizedKeyword = String(stockFilters.keyword || "").trim().replace(/\s+/g, " ");
    const response = await getInventoryStocks({
      page: stockPagination.page,
      page_size: stockPagination.page_size,
      keyword: normalizedKeyword || undefined,
      product_code: productCode || undefined,
      color: color || undefined,
      country: stockFilters.country || undefined,
      warehouse_region: stockFilters.warehouse_region || undefined,
      low_stock_threshold: Number.isFinite(Number(stockFilters.low_stock_threshold))
        ? Number(stockFilters.low_stock_threshold)
        : undefined
    });
    stockRows.value = response.items || [];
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
    ElMessage.success(`导入完成：新增 ${response.created_count} 条，跳过 ${response.skipped_count} 条`);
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

function resetStockFilters() {
  stockFilters.keyword = "";
  stockFilters.sku_key = "";
  stockFilters.country = "";
  stockFilters.warehouse_region = "";
  stockFilters.low_stock_threshold = null;
  handleStockSearch();
}

function applyFiltersFromRouteQuery() {
  stockFilters.keyword = String(route.query.keyword || "").trim();
  stockFilters.sku_key = buildSkuKey(...parseSkuKey(route.query.sku_key));
  stockFilters.country = String(route.query.country || "").trim();
  stockFilters.warehouse_region = String(route.query.warehouse_region || "").trim();
  const threshold = Number.parseInt(String(route.query.low_stock_threshold || "").trim(), 10);
  stockFilters.low_stock_threshold = Number.isInteger(threshold) && threshold >= 0 ? threshold : null;
}

function goToWarehouseSettings() {
  router.push("/settings/basic");
}

watch(
  () => [
    stockFilters.keyword,
    stockFilters.sku_key,
    stockFilters.country,
    stockFilters.warehouse_region,
    stockFilters.low_stock_threshold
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
        remark: stockDialog.form.remark
      });
    } else {
      await createInventoryStock({
        product_code: stockDialog.form.product_code,
        color: stockDialog.form.color,
        country: stockDialog.form.country,
        warehouse_region: stockDialog.form.warehouse_region,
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

  try {
    await ElMessageBox.confirm(
      `确定删除“${row.product_name || row.product_code} / ${row.country} / ${row.warehouse_region}”吗？这会同时删除该库存的流水记录。`,
      "删除库存",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning"
      }
    );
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
  await loadStocks();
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
