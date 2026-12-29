<template>
  <MainLayout>
    <section class="preorder-page">
      <div class="page-toolbar">
        <div class="toolbar-fields">
          <el-input
            v-model.trim="query.keyword"
            clearable
            placeholder="搜索备货单号、供应商或 SKU"
            @keyup.enter="loadList"
          />
          <el-select v-model="query.supplier_name" clearable filterable placeholder="供应商">
            <el-option
              v-for="item in options.suppliers"
              :key="item.id"
              :label="item.config_value"
              :value="item.config_value"
            />
          </el-select>
          <el-select v-model="query.status" clearable placeholder="备货状态">
            <el-option label="进行中" value="ACTIVE" />
            <el-option label="已完成" value="COMPLETED" />
            <el-option label="部分完成并关闭" value="PARTIAL_COMPLETED" />
            <el-option label="已取消" value="CANCELLED" />
          </el-select>
          <el-button :icon="Search" :loading="loading" @click="loadList">查询</el-button>
        </div>
        <el-button v-if="canManagePreorders" type="primary" :icon="Plus" @click="openCreateDialog">新建备货预付单</el-button>
      </div>

      <div class="summary-strip">
        <div><span>备货单</span><strong>{{ list.total }}</strong></div>
        <div><span>本页下定量</span><strong>{{ formatQty(pageTotals.planned) }}</strong></div>
        <div><span>已生产</span><strong>{{ formatQty(pageTotals.produced) }}</strong></div>
        <div><span>已中止</span><strong>{{ formatQty(pageTotals.stopped) }}</strong></div>
        <div><span>已发货</span><strong>{{ formatQty(pageTotals.shipped) }}</strong></div>
        <div><span>实际入仓</span><strong>{{ formatQty(pageTotals.received) }}</strong></div>
      </div>

      <el-table v-loading="loading" :data="list.items" stripe row-key="id" class="clickable-table" @row-click="(row) => openDetail(row.id)">
        <el-table-column prop="preorder_no" label="备货单号" min-width="210" fixed="left" />
        <el-table-column prop="created_by_name" label="下单用户" min-width="110">
          <template #default="{ row }">{{ row.created_by_name || "-" }}</template>
        </el-table-column>
        <el-table-column prop="supplier_name" label="供应商/工厂" min-width="140" />
        <el-table-column prop="country" label="国家/地区" min-width="110">
          <template #default="{ row }">{{ row.country || "-" }}</template>
        </el-table-column>
        <el-table-column label="SKU 明细" min-width="300">
          <template #default="{ row }">
            <div class="sku-stack">
              <div v-for="item in row.items" :key="item.id" class="sku-image-line">
                <el-popover v-if="getSkuImageUrl(item)" placement="right" trigger="hover" :width="320" popper-class="preorder-image-popover">
                  <template #reference><el-image :src="getSkuImageUrl(item)" :alt="item.product_name" fit="cover" class="preorder-product-thumb" /></template>
                  <img :src="getSkuImageUrl(item)" :alt="item.product_name" class="preorder-product-preview" />
                </el-popover>
                <span v-else class="preorder-product-thumb preorder-product-thumb--empty">无图</span>
                <span>{{ item.product_code }} / {{ item.color }} · {{ formatQty(item.planned_qty) }} 件</span>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="生产进度" min-width="170">
          <template #default="{ row }">
            <div class="progress-cell">
              <span>{{ formatQty(sumItems(row, 'produced_qty')) }} / {{ formatQty(effectivePlannedQty(row)) }}</span>
              <el-progress :percentage="productionPercent(row)" :stroke-width="6" :show-text="false" />
            </div>
          </template>
        </el-table-column>
        <el-table-column label="锁定 / 现货 / 已发 / 实入" min-width="230" align="center">
          <template #default="{ row }">
            {{ formatQty(sumItems(row, 'reserved_qty')) }} / {{ formatQty(sumItems(row, 'available_qty')) }} /
            {{ formatQty(sumItems(row, 'shipped_qty')) }} / {{ formatQty(sumItems(row, 'warehouse_received_qty')) }}
          </template>
        </el-table-column>
        <el-table-column v-if="canManagePreorders" label="付款" min-width="135">
          <template #default="{ row }">
            <el-tag :type="paymentTagType(row.payment_status)" effect="light">
              {{ paymentStatusLabel(row.payment_status) }}
            </el-tag>
            <div class="money-note">¥{{ formatMoney(row.total_paid_amount) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="95" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 'COMPLETED' ? 'success' : 'primary'" effect="light">
              {{ preorderStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="预定日期" min-width="115" align="center">
          <template #default="{ row }">{{ formatDate(row.preorder_date) }}</template>
        </el-table-column>
        <el-table-column v-if="!canManagePreorders" label="操作" width="145" align="center" fixed="right">
          <template #default="{ row }">
            <el-button
              link
              type="primary"
              :disabled="sumItems(row, 'available_qty') <= 0"
              @click.stop="requestSpotOrder(row)"
            >
              创建现货订单
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-row">
        <el-pagination
          v-model:current-page="query.page"
          v-model:page-size="query.page_size"
          layout="total, sizes, prev, pager, next"
          :page-sizes="[20, 50, 100]"
          :total="list.total"
          @change="loadList"
        />
      </div>
    </section>

    <el-dialog v-model="createDialog.visible" title="新建工厂备货预付单" width="1200px" top="6vh" class="create-preorder-dialog" destroy-on-close>
      <el-form label-position="top">
        <section class="create-form-section">
          <div class="create-section-bar">
            <div class="create-section-copy">
              <strong>基础信息</strong>
              <span>填写工厂、所属国家与交期信息</span>
            </div>
          </div>
        <div class="form-grid create-basic-grid">
          <el-form-item label="供应商/工厂" required>
            <el-select v-model="createDialog.form.supplier_name" filterable class="full-width">
              <el-option
                v-for="item in options.suppliers"
                :key="item.id"
                :label="item.config_value"
                :value="item.config_value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="国家/地区">
            <el-select v-model="createDialog.form.country" filterable clearable class="full-width" placeholder="可选，不填写则不限国家">
              <el-option
                v-for="item in options.local_countries"
                :key="item.id"
                :label="item.config_value"
                :value="item.config_value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="预定日期" required>
            <el-date-picker v-model="createDialog.form.preorder_date" type="date" value-format="YYYY-MM-DD" class="full-width" />
          </el-form-item>
          <el-form-item label="预计完成日期">
            <el-date-picker v-model="createDialog.form.expected_completion_date" type="date" value-format="YYYY-MM-DD" class="full-width" />
          </el-form-item>
          <el-form-item label="合同总额" class="amount-field">
            <el-input
              v-model.number="createDialog.form.total_amount"
              type="number"
              min="0"
              step="0.01"
              class="full-width"
              @input="markCreateTotalAmountManual"
              @change="markCreateTotalAmountManual"
              @blur="markCreateTotalAmountManual"
            >
              <template #prefix>¥</template>
            </el-input>
            <small class="form-field-help">默认按全部 SKU 的下定数量 × 采购单价自动汇总，也可手动修改。</small>
          </el-form-item>
        </div>
        </section>

        <section class="create-form-section">
        <div class="create-section-bar">
          <div class="create-section-copy">
            <strong>下定 SKU</strong>
            <span>按 SKU 记录下定数量、采购单价和备注</span>
          </div>
          <el-button type="primary" plain :icon="Plus" @click="addCreateItem">添加 SKU</el-button>
        </div>
        <div class="item-editor-head">
          <span>产品名称 / SKU / 颜色</span>
          <span>下定数量</span>
          <span>采购单价</span>
          <span>SKU 备注</span>
          <span></span>
        </div>
        <div v-for="(item, index) in createDialog.form.items" :key="item.key" class="item-editor-row create-sku-row">
          <el-select v-model="item.sku_key" filterable placeholder="产品名称 / SKU / 颜色" @change="applySku(item)">
            <el-option v-for="sku in flatSkuOptions" :key="sku.key" :label="sku.label" :value="sku.key">
              <div class="sku-option">
                <img v-if="getSkuImageUrl(sku)" :src="getSkuImageUrl(sku)" :alt="sku.product_name" />
                <span v-else class="sku-option-empty">无图</span>
                <span>{{ sku.label }}</span>
              </div>
            </el-option>
          </el-select>
          <el-input-number v-model="item.planned_qty" :min="1" :controls="false" placeholder="下定数量" @change="syncCreateTotalAmount" @blur="syncCreateTotalAmount" />
          <el-input-number v-model="item.unit_price" :min="0" :precision="4" :controls="false" placeholder="单价" @change="syncCreateTotalAmount" @blur="syncCreateTotalAmount" />
          <el-input v-model.trim="item.remark" placeholder="SKU 备注" />
          <el-button :icon="Delete" circle title="删除 SKU" :disabled="createDialog.form.items.length === 1" @click="removeCreateItem(index)" />
        </div>
        </section>

        <section class="create-form-section create-remark-section">
        <el-form-item label="备注" class="remark-field">
          <el-input v-model.trim="createDialog.form.remark" type="textarea" :rows="3" placeholder="可填写合同约定、交期或其他补充说明" />
        </el-form-item>
        </section>
      </el-form>
      <template #footer>
        <el-button @click="createDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="createDialog.saving" @click="submitCreate">创建备货单</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editDialog.visible" title="编辑订单信息" width="1040px" top="7vh" class="create-preorder-dialog" destroy-on-close>
      <el-form label-position="top">
        <section class="create-form-section">
          <div class="create-section-bar">
            <div class="create-section-copy">
              <strong>基础信息</strong>
              <span>补充采购资料；已关联申请或子订单后，供应商和国家不可修改</span>
            </div>
          </div>
          <div class="form-grid create-basic-grid">
            <el-form-item label="供应商/工厂" required>
              <el-select v-model="editDialog.form.supplier_name" filterable class="full-width" :disabled="editDialog.identityLocked">
                <el-option v-for="item in options.suppliers" :key="item.id" :label="item.config_value" :value="item.config_value" />
              </el-select>
            </el-form-item>
            <el-form-item label="国家/地区">
              <el-select v-model="editDialog.form.country" filterable clearable class="full-width" :disabled="editDialog.identityLocked">
                <el-option v-for="item in options.local_countries" :key="item.id" :label="item.config_value" :value="item.config_value" />
              </el-select>
            </el-form-item>
            <el-form-item label="预定日期" required>
              <el-date-picker v-model="editDialog.form.preorder_date" type="date" value-format="YYYY-MM-DD" class="full-width" />
            </el-form-item>
            <el-form-item label="预计完成日期">
              <el-date-picker v-model="editDialog.form.expected_completion_date" type="date" value-format="YYYY-MM-DD" class="full-width" />
            </el-form-item>
            <el-form-item label="合同总额" class="amount-field">
              <el-input v-model.number="editDialog.form.total_amount" type="number" min="0" step="0.01" class="full-width"><template #prefix>¥</template></el-input>
              <el-button link type="primary" @click="recalculateEditTotal">按下定量 × 采购单价重算</el-button>
            </el-form-item>
          </div>
        </section>

        <section class="create-form-section">
          <div class="create-section-bar">
            <div class="create-section-copy"><strong>SKU 采购信息</strong><span>商品和数量只读，仅补充采购单价与备注</span></div>
          </div>
          <div class="edit-item-editor-head">
            <span>产品 / SKU / 颜色</span><span>下定数量</span><span>采购单价</span><span>SKU 备注</span>
          </div>
          <div v-for="item in editDialog.form.items" :key="item.id" class="edit-item-editor-row">
            <div class="readonly-sku-field"><strong>{{ item.product_name }}</strong><span>{{ item.product_code }} / {{ item.color }}</span></div>
            <el-input-number :model-value="item.planned_qty" :controls="false" disabled />
            <el-input-number v-model="item.unit_price" :min="0" :precision="4" :controls="false" placeholder="待补充" />
            <el-input v-model.trim="item.remark" placeholder="SKU 备注" />
          </div>
        </section>

        <section class="create-form-section create-remark-section">
          <el-form-item label="整单备注" class="remark-field">
            <el-input v-model.trim="editDialog.form.remark" type="textarea" :rows="3" />
          </el-form-item>
        </section>
      </el-form>
      <template #footer>
        <el-button @click="editDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="editDialog.saving" @click="submitEdit">保存修改</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="detailDrawer.visible" title="工厂备货预付单" size="72%" destroy-on-close>
      <div v-if="detailDrawer.loading" class="drawer-loading"><el-skeleton :rows="12" animated /></div>
      <template v-else-if="detailDrawer.data">
        <div class="detail-header">
          <div>
            <span>{{ detailDrawer.data.supplier_name }}</span>
            <h2>{{ detailDrawer.data.preorder_no }}</h2>
            <p>{{ detailDrawer.data.country || "未设置国家" }} · 预定 {{ formatDate(detailDrawer.data.preorder_date) }} · 预计完成 {{ formatDate(detailDrawer.data.expected_completion_date) }}</p>
          </div>
          <div class="detail-actions">
            <el-button v-if="canManagePreorders" type="danger" plain :icon="Delete" :loading="deleting" @click="removePreorder">删除备货单</el-button>
            <el-button v-if="canManagePreorders" :icon="Edit" @click="openEditDialog">编辑订单信息</el-button>
            <el-button v-if="canManagePreorders" :icon="Wallet" @click="openPaymentDialog">登记付款</el-button>
          </div>
        </div>

        <div v-if="canManagePreorders" class="summary-strip detail-summary">
          <div><span>原合同金额</span><strong>¥{{ formatMoney(detailDrawer.data.total_amount) }}</strong></div>
          <div><span>中止后金额</span><strong>{{ detailDrawer.data.adjusted_total_amount == null ? "待补单价" : `¥${formatMoney(detailDrawer.data.adjusted_total_amount)}` }}</strong></div>
          <div><span>实际入仓金额</span><strong>{{ detailDrawer.data.warehouse_received_amount == null ? "待补单价" : `¥${formatMoney(detailDrawer.data.warehouse_received_amount)}` }}</strong></div>
          <div><span>预付款</span><strong>¥{{ formatMoney(detailDrawer.data.prepaid_amount) }}</strong></div>
          <div><span>累计付款</span><strong>¥{{ formatMoney(detailDrawer.data.total_paid_amount) }}</strong></div>
          <div><span>付款状态</span><strong>{{ paymentStatusLabel(detailDrawer.data.payment_status) }}</strong></div>
        </div>

        <div class="detail-section">
          <div class="section-heading"><div><strong>SKU 生产与发货</strong></div></div>
          <el-table :data="detailDrawer.data.items" stripe class="sku-production-table">
            <el-table-column label="产品" width="240">
              <template #default="{ row }">
                <div class="sku-image-line">
                  <el-popover v-if="getSkuImageUrl(row)" placement="right" trigger="hover" :width="320" popper-class="preorder-image-popover">
                    <template #reference><el-image :src="getSkuImageUrl(row)" :alt="row.product_name" fit="cover" class="preorder-product-thumb" /></template>
                    <img :src="getSkuImageUrl(row)" :alt="row.product_name" class="preorder-product-preview" />
                  </el-popover>
                  <span v-else class="preorder-product-thumb preorder-product-thumb--empty">无图</span>
                  <span>{{ row.product_name }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="product_code" label="SKU" width="210" />
            <el-table-column prop="color" label="颜色" width="72" />
            <el-table-column prop="planned_qty" label="下定量" width="82" align="center" />
            <el-table-column v-if="canManagePreorders" label="采购单价" width="100" align="center">
              <template #default="{ row }">{{ row.unit_price == null ? "待补充" : `¥${formatMoney(row.unit_price)}` }}</template>
            </el-table-column>
            <el-table-column prop="remaining_production_qty" label="待生产" width="82" align="center" />
            <el-table-column prop="stopped_qty" label="已中止" width="82" align="center" />
            <el-table-column prop="reserved_qty" width="116" align="center">
              <template #header>
                <span class="column-help-title">
                  订单锁定
                  <el-tooltip content="用户下单后锁定的数量" placement="top">
                    <span class="column-help-icon" tabindex="0" aria-label="订单锁定说明">?</span>
                  </el-tooltip>
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="available_qty" width="100" align="center">
              <template #header>
                <span class="column-help-title">
                  现货量
                  <el-tooltip content="当前可直接发货的现货数量" placement="top">
                    <span class="column-help-icon" tabindex="0" aria-label="现货量说明">?</span>
                  </el-tooltip>
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="shipped_qty" label="已发货" width="82" align="center" />
            <el-table-column prop="warehouse_received_qty" label="实际入仓" width="92" align="center" />
            <el-table-column v-if="canManagePreorders" label="入仓金额" width="110" align="right">
              <template #default="{ row }">{{ row.warehouse_received_amount == null ? "待补单价" : `¥${formatMoney(row.warehouse_received_amount)}` }}</template>
            </el-table-column>
            <el-table-column v-if="canManagePreorders" label="操作" width="310">
              <template #default="{ row }">
                <el-button link type="primary" :disabled="detailDrawer.data.status !== 'ACTIVE' || row.planned_qty - row.stopped_qty - row.reserved_qty - row.shipped_qty <= 0" @click="openReleaseDialog(row)">修改现货量</el-button>
                <el-button link type="danger" :disabled="detailDrawer.data.status !== 'ACTIVE' || row.stoppable_qty <= 0" @click="openStopDialog(row)">中止待生产</el-button>
                <el-button link type="primary" :disabled="row.available_qty <= 0" @click="openShipmentDialog(row)">创建现货订单</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <el-tabs v-if="canManagePreorders" class="records-tabs">
          <el-tab-pane :label="`子订单 ${detailDrawer.data.child_orders?.length || 0}`">
            <el-table :data="detailDrawer.data.child_orders" size="small" empty-text="暂无已引用子订单">
              <el-table-column label="创建时间" width="170"><template #default="{ row }">{{ formatDateTime(row.created_at) }}</template></el-table-column>
              <el-table-column prop="order_no" label="子订单号" min-width="180" />
              <el-table-column prop="submit_user_name" label="下单人" width="110" />
              <el-table-column label="SKU" min-width="190">
                <template #default="{ row }">
                  <div class="sku-stack">
                    <div v-for="item in row.items" :key="item.id" class="sku-image-line">
                      <el-popover v-if="getSkuImageUrl(item)" placement="right" trigger="hover" :width="320" popper-class="preorder-image-popover">
                        <template #reference><el-image :src="getSkuImageUrl(item)" :alt="item.product_name" fit="cover" class="preorder-product-thumb" /></template>
                        <img :src="getSkuImageUrl(item)" :alt="item.product_name" class="preorder-product-preview" />
                      </el-popover>
                      <span v-else class="preorder-product-thumb preorder-product-thumb--empty">无图</span>
                      <span>{{ item.product_code }} / {{ item.color }} · {{ item.quantity }} 件</span>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="total_quantity" label="订单数量" width="100" />
              <el-table-column prop="allocated_qty" label="备货锁定" width="100" />
              <el-table-column prop="shipped_qty" label="已发" width="80" />
              <el-table-column prop="warehouse_received_qty" label="实际入仓" width="100" />
              <el-table-column prop="remaining_qty" label="待发" width="80" />
              <el-table-column label="付款" width="110"><template #default="{ row }">{{ paymentStatusLabel(row.payment_status) }}</template></el-table-column>
              <el-table-column label="订单状态" width="130">
                <template #default="{ row }">{{ orderStatusLabel(row.current_status) }}</template>
              </el-table-column>
              <el-table-column label="操作" width="90" fixed="right">
                <template #default="{ row }"><el-button link type="primary" @click="openChildOrder(row)">查看订单</el-button></template>
              </el-table-column>
            </el-table>
          </el-tab-pane>
          <el-tab-pane label="订单锁定">
            <el-table :data="detailDrawer.data.allocations" size="small" empty-text="暂无订单锁定">
              <el-table-column prop="order_no" label="业务订单" min-width="170" />
              <el-table-column prop="product_code" label="SKU" min-width="130" />
              <el-table-column prop="color" label="颜色" width="100" />
              <el-table-column prop="allocated_qty" label="锁定数量" width="100" />
              <el-table-column prop="shipped_qty" label="已发" width="90" />
              <el-table-column label="实际入仓" width="100">
                <template #default="{ row }">{{ row.warehouse_received_qty == null ? "待确认" : row.warehouse_received_qty }}</template>
              </el-table-column>
              <el-table-column prop="remaining_qty" label="待发" width="90" />
              <el-table-column label="状态" width="120">
                <template #default="{ row }">{{ allocationStatusLabel(row.status) }}</template>
              </el-table-column>
              <el-table-column prop="warehouse_region" label="目的仓" min-width="150" />
            </el-table>
          </el-tab-pane>
          <el-tab-pane label="生产记录">
            <el-table :data="detailDrawer.data.productions" size="small" empty-text="暂无生产记录">
              <el-table-column label="SKU" min-width="150">
                <template #default="{ row }">{{ itemLabel(row.preorder_item_id) }}</template>
              </el-table-column>
              <el-table-column prop="quantity" label="完成数量" width="100" />
              <el-table-column label="完成时间" width="180"><template #default="{ row }">{{ formatDateTime(row.completed_at) }}</template></el-table-column>
              <el-table-column prop="operator_name" label="登记人" width="110" />
              <el-table-column prop="remark" label="备注" min-width="180" />
            </el-table>
          </el-tab-pane>
          <el-tab-pane :label="`中止记录 ${detailDrawer.data.stops?.length || 0}`">
            <el-table :data="detailDrawer.data.stops" size="small" empty-text="暂无中止记录">
              <el-table-column label="SKU" min-width="150"><template #default="{ row }">{{ itemLabel(row.preorder_item_id) }}</template></el-table-column>
              <el-table-column prop="quantity" label="中止数量" width="100" />
              <el-table-column prop="reason" label="中止原因" min-width="140" />
              <el-table-column prop="operator_name" label="操作人" width="110" />
              <el-table-column label="操作时间" width="180"><template #default="{ row }">{{ formatDateTime(row.created_at) }}</template></el-table-column>
              <el-table-column prop="remark" label="备注" min-width="180" />
            </el-table>
          </el-tab-pane>
          <el-tab-pane label="发货批次">
            <el-table :data="detailDrawer.data.shipments" size="small" empty-text="暂无发货记录">
              <el-table-column prop="shipment_no" label="发货批次" min-width="190" />
              <el-table-column label="类型" width="110"><template #default="{ row }">{{ row.shipment_type === 'ORDER' ? '订单发货' : '备货直发' }}</template></el-table-column>
              <el-table-column label="数量" width="90"><template #default="{ row }">{{ sumShipment(row) }}</template></el-table-column>
              <el-table-column prop="warehouse_region" label="目的仓" min-width="150" />
              <el-table-column prop="tracking_no" label="物流单号" min-width="160" />
              <el-table-column label="发货时间" width="180"><template #default="{ row }">{{ formatDateTime(row.shipped_at) }}</template></el-table-column>
            </el-table>
          </el-tab-pane>
          <el-tab-pane label="付款记录">
            <el-table :data="detailDrawer.data.payments" size="small" empty-text="暂无付款记录">
              <el-table-column label="类型" width="110"><template #default="{ row }">{{ paymentTypeLabel(row.payment_type) }}</template></el-table-column>
              <el-table-column label="金额" width="130"><template #default="{ row }">¥{{ formatMoney(row.amount) }}</template></el-table-column>
              <el-table-column label="付款时间" width="180"><template #default="{ row }">{{ formatDateTime(row.paid_at) }}</template></el-table-column>
              <el-table-column prop="payment_method" label="方式" width="120" />
              <el-table-column prop="reference_no" label="流水号" min-width="150" />
              <el-table-column prop="remark" label="备注" min-width="180" />
            </el-table>
          </el-tab-pane>
        </el-tabs>
      </template>
    </el-drawer>

    <el-dialog v-model="releaseDialog.visible" title="修改现货量" width="500px">
      <el-form label-position="top">
        <el-form-item label="SKU"><el-input :model-value="releaseDialog.itemLabel" disabled /></el-form-item>
        <el-form-item label="下定量"><el-input :model-value="formatQty(releaseDialog.planned_qty)" disabled /></el-form-item>
        <el-form-item label="订单锁定"><el-input :model-value="formatQty(releaseDialog.reserved_qty)" disabled /></el-form-item>
        <el-form-item label="已发货"><el-input :model-value="formatQty(releaseDialog.shipped_qty)" disabled /></el-form-item>
        <el-form-item label="当前现货量" required>
          <el-input-number v-model="releaseDialog.available_qty" :min="0" :max="releaseDialog.max_available_qty" class="full-width" />
        </el-form-item>
        <el-form-item label="更新后已生产"><el-input :model-value="formatQty(releaseDialog.reserved_qty + releaseDialog.shipped_qty + Number(releaseDialog.available_qty || 0))" disabled /></el-form-item>
        <div class="form-tip">现货量最多可填写 {{ formatQty(releaseDialog.max_available_qty) }} 件（下定量扣除已中止、订单锁定和已发货）</div>
        <el-form-item label="备注"><el-input v-model.trim="releaseDialog.remark" type="textarea" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="releaseDialog.visible = false">取消</el-button><el-button type="primary" :loading="releaseDialog.saving" @click="submitRelease">保存现货量</el-button></template>
    </el-dialog>

    <el-dialog v-model="stopDialog.visible" title="中止待生产" width="520px">
      <el-form label-position="top">
        <el-form-item label="SKU"><el-input :model-value="stopDialog.itemLabel" disabled /></el-form-item>
        <div class="form-grid">
          <el-form-item label="下定量"><el-input :model-value="formatQty(stopDialog.planned_qty)" disabled /></el-form-item>
          <el-form-item label="已生产"><el-input :model-value="formatQty(stopDialog.produced_qty)" disabled /></el-form-item>
          <el-form-item label="订单锁定"><el-input :model-value="formatQty(stopDialog.reserved_qty)" disabled /></el-form-item>
          <el-form-item label="现货量"><el-input :model-value="formatQty(stopDialog.available_qty)" disabled /></el-form-item>
        </div>
        <el-form-item label="中止数量" required><el-input-number v-model="stopDialog.quantity" :min="1" :max="stopDialog.max" class="full-width" /></el-form-item>
        <div class="form-tip">本次最多可中止 {{ formatQty(stopDialog.max) }} 件；已生产、锁单、现货和已发货数量均不会受影响。</div>
        <el-form-item label="中止原因" required>
          <el-select v-model="stopDialog.reason" class="full-width">
            <el-option label="客户取消剩余数量" value="客户取消剩余数量" />
            <el-option label="采购数量调整" value="采购数量调整" />
            <el-option label="工厂无法继续生产" value="工厂无法继续生产" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注"><el-input v-model.trim="stopDialog.remark" type="textarea" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="stopDialog.visible = false">取消</el-button><el-button type="danger" :loading="stopDialog.saving" @click="submitStop">确认中止</el-button></template>
    </el-dialog>

    <el-dialog v-model="paymentDialog.visible" title="登记备货付款" width="520px">
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="付款类型" required>
            <el-select v-model="paymentDialog.payment_type" class="full-width"><el-option label="预付款" value="PREPAYMENT" /><el-option label="尾款" value="BALANCE" /><el-option label="退款" value="REFUND" /></el-select>
          </el-form-item>
          <el-form-item label="金额" required><el-input-number v-model="paymentDialog.amount" :min="0.01" :precision="2" class="full-width" /></el-form-item>
          <el-form-item label="付款时间" required><el-date-picker v-model="paymentDialog.paid_at" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" class="full-width" /></el-form-item>
          <el-form-item label="付款方式"><el-input v-model.trim="paymentDialog.payment_method" /></el-form-item>
        </div>
        <el-form-item label="付款流水号"><el-input v-model.trim="paymentDialog.reference_no" /></el-form-item>
        <el-form-item label="备注"><el-input v-model.trim="paymentDialog.remark" type="textarea" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="paymentDialog.visible = false">取消</el-button><el-button type="primary" :loading="paymentDialog.saving" @click="submitPayment">保存付款记录</el-button></template>
    </el-dialog>

    <el-dialog v-model="shipmentDialog.visible" title="创建现货订单" width="640px">
      <el-form label-position="top">
        <el-form-item label="SKU"><el-input :model-value="shipmentDialog.itemLabel" disabled /></el-form-item>
        <div class="form-grid">
          <el-form-item label="本次发货数量" required><el-input-number v-model="shipmentDialog.quantity" :min="1" :max="shipmentDialog.max" class="full-width" /></el-form-item>
          <el-form-item label="发货时间" required><el-date-picker v-model="shipmentDialog.shipped_at" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" class="full-width" /></el-form-item>
          <el-form-item label="国家 / 仓区" required class="form-grid-full">
            <el-cascader
              v-model="shipmentDialog.warehouse_path"
              :options="countryWarehouseOptions"
              :props="countryWarehouseProps"
              clearable
              filterable
              class="full-width"
              placeholder="请选择国家、ERP 仓库地区、仓库地址"
              @change="handleShipmentWarehouseChange"
            />
          </el-form-item>
          <el-form-item label="国内运费">
            <el-input-number v-model="shipmentDialog.domestic_sea_fee" :min="0" :precision="2" :controls="false" placeholder="请输入国内运费" class="full-width" />
          </el-form-item>
        </div>
        <el-form-item label="备注"><el-input v-model.trim="shipmentDialog.remark" type="textarea" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="shipmentDialog.visible = false">取消</el-button><el-button type="primary" :loading="shipmentDialog.saving" @click="submitShipment">创建并发货</el-button></template>
    </el-dialog>
  </MainLayout>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { Delete, Edit, Plus, Search, Wallet } from "@element-plus/icons-vue";

import MainLayout from "../layouts/MainLayout.vue";
import { getOrderFormOptions } from "../api/config";
import { buildSkuKey, getPublicFileUrl, parseWarehouseAddresses } from "../utils/common";
import { hasAnyRole } from "../utils/auth";
import {
  addFactoryPreorderPayment,
  addFactoryPreorderShipment,
  createFactoryPreorder,
  deleteFactoryPreorder,
  getFactoryPreorder,
  getFactoryPreorders,
  releaseFactoryPreorderItem,
  stopFactoryPreorderItem,
  updateFactoryPreorder
} from "../api/factoryPreorder";

const nowValue = () => new Date().toISOString().slice(0, 19);
const router = useRouter();
const todayValue = () => new Date().toISOString().slice(0, 10);
const newItem = () => ({ key: `${Date.now()}-${Math.random()}`, sku_key: "", product_name: "", product_code: "", goods_name: "", color: "", planned_qty: 1, unit_price: null, remark: "" });

const loading = ref(false);
const deleting = ref(false);
const canManagePreorders = hasAnyRole(["admin", "purchaser"]);
const query = reactive({ page: 1, page_size: 20, keyword: "", supplier_name: "", status: "" });
const list = reactive({ total: 0, items: [] });
const options = reactive({ suppliers: [], product_tree: [], warehouse_regions: [], local_countries: [] });
const createDialog = reactive({ visible: false, saving: false, totalAmountManuallyEdited: false, form: {} });
const editDialog = reactive({ visible: false, saving: false, identityLocked: false, form: { items: [] } });
const detailDrawer = reactive({ visible: false, loading: false, data: null });
const releaseDialog = reactive({ visible: false, saving: false, preorder_item_id: null, itemLabel: "", planned_qty: 0, reserved_qty: 0, shipped_qty: 0, max_available_qty: 0, available_qty: 0, remark: "" });
const stopDialog = reactive({ visible: false, saving: false, preorder_item_id: null, itemLabel: "", planned_qty: 0, produced_qty: 0, reserved_qty: 0, available_qty: 0, max: 0, quantity: 1, reason: "客户取消剩余数量", remark: "" });
const paymentDialog = reactive({ visible: false, saving: false, payment_type: "PREPAYMENT", amount: null, paid_at: "", payment_method: "", reference_no: "", remark: "" });
const shipmentDialog = reactive({ visible: false, saving: false, preorder_item_id: null, itemLabel: "", quantity: 1, max: 1, warehouse_path: [], country: "", warehouse_region: "", warehouse_address: "", domestic_sea_fee: null, shipped_at: "", remark: "" });

const flatSkuOptions = computed(() => (options.product_tree || []).flatMap((product) => (product.sku_items || []).map((sku) => ({ key: `${sku.product_code}@@${sku.color}`, label: `${product.product_name} / ${sku.product_code} / ${sku.color}`, product_name: product.product_name, product_code: sku.product_code, goods_name: sku.goods_name || product.product_name, color: sku.color }))));
const productImageBySku = computed(() => new Map((options.product_tree || []).flatMap((product) => (product.sku_items || []).filter((sku) => sku.image_url).map((sku) => [buildSkuKey(sku.product_code, sku.color), sku.image_url]))));
const pageTotals = computed(() => list.items.reduce((total, preorder) => { preorder.items.forEach((item) => { total.planned += Number(item.planned_qty || 0); total.produced += Number(item.produced_qty || 0); total.stopped += Number(item.stopped_qty || 0); total.shipped += Number(item.shipped_qty || 0); total.received += Number(item.warehouse_received_qty || 0); }); return total; }, { planned: 0, produced: 0, stopped: 0, shipped: 0, received: 0 }));
const countryWarehouseOptions = computed(() => {
  const preorderCountry = String(detailDrawer.data?.country || "").trim();
  return (options.local_countries || [])
    .filter((country) => !preorderCountry || String(country.config_value || "").trim() === preorderCountry)
    .map((country) => ({
      value: country.config_value,
      label: country.config_value,
      children: (options.warehouse_regions || [])
        .filter((region) => String(region.country_value || "").trim() === String(country.config_value || "").trim())
        .map((region) => ({
          value: region.config_value,
          label: region.config_value,
          children: parseWarehouseAddresses(region.warehouse_address).map((address) => ({ value: address, label: address }))
        }))
        .filter((region) => region.children.length)
    }))
    .filter((country) => country.children.length);
});
const countryWarehouseProps = { checkStrictly: false, emitPath: true, expandTrigger: "click" };

function calculateCreateItemsTotal() {
  const total = (createDialog.form.items || []).reduce(
    (sum, item) => sum + Number(item.planned_qty || 0) * Number(item.unit_price || 0),
    0
  );
  return Math.round((total + Number.EPSILON) * 100) / 100;
}
function syncCreateTotalAmount() {
  if (!createDialog.totalAmountManuallyEdited) {
    createDialog.form.total_amount = calculateCreateItemsTotal();
  }
}
function markCreateTotalAmountManual(value) {
  const rawValue = value?.target?.value ?? value;
  const numericValue = Number(rawValue);
  if (rawValue !== "" && Number.isFinite(numericValue)) {
    createDialog.form.total_amount = Math.round((numericValue + Number.EPSILON) * 100) / 100;
  }
  createDialog.totalAmountManuallyEdited = true;
}
function resetCreateForm() {
  createDialog.totalAmountManuallyEdited = false;
  createDialog.form = { supplier_name: "", country: "", preorder_date: todayValue(), expected_completion_date: "", total_amount: 0, remark: "", items: [newItem()] };
}
function formatQty(value) { return Number(value || 0).toLocaleString("zh-CN"); }
function formatMoney(value) { return Number(value || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
function formatDate(value) { return value ? String(value).slice(0, 10) : "-"; }
function formatDateTime(value) { return value ? String(value).replace("T", " ").slice(0, 19) : "-"; }
function sumItems(row, field) { return (row.items || []).reduce((sum, item) => sum + Number(item[field] || 0), 0); }
function effectivePlannedQty(row) { return Math.max(0, sumItems(row, "planned_qty") - sumItems(row, "stopped_qty")); }
function productionPercent(row) { const planned = effectivePlannedQty(row); return planned ? Math.min(100, Math.round(sumItems(row, "produced_qty") / planned * 100)) : 100; }
function sumShipment(row) { return (row.items || []).reduce((sum, item) => sum + Number(item.quantity || 0), 0); }
function preorderStatusLabel(value) { return { ACTIVE: "进行中", COMPLETED: "已完成", PARTIAL_COMPLETED: "部分完成并关闭", CANCELLED: "已取消" }[value] || value; }
function paymentStatusLabel(value) { return { UNPAID: "未付款", PARTIAL_PAID: "部分付款", PAID: "已付清" }[value] || value; }
function paymentTagType(value) { return value === "PAID" ? "success" : value === "PARTIAL_PAID" ? "warning" : "info"; }
function paymentTypeLabel(value) { return { PREPAYMENT: "预付款", BALANCE: "尾款", REFUND: "退款" }[value] || value; }
function allocationStatusLabel(value) { return { RESERVED: "待发货", PARTIAL_SHIPPED: "部分发货", SHIPPED: "已发货", RELEASED: "锁定已取消" }[value] || value; }
function getSkuImageUrl(item) { const skuImage = productImageBySku.value.get(buildSkuKey(item.product_code, item.color)); if (skuImage) return getPublicFileUrl(skuImage); const product = (options.product_tree || []).find((row) => row.product_name === item.product_name); return product?.image_url ? getPublicFileUrl(product.image_url) : ""; }
function orderStatusLabel(value) { return { CREATED: "已下单", SCHEDULING: "排厂中", IN_PRODUCTION: "生产中", WAIT_FACTORY_SHIPMENT: "待工厂发货", FACTORY_SHIPPED: "工厂已发货", ARRIVED_DOMESTIC_WAREHOUSE: "已到国内仓", OVERSEAS_SHIPPED: "海外已发货", OVERSEAS_ARRIVED: "海外已到仓", OVERSEAS_WAREHOUSE_CONFIRMED: "海外仓入仓已确认", DOMESTIC_FINISHED: "已完成", READY_STOCK_DIRECT: "现货直发", VOID_REQUESTED: "申请作废", VOIDED: "已作废", CANCELLED: "已取消" }[value] || value; }
function itemLabel(id) { const item = detailDrawer.data?.items?.find((row) => row.id === id); return item ? `${item.product_code} / ${item.color}` : "-"; }
function openChildOrder(row) { router.push({ path: "/orders", query: { order_no: row.order_no } }); }
function requestSpotOrder(row) { router.push({ path: "/orders", query: { factory_preorder_request_id: row.id } }); }

async function loadList() { loading.value = true; try { const response = await getFactoryPreorders({ ...query, keyword: query.keyword || undefined, supplier_name: query.supplier_name || undefined, status: query.status || undefined }); list.total = response.total || 0; list.items = response.items || []; } finally { loading.value = false; } }
async function refreshDetail() { if (!detailDrawer.data?.id) return; detailDrawer.data = await getFactoryPreorder(detailDrawer.data.id); await loadList(); }
async function openDetail(id) { detailDrawer.visible = true; detailDrawer.loading = true; try { detailDrawer.data = await getFactoryPreorder(id); } finally { detailDrawer.loading = false; } }
function preorderDeleteBlockReason(preorder) {
  if (!preorder) return "未加载备货单信息";
  if (preorder.identity_fields_locked || (preorder.child_orders || []).length || (preorder.allocations || []).length) return "已绑定申请订单、子订单或库存分配，不能删除";
  if (preorder.status !== "ACTIVE" || Number(preorder.auto_paid || 0) !== 0) return "备货单状态已发生变化，不能删除";
  if ((preorder.productions || []).length || (preorder.payments || []).length || (preorder.shipments || []).length) return "已有生产、付款或发货记录，不能删除";
  if ((preorder.stops || []).length || (preorder.items || []).some((item) => ["produced_qty", "stopped_qty", "reserved_qty", "available_qty", "shipped_qty"].some((field) => Number(item[field] || 0) !== 0))) return "现货量、库存数量或待生产数量已经修改，不能删除";
  return "";
}
async function removePreorder() {
  const preorder = detailDrawer.data;
  const blockReason = preorderDeleteBlockReason(preorder);
  if (blockReason) { ElMessage.warning(blockReason); return; }
  try {
    await ElMessageBox.confirm(`确定删除备货单 ${preorder.preorder_no}？删除后无法恢复。`, "删除备货单", { type: "warning", confirmButtonText: "确认删除", cancelButtonText: "取消" });
  } catch {
    return;
  }
  deleting.value = true;
  try {
    await deleteFactoryPreorder(preorder.id);
    ElMessage.success("备货预付单已删除");
    detailDrawer.visible = false;
    detailDrawer.data = null;
    await loadList();
  } finally {
    deleting.value = false;
  }
}
function openCreateDialog() { resetCreateForm(); createDialog.visible = true; }
function addCreateItem() { createDialog.form.items.push(newItem()); syncCreateTotalAmount(); }
function removeCreateItem(index) { createDialog.form.items.splice(index, 1); syncCreateTotalAmount(); }
function applySku(item) { const sku = flatSkuOptions.value.find((row) => row.key === item.sku_key); if (!sku) return; Object.assign(item, { product_name: sku.product_name, product_code: sku.product_code, goods_name: sku.goods_name, color: sku.color }); }
async function submitCreate() { const form = createDialog.form; if (!form.supplier_name || !form.preorder_date || form.items.some((item) => !item.product_code || Number(item.planned_qty) < 1)) { ElMessage.warning("请填写供应商、预定日期和完整 SKU 数量"); return; } createDialog.saving = true; try { await createFactoryPreorder({ supplier_name: form.supplier_name, country: form.country || null, preorder_date: form.preorder_date, expected_completion_date: form.expected_completion_date || null, currency: "CNY", total_amount: form.total_amount, remark: form.remark || null, items: form.items.map(({ product_name, product_code, goods_name, color, planned_qty, unit_price, remark }) => ({ product_name, product_code, goods_name, color, planned_qty, unit_price, remark: remark || null })) }); ElMessage.success("备货预付单已创建"); createDialog.visible = false; await loadList(); } finally { createDialog.saving = false; } }

function openEditDialog() {
  const preorder = detailDrawer.data;
  if (!preorder) return;
  editDialog.identityLocked = Boolean(preorder.identity_fields_locked);
  editDialog.form = {
    supplier_name: preorder.supplier_name,
    country: preorder.country || "",
    preorder_date: formatDate(preorder.preorder_date),
    expected_completion_date: preorder.expected_completion_date ? formatDate(preorder.expected_completion_date) : "",
    total_amount: preorder.total_amount,
    remark: preorder.remark || "",
    items: (preorder.items || []).map((item) => ({
      id: item.id,
      product_name: item.product_name,
      product_code: item.product_code,
      color: item.color,
      planned_qty: item.planned_qty,
      unit_price: item.unit_price,
      remark: item.remark || ""
    }))
  };
  editDialog.visible = true;
}
function recalculateEditTotal() {
  const total = editDialog.form.items.reduce(
    (sum, item) => sum + Number(item.planned_qty || 0) * Number(item.unit_price || 0),
    0
  );
  editDialog.form.total_amount = Math.round((total + Number.EPSILON) * 100) / 100;
}
async function submitEdit() {
  const form = editDialog.form;
  if (!form.supplier_name || !form.preorder_date) {
    ElMessage.warning("请填写供应商和预定日期");
    return;
  }
  editDialog.saving = true;
  try {
    await updateFactoryPreorder(detailDrawer.data.id, {
      supplier_name: form.supplier_name,
      country: form.country || null,
      preorder_date: form.preorder_date,
      expected_completion_date: form.expected_completion_date || null,
      total_amount: form.total_amount == null || form.total_amount === "" ? null : Number(form.total_amount),
      remark: form.remark || null,
      items: form.items.map((item) => ({ id: item.id, unit_price: item.unit_price, remark: item.remark || null }))
    });
    ElMessage.success("订单信息已更新");
    editDialog.visible = false;
    await refreshDetail();
  } finally {
    editDialog.saving = false;
  }
}

function openReleaseDialog(item) { const plannedQty = Number(item.planned_qty || 0); const stoppedQty = Number(item.stopped_qty || 0); const reservedQty = Number(item.reserved_qty || 0); const shippedQty = Number(item.shipped_qty || 0); Object.assign(releaseDialog, { visible: true, saving: false, preorder_item_id: item.id, itemLabel: `${item.product_code} / ${item.color}`, planned_qty: plannedQty, reserved_qty: reservedQty, shipped_qty: shippedQty, max_available_qty: Math.max(0, plannedQty - stoppedQty - reservedQty - shippedQty), available_qty: Number(item.available_qty || 0), remark: "" }); }
async function submitRelease() { if (releaseDialog.available_qty == null || releaseDialog.available_qty < 0 || releaseDialog.available_qty > releaseDialog.max_available_qty) { ElMessage.warning(`现货量必须在 0 到 ${releaseDialog.max_available_qty} 之间`); return; } releaseDialog.saving = true; try { const updated = await releaseFactoryPreorderItem(detailDrawer.data.id, releaseDialog.preorder_item_id, { available_qty: releaseDialog.available_qty, remark: releaseDialog.remark || null }); ElMessage.success("现货量已更新"); releaseDialog.visible = false; if (detailDrawer.data?.id === updated.id) detailDrawer.data = updated; await loadList(); } finally { releaseDialog.saving = false; } }

function openStopDialog(item) { const max = Number(item.stoppable_qty || 0); Object.assign(stopDialog, { visible: true, saving: false, preorder_item_id: item.id, itemLabel: `${item.product_code} / ${item.color}`, planned_qty: Number(item.planned_qty || 0), produced_qty: Number(item.produced_qty || 0), reserved_qty: Number(item.reserved_qty || 0), available_qty: Number(item.available_qty || 0), max, quantity: max, reason: "客户取消剩余数量", remark: "" }); }
async function submitStop() { if (!stopDialog.reason || stopDialog.quantity < 1 || stopDialog.quantity > stopDialog.max) { ElMessage.warning(`中止数量必须在 1 到 ${stopDialog.max} 之间，并选择中止原因`); return; } stopDialog.saving = true; try { const updated = await stopFactoryPreorderItem(detailDrawer.data.id, stopDialog.preorder_item_id, { quantity: stopDialog.quantity, reason: stopDialog.reason, remark: stopDialog.remark || null }); ElMessage.success("待生产数量已中止"); stopDialog.visible = false; if (detailDrawer.data?.id === updated.id) detailDrawer.data = updated; await loadList(); } finally { stopDialog.saving = false; } }

function openPaymentDialog() { Object.assign(paymentDialog, { visible: true, saving: false, payment_type: "PREPAYMENT", amount: null, paid_at: nowValue(), payment_method: "", reference_no: "", remark: "" }); }
async function submitPayment() { if (!paymentDialog.amount) { ElMessage.warning("请输入付款金额"); return; } paymentDialog.saving = true; try { await addFactoryPreorderPayment(detailDrawer.data.id, { payment_type: paymentDialog.payment_type, amount: paymentDialog.amount, paid_at: paymentDialog.paid_at, payment_method: paymentDialog.payment_method || null, reference_no: paymentDialog.reference_no || null, remark: paymentDialog.remark || null }); ElMessage.success("付款记录已保存"); paymentDialog.visible = false; await refreshDetail(); } finally { paymentDialog.saving = false; } }

function openShipmentDialog(item) { Object.assign(shipmentDialog, { visible: true, saving: false, preorder_item_id: item.id, itemLabel: `${item.product_code} / ${item.color}`, quantity: 1, max: item.available_qty, warehouse_path: [], country: "", warehouse_region: "", warehouse_address: "", domestic_sea_fee: null, shipped_at: nowValue(), remark: "" }); }
function handleShipmentWarehouseChange(value) { const path = Array.isArray(value) ? value.map((item) => String(item || "").trim()).filter(Boolean) : []; shipmentDialog.warehouse_path = path; shipmentDialog.country = path[0] || ""; shipmentDialog.warehouse_region = path[1] || ""; shipmentDialog.warehouse_address = path[2] || ""; }
async function submitShipment() { if (!shipmentDialog.country || !shipmentDialog.warehouse_region || !shipmentDialog.warehouse_address || !shipmentDialog.quantity) { ElMessage.warning("请选择国家、ERP 仓库地区和仓库地址，并填写数量"); return; } shipmentDialog.saving = true; try { await addFactoryPreorderShipment(detailDrawer.data.id, { order_id: null, country: shipmentDialog.country, warehouse_region: shipmentDialog.warehouse_region, warehouse_address: shipmentDialog.warehouse_address, domestic_sea_fee: shipmentDialog.domestic_sea_fee, shipped_at: shipmentDialog.shipped_at, remark: shipmentDialog.remark || null, items: [{ preorder_item_id: shipmentDialog.preorder_item_id, allocation_id: null, quantity: shipmentDialog.quantity }] }); ElMessage.success("现货订单已创建并登记发货"); shipmentDialog.visible = false; await refreshDetail(); } finally { shipmentDialog.saving = false; } }

onMounted(async () => { resetCreateForm(); const response = await getOrderFormOptions({ include_shipping: false }); options.suppliers = response.suppliers || []; options.product_tree = response.product_tree || []; options.warehouse_regions = response.warehouse_regions || []; options.local_countries = response.local_countries || []; await loadList(); });
</script>

<style scoped>
.preorder-page { display: flex; flex-direction: column; gap: 16px; }
.page-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 14px 16px; background: #fff; border: 1px solid #dce5ef; border-radius: 8px; }
.toolbar-fields { display: grid; grid-template-columns: minmax(260px, 1fr) 180px 150px auto; gap: 10px; flex: 1; }
.summary-strip { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); background: #fff; border: 1px solid #dce5ef; border-radius: 8px; overflow: hidden; }
.summary-strip > div { min-height: 74px; padding: 14px 18px; border-right: 1px solid #e6edf5; }
.summary-strip > div:last-child { border-right: 0; }
.summary-strip span, .section-heading span, .detail-header p { display: block; color: #6b7788; font-size: 13px; }
.summary-strip strong { display: block; margin-top: 6px; color: #172438; font-size: 21px; }
.sku-stack { display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
.sku-image-line { display: flex; align-items: center; gap: 8px; min-width: 0; }
.preorder-product-thumb { width: 38px; height: 38px; flex: 0 0 38px; overflow: hidden; border: 1px solid #eadfce; border-radius: 10px; background: #fffaf3; }
.preorder-product-thumb--empty { display: flex; align-items: center; justify-content: center; color: #9aa6b2; font-size: 10px; }
.preorder-product-preview { display: block; width: 100%; max-height: 320px; object-fit: contain; border-radius: 14px; background: #fffaf3; }
:deep(.preorder-image-popover.el-popover) { padding: 10px; border: 1px solid #eadfce; border-radius: 16px; box-shadow: 0 20px 40px rgba(77, 56, 21, 0.18); }
:deep(.clickable-table .el-table__row) { cursor: pointer; }
.progress-cell { display: grid; gap: 7px; }
.money-note { margin-top: 5px; color: #536276; font-size: 12px; }
.pagination-row { display: flex; justify-content: flex-end; padding: 8px 0 0; }
.form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 16px; }
.form-grid-full { grid-column: 1 / -1; }
.form-grid-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.create-basic-grid { grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0 14px; }
.full-width { width: 100%; }
.form-field-help { display: block; width: 100%; margin-top: 5px; color: #7a8796; font-size: 11px; line-height: 1.4; }
.section-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin: 4px 0 12px; }
.section-heading strong { display: block; color: #172438; font-size: 16px; }
.section-heading span { margin-top: 3px; }
.item-editor-row { display: grid; grid-template-columns: minmax(260px, 2fr) 120px 120px minmax(160px, 1fr) 40px; gap: 10px; margin-bottom: 10px; }
.item-editor-head { display: grid; grid-template-columns: minmax(260px, 2fr) 120px 120px minmax(160px, 1fr) 40px; gap: 10px; margin-bottom: 6px; color: #68778a; font-size: 12px; }
.edit-item-editor-row, .edit-item-editor-head { display: grid; grid-template-columns: minmax(280px, 2fr) 120px 140px minmax(180px, 1fr); gap: 10px; align-items: center; margin-bottom: 10px; }
.edit-item-editor-head { margin-bottom: 6px; color: #68778a; font-size: 12px; }
.readonly-sku-field { display: flex; min-height: 32px; flex-direction: column; justify-content: center; padding: 4px 10px; border: 1px solid #e1e7ef; border-radius: 4px; background: #f5f7fa; }
.readonly-sku-field strong { color: #253348; font-size: 13px; }
.readonly-sku-field span { margin-top: 2px; color: #7a8796; font-size: 12px; }
.sku-option { display: flex; align-items: center; gap: 8px; }
.sku-option img, .sku-option-empty { width: 28px; height: 28px; flex: 0 0 28px; border-radius: 5px; object-fit: cover; }
.sku-option-empty { display: grid; place-items: center; background: #f1f4f8; color: #9aa6b2; font-size: 9px; }
.remark-field { margin-top: 18px; }
:deep(.create-preorder-dialog) { max-width: calc(100vw - 48px); overflow: hidden; border-radius: 16px; box-shadow: 0 28px 70px rgba(20, 38, 63, 0.24); }
:deep(.create-preorder-dialog .el-dialog__header) { margin-right: 0; padding: 22px 28px 18px; border-bottom: 1px solid #e8edf4; }
:deep(.create-preorder-dialog .el-dialog__title) { color: #172438; font-size: 21px; font-weight: 700; }
:deep(.create-preorder-dialog .el-dialog__body) { padding: 20px 28px 6px; background: #f6f8fb; }
:deep(.create-preorder-dialog .el-dialog__footer) { padding: 18px 28px 22px; border-top: 1px solid #e8edf4; background: #fff; }
.create-form-section { margin-bottom: 16px; padding: 18px 20px; border: 1px solid #e4eaf2; border-radius: 12px; background: #fff; box-shadow: 0 6px 20px rgba(43, 67, 96, 0.04); }
.create-section-bar { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 16px; }
.create-section-copy strong { display: block; color: #172438; font-size: 16px; line-height: 1.35; }
.create-section-copy span { display: block; margin-top: 4px; color: #7a8796; font-size: 12px; }
.create-basic-grid :deep(.el-form-item) { margin-bottom: 0; }
.amount-field :deep(.el-input__wrapper) { background: #f2f8ff; box-shadow: 0 0 0 1px #b9d8ff inset; }
.amount-field :deep(.el-input__inner) { color: #1769c2; font-weight: 700; }
.create-sku-row { margin-bottom: 8px; padding: 10px; border: 1px solid #e8edf4; border-radius: 10px; background: #fafcff; }
.create-sku-row:last-child { margin-bottom: 0; }
.create-remark-section { margin-bottom: 14px; }
.create-remark-section .remark-field { margin: 0; }
.create-remark-section :deep(.el-textarea__inner) { min-height: 82px !important; resize: vertical; }
.drawer-loading { padding: 24px; }
.detail-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; padding-bottom: 18px; border-bottom: 1px solid #e5ebf2; }
.detail-header h2 { margin: 5px 0; color: #172438; font-size: 25px; letter-spacing: 0; }
.detail-header p { margin: 0; }
.detail-summary { margin: 18px 0; grid-template-columns: repeat(5, minmax(0, 1fr)); }
.detail-section { margin-top: 22px; }
.sku-production-table :deep(.el-table__cell) { white-space: nowrap; }
.column-help-title { display: inline-flex; align-items: flex-start; justify-content: center; gap: 4px; }
.column-help-icon { display: inline-grid; place-items: center; width: 14px; height: 14px; margin-top: -4px; border: 1px solid #aeb8c5; border-radius: 50%; color: #7c8999; font-size: 10px; font-weight: 700; line-height: 1; cursor: help; }
.column-help-icon:focus-visible { outline: 2px solid #409eff; outline-offset: 2px; }
.records-tabs { margin-top: 24px; }
@media (max-width: 1100px) { .create-basic-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .create-basic-grid :deep(.el-form-item) { margin-bottom: 16px; } }
@media (max-width: 1000px) { .page-toolbar { align-items: stretch; flex-direction: column; } .toolbar-fields, .form-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); } .summary-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); } .item-editor-row { grid-template-columns: 1fr 110px; } .item-editor-head { display: none; } }
@media (max-width: 640px) { .toolbar-fields, .form-grid, .form-grid-4, .create-basic-grid, .summary-strip, .detail-summary { grid-template-columns: 1fr; } :deep(.create-preorder-dialog .el-dialog__body) { padding: 14px; } .create-form-section { padding: 15px; } }
</style>
