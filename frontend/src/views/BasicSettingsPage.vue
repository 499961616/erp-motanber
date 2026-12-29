<template>
  <MainLayout>
    <div class="settings-page">
      <section class="hero">
        <el-tabs v-model="activeTab" class="hero__tabs" @tab-change="handleTabChange">
          <el-tab-pane
            v-for="item in tabOptions"
            :key="item.key"
            :label="item.label"
            :name="item.key"
          />
        </el-tabs>

        <div class="hero__grid">
          <article class="hero__intro hero-card">
            <p class="hero__eyebrow">{{ activeTabMeta.badge }}</p>
            <h2>{{ activeTabMeta.heading }}</h2>
            <p>{{ activeTabMeta.description }}</p>
          </article>

          <article
            v-for="item in summaryCards"
            :key="item.label"
            class="hero-card stat-card"
          >
            <div>
              <p class="stat-card__label">{{ item.label }}</p>
              <strong>{{ item.value }}</strong>
              <span>{{ item.caption }}</span>
            </div>
            <div class="stat-card__icon" :class="`is-${item.tone}`">
              <component :is="item.icon" />
            </div>
          </article>
        </div>
      </section>

      <section class="content-card">
        <template v-if="activeTab === 'product-catalog'">
          <div class="toolbar">
            <el-input
              v-model="search.productCatalog"
              clearable
              class="toolbar__search"
              placeholder="搜索产品名称、SKU、颜色、备注"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <div class="toolbar__actions">
              <el-dropdown @command="handleBatchCommand">
                <el-button>
                  批量操作
                  <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="enable">批量启用</el-dropdown-item>
                    <el-dropdown-item command="disable">批量停用</el-dropdown-item>
                    <el-dropdown-item command="delete" divided>批量删除</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>

              <el-button plain @click="exportProductCatalog">
                <el-icon><Download /></el-icon>
                导出
              </el-button>

              <el-upload
                :auto-upload="false"
                :show-file-list="false"
                accept=".xlsx,.csv"
                :on-change="handleProductCatalogImportChange"
              >
                <el-button plain :loading="productCatalogImporting">
                  <el-icon><Download /></el-icon>
                  导入 Excel
                </el-button>
              </el-upload>
              <el-button plain @click="handleDownloadProductCatalogTemplate">
                <el-icon><Download /></el-icon>
                下载模板
              </el-button>
              <el-button type="primary" class="toolbar__primary" @click="openProductDialog()">
                <el-icon><Plus /></el-icon>
                新增产品 SKU
              </el-button>
            </div>
          </div>

          <el-card shadow="never" class="table-card">
            <el-table
              :data="pagedProductCatalogItems"
              v-loading="loading.productCatalog"
              @selection-change="selectedProductRows = $event"
            >
              <el-table-column type="selection" width="52" />
              <el-table-column label="产品图" width="94">
                <template #default="{ row }">
                  <el-popover
                    v-if="row.image_url"
                    placement="right"
                    trigger="hover"
                    :width="320"
                    popper-class="product-preview-popover"
                  >
                    <template #reference>
                      <el-image
                        :src="getPublicFileUrl(row.image_url)"
                        fit="cover"
                        class="product-thumb"
                      />
                    </template>
                    <img
                      :src="getPublicFileUrl(row.image_url)"
                      :alt="row.product_name"
                      class="product-preview-hover"
                    />
                  </el-popover>
                  <div v-else class="product-thumb product-thumb--empty">无图</div>
                </template>
              </el-table-column>
                            <el-table-column label="产品名称" min-width="200">
                <template #default="{ row }">
                  <span class="preserve-whitespace">{{ row.product_name }}</span>
                </template>
              </el-table-column>
              <el-table-column label="SKU" min-width="190">
                <template #default="{ row }">
                  <span class="preserve-whitespace">{{ row.product_code }}</span>
                </template>
              </el-table-column>
              <el-table-column label="颜色" min-width="240">
                <template #default="{ row }">
                  <div class="tag-wrap">
                    <el-tag
                      v-for="color in [row.color].filter(Boolean)"
                      :key="color"
                      effect="plain"
                      round
                      class="color-tag"
                    >
                      {{ color }}
                    </el-tag>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="110">
                <template #default="{ row }">
                  <span class="status-pill" :class="row.status === 1 ? 'is-on' : 'is-off'">
                    {{ row.status === 1 ? "启用" : "停用" }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
              <el-table-column label="操作" width="180" fixed="right">
                <template #default="{ row }">
                  <div class="table-actions">
                    <el-button link type="primary" @click="openProductDialog(row)">编辑</el-button>
                    <el-button link type="danger" @click="handleDeleteProductCatalog(row)">删除</el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>

            <div class="table-card__footer">
              <span>共 {{ filteredProductCatalogItems.length }} 条</span>
              <span>已选 {{ selectedProductRows.length }} 条</span>
            </div>
            <div class="pager">
              <el-pagination
                v-model:current-page="productPagination.page"
                v-model:page-size="productPagination.page_size"
                layout="total, sizes, prev, pager, next"
                :page-sizes="[10, 20, 50, 100]"
                :total="filteredProductCatalogItems.length"
              />
            </div>
          </el-card>

          <div class="note-card">
            <div class="note-card__title">
              <el-icon><InfoFilled /></el-icon>
              <span>使用说明</span>
            </div>
            <ol>
              <li>产品是商品的最小管理单元，每个产品可包含多个 SKU。</li>
              <li>只有状态为“启用”的 SKU 才会在订单和库存业务中生效。</li>
              <li>颜色支持自由录入，建议保持统一命名，便于后续搜索和导出。</li>
              <li>Excel 导入按四列读取：图片URL、产品名称、SKU、颜色；默认状态为启用，已存在记录会自动更新。</li>
            </ol>
          </div>
        </template>

        <template v-else>
          <div class="toolbar toolbar--config">
            <el-input
              v-model="search[activeTab]"
              clearable
              class="toolbar__search"
              :placeholder="`搜索${activeTabMeta.shortLabel}或备注`"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-button type="primary" class="toolbar__primary" @click="openConfigDialog(activeTab)">
              <el-icon><Plus /></el-icon>
              新增{{ activeTabMeta.shortLabel }}
            </el-button>
          </div>

          <el-card shadow="never" class="table-card">
            <el-table :data="pagedConfigItems(activeTab)" v-loading="loading[activeTab]">
              <el-table-column
                v-if="activeTab === 'warehouse_region'"
                prop="country_value"
                label="所属国家"
                min-width="140"
              />
              <el-table-column
                v-if="activeTab === 'warehouse_region'"
                prop="warehouse_name"
                label="仓库名称"
                min-width="160"
                show-overflow-tooltip
              />
              <el-table-column
                v-if="activeTab === 'warehouse_region'"
                label="仓库地址"
                min-width="240"
                show-overflow-tooltip
              >
                <template #default="{ row }">
                  {{ formatWarehouseAddresses(row.warehouse_address) }}
                </template>
              </el-table-column>
              <el-table-column
                v-if="activeTab === 'warehouse_region'"
                prop="receiver_address"
                label="收件地址"
                min-width="240"
                show-overflow-tooltip
              />
              <el-table-column
                v-if="activeTab === 'warehouse_region'"
                prop="return_address"
                label="退件地址"
                min-width="240"
                show-overflow-tooltip
              />
              <el-table-column
                v-if="activeTab === 'warehouse_region'"
                prop="erp_name"
                label="ERP"
                min-width="140"
                show-overflow-tooltip
              />
              <el-table-column
                v-if="activeTab === 'warehouse_region'"
                prop="erp_url"
                label="ERP 链接"
                min-width="220"
                show-overflow-tooltip
              />
              <el-table-column prop="config_value" :label="activeTabMeta.shortLabel" min-width="240" />
              <el-table-column label="状态" width="110">
                <template #default="{ row }">
                  <span class="status-pill" :class="row.status === 1 ? 'is-on' : 'is-off'">
                    {{ row.status === 1 ? "启用" : "停用" }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="remark" label="备注" min-width="220" show-overflow-tooltip />
              <el-table-column label="操作" width="140" fixed="right">
                <template #default="{ row }">
                  <div class="table-actions">
                    <el-button link type="primary" @click="openConfigDialog(activeTab, row)">编辑</el-button>
                    <el-button link type="danger" @click="handleDeleteConfig(activeTab, row)">删除</el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>

            <div class="table-card__footer">
              <span>共 {{ filteredConfigItems(activeTab).length }} 条</span>
              <span>{{ activeTabMeta.description }}</span>
            </div>
            <div class="pager">
              <el-pagination
                v-model:current-page="configPagination[activeTab].page"
                v-model:page-size="configPagination[activeTab].page_size"
                layout="total, sizes, prev, pager, next"
                :page-sizes="[10, 20, 50, 100]"
                :total="filteredConfigItems(activeTab).length"
              />
            </div>
          </el-card>
        </template>
      </section>

      <el-dialog
        v-model="configDialog.visible"
        :title="configDialog.isEdit ? `编辑${currentConfigTab?.singleLabel || '配置'}` : `新增${currentConfigTab?.singleLabel || '配置'}`"
        width="520px"
      >
        <el-form :model="configDialog.form" label-width="100px">
          <el-form-item v-if="configDialog.configType === 'warehouse_region'" label="所属国家">
            <el-select v-model="configDialog.form.country_value" filterable class="full-width" placeholder="请选择国家">
              <el-option
                v-for="item in configItems.country_type"
                :key="item.id"
                :label="item.config_value"
                :value="item.config_value"
              />
            </el-select>
          </el-form-item>
          <el-form-item v-if="configDialog.configType === 'warehouse_region'" label="仓库地址">
            <el-select
              v-model="configDialog.form.warehouse_address_list"
              multiple
              filterable
              allow-create
              default-first-option
              collapse-tags
              collapse-tags-tooltip
              class="full-width"
              placeholder="可输入多个仓库地址，回车确认"
            >
              <el-option
                v-for="item in warehouseAddressOptions"
                :key="item"
                :label="item"
                :value="item"
              />
            </el-select>
          </el-form-item>
          <el-form-item v-if="configDialog.configType === 'warehouse_region'" label="仓库名称">
            <el-input v-model.trim="configDialog.form.warehouse_name" placeholder="请输入仓库名称" />
          </el-form-item>
          <el-form-item v-if="configDialog.configType === 'warehouse_region'" label="收件地址">
            <el-input v-model.trim="configDialog.form.receiver_address" type="textarea" :rows="3" placeholder="请输入收件地址" />
          </el-form-item>
          <el-form-item v-if="configDialog.configType === 'warehouse_region'" label="退件地址">
            <el-input v-model.trim="configDialog.form.return_address" type="textarea" :rows="3" placeholder="请输入退件地址" />
          </el-form-item>
          <el-form-item v-if="configDialog.configType === 'warehouse_region'" label="ERP">
            <el-input v-model.trim="configDialog.form.erp_name" placeholder="请输入 ERP 名称" />
          </el-form-item>
          <el-form-item v-if="configDialog.configType === 'warehouse_region'" label="ERP 链接">
            <el-input v-model.trim="configDialog.form.erp_url" placeholder="请输入 ERP 链接" />
          </el-form-item>
          <el-form-item :label="currentConfigTab?.singleLabel || '名称'">
            <el-input v-model.trim="configDialog.form.config_value" />
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="configDialog.form.status" class="full-width">
              <el-option label="启用" :value="1" />
              <el-option label="停用" :value="0" />
            </el-select>
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model.trim="configDialog.form.remark" type="textarea" :rows="3" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="configDialog.visible = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="submitConfigDialog">保存</el-button>
        </template>
      </el-dialog>

      <el-dialog
        v-model="productDialog.visible"
        :title="productDialog.isEdit ? '编辑产品 SKU' : '新增产品 SKU'"
        width="620px"
      >
        <el-form :model="productDialog.form" label-width="110px">
          <el-form-item label="产品图">
            <div class="product-image-field">
              <el-upload
                :auto-upload="false"
                :show-file-list="false"
                accept="image/*"
                :on-change="handleProductImageChange"
              >
                <el-button :loading="imageUploading">上传产品图</el-button>
              </el-upload>
              <div class="product-image-tip">
                支持 JPG、PNG 等图片格式，超过 5MB 时会自动压缩后上传。
              </div>
              <el-image
                v-if="productDialog.previewUrl"
                :src="productDialog.previewUrl"
                fit="cover"
                class="product-preview"
                :preview-src-list="[productDialog.previewUrl]"
                hide-on-click-modal
                preview-teleported
              />
            </div>
          </el-form-item>
          <el-form-item label="产品名称">
            <el-input v-model.trim="productDialog.form.product_name" />
          </el-form-item>
          <el-form-item label="SKU">
            <el-input v-model.trim="productDialog.form.product_code" />
          </el-form-item>
          <el-form-item label="颜色">
            <el-select
              v-model="productDialog.form.color"
              filterable
              allow-create
              default-first-option
              placeholder="请输入或选择多个颜色"
              class="full-width"
            >
              <el-option
                v-for="color in allKnownColors"
                :key="color"
                :label="color"
                :value="color"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="productDialog.form.status" class="full-width">
              <el-option label="启用" :value="1" />
              <el-option label="停用" :value="0" />
            </el-select>
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model.trim="productDialog.form.remark" type="textarea" :rows="3" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="productDialog.visible = false">取消</el-button>
          <el-button type="primary" :loading="saving" @click="submitProductDialog">保存</el-button>
        </template>
      </el-dialog>

    </div>
  </MainLayout>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  ArrowDown,
  Box,
  Brush,
  CollectionTag,
  Download,
  InfoFilled,
  Plus,
  Search,
  Van
} from "@element-plus/icons-vue";

import MainLayout from "../layouts/MainLayout.vue";
import {
  createProductCatalogItem,
  createSettingConfigOption,
  downloadProductCatalogImportTemplate,
  deleteProductCatalogItem,
  deleteSettingConfigOption,
  getProductCatalogList,
  getSettingConfigOptions,
  importProductCatalog,
  updateProductCatalogItem,
  updateSettingConfigOption,
  uploadProductCatalogImage
} from "../api/settings";
import { downloadBlob, getPublicFileUrl, parseWarehouseAddresses } from "../utils/common";

const route = useRoute();
const router = useRouter();
const activeTab = ref("product-catalog");
const saving = ref(false);
const imageUploading = ref(false);
const productCatalogImporting = ref(false);
const selectedProductRows = ref([]);
const PRODUCT_IMAGE_MAX_SIZE = 5 * 1024 * 1024;

const configTabs = [
  {
    key: "country_type",
    label: "国家管理",
    shortLabel: "国家",
    singleLabel: "国家",
    badge: "Country Configuration",
    heading: "国家资料维护",
    description: "维护下单国家与本土仓目标国家，保证业务配置统一。"
  },
  {
    key: "warehouse_region",
    label: "ERP 仓库地区",
    shortLabel: "仓库地区",
    singleLabel: "仓库地区",
    badge: "Warehouse Region",
    heading: "ERP 仓库地区维护",
    description: "维护 ERP 仓库地区下拉项，确保仓区映射准确。"
  },
  {
    key: "supplier",
    label: "供应商管理",
    shortLabel: "供应商",
    singleLabel: "供应商",
    badge: "Supplier Management",
    heading: "供应商资料维护",
    description: "维护供应商基础档案，便于采购、订单与履约协同。"
  }
];

const tabOptions = [
  {
    key: "product-catalog",
    label: "产品与 SKU 维护",
    shortLabel: "产品 SKU",
    singleLabel: "产品 SKU",
    badge: "Product Catalog",
    heading: "产品与 SKU 维护",
    description: "维护产品图、SKU、颜色及备注信息，统一产品基础资料。"
  },
  ...configTabs
];

const loading = reactive({
  productCatalog: false,
  country_type: false,
  warehouse_region: false,
  supplier: false,
  shippingCompany: false
});

const search = reactive({
  productCatalog: "",
  country_type: "",
  warehouse_region: "",
  supplier: "",
  shippingCompany: ""
});

const configItems = reactive({
  country_type: [],
  warehouse_region: [],
  supplier: []
});

const shippingCompanyItems = ref([]);
const productCatalogItems = ref([]);

const productPagination = reactive({
  page: 1,
  page_size: 50
});
const configPagination = reactive({
  country_type: { page: 1, page_size: 50 },
  warehouse_region: { page: 1, page_size: 50 },
  supplier: { page: 1, page_size: 50 }
});

const configDialog = reactive({
  visible: false,
  isEdit: false,
  configType: "",
  itemId: null,
  form: createDefaultConfigForm()
});

const shippingCompanyDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  form: createDefaultShippingCompanyForm()
});

const productDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  previewUrl: "",
  form: createDefaultProductForm()
});

const currentConfigTab = computed(() =>
  configTabs.find((item) => item.key === configDialog.configType) || null
);

const activeTabMeta = computed(() =>
  tabOptions.find((item) => item.key === activeTab.value) || tabOptions[0]
);

const allKnownColors = computed(() => {
  const values = new Set();
  productCatalogItems.value.forEach((item) => {
    if (item.color) {
      values.add(item.color);
    }
  });
  return Array.from(values);
});

const filteredProductCatalogItems = computed(() => {
  const keyword = search.productCatalog.trim().toLowerCase();
  if (!keyword) {
    return productCatalogItems.value;
  }
  return productCatalogItems.value.filter((item) => {
    const haystack = [
      item.product_name,
      item.product_code,
      item.color || "",
      item.remark || ""
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(keyword);
  });
});

const pagedProductCatalogItems = computed(() => {
  const start = (productPagination.page - 1) * productPagination.page_size;
  const end = start + productPagination.page_size;
  return filteredProductCatalogItems.value.slice(start, end);
});

const filteredShippingCompanyItems = computed(() => {
  const keyword = search.shippingCompany.trim().toLowerCase();
  if (!keyword) {
    return shippingCompanyItems.value;
  }
  return shippingCompanyItems.value.filter((item) =>
    [item.company_name, item.company_code, item.company_type]
      .join(" ")
      .toLowerCase()
      .includes(keyword)
  );
});

const summaryCards = computed(() => {
  if (activeTab.value === "product-catalog") {
    const total = productCatalogItems.value.length;
    const enabled = productCatalogItems.value.filter((item) => item.status === 1).length;
    const colorCount = allKnownColors.value.length;
    const withImage = productCatalogItems.value.filter((item) => item.image_url).length;

    return [
      {
        label: "产品总数",
        value: total.toLocaleString(),
        caption: `启用 ${enabled} 项`,
        icon: Box,
        tone: "blue"
      },
      {
        label: "SKU 总数",
        value: total.toLocaleString(),
        caption: `已配图 ${withImage} 项`,
        icon: CollectionTag,
        tone: "green"
      },
      {
        label: "颜色数量",
        value: colorCount.toLocaleString(),
        caption: "覆盖常用颜色库",
        icon: Brush,
        tone: "orange"
      }
    ];
  }

  if (activeTab.value === "shipping-company") {
    const items = shippingCompanyItems.value;
    const enabled = items.filter((item) => item.status === 1).length;
    const types = new Set(items.map((item) => item.company_type).filter(Boolean));

    return [
      {
        label: "公司总数",
        value: items.length.toLocaleString(),
        caption: "支持下拉模糊搜索",
        icon: Van,
        tone: "blue"
      },
      {
        label: "启用数量",
        value: enabled.toLocaleString(),
        caption: "当前可用于物流录入",
        icon: CollectionTag,
        tone: "green"
      },
      {
        label: "公司类型",
        value: types.size.toLocaleString(),
        caption: "已覆盖的类型数",
        icon: Brush,
        tone: "orange"
      }
    ];
  }

  const items = configItems[activeTab.value] || [];
  const enabled = items.filter((item) => item.status === 1).length;
  const withRemark = items.filter((item) => item.remark).length;

  return [
    {
      label: `${activeTabMeta.value.shortLabel}总数`,
      value: items.length.toLocaleString(),
      caption: "当前已维护",
      icon: Van,
      tone: "blue"
    },
    {
      label: "启用数量",
      value: enabled.toLocaleString(),
      caption: "可参与业务流程",
      icon: CollectionTag,
      tone: "green"
    },
    {
      label: "备注完善度",
      value: withRemark.toLocaleString(),
      caption: "带备注配置项",
      icon: Brush,
      tone: "orange"
    }
  ];
});

const loaded = new Set();
watch(
  () => route.query.tab,
  async (tab) => {
    const matched = tabOptions.find((item) => item.key === tab);
    activeTab.value = matched?.key || "product-catalog";
    const key = activeTab.value === "product-catalog" ? "productCatalog" : activeTab.value;
    const required = key === "warehouse_region" ? [key, "country_type"] : [key];
    await Promise.all(required.map(async (name) => {
      if (loaded.has(name) || loading[name]) return;
      if (name === "productCatalog") await fetchProductCatalog();
      else await fetchConfigOptions(name);
      loaded.add(name);
    }));
  },
  { immediate: true }
);

function createDefaultConfigForm() {
  return {
    config_value: "",
    country_value: "",
    warehouse_name: "",
    warehouse_address: "",
    warehouse_address_list: [],
    receiver_address: "",
    return_address: "",
    erp_name: "",
    erp_url: "",
    sort_no: 0,
    status: 1,
    remark: ""
  };
}

function formatWarehouseAddresses(value) {
  const items = parseWarehouseAddresses(value);
  return items.length ? items.join(" / ") : "-";
}

const warehouseAddressOptions = computed(() =>
  Array.from(
    new Set(
      (configItems.warehouse_region || [])
        .flatMap((item) => parseWarehouseAddresses(item.warehouse_address))
        .filter(Boolean)
    )
  )
);

function createDefaultShippingCompanyForm() {
  return {
    company_name: "",
    company_code: "",
    company_type: "",
    status: 1
  };
}

function createDefaultProductForm() {
  return {
    product_name: "",
    product_code: "",
    color: "",
    image_url: "",
    sort_no: 0,
    status: 1,
    remark: ""
  };
}

function buildCompressedFileName(fileName) {
  const baseName = fileName.replace(/\.[^.]+$/, "") || "product-image";
  return `${baseName}.jpg`;
}


function filteredConfigItems(configType) {
  const keyword = (search[configType] || "").trim().toLowerCase();
  const items = configItems[configType] || [];
  if (!keyword) {
    return items;
  }
  return items.filter((item) => {
    const haystack = [
      item.country_value || "",
      item.config_value || "",
      item.warehouse_name || "",
      item.warehouse_address || "",
      item.receiver_address || "",
      item.return_address || "",
      item.erp_name || "",
      item.erp_url || "",
      item.remark || ""
    ].join(" ").toLowerCase();
    return haystack.includes(keyword);
  });
}

function pagedConfigItems(configType) {
  const pager = configPagination[configType];
  const items = filteredConfigItems(configType);
  if (!pager) {
    return items;
  }
  const start = (pager.page - 1) * pager.page_size;
  const end = start + pager.page_size;
  return items.slice(start, end);
}

function handleTabChange(tabName) {
  router.replace({ query: { ...route.query, tab: tabName } });
}

function buildProductPayload(source, overrides = {}) {
  return {
    product_name: source.product_name,
    product_code: normalizeSkuText(source.product_code),
    color: source.color || "",
    image_url: source.image_url || "",
    sort_no: source.sort_no || 0,
    status: source.status,
    remark: source.remark || "",
    ...overrides
  };
}

function normalizeSkuText(value) {
  return String(value || "").trim();
}

async function fetchProductCatalog() {
  loading.productCatalog = true;
  try {
    const response = await getProductCatalogList();
    productCatalogItems.value = (response.items || []).map((item) => ({
      ...item,
      product_code: normalizeSkuText(item.product_code),
    }));
  } finally {
    loading.productCatalog = false;
  }
}

async function fetchConfigOptions(configType) {
  loading[configType] = true;
  try {
    const response = await getSettingConfigOptions(configType);
    configItems[configType] = response.items || [];
  } finally {
    loading[configType] = false;
  }
}

async function fetchShippingCompanies() {
  loading.shippingCompany = true;
  try {
    const response = await getShippingCompanyList();
    shippingCompanyItems.value = response.items || [];
  } finally {
    loading.shippingCompany = false;
  }
}

function openConfigDialog(configType, row = null) {
  configDialog.visible = true;
  configDialog.configType = configType;
  configDialog.isEdit = Boolean(row);
  configDialog.itemId = row?.id || null;
  configDialog.form = row
    ? {
        country_value: row.country_value || "",
        warehouse_name: row.warehouse_name || "",
        warehouse_address_list: parseWarehouseAddresses(row.warehouse_address),
        receiver_address: row.receiver_address || "",
        return_address: row.return_address || "",
        erp_name: row.erp_name || "",
        erp_url: row.erp_url || "",
        config_value: row.config_value,
        sort_no: row.sort_no,
        status: row.status,
        remark: row.remark || ""
      }
    : createDefaultConfigForm();
}

function openShippingCompanyDialog(row = null) {
  shippingCompanyDialog.visible = true;
  shippingCompanyDialog.isEdit = Boolean(row);
  shippingCompanyDialog.itemId = row?.id || null;
  shippingCompanyDialog.form = row
    ? {
        company_name: row.company_name,
        company_code: row.company_code,
        company_type: row.company_type,
        status: row.status
      }
    : createDefaultShippingCompanyForm();
}

function openProductDialog(row = null) {
  productDialog.visible = true;
  productDialog.isEdit = Boolean(row);
  productDialog.itemId = row?.id || null;
  productDialog.form = row
    ? buildProductPayload(row)
    : createDefaultProductForm();
  productDialog.previewUrl = productDialog.form.image_url
    ? getPublicFileUrl(productDialog.form.image_url)
    : "";
}

function validateConfigForm() {
  if (configDialog.configType === "warehouse_region" && !configDialog.form.country_value) {
    return "请选择所属国家";
  }
  if (!configDialog.form.config_value) {
    return "请填写名称";
  }
  return "";
}

function validateShippingCompanyForm() {
  const { company_name, company_code, company_type } = shippingCompanyDialog.form;
  if (!company_name || !company_code || !company_type) {
    return "请完整填写公司名称、公司编码和公司类型";
  }
  return "";
}

function validateProductForm() {
  const { product_name, product_code, color } = productDialog.form;
  if (!product_name || !product_code || !String(color || "").trim()) {
    return "请填写完整的产品与 SKU 信息";
  }
  return "";
}

async function submitConfigDialog() {
  const errorMessage = validateConfigForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    const payload = {
      ...configDialog.form,
      warehouse_address:
        configDialog.configType === "warehouse_region"
          ? (configDialog.form.warehouse_address_list || [])
              .map((item) => String(item || "").trim())
              .filter(Boolean)
              .join("\n")
          : undefined
    };
    delete payload.warehouse_address_list;
    if (configDialog.isEdit && configDialog.itemId) {
      await updateSettingConfigOption(configDialog.configType, configDialog.itemId, payload);
      ElMessage.success("配置已更新");
    } else {
      await createSettingConfigOption(configDialog.configType, payload);
      ElMessage.success("配置已新增");
    }
    configDialog.visible = false;
    await fetchConfigOptions(configDialog.configType);
  } finally {
    saving.value = false;
  }
}

