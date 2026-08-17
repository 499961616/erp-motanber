<template>
  <MainLayout>
    <div class="page-stack">
      <el-card shadow="never" class="toolbar-card">
        <div class="toolbar">
          <div class="toolbar-copy">
            <span class="toolbar-eyebrow">订单中心</span>
            <h2>下单管理</h2>
            <p>支持按关键词和状态快速筛选订单，并可直接查看详情、编辑订单与维护物流信息。</p>
          </div>

          <div class="toolbar-actions">
            <div class="create-entry">
              <el-button class="create-entry__button" type="primary" @click="openCreateDialog">新建订单</el-button>
            </div>
          </div>
        </div>

<div class="toolbar-filters">
          <el-input
            class="toolbar-filters__keyword"
            v-model="query.keyword"
            clearable
            placeholder="搜索订单号、下单人、产品名称、商品编码"
          />
          <el-date-picker
            class="toolbar-filters__daterange"
            v-model="orderDateRange"
            type="daterange"
            unlink-panels
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            clearable
          />
          <el-select class="toolbar-filters__select" v-model="query.country" clearable filterable placeholder="国家筛选">
            <el-option
              v-for="item in countryOptions"
              :key="item.config_key"
              :label="item.config_value"
              :value="item.config_value"
            />
          </el-select>
          <el-select class="toolbar-filters__select" v-model="query.erp_warehouse_region" clearable filterable placeholder="ERP筛选">
            <el-option
              v-for="item in queryWarehouseRegionOptions"
              :key="item.config_key"
              :label="item.config_value"
              :value="item.config_value"
            />
          </el-select>
          <el-select class="toolbar-filters__select" v-model="query.current_status" clearable placeholder="状态筛选">
            <el-option
              v-for="item in statusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-select class="toolbar-filters__select" v-model="query.purchase_confirm_status" clearable placeholder="采购确认">
            <el-option
              v-for="item in purchaseConfirmStatusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-select
            v-if="canViewLogisticsFinanceFields"
            class="toolbar-filters__select"
            v-model="query.payment_status"
            clearable
            placeholder="付款状态"
          >
            <el-option
              v-for="item in paymentStatusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </div>

        <div class="summary-strip">
          <div class="summary-chip">
            <span>订单总数</span>
            <strong>{{ total }}</strong>
          </div>
          <div class="summary-chip">
            <span>每页条数</span>
            <strong>{{ query.page_size }}</strong>
          </div>
          <div class="summary-chip">
            <span>当前筛选</span>
            <strong>{{ activeStatusLabel }}</strong>
          </div>
        </div>
      </el-card>

      <el-card shadow="never" class="table-card">
        <div class="table-header">
          <div>
            <h3>订单列表</h3>
            <p>点击任意行可打开订单详情抽屉。</p>
          </div>
          <div class="table-header-meta">当前第 {{ query.page }} 页</div>
        </div>

        <el-table :data="orders" v-loading="loading" stripe row-class-name="clickable-row" @row-click="openDetailDrawer">
        <el-table-column prop="submit_user_name" label="下单人" width="120" />
        <el-table-column label="下单时间" width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.order_date) }}
          </template>
        </el-table-column>
        <el-table-column prop="order_no" label="订单号" min-width="180" />
        <el-table-column label="产品图片" width="100" align="center">
          <template #default="{ row }">
            <div class="order-list-image-cell">
              <el-popover
                v-if="getOrderItemImageUrl(row)"
                placement="right"
                trigger="hover"
                :width="320"
                popper-class="order-item-image-popover"
              >
                <template #reference>
                  <el-image
                    :src="getOrderItemImageUrl(row)"
                    fit="cover"
                    class="order-list-product-thumb"
                  />
                </template>
                <img :src="getOrderItemImageUrl(row)" :alt="row.product_name" class="order-item-product-preview" />
              </el-popover>
              <div v-else class="order-list-product-thumb order-item-product-thumb--empty">暂无图片</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="product_name" label="产品名称" min-width="140" />
        <el-table-column prop="product_code" label="SKU" min-width="150" />
        <el-table-column prop="color" label="颜色" width="100" />
        <el-table-column prop="quantity" label="数量" width="90" />
        <el-table-column prop="country" label="国家" width="120" />
        <el-table-column prop="erp_warehouse_region" label="ERP仓库地区" min-width="180" />
        <el-table-column prop="current_status" label="状态" width="150">
          <template #default="{ row }">
            <el-tag effect="light" round :class="getStatusTagClass(getDisplayOrderStatus(row))">
              {{ formatStatus(getDisplayOrderStatus(row)) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="canViewLogisticsFinanceFields" prop="payment_status" label="付款状态" width="120">
          <template #default="{ row }">
            <el-tag effect="light" round :class="getPaymentStatusTagClass(row.payment_status)">
              {{ formatPaymentStatusValue(row.payment_status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link @click.stop="openDetailDrawer(row)">详情</el-button>
            <el-button v-if="canEditOrder(row)" link type="primary" @click.stop="openEditDialog(row)">编辑</el-button>
          </template>
        </el-table-column>
      </el-table>

        <div class="pager">
          <el-pagination
            v-model:current-page="query.page"
            v-model:page-size="query.page_size"
            layout="total, sizes, prev, pager, next"
            :page-sizes="[20, 50, 100, 200]"
            :total="total"
            @current-change="fetchOrders"
            @size-change="handlePageSizeChange"
          />
        </div>
      </el-card>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑订单' : '新建订单'"
      width="1080px"
      class="order-dialog"
      destroy-on-close
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="formRules"
        label-width="110px"
        status-icon
      >
        <div class="dialog-section">
          <div class="section-title">基础信息</div>
          <el-row :gutter="12" class="base-info-grid">
          <el-col :span="12">
            <el-form-item label="下单时间" prop="order_date">
              <el-date-picker
                v-model="form.order_date"
                type="datetime"
                value-format="YYYY-MM-DDTHH:mm:ss"
                placeholder="请选择下单时间"
                class="full-width"
              />
            </el-form-item>
          </el-col>
          <el-col v-if="isEdit && !isMultiItemEdit" :span="12">
            <el-form-item label="产品名称" prop="product_name">
              <el-select
                v-model="form.product_name"
                filterable
                :filter-method="handleSingleProductFilter"
                :reserve-keyword="false"
                :loading="productOptionsLoading"
                :disabled="!form.country || !form.erp_warehouse_region"
                :placeholder="form.country && form.erp_warehouse_region ? '请选择产品' : '请先选择国家和ERP仓库地区'"
                class="full-width"
                @change="handleProductNameChange"
                @visible-change="handleSingleProductVisibleChange"
              >
                <el-option
                  v-for="item in filteredSingleProductOptions"
                  :key="item.product_name"
                  :label="item.product_name"
                  :value="item.product_name"
                >
                  <div class="product-option">
                    <el-image
                      v-if="item.image_url"
                      :src="getPublicFileUrl(item.image_url)"
                      fit="cover"
                      class="product-option-thumb"
                    />
                    <div v-else class="product-option-thumb product-option-thumb--empty">暂无图片</div>
                    <div class="product-option-body">
                      <span class="product-option-name">
                        {{ item.product_name }}
                        <template v-if="getProductSkuSummary(item)">----{{ getProductSkuSummary(item) }}</template>
                      </span>
                    </div>
                  </div>
                </el-option>
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="isEdit && !isMultiItemEdit" :span="12">
            <el-form-item label="SKU" prop="product_code">
              <el-select
                v-model="selectedSkuKey"
                filterable
                :placeholder="form.product_name ? '请选择 SKU' : '请先选择产品'"
                class="full-width"
                :disabled="!form.product_name"
                @change="handleSkuChange"
              >
                <el-option
                  v-for="item in skuOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="isEdit && !isMultiItemEdit" :span="12">
            <el-form-item label="颜色" prop="color">
              <el-select
                v-model="form.color"
                filterable
                placeholder="请选择颜色"
                class="full-width"
                :disabled="!selectedSkuKey"
              >
                <el-option
                  v-for="item in colorOptions"
                  :key="item"
                  :label="item"
                  :value="item"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="isEdit && !isMultiItemEdit" :span="12">
            <el-form-item label="数量" prop="quantity">
              <el-input-number v-model="form.quantity" :min="1" class="full-width" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="国家 / 仓区" prop="country">
              <el-cascader
                v-model="selectedCountryWarehousePath"
                class="full-width"
                clearable
                filterable
                :options="countryWarehouseOptions"
                :props="countryWarehouseProps"
                placeholder="请选择国家、ERP 仓库地区、仓库地址"
                @change="handleCountryWarehousePathChange"
              />
            </el-form-item>
          </el-col>
          </el-row>
        </div>
        <template v-if="!isEdit || isMultiItemEdit">
          <div class="dialog-section">
            <div class="section-title section-title--inline">
              <span>&#x5546;&#x54c1;&#x660e;&#x7ec6;</span>
              <div class="order-import-actions">
                <el-button
                  plain
                  size="small"
                  :disabled="!canUseOrderImport"
                  :loading="orderImportDownloading"
                  @click="handleDownloadOrderImportTemplate"
                >
                  下载模板
                </el-button>
                <el-upload
                  ref="orderImportUploadRef"
                  :auto-upload="false"
                  :show-file-list="false"
                  accept=".xlsx"
                  :disabled="!canUseOrderImport || orderImportUploading"
                  :on-change="handleOrderImportChange"
                >
                  <el-button
                    plain
                    size="small"
                    :disabled="!canUseOrderImport"
                    :loading="orderImportUploading"
                  >
                    导入 Excel
                  </el-button>
                </el-upload>
                <el-button type="primary" plain size="small" @click="addOrderItem">&#x65b0;&#x589e;&#x5546;&#x54c1;</el-button>
              </div>
            </div>
            <div v-if="!form.country || !form.erp_warehouse_region || !form.erp_warehouse_address" class="form-inline-tip">
              请先选择国家、ERP 仓库地区和仓库地址，再选择商品。
            </div>
            <div class="multi-item-list">
              <div v-for="(item, index) in orderItems" :key="index" class="multi-item-card">
                <div class="multi-item-head">
                  <span>&#x5546;&#x54c1; {{ index + 1 }}</span>
                  <el-button v-if="orderItems.length > 1" link type="danger" @click="removeOrderItem(index)">&#x5220;&#x9664;</el-button>
                </div>
                <el-row :gutter="16" class="multi-item-grid">
                  <el-col :span="12">
                    <el-form-item label="&#x4ea7;&#x54c1;&#x540d;&#x79f0;" required>
                      <el-select
                        v-model="item.product_name"
                        filterable
                        :filter-method="(keyword) => handleBatchProductFilter(item, keyword)"
                        :reserve-keyword="false"
                        :loading="productOptionsLoading"
                        :disabled="!form.country || !form.erp_warehouse_region"
                        :placeholder="form.country && form.erp_warehouse_region ? '&#x8bf7;&#x9009;&#x62e9;&#x4ea7;&#x54c1;&#x540d;&#x79f0;' : '&#x8bf7;&#x5148;&#x9009;&#x62e9;&#x56fd;&#x5bb6;&#x548c; ERP &#x4ed3;&#x5e93;&#x5730;&#x533a;'"
                        class="full-width"
                        @change="handleBatchProductNameChange(item)"
                        @visible-change="(visible) => handleBatchProductVisibleChange(item, visible)"
                      >
                        <el-option
                          v-for="product in getFilteredProductNameOptions(item)"
                          :key="product.product_name"
                          :label="product.product_name"
                          :value="product.product_name"
                        >
                          <div class="product-option">
                            <el-image
                              v-if="product.image_url"
                              :src="getPublicFileUrl(product.image_url)"
                              fit="cover"
                              class="product-option-thumb"
                            />
                            <div v-else class="product-option-thumb product-option-thumb--empty">暂无图片</div>
                            <div class="product-option-body">
                              <span class="product-option-name">
                                {{ product.product_name }}
                                <template v-if="getProductSkuSummary(product)">----{{ getProductSkuSummary(product) }}</template>
                              </span>
                            </div>
                          </div>
                        </el-option>
                      </el-select>
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="SKU" required>
                      <el-select
                        v-model="item.selectedSkuKey"
                        filterable
                        placeholder="&#x8bf7;&#x9009;&#x62e9; SKU"
                        class="full-width"
                        :disabled="!item.product_name"
                        @change="handleBatchSkuChange(item, $event)"
                      >
                        <el-option
                          v-for="sku in getSkuOptionsForItem(item)"
                          :key="sku.value"
                          :label="sku.label"
                          :value="sku.value"
                        />
                      </el-select>
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="&#x989c;&#x8272;" required>
                      <el-input :model-value="item.color" disabled />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="&#x6570;&#x91cf;" required>
                      <el-input-number v-model="item.quantity" :min="1" class="full-width" />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="&#x5f53;&#x524d;&#x5e93;&#x5b58;">
                      <el-select
                        :model-value="getOrderItemInventoryDisplay(item)"
                        class="full-width"
                        disabled
                        placeholder="&#x9009;&#x62e9; SKU&#x3001;&#x56fd;&#x5bb6;&#x548c;&#x4ed3;&#x5e93;&#x540e;&#x81ea;&#x52a8;&#x663e;&#x793a;"
                      >
                        <el-option
                          v-if="getOrderItemInventoryDisplay(item)"
                          :label="getOrderItemInventoryDisplay(item)"
                          :value="getOrderItemInventoryDisplay(item)"
                        />
                      </el-select>
                    </el-form-item>
                  </el-col>
                  <el-col v-if="canManageCommercialFields" :span="12">
                    <el-form-item label="&#x8ba2;&#x5355;&#x91d1;&#x989d;">
                      <el-input-number v-model="item.order_amount" :min="0" :precision="2" class="full-width" />
                    </el-form-item>
                  </el-col>
                  <el-col :span="24">
                    <el-form-item label="&#x5546;&#x54c1;&#x5907;&#x6ce8;">
                      <el-input
                        v-model.trim="item.remark"
                        type="textarea"
                        :rows="2"
                        placeholder="&#x53ef;&#x9009;&#xff0c;&#x586b;&#x5199;&#x8be5;&#x5546;&#x54c1;&#x7684;&#x8865;&#x5145;&#x8bf4;&#x660e;"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
              </div>
            </div>
          </div>
        </template>

        <div class="dialog-section">
          <div class="section-title">补充信息</div>
          <el-row :gutter="16">
          <el-col v-if="canManageCommercialFields" :span="12">
            <el-form-item label="供应商/工厂" prop="supplier_name">
              <el-select
                v-model="form.supplier_name"
                filterable
                placeholder="请选择供应商/工厂"
                class="full-width"
              >
                <el-option
                  v-for="item in formOptions.suppliers"
                  :key="item.config_key"
                  :label="item.config_value"
                  :value="item.config_value"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="canManageCommercialFields && isEdit" :span="12">
            <el-form-item label="订单金额" prop="order_amount">
              <el-input-number v-model="form.order_amount" :min="0" :precision="2" class="full-width" />
            </el-form-item>
          </el-col>
          <el-col v-if="canManageCommercialFields && !isCrossBorderForm" :span="12">
            <el-form-item label="海运/空运费用" prop="first_leg_fee_amount">
              <el-input-number v-model="form.first_leg_fee_amount" :min="0" :precision="2" class="full-width" />
            </el-form-item>
          </el-col>
          <el-col v-if="canManageCommercialFields" :span="12">
            <el-form-item label="国内运费">
              <el-input-number v-model="form.domestic_sea_fee" :min="0" :precision="2" class="full-width" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="整单备注">
              <el-input
                v-model.trim="form.remark"
                type="textarea"
                :rows="3"
                placeholder="填写该批次订单的整体备注说明"
              />
            </el-form-item>
          </el-col>
          </el-row>
        </div>

        <div class="dialog-section">
          <div class="section-title">下单截图</div>
          <el-form-item label="新增截图">
            <el-upload
              drag
              class="screenshot-upload"
              :auto-upload="false"
              :show-file-list="false"
              accept="image/*"
              multiple
              :on-change="handleUploadChange"
            >
              <div class="screenshot-upload-inner">
                <div class="screenshot-upload-title">点击选择图片，或直接拖拽图片到这里</div>
                <div class="upload-tip">支持批量上传。编辑时可先删除旧图，再补传新图完成替换。</div>
                <el-button type="primary" plain>选择图片</el-button>
              </div>
            </el-upload>
          </el-form-item>

          <div v-if="pendingScreenshotPreviews.length" class="preview-section">
            <div class="preview-label">待上传截图</div>
            <div class="preview-grid">
              <div v-for="item in pendingScreenshotPreviews" :key="item.uid" class="preview-card">
                <img :src="item.url" :alt="item.name" />
                <div class="preview-meta">
                  <span>{{ item.name }}</span>
                  <el-button link type="danger" @click="removePendingScreenshot(item.uid)">移除</el-button>
                </div>
              </div>
            </div>
          </div>

          <div v-if="existingScreenshots.length" class="preview-section">
            <div class="preview-label">已上传截图</div>
            <div class="preview-grid">
              <div v-for="(item, index) in existingScreenshots" :key="item.id" class="preview-card">
                <el-image
                  :src="getPublicFileUrl(item.file_url)"
                  :preview-src-list="existingPreviewUrls"
                  :initial-index="index"
                  fit="cover"
                />
                <div class="preview-meta">
                  <span>{{ item.file_name }}</span>
                  <el-button
                    link
                    type="danger"
                    :loading="deletingAttachmentId === item.id"
                    @click="removeExistingScreenshot(item)"
                  >
                    删除
                  </el-button>
                </div>
              </div>
            </div>
          </div>

        </div>

        <div v-if="showEditTransferScreenshotSection" class="dialog-section">
          <div class="section-title">付款截图</div>
          <el-form-item label="新增截图">
            <el-upload
              ref="editTransferUploadRef"
              drag
              class="screenshot-upload"
              :auto-upload="false"
              :show-file-list="false"
              accept="image/*"
              multiple
              :on-change="handleEditTransferScreenshotUpload"
            >
              <div class="screenshot-upload-inner">
                <div class="screenshot-upload-title">点击选择图片，或直接拖拽图片到这里</div>
                <div class="upload-tip">支持批量上传。编辑时可直接补充或替换付款转账截图。</div>
                <el-button type="primary" plain :loading="editTransferScreenshotSubmitting">选择图片</el-button>
              </div>
            </el-upload>
          </el-form-item>

          <div v-if="pendingEditTransferScreenshotPreviews.length" class="preview-section">
            <div class="preview-label">待上传转账截图</div>
            <div class="preview-grid">
              <div v-for="item in pendingEditTransferScreenshotPreviews" :key="item.uid" class="preview-card">
                <img :src="item.url" :alt="item.name" />
                <div class="preview-meta">
                  <span>{{ item.name }}</span>
                  <el-button link type="danger" @click="removePendingEditTransferScreenshot(item.uid)">移除</el-button>
                </div>
              </div>
            </div>
          </div>

          <div v-if="editTransferScreenshots.length" class="preview-section">
            <div class="preview-label">已上传转账截图</div>
            <div class="preview-grid">
              <div v-for="(item, index) in editTransferScreenshots" :key="item.id" class="preview-card">
                <el-image
                  :src="getPublicFileUrl(item.file_url)"
                  :preview-src-list="editTransferPreviewUrls"
                  :initial-index="index"
                  fit="cover"
                />
                <div class="preview-meta">
                  <span>{{ item.file_name }}</span>
                  <el-button
                    link
                    type="danger"
                    :loading="deletingTransferScreenshotId === item.id"
                    @click="removeEditTransferScreenshot(item)"
                  >
                    删除
                  </el-button>
                </div>
              </div>
            </div>
          </div>
          <el-empty v-else description="暂无转账截图" />
        </div>
      </el-form>

      <template #footer>
        <el-button @click="closeDialog">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <el-drawer
      v-model="drawerVisible"
      title="订单详情"
      size="60%"
      @opened="handleDetailDrawerOpened"
      @closed="handleDetailDrawerClosed"
    >
      <template v-if="detailLoading">
        <div class="drawer-loading">
          <el-skeleton :rows="12" animated />
        </div>
      </template>

      <template v-else-if="detail">
        <div class="detail-hero">
          <div class="detail-hero-main">
            <span class="detail-hero-eyebrow">订单详情</span>
            <div class="detail-hero-title-row">
              <h2>{{ detail.order_no }}</h2>
              <el-tag effect="light" round :class="getStatusTagClass(getDisplayOrderStatus(detail))">
                {{ formatStatus(getDisplayOrderStatus(detail)) }}
              </el-tag>
            </div>
            <p>下单人：{{ detail.submit_user_name }} · 下单时间：{{ formatDateTime(detail.order_date) }}</p>
          </div>
          <div class="detail-hero-stats">
            <div class="detail-stat">
              <span>商品种类</span>
              <strong>{{ detail.item_count || 1 }}</strong>
            </div>
            <div class="detail-stat">
              <span>商品总数</span>
              <strong>{{ detail.total_quantity || detail.quantity }}</strong>
            </div>
            <div class="detail-stat">
              <span>采购确认</span>
              <strong>{{ detail.purchase_confirm_status === 1 ? "已确认" : "未确认" }}</strong>
            </div>
          </div>
        </div>

        <div class="action-bar">
          <div class="action-bar-text">
            <span>可执行操作</span>
            <strong>根据当前状态自动显示</strong>
          </div>
          <div class="action-buttons">
            <el-button
              v-for="action in availableActions"
              :key="action.code"
              type="primary"
              plain
              :loading="actionSubmitting"
              @click="submitAction(action)"
            >
              {{ action.label }}
            </el-button>
            <span v-if="!availableActions.length" class="action-empty">当前状态暂无可执行动作</span>
          </div>
        </div>

        <div class="detail-card detail-card-wide">
          <div class="detail-card-head">
            <div>
              <span class="detail-card-kicker">订单内容</span>
              <h3>商品明细</h3>
            </div>
          </div>
          <el-table :data="detail.order_items?.length ? detail.order_items : [buildFallbackOrderItem(detail)]" size="small" stripe>
            <el-table-column type="index" label="#" width="60" />
            <el-table-column label="产品名称" min-width="260">
              <template #default="{ row }">
                <div class="order-item-product">
                  <el-popover
                    v-if="getOrderItemImageUrl(row)"
                    placement="right"
                    trigger="hover"
                    :width="320"
                    popper-class="order-item-image-popover"
                  >
                    <template #reference>
                      <el-image
                        :src="getOrderItemImageUrl(row)"
                        fit="cover"
                        class="order-item-product-thumb"
                      />
                    </template>
                    <img :src="getOrderItemImageUrl(row)" :alt="row.product_name" class="order-item-product-preview" />
                  </el-popover>
                  <div v-else class="order-item-product-thumb order-item-product-thumb--empty">暂无图片</div>
                  <div class="order-item-product-copy">
                    <strong>{{ row.product_name }}</strong>
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="product_code" label="SKU" min-width="140" />
            <el-table-column prop="color" label="颜色" width="120" />
            <el-table-column prop="quantity" label="数量" width="100" />
            <el-table-column v-if="canViewCommercialFields" label="产品单价" width="130" align="right">
              <template #default="{ row }">
                {{ formatItemUnitPrice(row) }}
              </template>
            </el-table-column>
            <el-table-column v-if="canViewCommercialFields" label="产品总金额" width="150" align="right">
              <template #default="{ row }">
                <template v-if="canInlineEditCommercialFields">
                  <el-input-number
                    v-model="row.order_amount"
                    :min="0"
                    :precision="2"
                    :controls="false"
                    size="small"
                    style="width:110px"
                    :class="{ 'item-amount-error': confirmItemAmountErrors[row.id || $index] }"
                    @change="delete confirmItemAmountErrors[row.id || $index]; recalcOrderTotalFromItems()"
                  />
                </template>
                <template v-else>
                  {{ formatItemAmount(row) }}
                </template>
              </template>
            </el-table-column>
            <el-table-column prop="remark" label="备注" min-width="200" show-overflow-tooltip>
              <template #default="{ row }">
                {{ row.remark || "-" }}
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="detail-grid">
          <div class="detail-card">
            <div class="detail-card-head">
              <div>
                <span class="detail-card-kicker">订单概览</span>
                <h3>基础信息</h3>
              </div>
            </div>
            <div class="detail-list">
              <div><span>订单号</span><strong>{{ detail.order_no }}</strong></div>
              <div><span>下单日期</span><strong>{{ formatDateTime(detail.order_date) }}</strong></div>
              <div><span>下单人</span><strong>{{ detail.submit_user_name }}</strong></div>
              <div><span>国家</span><strong>{{ detail.country }}</strong></div>
              <div><span>仓库地区</span><strong>{{ detail.erp_warehouse_region }}</strong></div>
              <div>
                <span>当前状态</span>
                <strong>
                  <el-tag effect="light" round :class="getStatusTagClass(getDisplayOrderStatus(detail))">
                    {{ formatStatus(getDisplayOrderStatus(detail)) }}
                  </el-tag>
                </strong>
              </div>
              <div><span>采购确认</span><strong>{{ detail.purchase_confirm_status === 1 ? "已确认" : "未确认" }}</strong></div>
              <div v-if="canViewCommercialFields">
                <span>供应商/工厂</span>
                <strong v-if="!canInlineEditCommercialFields">{{ detail.supplier_name || "-" }}</strong>
                <el-select
                  v-else
                  v-model="detail.supplier_name"
                  filterable
                  popper-class="shipping-company-dropdown"
                  placeholder="请选择供应商"
                  :class="['detail-inline-field', 'detail-inline-select', { 'detail-inline-field-invalid': confirmInlineErrors.supplier }]"
                  @change="clearConfirmInlineError('supplier')"
                >
                  <el-option
                    v-for="item in formOptions.suppliers"
                    :key="item.config_key"
                    :label="item.config_value"
                    :value="item.config_value"
                  />
                </el-select>
              </div>
              <div v-if="canViewCommercialFields">
                <span>订单金额</span>
                <strong v-if="!canInlineEditCommercialFields">{{ detail.order_amount ?? "-" }}</strong>
                <el-input-number
                  v-else
                  v-model="detail.order_amount"
                  :min="0"
                  :precision="2"
                  :controls="false"
                  :class="['detail-inline-field', { 'detail-inline-field-invalid': confirmInlineErrors.amount }]"
                  @input="clearConfirmInlineError('amount')"
                />
              </div>
              <div v-if="canViewCommercialFields && !isCrossBorderWarehouse">
                <span>海运/空运费用</span>
                <strong v-if="!canInlineEditCommercialFields">{{ detail.first_leg_fee_amount ?? "-" }}</strong>
                <el-input-number
                  v-else
                  v-model="detail.first_leg_fee_amount"
                  :min="0"
                  :precision="2"
                  :controls="false"
                  :class="['detail-inline-field', { 'detail-inline-field-invalid': confirmInlineErrors.firstLegFee }]"
                  @input="clearConfirmInlineError('firstLegFee')"
                />
              </div>
              <div v-if="canViewCommercialFields">
                <span>国内运费</span>
                <strong v-if="!canInlineEditCommercialFields">{{ Number(detail.domestic_sea_fee) || '-' }}</strong>
                <el-input-number
                  v-else
                  v-model="detail.domestic_sea_fee"
                  :min="0"
                  :precision="2"
                  :controls="false"
                  class="detail-inline-field"
                />
              </div>
              <div><span>备注</span><strong>{{ detail.remark || "-" }}</strong></div>
            </div>
          </div>

          <div class="detail-card">
            <div class="section-head">
              <div>
                <span class="detail-card-kicker">履约进度</span>
                <h3>物流信息</h3>
              </div>
              <div v-if="showErpActions" class="erp-actions">
                <el-button link type="primary" @click="openErpDialog('manual')">ERP补录</el-button>
                <template v-if="showTransitErpSyncAction">
                  <el-button link :loading="erpSyncing" :disabled="erpSyncing" @click="runErpSyncScript">ERP同步</el-button>
                  <span class="erp-actions__template">物流中转仓：{{ matchedTransitTemplateLabel }}</span>
                </template>
              </div>
            </div>
            <div class="detail-list">
              <div><span>国内物流状态</span><strong>{{ detail.domestic_shipping_status || "-" }}</strong></div>
              <div><span>物流公司</span><strong>{{ detail.domestic_logistics_company || "-" }}</strong></div>
              <template v-if="!isCrossBorderWarehouse">
                <div v-if="canViewErpRestrictedFields"><span>ERP 船运号</span><strong>{{ detail.erp_shipping_no || "-" }}</strong></div>
                <div v-if="canViewErpRestrictedFields"><span>开船时间</span><strong>{{ formatDateTime(detail.erp_departure_time) }}</strong></div>
                <div><span>预计到港</span><strong>{{ formatDateTime(detail.erp_expected_arrival_time) }}</strong></div>
                <div><span>到仓时间</span><strong>{{ formatDateTime(detail.erp_warehouse_arrival_time) }}</strong></div>
                <div v-if="canViewErpRestrictedFields"><span>入库单号</span><strong>{{ detail.erp_storage_no || "-" }}</strong></div>
                <div v-if="canViewLogisticsFinanceFields"><span>发货日期</span><strong>{{ formatDateTime(detail.factory_ship_date) }}</strong></div>
                <div v-if="canViewLogisticsFinanceFields">
                  <span>付款状态</span>
                  <strong v-if="!canInlineEditPaymentStatus">
                    <el-tag effect="light" round :class="getPaymentStatusTagClass(detail.payment_status)">
                      {{ formatPaymentStatusValue(detail.payment_status) }}
                    </el-tag>
                  </strong>
                  <el-select
                    v-else
                    v-model="detail.payment_status"
                    class="detail-inline-field detail-inline-select"
                    placeholder="请选择付款状态"
                    :loading="paymentStatusSubmitting"
                    @change="handlePaymentStatusChange"
                  >
                    <el-option
                      v-for="item in paymentStatusOptions"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </div>
              </template>
              <div v-if="canViewLogisticsFinanceFields && isCrossBorderWarehouse">
                <span>付款状态</span>
                <strong v-if="!canInlineEditPaymentStatus">
                  <el-tag effect="light" round :class="getPaymentStatusTagClass(detail.payment_status)">
                    {{ formatPaymentStatusValue(detail.payment_status) }}
                  </el-tag>
                </strong>
                <el-select
                  v-else
                  v-model="detail.payment_status"
                  class="detail-inline-field detail-inline-select"
                  placeholder="请选择付款状态"
                  :loading="paymentStatusSubmitting"
                  @change="handlePaymentStatusChange"
                >
                  <el-option
                    v-for="item in paymentStatusOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
              </div>
            </div>
          </div>

          <div
            v-if="detail.screenshot_files?.length || (canViewLogisticsFinanceFields && ((detail.transfer_screenshot_files && detail.transfer_screenshot_files.length) || canInlineEditPaymentStatus))"
            class="detail-card detail-card-wide"
          >
            <div class="detail-card-head">
              <div>
                <span class="detail-card-kicker">附件资料</span>
                <h3>图片凭证</h3>
              </div>
            </div>

            <div class="attachment-modules">
              <section class="attachment-module">
                <div class="attachment-module-head">
                  <div>
                    <span class="detail-card-kicker">附件资料</span>
                    <h3>下单截图</h3>
                  </div>
                  <div v-if="detail.screenshot_files?.length > 2" class="attachment-nav">
                    <el-button circle plain size="small" @click="scrollAttachmentTrack('order', 'prev')">&lt;</el-button>
                    <el-button circle plain size="small" @click="scrollAttachmentTrack('order', 'next')">&gt;</el-button>
                  </div>
                </div>
                <div
                  ref="orderScreenshotTrackRef"
                  class="attachment-track"
                >
                  <div v-for="(item, index) in visibleOrderScreenshots" :key="item.id" class="preview-card attachment-card">
                    <el-image
                      :src="getPublicFileUrl(item.file_url)"
                      :preview-src-list="detailPreviewUrls"
                      :initial-index="index"
                      fit="cover"
                      lazy
                      hide-on-click-modal
                      preview-teleported
                    />
                    <div class="preview-meta">
                      <span>{{ item.file_name }}</span>
                    </div>
                  </div>
                </div>
                <div v-if="showOrderScreenshotExpandButton" class="detail-records-footer">
                  <el-button link type="primary" @click="expandOrderScreenshots">
                    展开全部图片
                  </el-button>
                </div>
              </section>

              <section v-if="canViewLogisticsFinanceFields" class="attachment-module">
                <div class="attachment-module-head">
                  <div>
                    <span class="detail-card-kicker">付款凭证</span>
                    <h3>转账截图</h3>
                  </div>
                  <div class="attachment-module-actions">
                    <div v-if="detail.transfer_screenshot_files?.length > 2" class="attachment-nav">
                      <el-button circle plain size="small" @click="scrollAttachmentTrack('transfer', 'prev')">&lt;</el-button>
                      <el-button circle plain size="small" @click="scrollAttachmentTrack('transfer', 'next')">&gt;</el-button>
                    </div>
                    <el-upload
                      v-if="canInlineEditPaymentStatus"
                      ref="transferUploadRef"
                      :auto-upload="false"
                      :show-file-list="false"
                      accept="image/*"
                      multiple
                      :disabled="transferScreenshotSubmitting"
                      :on-change="handleTransferScreenshotUpload"
                    >
                      <el-button type="primary" plain :loading="transferScreenshotSubmitting">上传转账截图</el-button>
                    </el-upload>
                  </div>
                </div>
                <div v-if="detail.transfer_screenshot_files?.length" ref="transferScreenshotTrackRef" class="attachment-track">
                  <div v-for="(item, index) in visibleTransferScreenshots" :key="item.id" class="preview-card attachment-card">
                    <el-image
                      :src="getPublicFileUrl(item.file_url)"
                      :preview-src-list="transferScreenshotPreviewUrls"
                      :initial-index="index"
                      fit="cover"
                      lazy
                      hide-on-click-modal
                      preview-teleported
                    />
                    <div class="preview-meta">
                      <span>{{ item.file_name }}</span>
                      <el-button
                        v-if="canInlineEditPaymentStatus"
                        link
                        type="danger"
                        :loading="transferScreenshotSubmitting"
                        @click="removeTransferScreenshot(item)"
                      >
                        删除
                      </el-button>
                    </div>
                  </div>
                </div>
                <el-empty v-else description="暂无转账截图" />
              </section>
            </div>
          </div>

          <div ref="trackingSectionRef" class="detail-card detail-card-wide tracking-card">
            <div class="section-head tracking-card-head">
              <div class="tracking-card-title">
                <span class="detail-card-kicker">物流维护</span>
                <h3>物流单号</h3>
              </div>
              <div v-if="showTrackingLockedTip" class="tracking-locked-tip">
                请先完成采购确认，再新增或修改物流单号
              </div>
              <div v-if="canManageTracking" class="tracking-form">
                <el-input
                  ref="trackingNoInputRef"
                  v-model="trackingForm.tracking_no"
                  placeholder="输入快递单号"
                  :disabled="trackingLocked"
                  :class="{ 'tracking-field-error': trackingFormErrors.tracking_no }"
                  @input="clearTrackingFormError('tracking_no')"
                />
                <el-select
                  v-model="trackingForm.shipping_company"
                  filterable
                  placeholder="选择快递公司"
                  :disabled="trackingLocked"
                  :filter-method="handleTrackingShippingCompanyFilter"
                  @visible-change="resetTrackingShippingCompanyFilter"
                >
                  <el-option
                    v-for="item in filteredTrackingShippingCompanyOptions"
                    :key="item.id"
                    :label="item.company_name"
                    :value="item.company_code"
                  >
                    <div class="shipping-company-option">
                      <span>{{ item.company_name }}</span>
                    </div>
                  </el-option>
                </el-select>
                <el-select
                  v-model="trackingForm.transit_warehouse_code"
                  class="tracking-form__transit"
                  clearable
                  filterable
                  placeholder="同步中转仓"
                  :disabled="trackingLocked"
                >
                  <el-option
                    v-for="item in transitWarehouseOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
                <el-select v-model="trackingForm.tracking_status" placeholder="状态" :disabled="trackingLocked">
                  <el-option label="待揽收" value="待揽收" />
                  <el-option label="运输中" value="运输中" />
                  <el-option label="已签收" value="已签收" />
                  <el-option label="异常" value="异常" />
                </el-select>
                <el-input v-model.trim="trackingForm.logistics_remark" placeholder="物流备注" :disabled="trackingLocked" />
                <el-button type="primary" :loading="trackingSubmitting" :disabled="trackingLocked" @click="submitTracking">
                  新增单号
                </el-button>
              </div>
            </div>

            <el-table :data="trackingList" size="small" stripe>
              <el-table-column prop="tracking_no" label="快递单号" min-width="220" />
              <el-table-column label="快递公司" min-width="160">
                <template #default="{ row }">
                  {{ formatShippingCompany(row.shipping_company) }}
                </template>
              </el-table-column>
              <el-table-column label="同步中转仓" min-width="160">
                <template #default="{ row }">
                  {{ formatTransitWarehouse(row.transit_warehouse_code) }}
                </template>
              </el-table-column>
              <el-table-column prop="tracking_status" label="状态" width="120" />
              <el-table-column prop="tracking_remark" label="物流状态" min-width="180" show-overflow-tooltip />
              <el-table-column prop="logistics_remark" label="物流备注" min-width="180" show-overflow-tooltip />
              <el-table-column label="签收时间" width="180">
                <template #default="{ row }">
                  {{ formatDateTime(row.signed_at) }}
                </template>
              </el-table-column>
              <el-table-column label="更新时间" width="180">
                <template #default="{ row }">
                  {{ formatDateTime(row.updated_at) }}
                </template>
              </el-table-column>
              <el-table-column label="创建时间" width="180">
                <template #default="{ row }">
                  {{ formatDateTime(row.created_at) }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="220" fixed="right">
                <template #default="{ row }">
                  <el-button
                    v-if="canManageTracking"
                    link
                    type="primary"
                    :disabled="trackingLocked"
                    :loading="trackingSyncingId === row.id"
                    @click="syncTrackingStatus(row)"
                  >
                    API同步
                  </el-button>
                  <el-button
                    v-if="canManageTracking"
                    link
                    :disabled="trackingLocked"
                    @click="openTrackingEditDialog(row)"
                  >
                    手动修改
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
            <div v-if="false" class="detail-records-footer">
              <el-button v-if="showChangeLogExpandButton" link type="primary" @click="expandChangeLogs">
                展开更多记录
              </el-button>
              <el-pagination
                v-else-if="showChangeLogPagination"
                v-model:current-page="changeLogsPage"
                :page-size="DETAIL_EXPANDED_RECORD_COUNT"
                size="small"
                layout="prev, pager, next"
                :total="changeLogsTotal"
                @current-change="handleChangeLogsPageChange"
              />
            </div>
          </div>

          <div v-if="canManageErpFields" class="detail-card detail-card-wide transit-sync-card">
            <div class="detail-card-head">
              <div>
                <span class="detail-card-kicker">同步过程</span>
                <h3>物流中转同步</h3>
              </div>
              <el-button
                v-if="currentDetailId"
                link
                type="primary"
                :loading="transitLogsLoading"
                @click="fetchTransitDetailLogs(currentDetailId, detailRequestToken)"
              >
                刷新
              </el-button>
            </div>
            <el-table v-loading="transitLogsLoading" :data="visibleTransitDetailLogs" size="small" stripe>
              <el-table-column prop="started_at" label="开始时间" width="180" />
              <el-table-column prop="provider_name" label="模板" width="120">
                <template #default="{ row }">
                  {{ row.provider_name || "-" }}
                </template>
              </el-table-column>
              <el-table-column label="触发方式" width="110">
                <template #default="{ row }">
                  {{ formatTransitSyncTriggerType(row.trigger_type) }}
                </template>
              </el-table-column>
              <el-table-column prop="sync_status" label="结果" width="110">
                <template #default="{ row }">
                  <el-tag effect="light" round :type="row.sync_status === 'SUCCESS' ? 'success' : row.sync_status === 'FAILED' ? 'danger' : 'warning'">
                    {{ row.sync_status }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="tracking_no" label="物流单号" min-width="150" show-overflow-tooltip />
              <el-table-column prop="erp_shipping_no" label="ERP船运号" min-width="150" show-overflow-tooltip />
              <el-table-column prop="message" label="步骤/错误信息" min-width="360" show-overflow-tooltip>
                <template #default="{ row }">
                  {{ row.message || "-" }}
                </template>
              </el-table-column>
            </el-table>
            <el-empty v-if="!transitLogsLoading && !transitDetailLogs.length" description="暂无物流中转同步记录" />
            <div v-else-if="showTransitDetailLogExpandButton || showTransitDetailLogPagination" class="detail-records-footer">
              <el-button v-if="showTransitDetailLogExpandButton" link type="primary" @click="expandTransitDetailLogs">
                展开更多记录
              </el-button>
              <el-pagination
                v-else-if="showTransitDetailLogPagination"
                v-model:current-page="transitDetailLogsPage"
                :page-size="DETAIL_EXPANDED_RECORD_COUNT"
                size="small"
                layout="prev, pager, next"
                :total="transitDetailLogsTotal"
                @current-change="handleTransitDetailLogsPageChange"
              />
            </div>
          </div>

          <div class="detail-card detail-card-wide">
            <div class="detail-card-head">
              <div>
                <span class="detail-card-kicker">操作记录</span>
                <h3>物流留痕</h3>
              </div>
            </div>
            <el-table :data="visibleTrackingLogs" size="small" stripe>
              <el-table-column label="物流变更说明" min-width="520" show-overflow-tooltip>
                <template #default="{ row }">
                  {{ buildTrackingLogSummary(row) }}
                </template>
              </el-table-column>
              <el-table-column prop="operator_name" label="操作人" width="120">
                <template #default="{ row }">
                  {{ row.operator_name || "系统" }}
                </template>
              </el-table-column>
              <el-table-column label="时间" width="180">
                <template #default="{ row }">
                  {{ formatDateTime(row.created_at) }}
                </template>
              </el-table-column>
            </el-table>
            <div v-if="showTrackingLogExpandButton || showTrackingLogPagination" class="detail-records-footer">
              <el-button v-if="showTrackingLogExpandButton" link type="primary" @click="expandTrackingLogs">
                展开更多记录
              </el-button>
              <el-pagination
                v-else-if="showTrackingLogPagination"
                v-model:current-page="trackingLogsPage"
                :page-size="DETAIL_EXPANDED_RECORD_COUNT"
                size="small"
                layout="prev, pager, next"
                :total="trackingLogsTotal"
                @current-change="handleTrackingLogsPageChange"
              />
            </div>
          </div>

          <div class="detail-card">
            <div class="detail-card-head">
              <div>
                <span class="detail-card-kicker">时间线</span>
                <h3>状态流转日志</h3>
              </div>
            </div>
            <el-timeline>
              <el-timeline-item
                v-for="item in visibleStatusLogs"
                :key="`status-${item.id}`"
                :timestamp="formatDateTime(item.created_at)"
              >
                <div class="timeline-summary">
                  {{ buildStatusLogSummary(item) }}
                </div>
              </el-timeline-item>
            </el-timeline>
            <div v-if="showStatusLogExpandButton || showStatusLogPagination" class="detail-records-footer">
              <el-button v-if="showStatusLogExpandButton" link type="primary" @click="expandStatusLogs">
                展开更多记录
              </el-button>
              <el-pagination
                v-else-if="showStatusLogPagination"
                v-model:current-page="statusLogsPage"
                :page-size="DETAIL_EXPANDED_RECORD_COUNT"
                size="small"
                layout="prev, pager, next"
                :total="statusLogsTotal"
                @current-change="handleStatusLogsPageChange"
              />
            </div>
          </div>

          <div class="detail-card">
            <div class="detail-card-head">
              <div>
                <span class="detail-card-kicker">审计记录</span>
                <h3>字段变更日志</h3>
              </div>
            </div>
            <el-table :data="visibleChangeLogs" size="small" stripe>
              <el-table-column prop="field_label" label="字段" min-width="140" />
              <el-table-column label="旧值" min-width="180" show-overflow-tooltip>
                <template #default="{ row }">
                  {{ formatChangeLogValue(row.field_name, row.old_value) }}
                </template>
              </el-table-column>
              <el-table-column label="新值" min-width="180" show-overflow-tooltip>
                <template #default="{ row }">
                  {{ formatChangeLogValue(row.field_name, row.new_value) }}
                </template>
              </el-table-column>
              <el-table-column prop="changed_by_name" label="操作人" width="120" />
            </el-table>
            <div v-if="showChangeLogExpandButton || showChangeLogPagination" class="detail-records-footer">
              <el-button v-if="showChangeLogExpandButton" link type="primary" @click="expandChangeLogs">
                展开更多记录
              </el-button>
              <el-pagination
                v-else-if="showChangeLogPagination"
                v-model:current-page="changeLogsPage"
                :page-size="DETAIL_EXPANDED_RECORD_COUNT"
                size="small"
                layout="prev, pager, next"
                :total="changeLogsTotal"
                @current-change="handleChangeLogsPageChange"
              />
            </div>
          </div>
        </div>
      </template>
    </el-drawer>

    <el-dialog v-model="trackingDialog.visible" title="修改物流信息" width="520px">
      <el-form :model="trackingDialog" label-width="100px">
        <el-form-item label="快递单号">
          <el-input v-model="trackingDialog.tracking_no" disabled />
        </el-form-item>
        <el-form-item label="快递公司">
          <el-select
            v-model="trackingDialog.shipping_company"
            filterable
            class="full-width"
            popper-class="shipping-company-dropdown"
            :filter-method="handleTrackingDialogShippingCompanyFilter"
            @visible-change="resetTrackingDialogShippingCompanyFilter"
          >
            <el-option
              v-for="item in filteredDialogShippingCompanyOptions"
              :key="item.id"
              :label="item.company_name"
              :value="item.company_code"
            >
              <div class="shipping-company-option">
                <span>{{ item.company_name }}</span>
              </div>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="同步中转仓">
          <el-select
            v-model="trackingDialog.transit_warehouse_code"
            class="full-width"
            clearable
            filterable
            placeholder="不指定则按订单仓库地区匹配"
          >
            <el-option
              v-for="item in transitWarehouseOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="物流状态">
          <el-select v-model="trackingDialog.tracking_status" class="full-width">
            <el-option label="待揽收" value="待揽收" />
            <el-option label="运输中" value="运输中" />
            <el-option label="已签收" value="已签收" />
            <el-option label="异常" value="异常" />
          </el-select>
        </el-form-item>
        <el-form-item label="物流备注">
          <el-input v-model.trim="trackingDialog.logistics_remark" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="签收时间">
          <el-date-picker
            v-model="trackingDialog.signed_at"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            placeholder="未签收可留空"
            class="full-width"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resetTrackingDialog">取消</el-button>
        <el-button type="primary" :loading="trackingDialogSubmitting" @click="submitTrackingEdit">
          保存
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="erpDialog.visible" title="ERP人工补录" width="620px">
      <el-form :model="erpDialog.form" label-width="110px">
        <el-form-item label="船运号">
          <el-input v-model.trim="erpDialog.form.erp_shipping_no" />
        </el-form-item>
        <el-form-item label="开船时间">
          <el-date-picker
            v-model="erpDialog.form.erp_departure_time"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            class="full-width"
          />
        </el-form-item>
        <el-form-item label="预计到港">
          <el-date-picker
            v-model="erpDialog.form.erp_expected_arrival_time"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            class="full-width"
          />
        </el-form-item>
        <el-form-item label="到仓时间">
          <el-date-picker
            v-model="erpDialog.form.erp_warehouse_arrival_time"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            class="full-width"
          />
        </el-form-item>
        <el-form-item label="入库单号">
          <el-input v-model.trim="erpDialog.form.erp_storage_no" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resetErpDialog">取消</el-button>
        <el-button type="primary" :loading="erpDialog.saving" @click="submitErpDialog">
          保存
        </el-button>
      </template>
    </el-dialog>
  </MainLayout>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";

import { getOrderAvailableProducts, getOrderFormOptions } from "../api/config";
import { getInventoryStocks } from "../api/inventory";
import { emitNotificationChanged, markNotificationRead } from "../api/notification";
import MainLayout from "../layouts/MainLayout.vue";
import { getTransitSyncLogs, getTransitWarehouseConfigs } from "../api/systemSettings";
import {
  applyOrderAction,
  checkDuplicateOrder,
  createOrder,
  createOrderBatch,
  createOrderTrackingNumber,
  deleteOrderAttachment,
  deleteOrderTransferScreenshot,
  downloadOrderImportTemplate,
  getOrderAttachments,
  getOrderDetail,
  getOrderList,
  getOrderLogs,
  importOrderItems,
  syncOrderErpFields,
  syncOrderTrackingNumber,
  updateOrder,
  updateOrderTrackingNumber,
  uploadOrderAttachment,
  uploadOrderTransferScreenshot
} from "../api/order";
import { getCurrentUser, hasAnyRole } from "../utils/auth";
import { buildSkuKey, downloadBlob, formatDateTime, getPublicFileUrl, normalizeSkuKeyPart, parseWarehouseAddresses } from "../utils/common";

const route = useRoute();
const router = useRouter();
const user = getCurrentUser();
const userRoles = user?.roles || [];
const loading = ref(false);
const submitting = ref(false);
const actionSubmitting = ref(false);
const paymentStatusSubmitting = ref(false);
const trackingSubmitting = ref(false);
const trackingDialogSubmitting = ref(false);
const transferScreenshotSubmitting = ref(false);
const dialogVisible = ref(false);
const drawerVisible = ref(false);
const detailLoading = ref(false);
const detailLogsLoading = ref(false);
const transitLogsLoading = ref(false);
const trackingShippingCompanyKeyword = ref("");
const trackingDialogShippingCompanyKeyword = ref("");
const isEdit = ref(false);
const editingId = ref(null);
const deletingAttachmentId = ref(null);
const selectedSkuKey = ref("");
const singleProductKeyword = ref("");
const productOptionsLoading = ref(false);
const editingItemCount = ref(1);
const formRef = ref(null);
const editTransferUploadRef = ref(null);
const transferUploadRef = ref(null);
const orderImportUploadRef = ref(null);
const orderScreenshotTrackRef = ref(null);
const transferScreenshotTrackRef = ref(null);
const trackingSectionRef = ref(null);
const trackingNoInputRef = ref(null);
const orderItems = ref([]);
const orders = ref([]);
const total = ref(0);
const DETAIL_INITIAL_RECORD_COUNT = 5;
const DETAIL_EXPANDED_RECORD_COUNT = 10;
const DETAIL_INITIAL_ATTACHMENT_COUNT = 4;
const detail = ref(null);
const currentDetailId = ref(null);
const trackingList = ref([]);
const trackingSyncingId = ref(null);
const availableActions = ref([]);
const showCreateTips = ref(true);
const existingScreenshots = ref([]);
const pendingScreenshotPreviews = ref([]);
const editTransferScreenshots = ref([]);
const pendingEditTransferScreenshotPreviews = ref([]);
const deletingTransferScreenshotId = ref(null);
const editTransferScreenshotSubmitting = ref(false);
const orderImportDownloading = ref(false);
const orderImportUploading = ref(false);
const orderScreenshotsExpanded = ref(false);
const statusLogsExpanded = ref(false);
const statusLogsPage = ref(1);
const statusLogsTotal = ref(0);
const changeLogsExpanded = ref(false);
const changeLogsPage = ref(1);
const changeLogsTotal = ref(0);
const trackingLogsExpanded = ref(false);
const trackingLogsPage = ref(1);
const trackingLogsTotal = ref(0);
const transitDetailLogsExpanded = ref(false);
const transitDetailLogsPage = ref(1);
const transitDetailLogsTotal = ref(0);
const trackingFormErrors = reactive({
  tracking_no: false
});

const formOptions = reactive({
  product_tree: [],
  available_product_tree: [],
  warehouse_regions: [],
  local_countries: [],
  shipping_companies: [],
  transit_warehouses: [],
  suppliers: []
});

const detailLogs = reactive({
  status_logs: [],
  change_logs: [],
  tracking_logs: []
});
const transitDetailLogs = ref([]);
const confirmInlineErrors = reactive({
  supplier: false,
  amount: false,
  firstLegFee: false
});

const trackingForm = reactive({
  factory_ship_date: "",
  shipping_company: "",
  transit_warehouse_code: "",
  tracking_no: "",
  tracking_status: "待揽收",
  logistics_remark: ""
});

const trackingDialog = reactive({
  visible: false,
  id: null,
  tracking_no: "",
  shipping_company: "",
  transit_warehouse_code: "",
  tracking_status: "待揽收",
  logistics_remark: "",
  signed_at: ""
});

const erpDialog = reactive({
  visible: false,
  saving: false,
  mode: "manual",
  form: createDefaultErpForm()
});
const erpSyncing = ref(false);

const query = reactive({
  page: 1,
  page_size: 50,
  keyword: "",
  current_status: "",
  current_statuses: "",
  purchase_confirm_status: "",
  payment_status: "",
  country: "",
  erp_warehouse_region: "",
  order_start_date: "",
  order_end_date: ""
});
const orderDateRange = ref([]);
let searchDebounceTimer = null;
let detailRequestToken = 0;
let productOptionsRequestToken = 0;
const WAIT_PURCHASE_CONFIRM_STATUS = "WAIT_PURCHASE_CONFIRM";
const pendingDetailRequest = ref(null);
const confirmItemAmountErrors = ref({});
const statusOptions = [
  { label: "等待采购确认", value: WAIT_PURCHASE_CONFIRM_STATUS },
  { label: "已下单", value: "CREATED" },
  { label: "排产中", value: "SCHEDULING" },
  { label: "生产中", value: "IN_PRODUCTION" },
  { label: "现货直发", value: "READY_STOCK_DIRECT" },
  { label: "工厂已发货", value: "FACTORY_SHIPPED" },
  { label: "已到国内仓", value: "ARRIVED_DOMESTIC_WAREHOUSE" },
  { label: "海外已发货", value: "OVERSEAS_SHIPPED" },
  { label: "海外已到仓", value: "OVERSEAS_ARRIVED" },
  { label: "已完成", value: "DOMESTIC_FINISHED" },
  { label: "作废申请中", value: "VOID_REQUESTED" },
  { label: "已作废", value: "VOIDED" },
  { label: "已取消", value: "CANCELLED" }
];
const activeStatusLabel = computed(() => {
  if (query.current_statuses === "DOMESTIC_FINISHED,READY_STOCK_DIRECT") {
    return "已完成";
  }
  if (query.current_status === WAIT_PURCHASE_CONFIRM_STATUS) {
    return "等待采购确认";
  }
  if (query.current_status === "CREATED" && String(query.purchase_confirm_status) === "0") {
    return "等待采购确认";
  }
  if (!query.current_status) {
    return "全部状态";
  }
  return statusOptions.find((item) => item.value === query.current_status)?.label || query.current_status;
});

const purchaseConfirmStatusOptions = [
  { label: "\u5f85\u786e\u8ba4", value: "0" },
  { label: "\u5df2\u786e\u8ba4", value: "1" }
];

const paymentStatusOptions = [
  { label: "未付款", value: "UNPAID" },
  { label: "部分付款", value: "PARTIAL_PAID" },
  { label: "已付款", value: "PAID" }
];

function applyFiltersFromRouteQuery() {
  query.current_status = String(route.query.current_status || "").trim();
  query.current_statuses = String(route.query.current_statuses || "").trim();
  query.purchase_confirm_status = String(route.query.purchase_confirm_status || "").trim();
  query.payment_status = String(route.query.payment_status || "").trim();
  const routeStartDate = String(route.query.order_start_date || "").trim();
  const routeEndDate = String(route.query.order_end_date || "").trim();
  query.order_start_date = routeStartDate;
  query.order_end_date = routeEndDate;
  orderDateRange.value = routeStartDate && routeEndDate ? [routeStartDate, routeEndDate] : [];
}

const form = reactive(createDefaultForm());
const selectedCountryWarehousePath = ref([]);

const warehouseRegionOptions = computed(() => {
  if (!form.country) {
    return [];
  }
  return (formOptions.warehouse_regions || []).filter(
    (item) => String(item.country_value || "").trim() === String(form.country || "").trim()
  );
});

const productNameOptions = computed(() => formOptions.available_product_tree || []);
const filteredSingleProductOptions = computed(() =>
  filterProductNameOptions(productNameOptions.value, singleProductKeyword.value)
);

const currentProductNode = computed(() =>
  productNameOptions.value.find((item) => item.product_name === form.product_name) || null
);

function getProductNodeByName(productName) {
  return productNameOptions.value.find((item) => item.product_name === productName) || null;
}

function normalizeProductKeyword(keyword) {
  return String(keyword || "").trim().toLowerCase();
}

function getProductSkuSummary(product) {
  return (product?.sku_items || [])
    .map((item) => String(item.product_code || "").trim())
    .filter(Boolean)
    .join(" / ");
}

function buildProductSearchText(product) {
  return normalizeProductKeyword(
    [
      product?.product_name,
      ...(product?.sku_items || []).flatMap((item) => [item.product_code, item.color])
    ].join(" ")
  );
}

function filterProductNameOptions(options, keyword) {
  const normalizedKeyword = normalizeProductKeyword(keyword);
  if (!normalizedKeyword) {
    return options;
  }
  return options.filter((product) => buildProductSearchText(product).includes(normalizedKeyword));
}

function handleSingleProductFilter(keyword) {
  singleProductKeyword.value = keyword;
}

function handleSingleProductVisibleChange(visible) {
  if (!visible) {
    singleProductKeyword.value = "";
  }
}

function handleBatchProductFilter(item, keyword) {
  item.productKeyword = keyword;
}

function handleBatchProductVisibleChange(item, visible) {
  if (!visible) {
    item.productKeyword = "";
  }
}

function getFilteredProductNameOptions(item) {
  return filterProductNameOptions(productNameOptions.value, item.productKeyword);
}

const skuOptions = computed(() => {
  if (!currentProductNode.value) {
    return [];
  }
  return currentProductNode.value.sku_items.map((item) => ({
    value: buildSkuKey(item.product_code, item.color),
    label: `${item.product_code} / ${item.color}`,
    product_code: item.product_code,
    color: item.color
  }));
});

const currentSkuOption = computed(() =>
  skuOptions.value.find((item) => item.value === selectedSkuKey.value) || null
);

const colorOptions = computed(() => (currentSkuOption.value?.color ? [currentSkuOption.value.color] : []));
function getSkuOptionsForItem(item) {
  const productNode = getProductNodeByName(item.product_name);
  if (!productNode) {
    return [];
  }
  return productNode.sku_items.map((skuItem) => ({
    value: buildSkuKey(skuItem.product_code, skuItem.color),
    label: `${skuItem.product_code} / ${skuItem.color}`,
    product_code: skuItem.product_code,
    color: skuItem.color
  }));
}
const countryOptions = computed(() => formOptions.local_countries || []);
const countryWarehouseOptions = computed(() =>
  countryOptions.value.map((country) => ({
    value: country.config_value,
    label: country.config_value,
    children: (formOptions.warehouse_regions || [])
      .filter((item) => String(item.country_value || "").trim() === String(country.config_value || "").trim())
      .map((item) => {
        const addresses = parseWarehouseAddresses(item.warehouse_address);
        return {
          value: item.config_value,
          label: item.config_value,
          children: addresses.map((address) => ({
            value: address,
            label: address
          }))
        };
      })
  }))
);
const countryWarehouseProps = {
  checkStrictly: false,
  emitPath: true,
  expandTrigger: "click"
};
const queryWarehouseRegionOptions = computed(() => {
  const selectedCountry = String(query.country || "").trim();
  if (!selectedCountry) {
    return formOptions.warehouse_regions || [];
  }
  return (formOptions.warehouse_regions || []).filter(
    (item) => String(item.country_value || "").trim() === selectedCountry
  );
});
const selectedWarehouseRegionOption = computed(
  () =>
    warehouseRegionOptions.value.find(
      (item) => item.config_value === form.erp_warehouse_region
    ) || null
);
const shippingCompanyOptions = computed(() => formOptions.shipping_companies || []);
const transitWarehouseOptions = computed(() =>
  (formOptions.transit_warehouses || []).map((item) => ({
    value: String(item.id),
    label: item.provider_name || item.provider_code,
    provider_code: item.provider_code
  }))
);
const filteredTrackingShippingCompanyOptions = computed(() =>
  filterShippingCompanies(trackingShippingCompanyKeyword.value)
);
const filteredDialogShippingCompanyOptions = computed(() =>
  filterShippingCompanies(trackingDialogShippingCompanyKeyword.value)
);
const visibleStatusLogs = computed(() => detailLogs.status_logs || []);
const showStatusLogExpandButton = computed(
  () => !statusLogsExpanded.value && statusLogsTotal.value > DETAIL_INITIAL_RECORD_COUNT
);
const showStatusLogPagination = computed(
  () => statusLogsExpanded.value && statusLogsTotal.value > DETAIL_EXPANDED_RECORD_COUNT
);
const visibleChangeLogs = computed(() => detailLogs.change_logs || []);
const showChangeLogExpandButton = computed(
  () => !changeLogsExpanded.value && changeLogsTotal.value > DETAIL_INITIAL_RECORD_COUNT
);
const showChangeLogPagination = computed(
  () => changeLogsExpanded.value && changeLogsTotal.value > DETAIL_EXPANDED_RECORD_COUNT
);
const visibleTrackingLogs = computed(() => detailLogs.tracking_logs || []);
const showTrackingLogExpandButton = computed(
  () => !trackingLogsExpanded.value && trackingLogsTotal.value > DETAIL_INITIAL_RECORD_COUNT
);
const showTrackingLogPagination = computed(
  () => trackingLogsExpanded.value && trackingLogsTotal.value > DETAIL_EXPANDED_RECORD_COUNT
);
const visibleTransitDetailLogs = computed(() => transitDetailLogs.value);
const showTransitDetailLogExpandButton = computed(
  () => !transitDetailLogsExpanded.value && transitDetailLogsTotal.value > DETAIL_INITIAL_RECORD_COUNT
);
const showTransitDetailLogPagination = computed(
  () => transitDetailLogsExpanded.value && transitDetailLogsTotal.value > DETAIL_EXPANDED_RECORD_COUNT
);
const isAdmin = computed(() => userRoles.includes("admin"));
const isPurchaser = computed(() => userRoles.includes("purchaser"));
const isNormalUser = computed(() => userRoles.includes("user") && !isAdmin.value && !isPurchaser.value);
const canManageCommercialFields = computed(() => isAdmin.value || isPurchaser.value);
const canViewCommercialFields = computed(() => isAdmin.value || isPurchaser.value);
const canViewLogisticsFinanceFields = computed(() => isAdmin.value || isPurchaser.value);
const canViewErpRestrictedFields = computed(() => isAdmin.value || isPurchaser.value);
const canManageErpFields = computed(() => isAdmin.value || isPurchaser.value);
const isCrossBorderWarehouse = computed(() => (detail.value?.erp_warehouse_region || "").includes("跨境"));
const isCrossBorderForm = computed(() => (form.erp_warehouse_region || "").includes("跨境"));
const showErpActions = computed(() => canManageErpFields.value && !isCrossBorderWarehouse.value);
const matchedTransitTemplateNames = computed(() => {
  const names = detail.value?.matched_transit_template_names;
  if (!Array.isArray(names)) {
    return [];
  }
  return names.map((item) => String(item || "").trim()).filter(Boolean);
});
const matchedTransitTemplateLabel = computed(() => matchedTransitTemplateNames.value.join(" / "));
const showTransitErpSyncAction = computed(() => showErpActions.value && matchedTransitTemplateNames.value.length > 0);
const canInlineEditCommercialFields = computed(
  () => canManageCommercialFields.value && detail.value?.purchase_confirm_status !== 1
);

const canInlineEditPaymentStatus = computed(
  () =>
    canViewLogisticsFinanceFields.value &&
    detail.value?.is_cancelled !== 1 &&
    detail.value?.purchase_confirm_status === 1
);

const existingPreviewUrls = computed(() =>
  existingScreenshots.value.map((item) => getPublicFileUrl(item.file_url))
);
const editTransferPreviewUrls = computed(() =>
  editTransferScreenshots.value.map((item) => getPublicFileUrl(item.file_url))
);
const showEditTransferScreenshotSection = computed(
  () =>
    isEdit.value &&
    canViewLogisticsFinanceFields.value &&
    ["UNPAID", "PARTIAL_PAID", "PAID"].includes(String(form.payment_status || "").trim())
);

const detailPreviewUrls = computed(() =>
  (detail.value?.screenshot_files || []).map((item) => getPublicFileUrl(item.file_url))
);
const visibleOrderScreenshots = computed(() => {
  const screenshots = detail.value?.screenshot_files || [];
  if (orderScreenshotsExpanded.value) {
    return screenshots;
  }
  return screenshots.slice(0, DETAIL_INITIAL_ATTACHMENT_COUNT);
});
const showOrderScreenshotExpandButton = computed(
  () => !orderScreenshotsExpanded.value && (detail.value?.screenshot_files?.length || 0) > DETAIL_INITIAL_ATTACHMENT_COUNT
);
const transferScreenshotPreviewUrls = computed(() =>
  (detail.value?.transfer_screenshot_files || []).map((item) => getPublicFileUrl(item.file_url))
);
const visibleTransferScreenshots = computed(() => detail.value?.transfer_screenshot_files || []);
const canManageTracking = computed(() => hasAnyRole(["admin", "purchaser"]));
const trackingLocked = computed(() => canManageTracking.value && detail.value?.purchase_confirm_status !== 1);
const showTrackingLockedTip = computed(() => trackingLocked.value);
const isMultiItemEdit = computed(() => isEdit.value && editingItemCount.value > 1);
const canUseOrderImport = computed(
  () => Boolean(form.country && form.erp_warehouse_region && form.erp_warehouse_address)
);

const validateCountryWarehouseSelection = (_rule, _value, callback) => {
  if (!form.country || !form.erp_warehouse_region) {
    callback(new Error("请选择国家和 ERP 仓库地区"));
    return;
  }
  callback();
};

const validateSku = (_rule, value, callback) => {
  if (!selectedSkuKey.value || !value) {
    callback(new Error("请选择 SKU"));
    return;
  }
  callback();
};

const validateColor = (_rule, value, callback) => {
  if (Array.isArray(value)) {
    if (!value.length) {
      callback(new Error("请选择颜色"));
      return;
    }
    callback();
    return;
  }
  if (!value) {
    callback(new Error("请选择颜色"));
    return;
  }
  callback();
};

const validateQuantity = (_rule, value, callback) => {
  if (value === null || value === undefined || value === "") {
    callback(new Error("请输入数量"));
    return;
  }
  if (Number(value) < 1) {
    callback(new Error("数量必须大于 0"));
    return;
  }
  callback();
};

const validateOrderAmount = (_rule, value, callback) => {
  if (value === null || value === undefined || value === "") {
    callback(new Error("请输入订单金额"));
    return;
  }
  if (Number(value) < 0) {
    callback(new Error("订单金额不能小于 0"));
    return;
  }
  callback();
};

const formRules = computed(() => {
  const rules = {
    order_date: [{ required: true, message: "请选择下单日期", trigger: "change" }],
    product_name: [{ required: true, message: "请选择产品名称", trigger: "change" }],
    product_code: [{ validator: validateSku, trigger: "change" }],
    color: [{ validator: validateColor, trigger: "change" }],
    quantity: [{ validator: validateQuantity, trigger: "change" }],
    country: [{ validator: validateCountryWarehouseSelection, trigger: "change" }]
  };

  if (canManageCommercialFields.value) {
    rules.supplier_name = [{ required: true, message: "请选择供应商", trigger: "change" }];
    rules.order_amount = [{ validator: validateOrderAmount, trigger: "change" }];
    rules.first_leg_fee_amount = [{ validator: validateOrderAmount, trigger: "change" }];
  }

  return rules;
});

function createDefaultForm() {
  return {
    order_date: "",
    product_name: "",
    product_code: "",
    goods_name: "",
    quantity: 1,
    color: "",
    country: "",
    erp_warehouse_region: "",
    erp_warehouse_address: "",
    supplier_name: "",
    order_amount: null,
    first_leg_fee_amount: null,
    domestic_sea_fee: null,
    payment_status: "",
    remark: ""
  };
}

function createDefaultOrderItem() {
  return {
    product_name: "",
    productKeyword: "",
    selectedSkuKey: "",
    product_code: "",
    goods_name: "",
    color: "",
    quantity: 1,
    order_amount: null,
    remark: "",
    inventory_qty: null,
    inventory_loading: false,
    inventory_request_id: 0
  };
}

function createDefaultErpForm() {
  return {
    erp_shipping_no: "",
    erp_departure_time: "",
    erp_expected_arrival_time: "",
    erp_warehouse_arrival_time: "",
    erp_storage_no: ""
  };
}

function buildInventoryLookupKey(productCode, color, country, warehouseRegion, warehouseAddress) {
  return [productCode, color, country, warehouseRegion, warehouseAddress].map((item) => normalizeSkuKeyPart(item)).join("::");
}

const inventoryQtyCache = reactive({});

function resetOrderItemInventory(item) {
  item.inventory_qty = null;
  item.inventory_loading = false;
  item.inventory_request_id = Number(item.inventory_request_id || 0) + 1;
}

function getOrderItemInventoryDisplay(item) {
  if (!item.product_code || !item.color || !form.country) {
    return "";
  }
  if (item.inventory_loading) {
    return "\u5e93\u5b58\u52a0\u8f7d\u4e2d...";
  }
  if (item.inventory_qty === null || item.inventory_qty === undefined) {
    return "\u6682\u65e0\u5e93\u5b58\u4fe1\u606f";
  }
  return `\u5f53\u524d\u5e93\u5b58\uff1a${item.inventory_qty}`;
}

async function refreshOrderItemInventory(item) {
  if (!item) {
    return;
  }

  const lookupKey = buildInventoryLookupKey(
    item.product_code,
    item.color,
    form.country,
    form.erp_warehouse_region,
    form.erp_warehouse_address
  );

  if (!item.product_code || !item.color || !form.country || !form.erp_warehouse_region || !form.erp_warehouse_address) {
    resetOrderItemInventory(item);
    return;
  }

  if (Object.prototype.hasOwnProperty.call(inventoryQtyCache, lookupKey)) {
    item.inventory_qty = inventoryQtyCache[lookupKey];
    item.inventory_loading = false;
    return;
  }

  const currentRequestId = Number(item.inventory_request_id || 0) + 1;
  item.inventory_request_id = currentRequestId;
  item.inventory_loading = true;
  try {
    const response = await getInventoryStocks({
      page: 1,
      page_size: 100,
      product_code: item.product_code,
      color: item.color,
      country: form.country,
      warehouse_region: form.erp_warehouse_region || undefined,
      external_warehouse_name: form.erp_warehouse_address || undefined
    });
    if (currentRequestId !== item.inventory_request_id) {
      return;
    }
    const inventoryQty = (response.items || []).reduce(
      (sum, stockItem) => sum + Number(stockItem.current_qty || 0),
      0
    );
    inventoryQtyCache[lookupKey] = inventoryQty;
    item.inventory_qty = inventoryQty;
  } catch {
    if (currentRequestId === item.inventory_request_id) {
      item.inventory_qty = null;
    }
  } finally {
    if (currentRequestId === item.inventory_request_id) {
      item.inventory_loading = false;
    }
  }
}

function refreshAllOrderItemInventories() {
  orderItems.value.forEach((item) => {
    refreshOrderItemInventory(item);
  });
}

function resetAvailableProductOptions() {
  formOptions.available_product_tree = [];
  productOptionsLoading.value = false;
}

function clearSingleProductSelection() {
  singleProductKeyword.value = "";
  selectedSkuKey.value = "";
  form.product_name = "";
  form.product_code = "";
  form.goods_name = "";
  form.color = "";
}

function clearOrderItemProductSelection(item) {
  item.productKeyword = "";
  item.product_name = "";
  item.selectedSkuKey = "";
  item.product_code = "";
  item.goods_name = "";
  item.color = "";
  resetOrderItemInventory(item);
}

function clearAllOrderItemProductSelections() {
  orderItems.value.forEach((item) => {
    clearOrderItemProductSelection(item);
  });
}

function syncCountryWarehousePath() {
  const nextPath = [form.country, form.erp_warehouse_region, form.erp_warehouse_address]
    .map((item) => String(item || "").trim())
    .filter(Boolean);
  selectedCountryWarehousePath.value = nextPath;
}

async function fetchAvailableProductOptions() {
  const country = String(form.country || "").trim();
  const warehouseRegion = String(form.erp_warehouse_region || "").trim();
  const warehouseAddress = String(form.erp_warehouse_address || "").trim();
  const currentRequestToken = ++productOptionsRequestToken;

  if (!country || !warehouseRegion || !warehouseAddress) {
    resetAvailableProductOptions();
    return;
  }

  productOptionsLoading.value = true;
  try {
    const response = await getOrderAvailableProducts({
      country,
      warehouse_region: warehouseRegion,
      warehouse_address: warehouseAddress
    });
    if (currentRequestToken !== productOptionsRequestToken) {
      return;
    }
    formOptions.available_product_tree = response || [];
  } catch {
    if (currentRequestToken === productOptionsRequestToken) {
      formOptions.available_product_tree = [];
    }
  } finally {
    if (currentRequestToken === productOptionsRequestToken) {
      productOptionsLoading.value = false;
    }
  }
}

function handleCountryWarehousePathChange(value) {
  const nextPath = Array.isArray(value) ? value.map((item) => String(item || "").trim()).filter(Boolean) : [];
  form.country = nextPath[0] || "";
  form.erp_warehouse_region = nextPath[1] || "";
  form.erp_warehouse_address = nextPath[2] || "";
  selectedCountryWarehousePath.value = nextPath;
  resetAvailableProductOptions();
  clearSingleProductSelection();
  clearAllOrderItemProductSelections();
  if (form.country && form.erp_warehouse_region && form.erp_warehouse_address) {
    fetchAvailableProductOptions();
  }
  formRef.value?.validateField?.("country").catch?.(() => {});
}

function resetForm() {
  Object.assign(form, createDefaultForm());
  syncCountryWarehousePath();
  resetAvailableProductOptions();
  selectedSkuKey.value = "";
  editingItemCount.value = 1;
  orderItems.value = [createDefaultOrderItem()];
  editTransferScreenshots.value = [];
  deletingTransferScreenshotId.value = null;
  formRef.value?.clearValidate();
}

watch(
  () => [form.country, form.erp_warehouse_region, form.erp_warehouse_address],
  () => {
    refreshAllOrderItemInventories();
  }
);

function resetTrackingForm() {
  trackingFormErrors.tracking_no = false;
  trackingForm.factory_ship_date = "";
  trackingForm.shipping_company = "";
  trackingForm.transit_warehouse_code = "";
  trackingForm.tracking_no = "";
  trackingForm.tracking_status = "待揽收";
  trackingForm.logistics_remark = "";
}

function clearTrackingFormError(field) {
  if (field === "tracking_no") {
    trackingFormErrors.tracking_no = false;
  }
}

async function guideToTrackingNoField() {
  trackingFormErrors.tracking_no = true;
  await nextTick();
  trackingSectionRef.value?.scrollIntoView({
    behavior: "smooth",
    block: "center"
  });
  trackingNoInputRef.value?.focus?.();
}
function resetTrackingDialog() {
  trackingDialog.visible = false;
  trackingDialog.id = null;
  trackingDialog.tracking_no = "";
  trackingDialog.shipping_company = "";
  trackingDialog.transit_warehouse_code = "";
  trackingDialog.tracking_status = "待揽收";
  trackingDialog.logistics_remark = "";
  trackingDialog.signed_at = "";
}
function resetErpDialog() {
  erpDialog.visible = false;
  erpDialog.saving = false;
  erpDialog.mode = "manual";
  erpDialog.form = createDefaultErpForm();
}

function resetScreenshotState() {
  pendingScreenshotPreviews.value.forEach((item) => {
    if (item.url?.startsWith("blob:")) {
      URL.revokeObjectURL(item.url);
    }
  });
  pendingEditTransferScreenshotPreviews.value.forEach((item) => {
    if (item.url?.startsWith("blob:")) {
      URL.revokeObjectURL(item.url);
    }
  });
  pendingScreenshotPreviews.value = [];
  pendingEditTransferScreenshotPreviews.value = [];
  existingScreenshots.value = [];
  editTransferScreenshots.value = [];
}

function closeDialog() {
  dialogVisible.value = false;
  resetScreenshotState();
  deletingAttachmentId.value = null;
  deletingTransferScreenshotId.value = null;
  formRef.value?.clearValidate();
}

function formatStatus(status) {
  const statusMap = {
    [WAIT_PURCHASE_CONFIRM_STATUS]: "等待采购确认",
    CREATED: "已下单",
    SCHEDULING: "排产中",
    IN_PRODUCTION: "生产中",
    READY_STOCK_DIRECT: "现货直发",
    FACTORY_SHIPPED: "工厂已发货",
    ARRIVED_DOMESTIC_WAREHOUSE: "已到国内仓",
    OVERSEAS_SHIPPED: "海外已发货",
    OVERSEAS_ARRIVED: "海外已到仓",
    DOMESTIC_FINISHED: "已完成",
    VOID_REQUESTED: "作废申请中",
    VOIDED: "已作废",
    CANCELLED: "已取消"
  };
  return statusMap[status] || status || "-";
}

function getDisplayOrderStatus(order) {
  if (order?.current_status === "CREATED" && Number(order?.purchase_confirm_status || 0) === 0) {
    return WAIT_PURCHASE_CONFIRM_STATUS;
  }
  return order?.current_status || "";
}

function getStatusTagClass(status) {
  const classMap = {
    [WAIT_PURCHASE_CONFIRM_STATUS]: "status-tag status-tag--waiting-purchase",
    CREATED: "status-tag status-tag--created",
    SCHEDULING: "status-tag status-tag--scheduling",
    IN_PRODUCTION: "status-tag status-tag--production",
    READY_STOCK_DIRECT: "status-tag status-tag--ready",
    FACTORY_SHIPPED: "status-tag status-tag--factory-shipped",
    ARRIVED_DOMESTIC_WAREHOUSE: "status-tag status-tag--domestic-arrived",
    OVERSEAS_SHIPPED: "status-tag status-tag--overseas-shipped",
    OVERSEAS_ARRIVED: "status-tag status-tag--overseas-arrived",
    DOMESTIC_FINISHED: "status-tag status-tag--finished",
    VOID_REQUESTED: "status-tag status-tag--void-requested",
    VOIDED: "status-tag status-tag--voided",
    CANCELLED: "status-tag status-tag--cancelled"
  };
  return classMap[status] || "status-tag status-tag--default";
}

function getPaymentStatusTagClass(status) {
  const classMap = {
    UNPAID: "payment-tag payment-tag--unpaid",
    PARTIAL_PAID: "payment-tag payment-tag--partial",
    PAID: "payment-tag payment-tag--paid",
    RECONCILING: "payment-tag payment-tag--reconciling",
    RECONCILED: "payment-tag payment-tag--reconciled"
  };
  return classMap[status] || "payment-tag payment-tag--default";
}

function filterShippingCompanies(keyword) {
  const normalizedKeyword = String(keyword || "").trim().toLowerCase();
  if (!normalizedKeyword) {
    return shippingCompanyOptions.value;
  }
  return shippingCompanyOptions.value.filter((item) =>
    [item.company_name, item.company_code, item.company_type]
      .filter(Boolean)
      .join(" ")
      .toLowerCase()
      .includes(normalizedKeyword)
  );
}

function handleTrackingShippingCompanyFilter(query) {
  trackingShippingCompanyKeyword.value = query;
}

function resetTrackingShippingCompanyFilter(visible) {
  if (!visible) {
    trackingShippingCompanyKeyword.value = "";
  }
}

function handleTrackingDialogShippingCompanyFilter(query) {
  trackingDialogShippingCompanyKeyword.value = query;
}

function resetTrackingDialogShippingCompanyFilter(visible) {
  if (!visible) {
    trackingDialogShippingCompanyKeyword.value = "";
  }
}

function resolveShippingCompanyCode(value) {
  if (!value) {
    return "";
  }
  const matched = shippingCompanyOptions.value.find(
    (item) => item.company_code === value || item.company_name === value
  );
  return matched?.company_code || value;
}

function formatShippingCompany(value) {
  if (!value) {
    return "-";
  }
  const matched = shippingCompanyOptions.value.find(
    (item) => item.company_code === value || item.company_name === value
  );
  return matched?.company_name || value;
}

function formatTransitWarehouse(value) {
  if (!value) {
    return "按订单仓库匹配";
  }
  const normalizedValue = String(value);
  const matched = transitWarehouseOptions.value.find(
    (item) => item.value === normalizedValue || item.provider_code === normalizedValue
  );
  return matched?.label || value;
}

function getCurrentDateTimeValue() {
  const now = new Date();
  const pad = (value) => String(value).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
}

function formatTriggerType(triggerType) {
  const triggerTypeMap = {
    MANUAL: "手动操作",
    ACTION: "按钮操作",
    LOGISTICS: "物流自动更新",
    SYSTEM: "系统自动更新",
    ERP: "ERP同步"
  };
  return triggerTypeMap[triggerType] || triggerType || "系统";
}
function formatTransitSyncTriggerType(triggerType) {
  const triggerTypeMap = {
    ERP: "手动触发",
    MANUAL: "手动触发",
    AUTO: "定时触发"
  };
  return triggerTypeMap[triggerType] || triggerType || "-";
}
function formatYesNoValue(value) {
  if (value === null || value === undefined || value === "") return "-";
  if (String(value) === "1") return "是";
  if (String(value) === "0") return "否";
  return value;
}
function formatConfirmStatusValue(value) {
  if (value === null || value === undefined || value === "") return "-";
  return String(value) === "1" ? "已确认" : "未确认";
}
function formatPaymentStatusValue(value) {
  const paymentStatusMap = {
    UNPAID: "未付款",
    PARTIAL_PAID: "部分付款",
    PAID: "已付款",
    RECONCILING: "对账中",
    RECONCILED: "已对账"
  };
  return paymentStatusMap[value] || value || "-";
}

function formatChangeLogValue(fieldName, value) {
  if (value === null || value === undefined || value === "") {
    return "-";
  }

  if (fieldName === "current_status") {
    return formatStatus(value);
  }
  if (fieldName === "purchase_confirm_status") {
    return formatConfirmStatusValue(value);
  }
  if (fieldName === "is_cancelled") {
    return formatYesNoValue(value);
  }
  if (fieldName === "payment_status") {
    return formatPaymentStatusValue(value);
  }
  if (fieldName === "domestic_shipping_status" || fieldName === "tracking_status") {
    return value;
  }
  if (
    [
      "order_date",
      "factory_ship_date",
      "erp_departure_time",
      "erp_expected_arrival_time",
      "erp_warehouse_arrival_time"
    ].includes(fieldName)
  ) {
    return formatDateTime(value);
  }
  return value;
}

function repairMojibakeText(value) {
  const text = String(value || "");
  if (!text || !/[ÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿ]/.test(text)) {
    return text;
  }
  try {
    const cp1252Bytes = {
      "€": 0x80,
      "‚": 0x82,
      "ƒ": 0x83,
      "„": 0x84,
      "…": 0x85,
      "†": 0x86,
      "‡": 0x87,
      "ˆ": 0x88,
      "‰": 0x89,
      "Š": 0x8a,
      "‹": 0x8b,
      "Œ": 0x8c,
      "Ž": 0x8e,
      "‘": 0x91,
      "’": 0x92,
      "“": 0x93,
      "”": 0x94,
      "•": 0x95,
      "–": 0x96,
      "—": 0x97,
      "˜": 0x98,
      "™": 0x99,
      "š": 0x9a,
      "›": 0x9b,
      "œ": 0x9c,
      "ž": 0x9e,
      "Ÿ": 0x9f
    };
    const bytes = Uint8Array.from(Array.from(text), (char) => {
      const code = char.charCodeAt(0);
      return code <= 0xff ? code : cp1252Bytes[char] ?? 0x3f;
    });
    const decoded = new TextDecoder("utf-8", { fatal: false }).decode(bytes);
    const decodedChineseCount = (decoded.match(/[\u4e00-\u9fff]/g) || []).length;
    const originalChineseCount = (text.match(/[\u4e00-\u9fff]/g) || []).length;
    return decodedChineseCount > originalChineseCount ? decoded : text;
  } catch {
    return text;
  }
}

function buildStatusLogSummary(item) {
  const actor = item.trigger_by_name || "系统";
  const triggerType = formatTriggerType(item.trigger_type);
  const fromStatus = formatStatus(item.from_status) || "初始状态";
  const toStatus = formatStatus(item.to_status);
  const triggerRemark = repairMojibakeText(item.trigger_remark);
  const remark = triggerRemark ? `，说明：${triggerRemark}` : "";
  return `${actor}通过${triggerType}，将订单状态从“${fromStatus}”更新为“${toStatus}”${remark}`;
}
function formatTrackingAction(actionType) {
  const actionMap = {
    CREATE: "新增单号",
    MANUAL_UPDATE: "手动修改",
    API_SYNC: "API同步"
  };
  return actionMap[actionType] || actionType || "-";
}
function formatTrackingStatusValue(value) {
  return value || "-";
}

function buildTrackingLogSummary(row) {
  const trackingNo = getTrackingNoById(row.tracking_id);
  const actionText = formatTrackingAction(row.action_type);
  const oldStatus = formatTrackingStatusValue(row.old_status);
  const newStatus = formatTrackingStatusValue(row.new_status);
  const oldRemark = row.old_remark || "无";
  const newRemark = row.new_remark || "无";

  if (row.action_type === "CREATE") {
    return `新增物流单号“${trackingNo}”，状态为“${newStatus}”，备注为“${newRemark}”。`;
  }

  if (row.action_type === "API_SYNC") {
    return `通过${actionText}更新物流单号“${trackingNo}”，状态从“${oldStatus}”变为“${newStatus}”，备注从“${oldRemark}”变为“${newRemark}”。`;
  }

  return `手动更新物流单号“${trackingNo}”，状态从“${oldStatus}”变为“${newStatus}”，备注从“${oldRemark}”变为“${newRemark}”。`;
}
function buildOperatorName() {
  return user?.real_name || user?.username || "系统管理员";
}
function canEditOrder(row) {
  if (isAdmin.value || isPurchaser.value) {
    return !["CANCELLED", "VOIDED"].includes(row.current_status);
  }
  if (!isNormalUser.value) {
    return false;
  }
  return row.submit_user_id === user?.id && row.purchase_confirm_status === 0 && !["CANCELLED", "VOIDED"].includes(row.current_status);
}

function buildFallbackOrderItem(order) {
  return {
    id: `fallback-${order.id}`,
    order_id: order.id,
    product_name: order.product_name,
    product_code: order.product_code,
    goods_name: order.goods_name,
    quantity: order.quantity,
    color: order.color,
    order_amount: order.order_amount,
    remark: order.remark
  };
}

function formatItemUnitPrice(row) {
  const amt = Number(row?.order_amount);
  const qty = Number(row?.quantity);
  if (!amt || !qty || qty <= 0) return "-";
  return `¥ ${(amt / qty).toFixed(2)}`;
}

function formatItemAmount(row) {
  const amt = Number(row?.order_amount);
  if (!amt) return "-";
  return `¥ ${amt.toFixed(2)}`;
}

function recalcOrderTotalFromItems() {
  if (!detail.value?.order_items?.length) return;
  const total = detail.value.order_items.reduce((sum, item) => sum + (Number(item.order_amount) || 0), 0);
  detail.value.order_amount = total > 0 ? total : null;
}

function getFirstSummaryValue(value) {
  return String(value || "")
    .split(" 等")[0]
    .trim();
}

function getOrderItemImageUrl(item) {
  const firstProductName = getFirstSummaryValue(item.product_name);
  const firstProductCode = getFirstSummaryValue(item.product_code);
  const matchedProduct = formOptions.product_tree.find((product) => {
    if (product.product_name === item.product_name || product.product_name === firstProductName) {
      return true;
    }
    return product.sku_items?.some(
      (skuItem) => skuItem.product_code === item.product_code || skuItem.product_code === firstProductCode
    );
  });
  return matchedProduct?.image_url ? getPublicFileUrl(matchedProduct.image_url) : "";
}

function openErpDialog(mode = "manual") {
  erpDialog.mode = mode;
  erpDialog.visible = true;
  erpDialog.form = {
    erp_shipping_no: detail.value?.erp_shipping_no || "",
    erp_departure_time: detail.value?.erp_departure_time ? String(detail.value.erp_departure_time).slice(0, 19) : "",
    erp_expected_arrival_time: detail.value?.erp_expected_arrival_time ? String(detail.value.erp_expected_arrival_time).slice(0, 19) : "",
    erp_warehouse_arrival_time: detail.value?.erp_warehouse_arrival_time ? String(detail.value.erp_warehouse_arrival_time).slice(0, 19) : "",
    erp_storage_no: detail.value?.erp_storage_no || ""
  };
}

function handleProductNameChange() {
  singleProductKeyword.value = "";
  selectedSkuKey.value = "";
  form.product_code = "";
  form.goods_name = form.product_name || "";
  form.color = "";
  formRef.value?.validateField(["product_name", "product_code", "color"]);
}

function addOrderItem() {
  orderItems.value.push(createDefaultOrderItem());
}

function removeOrderItem(index) {
  if (orderItems.value.length <= 1) {
    return;
  }
  orderItems.value.splice(index, 1);
}

function handleBatchProductNameChange(item) {
  item.productKeyword = "";
  item.selectedSkuKey = "";
  item.product_code = "";
  item.goods_name = item.product_name || "";
  item.color = "";
  resetOrderItemInventory(item);
}

function handleBatchSkuChange(item, value) {
  const target = getSkuOptionsForItem(item).find((sku) => sku.value === value);
  item.product_code = target?.product_code || "";
  item.goods_name = item.product_name || "";
  item.color = target?.color || "";
  refreshOrderItemInventory(item);
}

function handleSkuChange(value) {
  const target = skuOptions.value.find((item) => item.value === value);
  form.product_code = target?.product_code || "";
  form.goods_name = form.product_name || "";
  form.color = target?.color || "";
  formRef.value?.validateField(["product_code", "color"]);
}

function syncSkuSelectionFromForm() {
  selectedSkuKey.value = form.product_code && form.color ? buildSkuKey(form.product_code, form.color) : "";
  if (form.product_name && !form.goods_name) {
    form.goods_name = form.product_name;
  }
}

function getSelectedColors() {
  return String(form.color || "").trim() ? [String(form.color).trim()] : [];
}

function buildColorValue() {
  return getSelectedColors().join(" / ");
}

function validateBatchOrderItems() {
  if (!orderItems.value.length) {
    return "请至少添加一个商品";
  }

  for (const [index, item] of orderItems.value.entries()) {
    if (!item.product_name || !item.product_code || !item.color) {
      return `请完善商品 ${index + 1} 的产品、SKU 和颜色`;
    }
    if (!item.quantity || Number(item.quantity) < 1) {
      return `商品 ${index + 1} 的数量必须大于 0`;
    }
    if (canManageCommercialFields.value && item.order_amount != null && Number(item.order_amount) < 0) {
      return `商品 ${index + 1} 的订单金额不能小于 0`;
    }
  }

  return "";
}

async function fetchOrderFormOptions() {
  const [response, transitResponse] = await Promise.all([
    getOrderFormOptions(),
    getTransitWarehouseConfigs({ page: 1, page_size: 200 }).catch(() => ({ items: [] }))
  ]);
  formOptions.product_tree = response.product_tree || [];
  formOptions.available_product_tree = [];
  formOptions.warehouse_regions = response.warehouse_regions || [];
  formOptions.local_countries = response.local_countries || [];
  formOptions.shipping_companies = response.shipping_companies || [];
  formOptions.transit_warehouses = transitResponse.items || [];
  formOptions.suppliers = response.suppliers || [];
}

async function fetchOrders() {
  loading.value = true;
  try {
    const isWaitingPurchaseConfirm = query.current_status === WAIT_PURCHASE_CONFIRM_STATUS;
    const response = await getOrderList({
      ...query,
      current_status: isWaitingPurchaseConfirm ? "CREATED" : query.current_status || undefined,
      current_statuses: query.current_statuses || undefined,
      purchase_confirm_status: isWaitingPurchaseConfirm ? "0" : query.purchase_confirm_status || undefined,
      payment_status: query.payment_status || undefined,
      order_start_date: query.order_start_date || undefined,
      order_end_date: query.order_end_date || undefined
    });
    orders.value = response.items;
    total.value = response.total;
  } finally {
    loading.value = false;
  }
}

function handlePageSizeChange() {
  query.page = 1;
  fetchOrders();
}

watch(
  () => [
    query.keyword,
    query.current_status,
    query.purchase_confirm_status,
    query.payment_status,
    query.country,
    query.erp_warehouse_region,
    query.order_start_date,
    query.order_end_date
  ],
  () => {
    query.page = 1;
    if (searchDebounceTimer) {
      clearTimeout(searchDebounceTimer);
    }
    searchDebounceTimer = setTimeout(() => {
      fetchOrders();
    }, 300);
  }
);

watch(orderDateRange, (value) => {
  query.order_start_date = value?.[0] || "";
  query.order_end_date = value?.[1] || "";
});

watch(
  () => query.current_status,
  () => {
    query.current_statuses = "";
    if (query.current_status === WAIT_PURCHASE_CONFIRM_STATUS) {
      query.purchase_confirm_status = "0";
    }
  }
);

watch(
  () => query.purchase_confirm_status,
  () => {
    if (query.current_status === WAIT_PURCHASE_CONFIRM_STATUS && String(query.purchase_confirm_status) !== "0") {
      query.current_status = "";
    }
  }
);

watch(
  () => query.country,
  () => {
    if (
      query.erp_warehouse_region
      && !queryWarehouseRegionOptions.value.some(
        (item) => item.config_value === query.erp_warehouse_region
      )
    ) {
      query.erp_warehouse_region = "";
    }
  }
);

async function refreshDetailState(orderId, requestToken = detailRequestToken) {
  const detailResponse = await getOrderDetail(orderId);
  if (requestToken !== detailRequestToken || currentDetailId.value !== orderId) {
    return;
  }
  detail.value = detailResponse;
  confirmInlineErrors.supplier = false;
  confirmInlineErrors.amount = false;
    confirmInlineErrors.firstLegFee = false;
  if (canInlineEditCommercialFields.value && detail.value.order_amount == null) {
    detail.value.order_amount = 0;
  }
  trackingList.value = detailResponse.tracking_numbers || [];
  availableActions.value = detailResponse.available_actions || [];
  trackingForm.factory_ship_date = "";
}

async function loadDetailDrawerContent(orderId, requestToken) {
  try {
    await refreshDetailState(orderId, requestToken);
    fetchDetailLogs(orderId, requestToken);
    if (canManageErpFields.value) {
      fetchTransitDetailLogs(orderId, requestToken);
    }
  } finally {
    if (requestToken === detailRequestToken && currentDetailId.value === orderId) {
      detailLoading.value = false;
    }
  }
}

function scrollAttachmentTrack(type, direction) {
  const targetRef = type === "order" ? orderScreenshotTrackRef.value : transferScreenshotTrackRef.value;
  if (!targetRef) {
    return;
  }

  const card = targetRef.querySelector(".attachment-card");
  const step = card ? card.offsetWidth + 12 : 220;
  const delta = direction === "prev" ? -step * 2 : step * 2;
  targetRef.scrollBy({
    left: delta,
    behavior: "smooth"
  });
}

async function handlePaymentStatusChange(value) {
  if (!currentDetailId.value) {
    return;
  }

  paymentStatusSubmitting.value = true;
  try {
    await updateOrder(currentDetailId.value, {
      payment_status: value || null,
      updated_by: user?.id || 1,
      updated_by_name: buildOperatorName()
    });
    ElMessage.success("付款状态已更新");
    await refreshDetailState(currentDetailId.value);
    await fetchOrders();
  } catch (error) {
    await refreshDetailState(currentDetailId.value);
    throw error;
  } finally {
    paymentStatusSubmitting.value = false;
  }
}

async function handleTransferScreenshotUpload(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw || !currentDetailId.value) {
    return;
  }
  if (!raw.type.startsWith("image/")) {
    ElMessage.warning("仅支持上传图片文件");
    transferUploadRef.value?.clearFiles?.();
    return;
  }

  transferScreenshotSubmitting.value = true;
  try {
    await uploadOrderTransferScreenshot(currentDetailId.value, raw);
    ElMessage.success("转账截图上传成功");
    await refreshDetailState(currentDetailId.value);
  } finally {
    transferUploadRef.value?.clearFiles?.();
    transferScreenshotSubmitting.value = false;
  }
}

async function removeTransferScreenshot(item) {
  if (!currentDetailId.value || !item?.id) {
    return;
  }

  await ElMessageBox.confirm(
    `确认删除转账截图“${item.file_name}”吗？`,
    "删除转账截图",
    {
      confirmButtonText: "确认删除",
      cancelButtonText: "取消",
      type: "warning"
    }
  );

  transferScreenshotSubmitting.value = true;
  try {
    await deleteOrderTransferScreenshot(currentDetailId.value, item.id);
    ElMessage.success("转账截图已删除");
    await refreshDetailState(currentDetailId.value);
  } finally {
    transferScreenshotSubmitting.value = false;
  }
}

async function handleEditTransferScreenshotUpload(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }
  if (!raw.type.startsWith("image/")) {
    ElMessage.warning("仅支持上传图片文件");
    editTransferUploadRef.value?.clearFiles?.();
    return;
  }

  pendingEditTransferScreenshotPreviews.value.push({
    uid: uploadFile.uid,
    name: raw.name,
    raw,
    url: URL.createObjectURL(raw)
  });
  editTransferUploadRef.value?.clearFiles?.();
}

async function removeEditTransferScreenshot(item) {
  if (!editingId.value || !item?.id) {
    return;
  }

  await ElMessageBox.confirm(
    `确认删除转账截图“${item.file_name}”吗？`,
    "删除转账截图",
    {
      confirmButtonText: "确认删除",
      cancelButtonText: "取消",
      type: "warning"
    }
  );

  deletingTransferScreenshotId.value = item.id;
  try {
    await deleteOrderTransferScreenshot(editingId.value, item.id);
    editTransferScreenshots.value = editTransferScreenshots.value.filter((screenshot) => screenshot.id !== item.id);
    ElMessage.success("转账截图已删除");
  } finally {
    deletingTransferScreenshotId.value = null;
  }
}

function removePendingEditTransferScreenshot(uid) {
  const target = pendingEditTransferScreenshotPreviews.value.find((item) => item.uid === uid);
  if (target?.url?.startsWith("blob:")) {
    URL.revokeObjectURL(target.url);
  }
  pendingEditTransferScreenshotPreviews.value = pendingEditTransferScreenshotPreviews.value.filter((item) => item.uid !== uid);
}

async function fetchDetailLogs(orderId, requestToken) {
  detailLogsLoading.value = true;
  try {
    const logsResponse = await getOrderLogs(orderId, {
      status_page: statusLogsPage.value,
      status_page_size: statusLogsExpanded.value ? DETAIL_EXPANDED_RECORD_COUNT : DETAIL_INITIAL_RECORD_COUNT,
      change_page: changeLogsPage.value,
      change_page_size: changeLogsExpanded.value ? DETAIL_EXPANDED_RECORD_COUNT : DETAIL_INITIAL_RECORD_COUNT,
      tracking_page: trackingLogsPage.value,
      tracking_page_size: trackingLogsExpanded.value ? DETAIL_EXPANDED_RECORD_COUNT : DETAIL_INITIAL_RECORD_COUNT
    });
    if (requestToken !== detailRequestToken || currentDetailId.value !== orderId) {
      return;
    }
    detailLogs.status_logs = logsResponse.status_logs;
    detailLogs.change_logs = logsResponse.change_logs;
    detailLogs.tracking_logs = logsResponse.tracking_logs || [];
    statusLogsTotal.value = Number(logsResponse.status_logs_total || 0);
    changeLogsTotal.value = Number(logsResponse.change_logs_total || 0);
    trackingLogsTotal.value = Number(logsResponse.tracking_logs_total || 0);
  } finally {
    if (requestToken === detailRequestToken) {
      detailLogsLoading.value = false;
    }
  }
}

async function loadExistingAttachments(orderId) {
  const response = await getOrderAttachments(orderId);
  existingScreenshots.value = response.items || [];
}

function openCreateDialog() {
  isEdit.value = false;
  editingId.value = null;
  deletingAttachmentId.value = null;
  resetForm();
  resetScreenshotState();
  form.order_date = new Date().toISOString().slice(0, 19);
  syncCountryWarehousePath();
  if (!canManageCommercialFields.value) {
    form.supplier_name = "";
    form.order_amount = null;
    form.first_leg_fee_amount = null;
    form.domestic_sea_fee = null;
  }
  dialogVisible.value = true;
}

async function openEditDialog(row) {
  const editDetail = await getOrderDetail(row.id);
  isEdit.value = true;
  editingId.value = row.id;
  deletingAttachmentId.value = null;
  editingItemCount.value = editDetail.item_count || editDetail.order_items?.length || 1;
  resetScreenshotState();
  Object.assign(form, {
    order_date: editDetail.order_date ? String(editDetail.order_date).slice(0, 19) : "",
    product_name: editDetail.product_name,
    product_code: editDetail.product_code,
    goods_name: editDetail.goods_name || editDetail.product_name,
    quantity: editDetail.quantity,
    color: String(editDetail.color || "").split(/\s*\/\s*|\s*,\s*/)[0]?.trim() || "",
    country: editDetail.country,
    erp_warehouse_region: editDetail.erp_warehouse_region,
    erp_warehouse_address: editDetail.erp_warehouse_address || "",
    supplier_name: editDetail.supplier_name || "",
    order_amount: editDetail.order_amount,
    first_leg_fee_amount: editDetail.first_leg_fee_amount,
    domestic_sea_fee: editDetail.domestic_sea_fee ?? null,
    payment_status: editDetail.payment_status || "",
    remark: editDetail.remark || ""
  });
  syncCountryWarehousePath();
  editTransferScreenshots.value = editDetail.transfer_screenshot_files || [];
  orderItems.value = (editDetail.order_items?.length
    ? editDetail.order_items
    : [buildFallbackOrderItem(editDetail)]
  ).map((item) => ({
    product_name: item.product_name,
    selectedSkuKey: buildSkuKey(item.product_code, item.color),
    product_code: item.product_code,
    goods_name: item.goods_name || item.product_name,
    color: item.color,
    quantity: item.quantity,
    order_amount: item.order_amount,
    remark: item.remark || "",
    inventory_qty: null,
    inventory_loading: false,
    inventory_request_id: 0
  }));
  await fetchAvailableProductOptions();
  if (!canManageCommercialFields.value) {
    form.supplier_name = "";
    form.order_amount = null;
    form.first_leg_fee_amount = null;
    form.domestic_sea_fee = null;
  }
  if (!isMultiItemEdit.value) {
    syncSkuSelectionFromForm();
  } else {
    selectedSkuKey.value = "";
    refreshAllOrderItemInventories();
  }
  await loadExistingAttachments(row.id);
  dialogVisible.value = true;
}

async function openDetailDrawer(row) {
  const wasVisible = drawerVisible.value;
  const orderId = row.id;
  const requestToken = ++detailRequestToken;
  detailLoading.value = true;
  detailLogsLoading.value = true;
  transitLogsLoading.value = canManageErpFields.value;
  currentDetailId.value = orderId;
  detail.value = null;
  trackingList.value = [];
  availableActions.value = [];
  detailLogs.status_logs = [];
  detailLogs.change_logs = [];
  detailLogs.tracking_logs = [];
  transitDetailLogs.value = [];
  resetDetailRecordViews();
  resetTrackingForm();
  resetTrackingDialog();
  pendingDetailRequest.value = { orderId, requestToken };

  if (!wasVisible) {
    drawerVisible.value = true;
    await nextTick();
    return;
  }

  pendingDetailRequest.value = null;
  await loadDetailDrawerContent(orderId, requestToken);
}

async function handleDetailDrawerOpened() {
  const request = pendingDetailRequest.value;
  if (!request) {
    return;
  }
  pendingDetailRequest.value = null;
  await loadDetailDrawerContent(request.orderId, request.requestToken);
}

function handleDetailDrawerClosed() {
  pendingDetailRequest.value = null;
}

async function openOrderDetailFromRouteQuery() {
  const orderId = Number(route.query.orderId || 0);
  if (!orderId) {
    return;
  }

  if (route.query.notificationId) {
    const notificationId = Number(route.query.notificationId || 0);
    if (notificationId) {
      try {
        await markNotificationRead(notificationId);
        emitNotificationChanged();
      } catch {
        // keep opening the order even if marking read fails
      }
    }
  }

  await openDetailDrawer({ id: orderId });
  router.replace({ path: "/orders" });
}

async function submitAction(action) {
  if (!currentDetailId.value) {
    return;
  }
  let actionRemark = action.code === "CANCEL_ORDER" ? "前台按钮操作" : null;

  if (action.code === "CANCEL_ORDER" && (isAdmin.value || isPurchaser.value)) {
    await ElMessageBox.confirm(
      "确认要取消这个订单吗？取消后会记录取消状态和操作日志。",
      "取消订单确认",
      {
        confirmButtonText: "确认取消",
        cancelButtonText: "先不取消",
        type: "warning"
      }
    );
  }

  if (action.code === "REQUEST_VOID" || action.code === "VOID_ORDER") {
    const promptResult = await ElMessageBox.prompt(
      action.code === "REQUEST_VOID" ? "请填写作废原因" : "可填写作废原因",
      action.label,
      {
        confirmButtonText: action.code === "REQUEST_VOID" ? "提交申请" : "确认作废",
        cancelButtonText: "取消",
        inputType: "textarea",
        inputValue: detail.value?.cancel_reason || "",
        inputPlaceholder: "请输入作废原因",
        inputValidator: (value) => {
          if (action.code === "REQUEST_VOID" && !String(value || "").trim()) {
            return "作废原因不能为空";
          }
          return true;
        }
      }
    );
    actionRemark = String(promptResult.value || "").trim() || null;
  }

  if (action.code === "CONFIRM_PURCHASE") {
    confirmInlineErrors.supplier = false;
    confirmInlineErrors.amount = false;
    confirmInlineErrors.firstLegFee = false;
    confirmItemAmountErrors.value = {};
    if (!String(detail.value?.supplier_name || "").trim()) {
      confirmInlineErrors.supplier = true;
      ElMessage.warning("采购确认前请先填写供应商/工厂");
      return;
    }

    // 校验每个商品的金额
    const items = detail.value?.order_items || [];
    const emptyItems = [];
    items.forEach((item, idx) => {
      if (item.order_amount == null || Number(item.order_amount) <= 0) {
        confirmItemAmountErrors.value[item.id || idx] = true;
        emptyItems.push(idx + 1);
      }
    });
    if (emptyItems.length > 0) {
      ElMessage.warning(`请填写商品明细中第 ${emptyItems.join("、")} 项的产品总金额`);
      return;
    }

    // 总额自动汇总
    recalcOrderTotalFromItems();

    const updatePayload = {
      supplier_name: detail.value.supplier_name,
      order_amount: Number(detail.value.order_amount),
      first_leg_fee_amount: Number(detail.value.first_leg_fee_amount),
      items: (detail.value.order_items || []).map((item) => ({
        product_name: item.product_name,
        product_code: item.product_code,
        goods_name: item.goods_name || item.product_name,
        quantity: item.quantity,
        color: item.color,
        order_amount: item.order_amount ?? null,
        remark: item.remark || null
      })),
      updated_by: user?.id || 1,
      updated_by_name: buildOperatorName()
    };
    await updateOrder(currentDetailId.value, updatePayload);
    await refreshDetailState(currentDetailId.value);
  }

  if (
    ["MARK_FACTORY_SHIPPED", "MARK_READY_STOCK_DIRECT"].includes(action.code) &&
    !trackingList.value.some((item) => item.tracking_no && String(item.tracking_no).trim())
  ) {
    ElMessage.warning("还未填写物流单号，请先新增物流单号");
    await guideToTrackingNoField();
    return;
  }

  if (action.code === "MARK_DOMESTIC_WAREHOUSE_ARRIVED") {
    const isDomesticShippingInTransit = detail.value?.domestic_shipping_status === "运输中";
    const hasTrackingInTransit = trackingList.value.some((item) => item.tracking_status === "运输中");
    if (isDomesticShippingInTransit || hasTrackingInTransit) {
      await ElMessageBox.confirm(
        "物流状态还在运输中，确定状态改为到达国内仓吗？",
        "状态变更确认",
        {
          confirmButtonText: "确定修改",
          cancelButtonText: "取消",
          type: "warning"
        }
      );
    }
  }

  actionSubmitting.value = true;
  try {
    await applyOrderAction(currentDetailId.value, action.code, {
      operator_id: user?.id || 1,
      operator_name: buildOperatorName(),
      remark: actionRemark
    });
    ElMessage.success(`${action.label}成功`);
    await refreshDetailState(currentDetailId.value);
    await fetchOrders();
  } finally {
    actionSubmitting.value = false;
  }
}

async function submitTracking() {
  if (!currentDetailId.value) {
    return;
  }
  if (!ensureTrackingEditable()) {
    return;
  }
  if (!trackingForm.tracking_no) {
    ElMessage.warning("请输入快递单号");
    await guideToTrackingNoField();
    return;
  }
  if (!trackingForm.shipping_company) {
    ElMessage.warning("请选择快递公司");
    return;
  }

  trackingForm.factory_ship_date = getCurrentDateTimeValue();
  trackingSubmitting.value = true;
  try {
    await createOrderTrackingNumber(currentDetailId.value, {
      factory_ship_date: trackingForm.factory_ship_date || null,
      shipping_company: trackingForm.shipping_company,
      transit_warehouse_code: trackingForm.transit_warehouse_code || null,
      tracking_no: trackingForm.tracking_no,
      tracking_status: trackingForm.tracking_status,
      logistics_remark: trackingForm.logistics_remark || null,
      created_by: user?.id || 1,
      created_by_name: buildOperatorName()
    });
    ElMessage.success("物流单号已新增");
    await refreshDetailState(currentDetailId.value);
    await fetchOrders();
    resetTrackingForm();
  } finally {
    trackingSubmitting.value = false;
  }
}

function openTrackingEditDialog(row) {
  if (!ensureTrackingEditable()) {
    return;
  }
  trackingDialog.visible = true;
  trackingDialog.id = row.id;
  trackingDialog.tracking_no = row.tracking_no;
  trackingDialog.shipping_company = resolveShippingCompanyCode(row.shipping_company);
  trackingDialog.transit_warehouse_code = row.transit_warehouse_code ? String(row.transit_warehouse_code) : "";
  trackingDialog.tracking_status = row.tracking_status || "待揽收";
  trackingDialog.logistics_remark = row.logistics_remark || "";
  trackingDialog.signed_at = row.signed_at ? String(row.signed_at).slice(0, 19) : "";
}

async function submitTrackingEdit() {
  if (!currentDetailId.value || !trackingDialog.id) {
    return;
  }
  if (!ensureTrackingEditable()) {
    return;
  }

  trackingDialogSubmitting.value = true;
  try {
    await updateOrderTrackingNumber(currentDetailId.value, trackingDialog.id, {
      shipping_company: trackingDialog.shipping_company || null,
      transit_warehouse_code: trackingDialog.transit_warehouse_code || null,
      tracking_status: trackingDialog.tracking_status,
      logistics_remark: trackingDialog.logistics_remark || null,
      signed_at: trackingDialog.signed_at || null,
      updated_by: user?.id || 1,
      updated_by_name: buildOperatorName()
    });
    ElMessage.success("物流信息已更新");
    resetTrackingDialog();
    await refreshDetailState(currentDetailId.value);
  } finally {
    trackingDialogSubmitting.value = false;
  }
}

async function submitErpDialog() {
  if (!currentDetailId.value) {
    return;
  }

  erpDialog.saving = true;
  try {
    const payload = { ...erpDialog.form };
    Object.keys(payload).forEach((key) => {
      if (payload[key] === "") {
        payload[key] = null;
      }
    });

    await updateOrder(currentDetailId.value, {
      ...payload,
      updated_by: user?.id || 1,
      updated_by_name: buildOperatorName()
    });
    ElMessage.success("ERP补录已保存");

    resetErpDialog();
    await refreshDetailState(currentDetailId.value);
    await fetchOrders();
  } finally {
    erpDialog.saving = false;
  }
}

async function fetchTransitDetailLogs(orderId, requestToken) {
  if (!canManageErpFields.value) {
    transitDetailLogs.value = [];
    transitDetailLogsTotal.value = 0;
    transitLogsLoading.value = false;
    return;
  }
  transitLogsLoading.value = true;
  try {
    const response = await getTransitSyncLogs({
      page: transitDetailLogsExpanded.value ? transitDetailLogsPage.value : 1,
      page_size: transitDetailLogsExpanded.value ? DETAIL_EXPANDED_RECORD_COUNT : DETAIL_INITIAL_RECORD_COUNT,
      order_id: orderId
    });
    if (requestToken !== detailRequestToken || currentDetailId.value !== orderId) {
      return;
    }
    transitDetailLogs.value = response.items || [];
    transitDetailLogsTotal.value = Number(response.total || 0);
  } finally {
    if (requestToken === detailRequestToken) {
      transitLogsLoading.value = false;
    }
  }
}

async function runErpSyncScript() {
  if (!currentDetailId.value) {
    return;
  }
  if (erpSyncing.value) {
    return;
  }
  if (!showTransitErpSyncAction.value) {
    ElMessage.warning("当前 ERP 仓库地区未匹配到物流中转仓模板");
    return;
  }
  erpSyncing.value = true;
  const syncingOrderId = currentDetailId.value;
  window.setTimeout(() => {
    if (erpSyncing.value && currentDetailId.value === syncingOrderId) {
      fetchTransitDetailLogs(syncingOrderId, detailRequestToken);
    }
  }, 500);
  try {
    await syncOrderErpFields(syncingOrderId, {});
    ElMessage.success("ERP同步已执行");
    await refreshDetailState(syncingOrderId);
    await fetchOrders();
  } finally {
    erpSyncing.value = false;
  }
}

async function syncTrackingStatus(row) {
  if (!currentDetailId.value) {
    return;
  }
  if (!ensureTrackingEditable()) {
    return;
  }

  trackingSyncingId.value = row.id;
  try {
    await syncOrderTrackingNumber(currentDetailId.value, row.id);
    ElMessage.success("物流状态已同步");
    await refreshDetailState(currentDetailId.value);
  } finally {
    trackingSyncingId.value = null;
  }
}

function getTrackingNoById(trackingId) {
  return trackingList.value.find((item) => item.id === trackingId)?.tracking_no || `#${trackingId}`;
}
function clearConfirmInlineError(field) {
  if (field === "supplier") {
    confirmInlineErrors.supplier = false;
    return;
  }
  if (field === "amount") {
    confirmInlineErrors.amount = false;
    confirmInlineErrors.firstLegFee = false;
  }
}

function resetDetailRecordViews() {
  orderScreenshotsExpanded.value = false;
  statusLogsExpanded.value = false;
  statusLogsPage.value = 1;
  statusLogsTotal.value = 0;
  changeLogsExpanded.value = false;
  changeLogsPage.value = 1;
  changeLogsTotal.value = 0;
  trackingLogsExpanded.value = false;
  trackingLogsPage.value = 1;
  trackingLogsTotal.value = 0;
  transitDetailLogsExpanded.value = false;
  transitDetailLogsPage.value = 1;
  transitDetailLogsTotal.value = 0;
}

function expandOrderScreenshots() {
  orderScreenshotsExpanded.value = true;
}

async function expandStatusLogs() {
  if (!currentDetailId.value) {
    return;
  }
  statusLogsExpanded.value = true;
  statusLogsPage.value = 1;
  await fetchDetailLogs(currentDetailId.value, detailRequestToken);
}

async function handleStatusLogsPageChange(page) {
  if (!currentDetailId.value) {
    return;
  }
  statusLogsPage.value = page;
  await fetchDetailLogs(currentDetailId.value, detailRequestToken);
}

async function expandChangeLogs() {
  if (!currentDetailId.value) {
    return;
  }
  changeLogsExpanded.value = true;
  changeLogsPage.value = 1;
  await fetchDetailLogs(currentDetailId.value, detailRequestToken);
}

async function handleChangeLogsPageChange(page) {
  if (!currentDetailId.value) {
    return;
  }
  changeLogsPage.value = page;
  await fetchDetailLogs(currentDetailId.value, detailRequestToken);
}

async function expandTrackingLogs() {
  if (!currentDetailId.value) {
    return;
  }
  trackingLogsExpanded.value = true;
  trackingLogsPage.value = 1;
  await fetchDetailLogs(currentDetailId.value, detailRequestToken);
}

async function handleTrackingLogsPageChange(page) {
  if (!currentDetailId.value) {
    return;
  }
  trackingLogsPage.value = page;
  await fetchDetailLogs(currentDetailId.value, detailRequestToken);
}

async function expandTransitDetailLogs() {
  if (!currentDetailId.value) {
    return;
  }
  transitDetailLogsExpanded.value = true;
  transitDetailLogsPage.value = 1;
  await fetchTransitDetailLogs(currentDetailId.value, detailRequestToken);
}

async function handleTransitDetailLogsPageChange(page) {
  if (!currentDetailId.value) {
    return;
  }
  transitDetailLogsPage.value = page;
  await fetchTransitDetailLogs(currentDetailId.value, detailRequestToken);
}

function ensureTrackingEditable() {
  if (detail.value?.purchase_confirm_status !== 1) {
    ElMessage.warning("请先完成采购确认，再管理物流单号。");
    return false;
  }
  return true;
}

async function validateForm() {
  const valid = await formRef.value?.validate().catch(() => false);
  if (!valid) {
    return false;
  }
  if (!isEdit.value || isMultiItemEdit.value) {
    const batchError = validateBatchOrderItems();
    if (batchError) {
      ElMessage.warning(batchError);
      return false;
    }
  }
  return true;
}

async function confirmDuplicateIfNeeded() {
  const duplicateSections = [];
  let duplicateTotal = 0;
  const duplicateTargets = isEdit.value && !isMultiItemEdit.value
    ? [{ product_code: form.product_code, color: buildColorValue() }]
    : orderItems.value.map((item) => ({ product_code: item.product_code, color: item.color }));

  for (const target of duplicateTargets) {
    const response = await checkDuplicateOrder({
      product_code: target.product_code,
      color: target.color,
      country: form.country
    });

    if (!response.has_duplicates) {
      continue;
    }

    duplicateTotal += response.total;
    const duplicateText = response.items
      .map((item) => `${item.order_no} / ${item.product_code} / ${formatStatus(item.current_status)}`)
      .join("\n");
    duplicateSections.push(`${target.product_code} / ${target.color}\n${duplicateText}`);
  }

  if (!duplicateSections.length) {
    return;
  }

  await ElMessageBox.confirm(
    `检测到 ${duplicateTotal} 条可能重复的订单记录，它们的 SKU、颜色和国家一致。\n\n${duplicateSections.join("\n\n")}\n\n是否仍要继续提交？`,
    "重复订单提醒",
    {
      confirmButtonText: "继续提交",
      cancelButtonText: "返回检查",
      type: "warning"
    }
  );
}

function buildOrderPayload() {
  const payload = {
    ...form,
    color: buildColorValue(),
    goods_name: form.product_name,
    order_date: form.order_date,
    submit_user_id: user?.id || 1,
    submit_user_name: buildOperatorName(),
    created_by: user?.id || 1,
    updated_by_name: buildOperatorName(),
    updated_by: user?.id || 1,
    current_status: "CREATED"
  };
  if (!canManageCommercialFields.value) {
    payload.supplier_name = null;
    payload.order_amount = null;
    payload.first_leg_fee_amount = null;
    payload.domestic_sea_fee = null;
  }
  return payload;
}

function buildBatchOrderPayload() {
  return {
    order_date: form.order_date,
    country: form.country,
    erp_warehouse_region: form.erp_warehouse_region,
    erp_warehouse_address: form.erp_warehouse_address,
    supplier_name: canManageCommercialFields.value ? form.supplier_name || null : null,
    first_leg_fee_amount: canManageCommercialFields.value ? form.first_leg_fee_amount : null,
    domestic_sea_fee: canManageCommercialFields.value ? form.domestic_sea_fee : null,
    remark: form.remark || null,
    submit_user_id: user?.id || 1,
    submit_user_name: buildOperatorName(),
    created_by: user?.id || 1,
    current_status: "CREATED",
    items: orderItems.value.map((item) => ({
      product_name: item.product_name,
      product_code: item.product_code,
      goods_name: item.goods_name || item.product_name,
      quantity: Number(item.quantity),
      color: item.color,
      order_amount: canManageCommercialFields.value ? item.order_amount : null,
      remark: item.remark || null
    }))
  };
}

function getOrderImportWarehouseParams() {
  return {
    country: form.country,
    erp_warehouse_region: form.erp_warehouse_region,
    erp_warehouse_address: form.erp_warehouse_address
  };
}

async function handleDownloadOrderImportTemplate() {
  if (!canUseOrderImport.value) {
    ElMessage.warning("请先选择国家、ERP仓区和仓库地址");
    return;
  }

  orderImportDownloading.value = true;
  try {
    const blob = await downloadOrderImportTemplate(getOrderImportWarehouseParams());
    downloadBlob(blob, "order-import-template.xlsx");
    ElMessage.success("模板下载成功");
  } finally {
    orderImportDownloading.value = false;
  }
}

function buildOrderItemFromImportItem(item) {
  return {
    product_name: item.product_name,
    productKeyword: "",
    selectedSkuKey: buildSkuKey(item.product_code, item.color),
    product_code: item.product_code,
    goods_name: item.goods_name || item.product_name,
    color: item.color,
    quantity: Number(item.quantity || 1),
    order_amount: canManageCommercialFields.value ? item.order_amount : null,
    remark: item.remark || "",
    inventory_qty: null,
    inventory_loading: false,
    inventory_request_id: 0
  };
}

async function handleOrderImportChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }
  if (!canUseOrderImport.value) {
    ElMessage.warning("请先选择国家、ERP仓区和仓库地址");
    orderImportUploadRef.value?.clearFiles?.();
    return;
  }

  orderImportUploading.value = true;
  try {
    const response = await importOrderItems(raw, getOrderImportWarehouseParams());
    const parsedItems = response.items || [];
    const errors = response.errors || [];

    if (!parsedItems.length) {
      const firstError = errors[0]?.message ? `：第 ${errors[0].row_no} 行 ${errors[0].message}` : "";
      ElMessage.warning(`没有可导入的商品明细${firstError}`);
      return;
    }

    if (errors.length) {
      const preview = errors
        .slice(0, 5)
        .map((item) => `第 ${item.row_no} 行：${item.message}`)
        .join("\n");
      await ElMessageBox.confirm(
        `检测到 ${errors.length} 行错误，将只导入 ${parsedItems.length} 行有效商品。\n\n${preview}${errors.length > 5 ? "\n..." : ""}\n\n是否继续？`,
        "导入 Excel",
        {
          confirmButtonText: "导入有效行",
          cancelButtonText: "返回检查",
          type: "warning"
        }
      );
    }

    await fetchAvailableProductOptions();
    orderItems.value = parsedItems.map(buildOrderItemFromImportItem);
    refreshAllOrderItemInventories();
    ElMessage.success(`已导入 ${parsedItems.length} 条商品明细`);
  } finally {
    orderImportUploadRef.value?.clearFiles?.();
    orderImportUploading.value = false;
  }
}

function handleUploadChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }
  if (!raw.type.startsWith("image/")) {
    ElMessage.warning("仅支持上传图片文件");
    return;
  }

  pendingScreenshotPreviews.value.push({
    uid: uploadFile.uid,
    name: raw.name,
    raw,
    url: URL.createObjectURL(raw)
  });
}

function removePendingScreenshot(uid) {
  const target = pendingScreenshotPreviews.value.find((item) => item.uid === uid);
  if (target?.url?.startsWith("blob:")) {
    URL.revokeObjectURL(target.url);
  }
  pendingScreenshotPreviews.value = pendingScreenshotPreviews.value.filter((item) => item.uid !== uid);
}

async function removeExistingScreenshot(item) {
  if (!editingId.value) {
    return;
  }

  await ElMessageBox.confirm(`确认删除截图“${item.file_name}”吗？`, "删除截图", {
    confirmButtonText: "确认删除",
    cancelButtonText: "取消",
    type: "warning"
  });

  deletingAttachmentId.value = item.id;
  try {
    await deleteOrderAttachment(editingId.value, item.id);
    existingScreenshots.value = existingScreenshots.value.filter((screenshot) => screenshot.id !== item.id);
    ElMessage.success("截图已删除");
  } finally {
    deletingAttachmentId.value = null;
  }
}

async function uploadPendingScreenshots(orderIds) {
  if (!pendingScreenshotPreviews.value.length) {
    return;
  }

  const targetIds = Array.isArray(orderIds) ? orderIds : [orderIds];
  for (const orderId of targetIds) {
    for (const item of pendingScreenshotPreviews.value) {
      await uploadOrderAttachment(orderId, item.raw, user?.id || 1);
    }
  }
}

async function uploadPendingTransferScreenshots(orderId) {
  if (!pendingEditTransferScreenshotPreviews.value.length || !orderId) {
    return;
  }

  for (const item of pendingEditTransferScreenshotPreviews.value) {
    await uploadOrderTransferScreenshot(orderId, item.raw);
  }
}

async function submitForm() {
  const isValid = await validateForm();
  if (!isValid) {
    ElMessage.warning("请先完善必填信息");
    return;
  }

  submitting.value = true;
  try {
    let savedOrderId = editingId.value;

    if (isEdit.value && editingId.value) {
      const updatePayload = isMultiItemEdit.value
        ? {
            order_date: form.order_date,
            country: form.country,
            erp_warehouse_region: form.erp_warehouse_region,
            erp_warehouse_address: form.erp_warehouse_address,
            supplier_name: canManageCommercialFields.value ? form.supplier_name || null : null,
            order_amount: canManageCommercialFields.value ? form.order_amount : null,
            first_leg_fee_amount: canManageCommercialFields.value ? form.first_leg_fee_amount : null,
            domestic_sea_fee: canManageCommercialFields.value ? form.domestic_sea_fee : null,
            remark: form.remark || null,
            items: orderItems.value.map((item) => ({
              product_name: item.product_name,
              product_code: item.product_code,
              goods_name: item.goods_name || item.product_name,
              quantity: Number(item.quantity),
              color: item.color,
              order_amount: canManageCommercialFields.value ? item.order_amount : null,
              remark: item.remark || null
            })),
            updated_by: user?.id || 1,
            updated_by_name: buildOperatorName()
          }
        : {
            ...form,
            color: buildColorValue(),
            goods_name: form.product_name,
            updated_by: user?.id || 1,
            updated_by_name: buildOperatorName()
          };
      if (!canManageCommercialFields.value) {
        delete updatePayload.supplier_name;
        delete updatePayload.order_amount;
        delete updatePayload.first_leg_fee_amount;
        delete updatePayload.domestic_sea_fee;
      }
      const updated = await updateOrder(editingId.value, updatePayload);
      savedOrderId = updated.id;
      ElMessage.success("订单更新成功");
    } else {
      await confirmDuplicateIfNeeded();
      const created = await createOrderBatch(buildBatchOrderPayload());
      savedOrderId = created.item?.id || null;
      if (savedOrderId) {
        await uploadPendingScreenshots(savedOrderId);
      }
      ElMessage.success("成功创建 1 条多商品订单");
    }

    if (isEdit.value && savedOrderId) {
      await uploadPendingScreenshots(savedOrderId);
      await uploadPendingTransferScreenshots(savedOrderId);
    }
    if (pendingScreenshotPreviews.value.length) {
      ElMessage.success("截图上传成功");
    }
    if (pendingEditTransferScreenshotPreviews.value.length) {
      ElMessage.success("转账截图上传成功");
    }

    if (currentDetailId.value === savedOrderId) {
      await refreshDetailState(savedOrderId);
    }

    dialogVisible.value = false;
    resetScreenshotState();
    await fetchOrders();
  } finally {
    submitting.value = false;
  }
}

watch(
  () => route.query.orderId,
  async (orderId) => {
    if (orderId) {
      await openOrderDetailFromRouteQuery();
    }
  }
);

onMounted(async () => {
  applyFiltersFromRouteQuery();
  await Promise.all([fetchOrderFormOptions(), fetchOrders()]);
  await openOrderDetailFromRouteQuery();
});
</script>

<style scoped>
.page-stack {
  display: grid;
  gap: 18px;
}

.toolbar-card,
.table-card,
.detail-card {
  border-radius: 20px;
  border: 1px solid #e7dccd;
  background: rgba(255, 255, 255, 0.92);
}

.toolbar {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  align-items: flex-start;
}

.toolbar-copy h2 {
  margin: 6px 0 8px;
  font-size: 28px;
  line-height: 1.1;
  color: #2a3947;
}

.toolbar-copy p {
  margin: 0;
  max-width: 680px;
  color: #6e7b88;
  line-height: 1.65;
}

.toolbar-eyebrow {
  display: inline-flex;
  align-items: center;
  padding: 6px 10px;
  border-radius: 999px;
  background: #fff4e5;
  color: #9b6a26;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.toolbar-actions {
  display: flex;
  justify-content: flex-end;
}

.create-entry {
  min-width: 240px;
  padding: 14px;
  border: 1px solid rgba(69, 132, 245, 0.18);
  border-radius: 20px;
  background: linear-gradient(135deg, rgba(240, 247, 255, 0.96), rgba(229, 240, 255, 0.88));
  box-shadow: 0 14px 30px rgba(73, 126, 204, 0.12);
}

.create-entry__hint {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(47, 131, 255, 0.1);
  color: #2f6fdb;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.create-entry__button {
  width: 100%;
  min-height: 52px;
  margin-top: 10px;
  border-radius: 16px;
  border: none;
  background: linear-gradient(135deg, #2f83ff 0%, #5aa2ff 100%);
  box-shadow: 0 14px 24px rgba(47, 131, 255, 0.28);
  font-size: 18px;
  font-weight: 700;
}

.create-entry__button:hover {
  opacity: 0.96;
  transform: translateY(-1px);
}

.create-entry__copy {
  margin: 10px 2px 0;
  color: #5f7187;
  font-size: 13px;
  line-height: 1.6;
}

.toolbar-filters {
  display: grid;
  grid-template-columns:
    minmax(240px, 1.45fr)
    minmax(260px, 1.15fr)
    repeat(5, minmax(118px, 0.68fr));
  gap: 10px;
  align-items: center;
  margin-top: 18px;
}

.toolbar-filters__keyword,
.toolbar-filters__daterange,
.toolbar-filters__select {
  min-width: 0;
}

.summary-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 16px;
}

.summary-chip {
  padding: 14px 16px;
  border: 1px solid #eee1d0;
  border-radius: 16px;
  background: linear-gradient(180deg, #fffdfa 0%, #fff8ef 100%);
}

.summary-chip span {
  display: block;
  margin-bottom: 6px;
  color: #8d7a63;
  font-size: 12px;
}

.summary-chip strong {
  color: #2a3947;
  font-size: 20px;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  margin-bottom: 16px;
}

.table-header h3 {
  margin: 0 0 6px;
  font-size: 20px;
  color: #2a3947;
}

.table-header p,
.table-header-meta {
  margin: 0;
  color: #73808d;
  font-size: 13px;
}

.dialog-section {
  padding: 18px;
  margin-bottom: 16px;
  border: 1px solid #efe2d0;
  border-radius: 18px;
  background: linear-gradient(180deg, #fffdfa 0%, #fff 100%);
}

.dialog-section :deep(.el-form-item) {
  margin-bottom: 14px;
}

.base-info-grid {
  align-items: start;
}

.base-info-grid :deep(.el-form-item__label) {
  display: flex;
  align-items: center;
  min-height: 36px;
  color: #5f6672;
  font-weight: 600;
}

.base-info-grid :deep(.el-input__wrapper),
.base-info-grid :deep(.el-select__wrapper),
.base-info-grid :deep(.el-cascader .el-input__wrapper),
.base-info-grid :deep(.el-date-editor.el-input__wrapper) {
  min-height: 40px;
}

.base-info-grid :deep(.el-cascader) {
  width: 100%;
}

.base-info-grid :deep(.el-cascader .el-input__inner) {
  text-overflow: ellipsis;
}

.multi-item-list {
  display: grid;
  gap: 14px;
}

.multi-item-card {
  padding: 18px;
  border: 1px solid #eadfce;
  border-radius: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #fffaf2 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
}

.multi-item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 18px;
  color: #2a3947;
  font-weight: 700;
}

.multi-item-grid {
  position: relative;
}

.multi-item-grid::before {
  content: "";
  position: absolute;
  inset: 0;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.5);
  pointer-events: none;
}

.multi-item-grid :deep(.el-form-item) {
  margin-bottom: 18px;
}

.multi-item-grid :deep(.el-select__wrapper.is-disabled),
.multi-item-grid :deep(.el-input__wrapper.is-disabled) {
  background: #f8f3ea;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

:deep(.clickable-row) {
  cursor: pointer;
}

.full-width {
  width: 100%;
}

.section-title {
  margin: 0 0 14px;
  font-size: 14px;
  font-weight: 700;
  color: #8d662a;
  letter-spacing: 0.04em;
}

.section-title--inline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.order-import-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.order-import-actions :deep(.el-upload) {
  display: inline-flex;
}

.form-tip {
  margin-top: 6px;
}

.screenshot-block {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.screenshot-upload {
  width: 100%;
}

.screenshot-upload-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  text-align: center;
}

.screenshot-upload-title {
  color: #2a3947;
  font-size: 14px;
  font-weight: 600;
}

.upload-tip {
  color: #7a8795;
  font-size: 13px;
}

:deep(.screenshot-upload .el-upload-dragger) {
  width: 100%;
  border-radius: 18px;
  border: 1px dashed #d8c7aa;
  background: linear-gradient(180deg, #fffdf9 0%, #fff8ee 100%);
}

:deep(.screenshot-upload .el-upload-dragger:hover) {
  border-color: #c89a52;
}

.preview-section {
  margin: 8px 0 0;
}

.preview-label {
  margin-bottom: 10px;
  color: #8d662a;
  font-size: 13px;
  font-weight: 600;
}

.preview-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 12px;
}

.attachment-modules {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.attachment-module {
  min-width: 0;
  padding: 12px;
  border: 1px solid #efe4d5;
  border-radius: 18px;
  background: linear-gradient(180deg, #fffdfa 0%, #fff 100%);
}

.attachment-module-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.attachment-module-actions,
.attachment-nav {
  display: flex;
  align-items: center;
  gap: 8px;
}

.attachment-track {
  display: flex;
  gap: 12px;
  overflow-x: auto;
  scroll-behavior: smooth;
  scrollbar-width: none;
  padding-bottom: 4px;
}

.attachment-track::-webkit-scrollbar {
  display: none;
}

.attachment-card {
  min-width: 206px;
  max-width: 206px;
  flex: 0 0 206px;
}

.preview-card {
  overflow: hidden;
  border: 1px solid #eadfce;
  border-radius: 16px;
  background: #fff;
}

.preview-card img,
.preview-card :deep(.el-image) {
  display: block;
  width: 100%;
  height: 120px;
  object-fit: cover;
}

.preview-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  font-size: 12px;
  color: #61707e;
}

.shipping-company-option {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 6px 0;
  line-height: 1.45;
}

.shipping-company-option span {
  font-size: 15px;
  line-height: 1.35;
}

:deep(.shipping-company-dropdown .el-select-dropdown__item) {
  height: auto;
  min-height: 56px;
  padding-top: 6px;
  padding-bottom: 6px;
  line-height: 1.4;
  display: flex;
  align-items: center;
}

.preview-meta span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.product-option {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 2px 0;
}

.product-option-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.product-option-thumb {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  border: 1px solid #eadfce;
  background: #fffaf3;
  flex-shrink: 0;
  overflow: hidden;
}

.product-option-thumb--empty {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9aa6b2;
  font-size: 12px;
}

.product-option-name {
  color: #2a3947;
  font-weight: 500;
  line-height: 1.4;
  word-break: break-all;
}

.order-item-product {
  display: flex;
  align-items: center;
  gap: 12px;
}

.order-list-image-cell {
  display: flex;
  justify-content: center;
}

.order-list-product-thumb {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  border: 1px solid #eadfce;
  background: #fffaf3;
  overflow: hidden;
  flex-shrink: 0;
}

.order-item-product-thumb {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  border: 1px solid #eadfce;
  background: #fffaf3;
  flex-shrink: 0;
  overflow: hidden;
}

.order-item-product-thumb--empty {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9aa6b2;
  font-size: 12px;
  text-align: center;
  line-height: 1.3;
}

.order-item-product-copy {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.order-item-product-copy strong {
  color: #2a3947;
  line-height: 1.45;
}

.order-item-product-preview {
  display: block;
  width: 100%;
  max-height: 320px;
  object-fit: contain;
  border-radius: 16px;
  background: #fffaf3;
}

:deep(.order-item-image-popover.el-popover) {
  padding: 10px;
  border-radius: 18px;
  border: 1px solid #eadfce;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 20px 40px rgba(77, 56, 21, 0.18);
}

.drawer-loading {
  padding: 12px;
}

.detail-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(300px, 0.9fr);
  gap: 18px;
  margin-bottom: 18px;
}

.detail-hero-main,
.detail-hero-stats {
  padding: 22px 24px;
  border: 1px solid #e8dcc8;
  border-radius: 22px;
  background:
    radial-gradient(circle at top left, rgba(255, 244, 224, 0.9), transparent 38%),
    linear-gradient(180deg, #fffdf9 0%, #fff8ef 100%);
}

.detail-hero-eyebrow,
.detail-card-kicker {
  display: inline-flex;
  align-items: center;
  color: #9b6a26;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.detail-hero-title-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin: 10px 0 8px;
}

.detail-hero-title-row h2 {
  margin: 0;
  color: #223241;
  font-size: 28px;
  line-height: 1.15;
}

.detail-hero-main p {
  margin: 0;
  color: #6f7d8b;
  line-height: 1.6;
}

.detail-hero-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.detail-stat {
  padding: 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.8);
  box-shadow: 0 0 0 1px rgba(230, 220, 204, 0.85) inset;
}

.detail-stat span {
  display: block;
  margin-bottom: 8px;
  color: #85745f;
  font-size: 12px;
}

.detail-stat strong {
  color: #243545;
  font-size: 24px;
  line-height: 1;
}

.action-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
  padding: 16px 18px;
  border: 1px solid #e7dccd;
  border-radius: 18px;
  background: #fff9f1;
}

.action-bar-text {
  display: grid;
  gap: 4px;
  color: #2a3947;
}

.action-bar-text span {
  color: #8d662a;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
}

.action-bar-text strong {
  font-size: 16px;
  font-weight: 700;
}

.action-buttons {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.action-empty {
  color: #7a8795;
  font-size: 13px;
}

.status-tag,
.payment-tag {
  font-weight: 700;
  border-width: 1px;
}

.status-tag--default,
.payment-tag--default {
  --el-tag-bg-color: #f3f6f8;
  --el-tag-border-color: #d7e0e7;
  --el-tag-text-color: #60707f;
}

.status-tag--created {
  --el-tag-bg-color: #eef4ff;
  --el-tag-border-color: #c8d9ff;
  --el-tag-text-color: #2f63d7;
}

.status-tag--waiting-purchase {
  --el-tag-bg-color: #fff8db;
  --el-tag-border-color: #f2d36b;
  --el-tag-text-color: #8a5a00;
}

.status-tag--scheduling {
  --el-tag-bg-color: #fff4e6;
  --el-tag-border-color: #ffd8a8;
  --el-tag-text-color: #c76b12;
}

.status-tag--production {
  --el-tag-bg-color: #f3ecff;
  --el-tag-border-color: #d8c4ff;
  --el-tag-text-color: #6e42c1;
}

.status-tag--ready {
  --el-tag-bg-color: #e9fbf3;
  --el-tag-border-color: #b8efd1;
  --el-tag-text-color: #1d8a57;
}

.status-tag--factory-shipped {
  --el-tag-bg-color: #fff2cc;
  --el-tag-border-color: #f4d88b;
  --el-tag-text-color: #9a6700;
}

.status-tag--domestic-arrived {
  --el-tag-bg-color: #e8f7ff;
  --el-tag-border-color: #b9e6fb;
  --el-tag-text-color: #0f7490;
}

.status-tag--overseas-shipped {
  --el-tag-bg-color: #fceef3;
  --el-tag-border-color: #f6c4d6;
  --el-tag-text-color: #c03f6c;
}

.status-tag--overseas-arrived {
  --el-tag-bg-color: #edf7ea;
  --el-tag-border-color: #c7e6bf;
  --el-tag-text-color: #3b7f2b;
}

.status-tag--finished {
  --el-tag-bg-color: #e6f7ef;
  --el-tag-border-color: #b7e4ca;
  --el-tag-text-color: #157347;
}

.status-tag--void-requested {
  --el-tag-bg-color: #fff7e8;
  --el-tag-border-color: #ffd79b;
  --el-tag-text-color: #a15c00;
}

.status-tag--voided {
  --el-tag-bg-color: #f4f1f8;
  --el-tag-border-color: #d6c8ff;
  --el-tag-text-color: #6840a2;
}

.status-tag--cancelled {
  --el-tag-bg-color: #fdecec;
  --el-tag-border-color: #f3b8b8;
  --el-tag-text-color: #c03a3a;
}

.payment-tag--unpaid {
  --el-tag-bg-color: #fdeeee;
  --el-tag-border-color: #f5c2c2;
  --el-tag-text-color: #c23b3b;
}

.payment-tag--partial {
  --el-tag-bg-color: #fff4db;
  --el-tag-border-color: #ffe0a3;
  --el-tag-text-color: #b9770e;
}

.payment-tag--paid {
  --el-tag-bg-color: #e8f8ee;
  --el-tag-border-color: #bde5cb;
  --el-tag-text-color: #1e8449;
}

.payment-tag--reconciling {
  --el-tag-bg-color: #eaf2ff;
  --el-tag-border-color: #c7d8ff;
  --el-tag-text-color: #355cbe;
}

.payment-tag--reconciled {
  --el-tag-bg-color: #f1ecff;
  --el-tag-border-color: #d6c8ff;
  --el-tag-text-color: #6f42c1;
}

.form-inline-tip {
  margin-bottom: 14px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #fff8ee;
  border: 1px solid #f0dcc0;
  color: #8b6738;
  font-size: 13px;
}

.detail-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.detail-card {
  padding: 20px;
  box-shadow: 0 18px 40px rgba(173, 146, 104, 0.08);
}

.detail-card h3 {
  margin: 6px 0 0;
  font-size: 18px;
  color: #2b3e4e;
}

.detail-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 16px;
}

.detail-card-wide {
  grid-column: 1 / -1;
}

.detail-records-footer {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}

.detail-list {
  display: grid;
  gap: 12px;
}

.detail-list div {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
  padding: 12px 14px;
  border: 1px solid #efe4d5;
  border-radius: 14px;
  background: #fffdfa;
}

.detail-list span {
  color: #7a8795;
  font-size: 13px;
}

.detail-list strong {
  color: #2a3947;
  text-align: right;
  line-height: 1.5;
  word-break: break-word;
}

.detail-inline-field {
  width: 280px;
  justify-self: end;
}

:deep(.detail-inline-field.el-select),
:deep(.detail-inline-field.el-input-number) {
  width: 280px;
}

:deep(.detail-inline-select) {
  display: inline-flex;
  width: 280px;
}

:deep(.detail-inline-field .el-select__wrapper),
:deep(.detail-inline-field .el-input__wrapper) {
  min-height: 44px;
  border-radius: 12px;
  background: #fbfcfd;
  box-shadow: 0 0 0 1px #d8e0e8 inset;
}

:deep(.detail-inline-select .el-select__wrapper) {
  width: 100%;
}

:deep(.detail-inline-field .el-input__inner) {
  text-align: right;
}

:deep(.detail-inline-field-invalid .el-select__wrapper),
:deep(.detail-inline-field-invalid .el-input__wrapper),
:deep(.item-amount-error .el-input__wrapper) {
  background: #fff7f7;
  border-color: #E24B4A;
  box-shadow: 0 0 0 1px #e85b5b inset;
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.erp-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.erp-actions__template {
  color: #8d7f69;
  font-size: 13px;
  line-height: 1.4;
}

.tracking-form {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  width: 100%;
  justify-content: flex-end;
}

.tracking-locked-tip {
  padding: 8px 12px;
  border-radius: 10px;
  background: #f3f5f7;
  border: 1px solid #dde3ea;
  color: #6b7785;
  font-size: 13px;
  line-height: 1.4;
}

.tracking-form :deep(.el-input) {
  max-width: 240px;
}

.tracking-form :deep(.tracking-field-error .el-input__wrapper) {
  box-shadow: 0 0 0 1px #e85b5b inset;
  background: #fff7f7;
}

.tracking-form :deep(.el-select) {
  width: 140px;
}

.tracking-form :deep(.tracking-form__transit) {
  width: 180px;
}

.tracking-card {
  padding-bottom: 28px;
}

.tracking-card-head {
  min-height: 76px;
}

.tracking-card-title h3 {
  white-space: nowrap;
}

.transit-sync-card {
  padding-bottom: 12px;
}

.transit-sync-card :deep(.el-empty) {
  padding: 20px 0 8px;
}

.transit-sync-card :deep(.el-empty__image) {
  width: 96px;
  height: 96px;
}

.transit-sync-card :deep(.el-empty__description) {
  margin-top: 8px;
}

.timeline-summary {
  color: #2a3947;
  line-height: 1.7;
  padding: 10px 14px;
  border-radius: 14px;
  background: #fffdfa;
  border: 1px solid #efe3d3;
}

:deep(.order-dialog .el-dialog__body) {
  padding-top: 12px;
}

@media (max-width: 960px) {
  .detail-hero,
  .detail-hero-stats {
    grid-template-columns: 1fr;
  }

  .toolbar,
  .action-bar {
    flex-direction: column;
    align-items: stretch;
  }

  .toolbar-actions,
  .tracking-form,
  .section-head,
  .action-buttons {
    flex-wrap: wrap;
  }

  .create-entry {
    min-width: 0;
    width: 100%;
  }

  .toolbar-filters,
  .summary-strip {
    grid-template-columns: 1fr;
  }

  .attachment-modules {
    grid-template-columns: 1fr;
  }

.toolbar-filters :deep(.el-input),
.toolbar-filters :deep(.el-date-editor),
.toolbar-filters :deep(.el-select),
.tracking-form :deep(.el-input),
.tracking-form :deep(.el-select) {
    width: 100%;
  }

  .detail-grid {
    grid-template-columns: 1fr;
  }

  .dialog-section {
    padding: 16px;
  }

  .table-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .multi-item-head,
  .section-title--inline,
  .attachment-module-head {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