async function submitShippingCompanyDialog() {
  const errorMessage = validateShippingCompanyForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    const payload = {
      company_name: shippingCompanyDialog.form.company_name,
      company_code: shippingCompanyDialog.form.company_code,
      company_type: shippingCompanyDialog.form.company_type,
      status: shippingCompanyDialog.form.status
    };
    if (shippingCompanyDialog.isEdit && shippingCompanyDialog.itemId) {
      await updateShippingCompany(shippingCompanyDialog.itemId, payload);
      ElMessage.success("快递公司已更新");
    } else {
      await createShippingCompany(payload);
      ElMessage.success("快递公司已新增");
    }
    shippingCompanyDialog.visible = false;
    await fetchShippingCompanies();
  } finally {
    saving.value = false;
  }
}

async function submitProductDialog() {
  const errorMessage = validateProductForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    const payload = {
      ...productDialog.form,
      product_code: normalizeSkuText(productDialog.form.product_code),
      color: String(productDialog.form.color || "").trim()
    };
    if (productDialog.isEdit && productDialog.itemId) {
      await updateProductCatalogItem(productDialog.itemId, payload);
      ElMessage.success("产品 SKU 已更新");
    } else {
      await createProductCatalogItem(payload);
      ElMessage.success("产品 SKU 已新增");
    }
    productDialog.visible = false;
    await fetchProductCatalog();
  } finally {
    saving.value = false;
  }
}

function readImageResolution(file) {
  return new Promise((resolve, reject) => {
    const objectUrl = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      resolve({ width: image.width, height: image.height, objectUrl });
    };
    image.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      reject(new Error("INVALID_IMAGE"));
    };
    image.src = objectUrl;
  });
}

function canvasToBlob(canvas, quality) {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          reject(new Error("CANVAS_TO_BLOB_FAILED"));
          return;
        }
        resolve(blob);
      },
      "image/jpeg",
      quality
    );
  });
}

async function compressProductImageIfNeeded(file) {
  const initial = await readImageResolution(file);
  const needsCompress = file.size > PRODUCT_IMAGE_MAX_SIZE;

  if (!needsCompress) {
    return {
      file,
      previewUrl: initial.objectUrl,
      compressed: false
    };
  }

  URL.revokeObjectURL(initial.objectUrl);

  const sourceUrl = URL.createObjectURL(file);
  const sourceImage = await new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("INVALID_IMAGE"));
    image.src = sourceUrl;
  });

  let width = sourceImage.width;
  let height = sourceImage.height;

  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d");
  if (!context) {
    throw new Error("CANVAS_CONTEXT_UNAVAILABLE");
  }

  let blob = null;
  let quality = 0.92;

  while (true) {
    canvas.width = width;
    canvas.height = height;
    context.clearRect(0, 0, width, height);
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, width, height);
    context.drawImage(sourceImage, 0, 0, width, height);

    blob = await canvasToBlob(canvas, quality);
    if (blob.size <= PRODUCT_IMAGE_MAX_SIZE) {
      break;
    }

    if (quality > 0.55) {
      quality = Math.max(0.55, Number((quality - 0.08).toFixed(2)));
      continue;
    }

    break;
  }

  if (!blob || blob.size > PRODUCT_IMAGE_MAX_SIZE) {
    throw new Error("COMPRESS_IMAGE_FAILED");
  }

  const compressedFile = new File([blob], buildCompressedFileName(file.name), {
    type: "image/jpeg"
  });
  URL.revokeObjectURL(sourceUrl);
  return {
    file: compressedFile,
    previewUrl: URL.createObjectURL(blob),
    compressed: true
  };
}

async function handleProductImageChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }
  if (!raw.type.startsWith("image/")) {
    ElMessage.warning("请上传图片文件");
    return;
  }

  let preparedImage;
  try {
    preparedImage = await compressProductImageIfNeeded(raw);
  } catch {
    ElMessage.warning("图片处理失败，请更换图片后重试");
    return;
  }

  imageUploading.value = true;
  try {
    const response = await uploadProductCatalogImage(preparedImage.file);
    productDialog.form.image_url = response.image_url;
    productDialog.previewUrl = preparedImage.previewUrl;
    ElMessage.success(preparedImage.compressed ? "产品图已压缩并上传" : "产品图已上传");
  } finally {
    imageUploading.value = false;
  }
}

async function handleShippingCompanyImportChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }

  shippingCompanyImporting.value = true;
  try {
    const response = await importShippingCompanies(raw, true);
    ElMessage.success(
      `导入完成：新增 ${response.created_count} 条，更新 ${response.updated_count} 条，跳过 ${response.skipped_count} 条`
    );
    await fetchShippingCompanies();
  } finally {
    shippingCompanyImporting.value = false;
  }
}

async function handleProductCatalogImportChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }

  productCatalogImporting.value = true;
  try {
    const response = await importProductCatalog(raw);
    ElMessage.success(
      `导入完成：新增 ${response.created_count} 条，更新 ${response.updated_count || 0} 条，跳过 ${response.skipped_count} 条`
    );
    await fetchProductCatalog();
  } finally {
    productCatalogImporting.value = false;
  }
}

async function handleDownloadProductCatalogTemplate() {
  const blob = await downloadProductCatalogImportTemplate();
  downloadBlob(blob, "product-catalog-import-template.xlsx");
  ElMessage.success("模板下载成功");
}

async function handleDeleteConfig(configType, row) {
  await ElMessageBox.confirm(
    `确定删除“${row.config_value}”吗？`,
    "删除配置",
    {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning"
    }
  );
  await deleteSettingConfigOption(configType, row.id);
  ElMessage.success("配置已删除");
  await fetchConfigOptions(configType);
}

async function handleDeleteShippingCompany(row) {
  await ElMessageBox.confirm(
    `确定删除“${row.company_name}”吗？`,
    "删除快递公司",
    {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning"
    }
  );
  await deleteShippingCompany(row.id);
  ElMessage.success("快递公司已删除");
  await fetchShippingCompanies();
}

async function handleDeleteProductCatalog(row) {
  await ElMessageBox.confirm(
    `确定删除“${row.product_name} / ${row.product_code}”吗？`,
    "删除产品 SKU",
    {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning"
    }
  );
  await deleteProductCatalogItem(row.id);
  ElMessage.success("产品 SKU 已删除");
  await fetchProductCatalog();
}

async function handleBatchCommand(command) {
  if (!selectedProductRows.value.length) {
    ElMessage.warning("请先选择需要操作的产品");
    return;
  }

  if (command === "delete") {
    await ElMessageBox.confirm(
      `确定删除选中的 ${selectedProductRows.value.length} 条产品记录吗？`,
      "批量删除",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning"
      }
    );
    await Promise.all(selectedProductRows.value.map((row) => deleteProductCatalogItem(row.id)));
    ElMessage.success("批量删除完成");
    selectedProductRows.value = [];
    await fetchProductCatalog();
    return;
  }

  const status = command === "enable" ? 1 : 0;
  await Promise.all(
    selectedProductRows.value.map((row) =>
      updateProductCatalogItem(row.id, buildProductPayload(row, { status }))
    )
  );
  ElMessage.success(status === 1 ? "批量启用完成" : "批量停用完成");
  await fetchProductCatalog();
}

function exportProductCatalog() {
  const rows = filteredProductCatalogItems.value;
  if (!rows.length) {
    ElMessage.warning("当前没有可导出的数据");
    return;
  }

  const header = ["产品名称", "SKU", "颜色", "状态", "备注"];
  const body = rows.map((row) => [
    row.product_name,
    row.product_code,
    row.color || "",
    row.status === 1 ? "启用" : "停用",
    row.remark || ""
  ]);

  const csv = [header, ...body]
    .map((line) =>
      line
        .map((cell) => `"${String(cell ?? "").replace(/"/g, "\"\"")}"`)
        .join(",")
    )
    .join("\n");

  downloadBlob(new Blob([`\uFEFF${csv}`], { type: "text/csv;charset=utf-8;" }), "product-sku-list.csv");
  ElMessage.success("导出成功");
}

</script>

<style scoped>
.settings-page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.hero {
  padding: 8px 0 0;
}

.hero__tabs :deep(.el-tabs__header) {
  margin: 0 0 20px;
}

.hero__tabs :deep(.el-tabs__nav-wrap::after) {
  background: rgba(215, 226, 242, 0.72);
}

.hero__tabs :deep(.el-tabs__item) {
  height: 44px;
  font-size: 16px;
  color: #53647f;
}

.hero__tabs :deep(.el-tabs__item.is-active) {
  color: #2478ff;
  font-weight: 700;
}

.hero__tabs :deep(.el-tabs__active-bar) {
  height: 3px;
  border-radius: 999px;
  background: linear-gradient(90deg, #2e82ff, #63b1ff);
}

.hero__grid {
  display: grid;
  grid-template-columns: 1.1fr repeat(3, minmax(180px, 1fr));
  gap: 16px;
}

.hero-card {
  min-height: 150px;
  padding: 26px 24px;
  border-radius: 24px;
  border: 1px solid rgba(222, 232, 246, 0.95);
  background: rgba(255, 255, 255, 0.84);
  backdrop-filter: blur(14px);
  box-shadow: 0 16px 40px rgba(71, 104, 156, 0.08);
}

.hero__intro {
  background:
    radial-gradient(circle at top right, rgba(60, 142, 255, 0.15), transparent 34%),
    rgba(255, 255, 255, 0.9);
}

.hero__eyebrow {
  margin: 0 0 16px;
  color: #3e8cff;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.hero__intro h2 {
  margin: 0 0 12px;
  color: #17263d;
  font-size: 32px;
  line-height: 1.2;
}

.hero__intro p {
  margin: 0;
  color: #6b7a92;
  line-height: 1.8;
}

.stat-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.stat-card__label {
  margin: 0 0 14px;
  color: #6f7f97;
  font-size: 14px;
}

.stat-card strong {
  display: block;
  color: #111f33;
  font-size: 42px;
  line-height: 1;
}

.stat-card span {
  display: block;
  margin-top: 12px;
  color: #6f7f97;
  font-size: 14px;
}

.stat-card__icon {
  width: 64px;
  height: 64px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  font-size: 28px;
}

.stat-card__icon.is-blue {
  background: rgba(58, 132, 255, 0.12);
  color: #3d86ff;
}

.stat-card__icon.is-green {
  background: rgba(56, 194, 122, 0.12);
  color: #2ab56e;
}

.stat-card__icon.is-orange {
  background: rgba(255, 176, 32, 0.14);
  color: #f2a100;
}

.content-card {
  padding: 18px;
  border-radius: 28px;
  border: 1px solid rgba(219, 230, 247, 0.95);
  background: rgba(255, 255, 255, 0.84);
  box-shadow: 0 20px 44px rgba(71, 104, 156, 0.08);
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.toolbar__search {
  max-width: 420px;
}

.toolbar__search :deep(.el-input__wrapper) {
  min-height: 44px;
  border-radius: 14px;
  box-shadow: none;
  border: 1px solid #dce6f5;
}

.toolbar__actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.toolbar__primary {
  min-width: 156px;
}

.table-card {
  border: 1px solid #e1eaf8;
  border-radius: 24px;
}

.table-card :deep(.el-card__body) {
  padding: 0;
}

.table-card :deep(.el-table) {
  --el-table-border-color: #eef3fb;
  --el-table-header-bg-color: #fbfdff;
  --el-table-row-hover-bg-color: #f6faff;
  border-radius: 24px 24px 0 0;
}

.table-card :deep(.el-table th.el-table__cell) {
  color: #6d7d96;
  font-weight: 700;
}

.table-card :deep(.el-table td.el-table__cell),
.table-card :deep(.el-table th.el-table__cell) {
  padding: 18px 0;
}

.table-card__footer {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px 18px;
  color: #6e7d93;
  font-size: 14px;
  border-top: 1px solid #eef3fb;
}

.product-thumb {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  border: 1px solid #e1eaf8;
  background: linear-gradient(180deg, #ffffff, #f4f8ff);
  overflow: hidden;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
}

.product-thumb--empty {
  display: grid;
  place-items: center;
  color: #9aa9bf;
  font-size: 12px;
}

.product-preview-hover {
  display: block;
  width: 100%;
  max-width: 280px;
  border-radius: 18px;
  background: #ffffff;
  object-fit: contain;
}

.product-image-field {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
}

.product-image-tip {
  font-size: 12px;
  color: #7a8795;
}

.product-preview {
  width: 112px;
  height: 112px;
  border-radius: 18px;
  border: 1px solid #dfe9f8;
  background: linear-gradient(180deg, #ffffff, #f4f8ff);
  overflow: hidden;
}

.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.color-tag {
  border-color: #d3e3ff;
  color: #2e7cff;
  background: #f5f9ff;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 52px;
  height: 28px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 600;
}

.status-pill.is-on {
  color: #1f9c5c;
  background: rgba(46, 189, 107, 0.12);
}

.status-pill.is-off {
  color: #8a99ad;
  background: rgba(130, 145, 166, 0.12);
}

.empty-text {
  color: #9aa9bf;
}

.table-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.note-card {
  margin-top: 18px;
  padding: 18px 20px;
  border-radius: 22px;
  background: linear-gradient(180deg, rgba(238, 246, 255, 0.92), rgba(243, 247, 255, 0.92));
  border: 1px solid #dfebff;
}

.note-card__title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  color: #327ef1;
  font-weight: 700;
}

.note-card ol {
  margin: 0;
  padding-left: 20px;
  color: #60708a;
  line-height: 1.9;
}

.full-width {
  width: 100%;
}

.preserve-whitespace {
  white-space: pre-wrap;
  word-break: break-word;
}

@media (max-width: 1280px) {
  .hero__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .hero__grid {
    grid-template-columns: 1fr;
  }

  .toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .toolbar__search {
    max-width: none;
  }

  .toolbar__actions {
    justify-content: flex-end;
  }

  .table-card__footer {
    flex-direction: column;
  }
}
</style>
