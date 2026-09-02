<template>
  <MainLayout>
    <div class="settings-page">
      <section class="hero">
        <el-tabs v-model="activeTab" class="hero__tabs">
          <el-tab-pane label="冰拓打码平台" name="captcha-platform" />
          <el-tab-pane label="快递100 API" name="express" />
          <el-tab-pane label="物流中转仓" name="transit-warehouse" />
          <el-tab-pane label="快递公司设置" name="shipping-company" />
          <el-tab-pane label="ERP库存同步" name="erp-sync" />
        </el-tabs>

        <div class="hero__grid">
          <article class="hero__intro hero-card">
            <p class="hero__eyebrow">System Settings</p>
            <h2>{{ activeTabMeta.heading }}</h2>
            <p>{{ activeTabMeta.description }}</p>
          </article>

          <article v-for="item in summaryCards" :key="item.label" class="hero-card stat-card">
            <div>
              <p class="stat-card__label">{{ item.label }}</p>
              <strong>{{ item.value }}</strong>
              <span>{{ item.caption }}</span>
            </div>
          </article>
        </div>
      </section>

      <section class="content-card">
        <template v-if="activeTab === 'captcha-platform'">
          <div class="toolbar">
            <el-input
              v-model="captchaQuery.keyword"
              clearable
              class="toolbar__search"
              placeholder="搜索账号、备注"
              @clear="handleCaptchaSearch"
              @input="handleCaptchaSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-button type="primary" class="toolbar__primary" @click="openCaptchaDialog(captchaConfigs[0] || null)">
              <el-icon><Plus /></el-icon>
              {{ captchaConfigs.length ? "编辑冰拓打码平台" : "新增冰拓打码平台" }}
            </el-button>
          </div>

          <el-card shadow="never" class="table-card">
            <el-table :data="captchaConfigs" v-loading="loading.captcha">
              <el-table-column prop="provider_name" label="平台" min-width="180" />
              <el-table-column label="账号" min-width="220">
                <template #default="{ row }">
                  {{ row.api_key || "-" }}
                </template>
              </el-table-column>
              <el-table-column label="密码" min-width="180">
                <template #default="{ row }">
                  {{ maskSecret(row.api_secret) }}
                </template>
              </el-table-column>
              <el-table-column label="余额" min-width="140">
                <template #default="{ row }">
                  <span v-if="row.balance_points !== null && row.balance_points !== undefined">
                    {{ row.balance_points }}
                  </span>
                  <span v-else class="balance-fallback">
                    {{ row.balance_status || "-" }}
                  </span>
                </template>
              </el-table-column>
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
                    <el-button link type="primary" @click="openCaptchaDialog(row)">编辑</el-button>
                    <el-button link type="danger" @click="handleDeleteCaptcha(row)">删除</el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>

            <div class="table-card__footer">
              <span>共 {{ captchaTotal }} 条</span>
              <span>所有需要验证码识别的 ERP 都会优先使用这里启用中的冰拓账号。</span>
            </div>

            <div class="pager">
              <el-pagination
                v-model:current-page="captchaQuery.page"
                v-model:page-size="captchaQuery.page_size"
                layout="total, sizes, prev, pager, next"
                :page-sizes="[10, 20, 50, 100]"
                :total="captchaTotal"
                @current-change="fetchCaptchaConfigs"
                @size-change="handleCaptchaPageSizeChange"
              />
            </div>
          </el-card>
        </template>

        <template v-else-if="activeTab === 'express'">
          <div class="toolbar">
            <el-input
              v-model="expressQuery.keyword"
              clearable
              class="toolbar__search"
              placeholder="搜索客户号、备注"
              @clear="handleExpressSearch"
              @input="handleExpressSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-button type="primary" class="toolbar__primary" @click="openExpressDialog(expressConfigs[0] || null)">
              <el-icon><Plus /></el-icon>
              {{ expressConfigs.length ? "编辑快递100配置" : "新增快递100配置" }}
            </el-button>
          </div>

          <el-card shadow="never" class="table-card">
            <el-table :data="expressConfigs" v-loading="loading.express">
              <el-table-column prop="provider_name" label="服务商" min-width="140" />
              <el-table-column prop="api_secret" label="Customer" min-width="200" />
              <el-table-column label="授权Key" min-width="220">
                <template #default="{ row }">
                  {{ maskSecret(row.api_key) }}
                </template>
              </el-table-column>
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
                    <el-button link type="primary" @click="openExpressDialog(row)">编辑</el-button>
                    <el-button link type="danger" @click="handleDeleteExpress(row)">删除</el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>

            <div class="table-card__footer">
              <span>共 {{ expressTotal }} 条</span>
              <span>订单详情中的 API同步 会直接调用当前启用的快递100配置。</span>
            </div>

            <div class="pager">
              <el-pagination
                v-model:current-page="expressQuery.page"
                v-model:page-size="expressQuery.page_size"
                layout="total, sizes, prev, pager, next"
                :page-sizes="[10, 20, 50, 100]"
                :total="expressTotal"
                @current-change="fetchExpressConfigs"
                @size-change="handleExpressPageSizeChange"
              />
            </div>
          </el-card>
        </template>

        <template v-else-if="activeTab === 'transit-warehouse'">
          <div class="toolbar">
            <el-input
              v-model="transitQuery.keyword"
              clearable
              class="toolbar__search"
              placeholder="搜索模板、账号或备注"
              @clear="handleTransitSearch"
              @input="handleTransitSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-button type="primary" class="toolbar__primary" @click="openTransitDialog()">
              <el-icon><Plus /></el-icon>
              新建中转仓
            </el-button>
          </div>

          <el-card shadow="never" class="table-card">
            <el-table :data="transitConfigs" v-loading="loading.transit">
              <el-table-column prop="provider_name" label="模板" min-width="180" />
              <el-table-column label="账号" min-width="220">
                <template #default="{ row }">
                  {{ row.api_key || "-" }}
                </template>
              </el-table-column>
              <el-table-column label="密码" min-width="180">
                <template #default="{ row }">
                  {{ maskSecret(row.api_secret) }}
                </template>
              </el-table-column>
              <el-table-column prop="warehouse_region" label="ERP仓库地区" min-width="180">
                <template #default="{ row }">
                  {{ formatTransitWarehouseRegions(row) }}
                </template>
              </el-table-column>
              <el-table-column prop="polling_interval_minutes" label="同步时间(分钟)" width="130" />
              <el-table-column label="状态" width="110">
                <template #default="{ row }">
                  <span class="status-pill" :class="row.status === 1 ? 'is-on' : 'is-off'">
                    {{ row.status === 1 ? "启用" : "停用" }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="remark" label="备注" min-width="220" show-overflow-tooltip />
              <el-table-column label="操作" width="160" fixed="right">
                <template #default="{ row }">
                  <div class="table-actions">
                    <el-button link type="primary" @click="openTransitDialog(row)">编辑</el-button>
                    <el-button link type="danger" @click="handleDeleteTransit(row)">删除</el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>

            <div class="table-card__footer">
              <span>共 {{ transitTotal }} 条</span>
              <span>支持按不同中转仓模板扩展抓取规则，当前已支持 Mulupost、百世快递、宝涵物流和鲲运物流。</span>
            </div>

            <div class="pager">
              <el-pagination
                v-model:current-page="transitQuery.page"
                v-model:page-size="transitQuery.page_size"
                layout="total, sizes, prev, pager, next"
                :page-sizes="[10, 20, 50, 100]"
                :total="transitTotal"
                @current-change="fetchTransitConfigs"
                @size-change="handleTransitPageSizeChange"
              />
            </div>
          </el-card>

          <el-card shadow="never" class="table-card transit-log-card">
            <template #header>
              <div class="section-header">
                <div>
                  <strong>同步日志</strong>
                  <p>记录每次中转仓同步的时间、订单、运单号、结果和返回说明。</p>
                </div>
                <el-input
                  v-model="transitSyncQuery.keyword"
                  clearable
                  class="toolbar__mini"
                  placeholder="搜索订单号/运单号"
                  @clear="handleTransitSyncSearch"
                  @input="handleTransitSyncSearch"
                >
                  <template #prefix>
                    <el-icon><Search /></el-icon>
                  </template>
                </el-input>
              </div>
            </template>

            <el-table :data="transitSyncLogs" v-loading="loading.transitSyncLogs">
              <el-table-column prop="started_at" label="同步时间" min-width="170" />
              <el-table-column prop="provider_name" label="模板" min-width="120" />
              <el-table-column label="ERP仓库地区" min-width="160">
                <template #default="{ row }">
                  {{ row.warehouse_region || "通用" }}
                </template>
              </el-table-column>
              <el-table-column prop="order_no" label="订单号" min-width="170" show-overflow-tooltip />
              <el-table-column prop="tracking_no" label="物流单号" min-width="160" show-overflow-tooltip />
              <el-table-column prop="erp_shipping_no" label="ERP船运号" min-width="140" show-overflow-tooltip />
              <el-table-column label="触发方式" width="110">
                <template #default="{ row }">
                  {{ transitSyncTriggerLabel(row.trigger_type) }}
                </template>
              </el-table-column>
              <el-table-column label="结果" width="120">
                <template #default="{ row }">
                  <span class="status-pill" :class="transitSyncStatusClass(row.sync_status)">
                    {{ transitSyncStatusLabel(row.sync_status) }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="message" label="说明" min-width="260" show-overflow-tooltip />
            </el-table>

            <div class="table-card__footer">
              <span>共 {{ transitSyncTotal }} 条</span>
              <span>手动同步和自动同步都会在这里留痕，方便核对中转仓抓取返回结果。</span>
            </div>

            <div class="pager">
              <el-pagination
                v-model:current-page="transitSyncQuery.page"
                v-model:page-size="transitSyncQuery.page_size"
                layout="total, sizes, prev, pager, next"
                :page-sizes="[10, 20, 50, 100]"
                :total="transitSyncTotal"
                @current-change="fetchTransitSyncLogs"
                @size-change="handleTransitSyncPageSizeChange"
              />
            </div>
          </el-card>
        </template>
        <template v-else-if="activeTab === 'shipping-company'">
          <div class="toolbar">
            <el-input
              v-model="shippingQuery.keyword"
              clearable
              class="toolbar__search"
              placeholder="搜索公司名称、编码、类型"
              @clear="handleShippingSearch"
              @input="handleShippingSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <div class="toolbar__actions">
              <el-upload
                :auto-upload="false"
                :show-file-list="false"
                accept=".xlsx,.csv"
                :on-change="handleShippingCompanyImportChange"
              >
                <el-button :loading="shippingImporting">
                  <el-icon><Upload /></el-icon>
                  导入 Excel
                </el-button>
              </el-upload>

              <el-button type="primary" class="toolbar__primary" @click="openShippingDialog()">
                <el-icon><Plus /></el-icon>
                新增快递公司
              </el-button>
            </div>
          </div>

          <el-card shadow="never" class="table-card">
            <el-table :data="shippingCompanies" v-loading="loading.shipping">
              <el-table-column prop="company_name" label="公司名称" min-width="220" />
              <el-table-column prop="company_code" label="公司编码" min-width="180" />
              <el-table-column prop="company_type" label="公司类型" min-width="180" />
              <el-table-column label="状态" width="110">
                <template #default="{ row }">
                  <span class="status-pill" :class="row.status === 1 ? 'is-on' : 'is-off'">
                    {{ row.status === 1 ? "启用" : "停用" }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="操作" width="140" fixed="right">
                <template #default="{ row }">
                  <div class="table-actions">
                    <el-button link type="primary" @click="openShippingDialog(row)">编辑</el-button>
                    <el-button link type="danger" @click="handleDeleteShipping(row)">删除</el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>

            <div class="table-card__footer">
              <span>共 {{ shippingTotal }} 条</span>
              <span>导入格式：公司名称 / 公司编码 / 公司类型。</span>
            </div>

            <div class="pager">
              <el-pagination
                v-model:current-page="shippingQuery.page"
                v-model:page-size="shippingQuery.page_size"
                layout="total, sizes, prev, pager, next"
                :page-sizes="[10, 20, 50, 100]"
                :total="shippingTotal"
                @current-change="fetchShippingCompanies"
                @size-change="handleShippingPageSizeChange"
              />
            </div>
          </el-card>
        </template>

        <template v-else>
          <div class="toolbar">
            <el-input
              v-model="erpQuery.keyword"
              clearable
              class="toolbar__search"
              placeholder="搜索 ERP 名称、账号、地址、备注"
              @clear="handleErpSearch"
              @input="handleErpSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-button type="primary" class="toolbar__primary" @click="openErpDialog()">
              <el-icon><Plus /></el-icon>
              新增 ERP 同步配置
            </el-button>
          </div>

          <div class="erp-layout">
            <el-card shadow="never" class="table-card">
              <template #header>
                <div class="section-header">
                  <div>
                    <strong>ERP账号采集配置</strong>
                    <p>配置 ERP 登录账号、库存页地址和定时同步频率。</p>
                  </div>
                </div>
              </template>

<el-table :data="erpConfigs" v-loading="loading.erpConfigs">
                <el-table-column prop="provider_name" label="ERP" min-width="140" />
                <el-table-column label="账号" min-width="160">
                  <template #default="{ row }">
                    {{ maskSecret(row.account) }}
                  </template>
                </el-table-column>
                <el-table-column prop="login_url" label="登录地址" min-width="220" show-overflow-tooltip />
                <el-table-column prop="stock_url" label="库存地址" min-width="220" show-overflow-tooltip />
                <el-table-column prop="polling_interval_minutes" label="频率(分钟)" width="110" />
                <el-table-column label="状态" width="110">
                  <template #default="{ row }">
                    <span class="status-pill" :class="row.status === 1 ? 'is-on' : 'is-off'">
                      {{ row.status === 1 ? "启用" : "停用" }}
                    </span>
                  </template>
                </el-table-column>
                <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
                <el-table-column label="操作" width="280" fixed="right">
                  <template #default="{ row }">
                    <div class="table-actions table-actions--wide">
                      <el-button link type="success" :loading="syncingConfigId === row.id" @click="handleManualSync(row)">
                        立即同步
                      </el-button>
                      <el-button link type="primary" @click="openMappingDrawer(row)">仓区映射</el-button>
                      <el-button link type="primary" @click="openErpDialog(row)">编辑</el-button>
                      <el-button link type="danger" @click="handleDeleteErp(row)">删除</el-button>
                    </div>
                  </template>
                </el-table-column>
              </el-table>

              <div class="table-card__footer">
                <span>共 {{ erpTotal }} 条</span>
                <span>首版仅接入 1 个 ERP，但结构已经支持继续扩展多个 ERP。</span>
              </div>

              <div class="pager">
                <el-pagination
                  v-model:current-page="erpQuery.page"
                  v-model:page-size="erpQuery.page_size"
                  layout="total, sizes, prev, pager, next"
                  :page-sizes="[10, 20, 50, 100]"
                  :total="erpTotal"
                  @current-change="fetchErpConfigs"
                  @size-change="handleErpPageSizeChange"
                />
              </div>
            </el-card>

            <el-card shadow="never" class="table-card">
              <template #header>
                <div class="section-header">
                  <div>
                    <strong>同步执行日志</strong>
                    <p>留痕每次同步时间、结果、失败条数和异常摘要。</p>
                  </div>
                  <el-select v-model="erpJobQuery.config_id" clearable placeholder="按 ERP 过滤" class="toolbar__mini" @change="handleErpJobFilterChange">
                    <el-option v-for="item in erpConfigs" :key="item.id" :label="item.provider_name" :value="item.id" />
                  </el-select>
                </div>
              </template>

              <el-table :data="erpJobs" v-loading="loading.erpJobs">
                <el-table-column prop="provider_name" label="ERP" min-width="120" />
                <el-table-column label="触发方式" width="120">
                  <template #default="{ row }">
                    {{ row.trigger_type === "MANUAL" ? "手动" : "定时" }}
                  </template>
                </el-table-column>
                <el-table-column label="结果" width="140">
                  <template #default="{ row }">
                    <span class="status-pill" :class="jobStatusClass(row.status)">
                      {{ jobStatusLabel(row.status) }}
                    </span>
                  </template>
                </el-table-column>
                <el-table-column prop="started_at" label="开始时间" min-width="170" />
                <el-table-column prop="finished_at" label="结束时间" min-width="170" />
                <el-table-column prop="updated_rows" label="更新条数" width="96" />
                <el-table-column prop="failed_rows" label="失败条数" width="96" />
                <el-table-column prop="error_message" label="错误摘要" min-width="220" show-overflow-tooltip />
                <el-table-column label="操作" width="120" fixed="right">
                  <template #default="{ row }">
                    <el-button link type="primary" @click="openJobDetailDrawer(row)">查看明细</el-button>
                  </template>
                </el-table-column>
              </el-table>

              <div class="table-card__footer">
                <span>共 {{ erpJobTotal }} 条</span>
                <span>成功同步会更新库存并写入库存流水，失败会保留逐条失败原因。</span>
              </div>

              <div class="pager">
                <el-pagination
                  v-model:current-page="erpJobQuery.page"
                  v-model:page-size="erpJobQuery.page_size"
                  layout="total, sizes, prev, pager, next"
                  :page-sizes="[10, 20, 50, 100]"
                  :total="erpJobTotal"
                  @current-change="fetchErpJobs"
                  @size-change="handleErpJobPageSizeChange"
                />
              </div>
            </el-card>
          </div>
        </template>
      </section>
    </div>

    <el-dialog v-model="captchaDialog.visible" :title="captchaDialog.isEdit ? '编辑冰拓打码平台' : '新增冰拓打码平台'" width="560px">
      <el-form :model="captchaDialog.form" label-width="110px">
        <el-form-item label="平台名称">
          <el-input v-model.trim="captchaDialog.form.provider_name" />
        </el-form-item>
        <el-form-item label="打码账号">
          <el-input v-model.trim="captchaDialog.form.api_key" placeholder="填写冰拓打码平台账号" />
        </el-form-item>
        <el-form-item label="打码密码">
          <el-input v-model.trim="captchaDialog.form.api_secret" show-password placeholder="填写冰拓打码平台密码" />
        </el-form-item>
        <el-form-item label="接口地址">
          <el-input v-model.trim="captchaDialog.form.api_base_url" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="captchaDialog.form.status" class="full-width">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model.trim="captchaDialog.form.remark" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="captchaDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCaptchaDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="expressDialog.visible" :title="expressDialog.isEdit ? '编辑快递100配置' : '新增快递100配置'" width="560px">
      <el-form :model="expressDialog.form" label-width="110px">
        <el-form-item label="服务商">
          <el-input v-model.trim="expressDialog.form.provider_name" disabled />
        </el-form-item>
        <el-form-item label="授权Key">
          <el-input v-model.trim="expressDialog.form.api_key" show-password placeholder="填写快递100授权 key" />
        </el-form-item>
        <el-form-item label="Customer">
          <el-input v-model.trim="expressDialog.form.api_secret" placeholder="填写快递100 customer" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="expressDialog.form.status" class="full-width">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model.trim="expressDialog.form.remark" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="expressDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitExpressDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="transitDialog.visible" :title="transitDialog.isEdit ? '编辑物流中转仓' : '新增物流中转仓'" width="560px">
      <el-form :model="transitDialog.form" label-width="110px">
        <el-form-item label="模板">
          <el-select v-model="transitDialog.form.provider_code" class="full-width" @change="handleTransitProviderChange">
            <el-option v-for="item in transitProviderOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="账号">
          <el-input v-model.trim="transitDialog.form.api_key" placeholder="请输入中转仓账号" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model.trim="transitDialog.form.api_secret" show-password placeholder="请输入中转仓密码" />
        </el-form-item>
        <el-form-item label="ERP仓库地区">
          <el-select
            v-model="transitDialog.form.warehouse_regions"
            multiple
            collapse-tags
            collapse-tags-tooltip
            clearable
            filterable
            class="full-width"
            placeholder="不选则作为通用模板"
          >
            <el-option v-for="item in warehouseRegionOptions" :key="item.config_value" :label="item.config_value" :value="item.config_value" />
          </el-select>
        </el-form-item>
        <el-form-item label="同步时间">
          <div class="field-inline">
            <el-input-number v-model="transitDialog.form.polling_interval_minutes" :min="1" :max="1440" />
            <span class="field-tip">分钟</span>
          </div>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="transitDialog.form.status" class="full-width">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model.trim="transitDialog.form.remark" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="transitDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitTransitDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="shippingDialog.visible" :title="shippingDialog.isEdit ? '编辑快递公司' : '新增快递公司'" width="560px">
      <el-form :model="shippingDialog.form" label-width="100px">
        <el-form-item label="公司名称">
          <el-input v-model.trim="shippingDialog.form.company_name" />
        </el-form-item>
        <el-form-item label="公司编码">
          <el-input v-model.trim="shippingDialog.form.company_code" />
        </el-form-item>
        <el-form-item label="公司类型">
          <el-input v-model.trim="shippingDialog.form.company_type" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="shippingDialog.form.status" class="full-width">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="shippingDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitShippingDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="erpDialog.visible" :title="erpDialog.isEdit ? '编辑 ERP 同步配置' : '新增 ERP 同步配置'" width="680px">
      <el-form :model="erpDialog.form" label-width="110px">
        <el-form-item label="ERP选项">
          <el-select v-model="erpDialog.form.provider_code" class="full-width" @change="handleProviderChange">
            <el-option v-for="item in erpProviderOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="显示名称">
          <el-input v-model.trim="erpDialog.form.provider_name" />
        </el-form-item>
        <el-form-item label="账号">
          <el-input v-model.trim="erpDialog.form.account" placeholder="填写 ERP 登录账号" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model.trim="erpDialog.form.password" show-password placeholder="填写 ERP 登录密码" />
        </el-form-item>
        <el-form-item label="登录地址">
          <el-input v-model.trim="erpDialog.form.login_url" />
        </el-form-item>
        <el-form-item label="库存地址">
          <el-input v-model.trim="erpDialog.form.stock_url" />
        </el-form-item>
        <el-form-item label="同步频率">
          <el-input-number v-model="erpDialog.form.polling_interval_minutes" :min="1" :max="1440" />
          <span class="field-tip">分钟</span>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="erpDialog.form.status" class="full-width">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model.trim="erpDialog.form.remark" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="erpDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitErpDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="mappingDrawer.visible" title="仓区映射" size="780px">
      <div class="drawer-toolbar">
        <div>
          <strong>{{ mappingDrawer.providerName || "-" }}</strong>
          <p>将外部 ERP 仓区名称映射到系统里的 ERP 仓库地区。</p>
        </div>
        <div class="toolbar__actions">
          <el-button type="primary" @click="openMappingDialog()">
            <el-icon><Plus /></el-icon>
            新增映射
          </el-button>
        </div>
      </div>

      <el-table :data="mappingDrawer.items" v-loading="loading.erpMappings" class="drawer-table">
        <el-table-column prop="external_warehouse_name" label="外部仓区" min-width="220" />
        <el-table-column prop="internal_warehouse_region" label="内部ERP仓库地区" min-width="220" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <span class="status-pill" :class="row.status === 1 ? 'is-on' : 'is-off'">
              {{ row.status === 1 ? "启用" : "停用" }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <div class="table-actions">
              <el-button link type="primary" @click="openMappingDialog(row)">编辑</el-button>
              <el-button link type="danger" @click="handleDeleteMapping(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-drawer>

    <el-dialog v-model="mappingDialog.visible" :title="mappingDialog.isEdit ? '编辑仓区映射' : '新增仓区映射'" width="560px">
        <el-form :model="mappingDialog.form" label-width="120px">
        <el-form-item label="外部仓区名称">
            <el-input v-model.trim="mappingDialog.form.external_warehouse_name" placeholder="填写单个外部仓区名称" />
          </el-form-item>
        <el-form-item label="内部ERP仓区">
          <el-select v-model="mappingDialog.form.internal_warehouse_region" class="full-width" filterable>
            <el-option v-for="item in warehouseRegionOptions" :key="item.config_value" :label="item.config_value" :value="item.config_value" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="mappingDialog.form.status" class="full-width">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model.trim="mappingDialog.form.remark" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="mappingDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitMappingDialog">保存</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="jobDetailDrawer.visible" title="同步日志明细" size="920px">
      <div class="drawer-toolbar">
        <div>
          <strong>{{ jobDetailDrawer.summary }}</strong>
          <p>逐条查看 SKU、仓区映射、同步前后库存和失败原因。</p>
        </div>
      </div>

      <el-table :data="jobDetailDrawer.items" v-loading="loading.erpJobDetails" class="drawer-table">
        <el-table-column prop="external_sku" label="外部SKU" min-width="140" />
        <el-table-column prop="external_warehouse_name" label="外部仓区" min-width="160" />
        <el-table-column prop="internal_warehouse_region" label="内部仓区" min-width="160" />
        <el-table-column prop="available_qty" label="外部可用库存" width="110" />
        <el-table-column prop="before_qty" label="同步前" width="90" />
        <el-table-column prop="after_qty" label="同步后" width="90" />
        <el-table-column label="结果" width="110">
          <template #default="{ row }">
            <span class="status-pill" :class="row.result_status === 'SUCCESS' ? 'is-on' : 'is-error'">
              {{ row.result_status === "SUCCESS" ? "成功" : "失败" }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="failure_reason" label="失败原因" min-width="220" show-overflow-tooltip />
      </el-table>
    </el-drawer>
  </MainLayout>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Download, Plus, Search, Upload } from "@element-plus/icons-vue";

import MainLayout from "../layouts/MainLayout.vue";
import {
  createShippingCompany,
  deleteShippingCompany,
  getShippingCompanyList,
  importShippingCompanies,
  updateShippingCompany
} from "../api/settings";
import { getInventoryWarehouseRegions } from "../api/inventory";
import { emitNotificationChanged } from "../api/notification";
import {
  createCaptchaPlatformConfig,
  createErpStockSyncConfig,
  createErpStockSyncMapping,
  createExpressConfig,
  deleteCaptchaPlatformConfig,
  deleteErpStockSyncConfig,
  deleteErpStockSyncMapping,
  deleteExpressConfig,
  getCaptchaPlatformConfigs,
  getErpStockSyncConfigs,
  getErpStockSyncJobDetails,
  getErpStockSyncJobs,
  getErpStockSyncMappings,
  getExpressConfigs,
  triggerErpStockSync,
  updateCaptchaPlatformConfig,
  updateErpStockSyncConfig,
  updateErpStockSyncMapping,
  updateExpressConfig,
  getTransitSyncLogs,
  getTransitWarehouseConfigs,
  createTransitWarehouseConfig,
  updateTransitWarehouseConfig,
  deleteTransitWarehouseConfig
} from "../api/systemSettings";

const KUAIDI100_PROVIDER_CODE = "kuaidi100";
const KUAIDI100_PROVIDER_NAME = "快递100";
const KUAIDI100_QUERY_URL = "https://poll.kuaidi100.com/poll/query.do";
const BINGTOP_PROVIDER_CODE = "bingtop";
const BINGTOP_PROVIDER_NAME = "冰拓打码平台";
const BINGTOP_API_URL = "http://www.bingtop.com/ocr/upload/";
const MULUPOST_PROVIDER_CODE = "mulupost";
const MULUPOST_PROVIDER_NAME = "Mulupost";
const BEST800_PROVIDER_CODE = "best800";
const BEST800_PROVIDER_NAME = "百世快递";
const BAOHAN_PROVIDER_CODE = "baohan";
const BAOHAN_PROVIDER_NAME = "宝涵物流";
const AMYIGO_PROVIDER_CODE = "amyigo";
const AMYIGO_PROVIDER_NAME = "鲲运物流";

const TRANSIT_PROVIDER_OPTIONS = [
  { value: MULUPOST_PROVIDER_CODE, label: MULUPOST_PROVIDER_NAME, provider_name: MULUPOST_PROVIDER_NAME },
  { value: BEST800_PROVIDER_CODE, label: BEST800_PROVIDER_NAME, provider_name: BEST800_PROVIDER_NAME },
  { value: BAOHAN_PROVIDER_CODE, label: BAOHAN_PROVIDER_NAME, provider_name: BAOHAN_PROVIDER_NAME },
  { value: AMYIGO_PROVIDER_CODE, label: AMYIGO_PROVIDER_NAME, provider_name: AMYIGO_PROVIDER_NAME }
];

function formatCustomerPreview(value) {
  if (!value) {
    return "-";
  }
  return String(value).slice(0, 6);
}

const ERP_PROVIDER_OPTIONS = [
  {
    value: "topwms",
    label: "TopWMS",
    provider_name: "TopWMS",
    login_url: "https://lucien.topwms.com/auth/login",
    stock_url: "https://lucien.topwms.com/warehouse/stock_list"
  },
  {
    value: "antcoor",
    label: "羚羊ERP",
    provider_name: "羚羊ERP",
    login_url: "https://uni.antcoor.com/login?redirect=/index",
    stock_url: "https://uni.antcoor.com/shsp/shspkc"
  },
  {
    value: "borurio",
    label: "Borurio OMS",
    provider_name: "Borurio OMS",
    login_url: "https://oms.borurio.com/login",
    stock_url: "https://oms.borurio.com/product/productOp"
  },
  {
    value: "bigseller",
    label: "BigSeller",
    provider_name: "BigSeller",
    login_url: "https://www.bigseller.pro/zh_CN/login.htm",
    stock_url: "https://www.bigseller.pro/web/inventory/merchant/index.htm"
  },
  {
    value: "qianyierp",
    label: "千易ERP",
    provider_name: "千易ERP",
    login_url: "https://www.qianyierp.com/views/login",
    stock_url: "https://www.qianyierp.com/views/inventory/querynew"
  }
];

const activeTab = ref("express");
const loading = reactive({
  captcha: false,
  express: false,
  transit: false,
  transitSyncLogs: false,
  shipping: false,
  erpConfigs: false,
  erpMappings: false,
  erpJobs: false,
  erpJobDetails: false
});
const saving = ref(false);
const shippingImporting = ref(false);
const syncingConfigId = ref(null);

const captchaConfigs = ref([]);
const captchaTotal = ref(0);
const captchaQuery = reactive({
  page: 1,
  page_size: 50,
  keyword: ""
});

const expressConfigs = ref([]);
const expressTotal = ref(0);
const expressQuery = reactive({
  page: 1,
  page_size: 50,
  keyword: ""
});

const transitConfigs = ref([]);
const transitTotal = ref(0);
const transitQuery = reactive({
  page: 1,
  page_size: 50,
  keyword: ""
});
const transitSyncLogs = ref([]);
const transitSyncTotal = ref(0);
const transitSyncQuery = reactive({
  page: 1,
  page_size: 20,
  keyword: ""
});

const shippingCompanies = ref([]);
const shippingTotal = ref(0);
const shippingQuery = reactive({
  page: 1,
  page_size: 50,
  keyword: ""
});

const erpConfigs = ref([]);
const erpTotal = ref(0);
const erpQuery = reactive({
  page: 1,
  page_size: 20,
  keyword: ""
});

const erpJobs = ref([]);
const erpJobTotal = ref(0);
const erpJobQuery = reactive({
  page: 1,
  page_size: 20,
  config_id: null
});

const warehouseRegionOptions = ref([]);

const expressDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  form: createDefaultExpressForm()
});

const transitDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  form: createDefaultTransitForm()
});

const captchaDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  form: createDefaultCaptchaForm()
});

const shippingDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  form: createDefaultShippingForm()
});

const erpDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  form: createDefaultErpForm()
});

const mappingDrawer = reactive({
  visible: false,
  configId: null,
  providerName: "",
  items: []
});

const mappingDialog = reactive({
  visible: false,
  isEdit: false,
  itemId: null,
  form: createDefaultMappingForm()
});

const jobDetailDrawer = reactive({
  visible: false,
  summary: "",
  items: []
});

const erpProviderOptions = computed(() => ERP_PROVIDER_OPTIONS);
const transitProviderOptions = computed(() => TRANSIT_PROVIDER_OPTIONS);

const activeTabMeta = computed(() => {
  if (activeTab.value === "captcha-platform") {
    return {
      heading: "冰拓打码平台",
      description: "统一维护验证码识别账号，供需要图形验证码的 ERP 使用。"
    };
  }
  if (activeTab.value === "express") {
    return {
      heading: "快递100 API 配置",
      description: "维护快递100查询配置，供订单物流同步使用。"
    };
  }
  if (activeTab.value === "transit-warehouse") {
    return {
      heading: "物流中转仓",
      description: "维护物流中转仓模板和账号密码，供本土仓订单自动查询物流信息使用。"
    };
  }
  if (activeTab.value === "shipping-company") {
    return {
      heading: "快递公司设置",
      description: "维护物流公司主数据，供订单和物流流程使用。"
    };
  }
  return {
    heading: "ERP库存同步设置",
    description: "配置 ERP 账号、仓区映射、手动同步和定时同步日志。"
  };
});

const summaryCards = computed(() => {
  if (activeTab.value === "captcha-platform") {
    const enabledCount = captchaConfigs.value.filter((item) => item.status === 1).length;
    return [
      { label: "配置总数", value: captchaTotal.value, caption: "通常保留 1 套启用中的打码账号" },
      { label: "启用数量", value: enabledCount, caption: "供需要验证码的 ERP 复用" },
      { label: "当前账号", value: captchaConfigs.value.find((item) => item.status === 1)?.api_key || "-", caption: "当前启用中的打码账号" }
    ];
  }
  if (activeTab.value === "express") {
    const enabledCount = expressConfigs.value.filter((item) => item.status === 1).length;
    return [
      { label: "配置总数", value: expressTotal.value, caption: "通常保留 1 套启用中的快递100配置" },
      { label: "启用数量", value: enabledCount, caption: "只有启用配置会参与 API 同步" },
      { label: "当前Customer", value: formatCustomerPreview(expressConfigs.value.find((item) => item.status === 1)?.api_secret), caption: "当前启用中的 customer" }
    ];
  }
  if (activeTab.value === "transit-warehouse") {
    const enabledCount = transitConfigs.value.filter((item) => item.status === 1).length;
    return [
      { label: "配置总数", value: transitTotal.value, caption: "当前维护中的中转仓模板数量" },
      { label: "启用数量", value: enabledCount, caption: "当前可用于本土仓自动查询的中转仓模板" }
    ];
  }
  if (activeTab.value === "shipping-company") {
    const enabledCount = shippingCompanies.value.filter((item) => item.status === 1).length;
    const typeCount = new Set(shippingCompanies.value.map((item) => item.company_type).filter(Boolean)).size;
    return [
      { label: "公司总数", value: shippingTotal.value, caption: "供订单和物流流程统一引用" },
      { label: "启用数量", value: enabledCount, caption: "当前可用的物流公司" },
      { label: "公司类型", value: typeCount, caption: "当前维护的公司类型数量" }
    ];
  }
  const enabledCount = erpConfigs.value.filter((item) => item.status === 1).length;
  const latestJob = erpJobs.value[0];
  return [
    { label: "ERP配置数", value: erpTotal.value, caption: "支持后续继续扩展更多 ERP 来源" },
    { label: "启用数量", value: enabledCount, caption: "只有启用配置会参与定时同步" },
    { label: "最近同步", value: latestJob?.status ? jobStatusLabel(latestJob.status) : "-", caption: latestJob?.finished_at || "暂无同步记录" }
  ];
});
watch(activeTab, async (tab) => {
  if (tab === "captcha-platform") {
    await fetchCaptchaConfigs();
    return;
  }
  if (tab === "express") {
    await fetchExpressConfigs();
    return;
  }
  if (tab === "transit-warehouse") {
    await Promise.all([fetchTransitConfigs(), fetchTransitSyncLogs()]);
    return;
  }
  if (tab === "shipping-company") {
    await fetchShippingCompanies();
    return;
  }
  await Promise.all([fetchErpConfigs(), fetchErpJobs()]);
});

function createDefaultExpressForm() {
  return {
    provider_code: KUAIDI100_PROVIDER_CODE,
    provider_name: KUAIDI100_PROVIDER_NAME,
    api_base_url: KUAIDI100_QUERY_URL,
    api_key: "",
    api_secret: "",
    polling_interval_minutes: 30,
    status: 1,
    remark: ""
  };
}

function createDefaultTransitForm() {
  return {
    provider_code: MULUPOST_PROVIDER_CODE,
    provider_name: MULUPOST_PROVIDER_NAME,
    api_key: "",
    api_secret: "",
    warehouse_regions: [],
    polling_interval_minutes: 30,
    status: 1,
    remark: ""
  };
}

function handleTransitProviderChange(providerCode) {
  const provider = TRANSIT_PROVIDER_OPTIONS.find((item) => item.value === providerCode);
  if (!provider) {
    return;
  }
  transitDialog.form.provider_name = provider.provider_name;
}

function createDefaultCaptchaForm() {
  return {
    provider_code: BINGTOP_PROVIDER_CODE,
    provider_name: BINGTOP_PROVIDER_NAME,
    api_base_url: BINGTOP_API_URL,
    api_key: "",
    api_secret: "",
    polling_interval_minutes: 30,
    status: 1,
    remark: ""
  };
}

function createDefaultShippingForm() {
  return {
    company_name: "",
    company_code: "",
    company_type: "",
    status: 1
  };
}

function createDefaultErpForm() {
  const provider = ERP_PROVIDER_OPTIONS[0];
  return {
    provider_code: provider.value,
    provider_name: provider.provider_name,
    login_url: provider.login_url,
    stock_url: provider.stock_url,
    account: "",
    password: "",
    polling_interval_minutes: 30,
    status: 1,
    remark: ""
  };
}

function createDefaultMappingForm() {
  return {
    external_warehouse_name: "",
    internal_warehouse_region: "",
    status: 1,
    remark: ""
  };
}

function maskSecret(value) {
  const normalized = String(value || "").trim();
  if (!normalized) {
    return "-";
  }
  if (normalized.length <= 6) {
    return `${normalized.slice(0, 1)}***${normalized.slice(-1)}`;
  }
  return `${normalized.slice(0, 2)}****${normalized.slice(-2)}`;
}

function parseTransitWarehouseRegions(value) {
  if (Array.isArray(value)) {
    return value.map((item) => String(item || "").trim()).filter(Boolean);
  }
  return String(value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function formatTransitWarehouseRegions(row) {
  const regions = parseTransitWarehouseRegions(row?.warehouse_regions?.length ? row.warehouse_regions : row?.warehouse_region);
  return regions.length ? regions.join(" / ") : "通用";
}

function jobStatusLabel(status) {
  const map = {
    RUNNING: "进行中",
    SUCCESS: "成功",
    PARTIAL_FAILED: "部分失败",
    FAILED: "失败"
  };
  return map[status] || status || "-";
}

function jobStatusClass(status) {
  if (status === "SUCCESS") {
    return "is-on";
  }
  if (status === "RUNNING") {
    return "is-warn";
  }
  return "is-error";
}

function transitSyncStatusLabel(status) {
  const map = {
    SUCCESS: "已匹配",
    NO_MATCH: "未匹配",
    FAILED: "失败",
    SKIPPED: "已跳过"
  };
  return map[status] || status || "-";
}

function transitSyncStatusClass(status) {
  if (status === "SUCCESS") {
    return "is-on";
  }
  if (status === "NO_MATCH" || status === "SKIPPED") {
    return "is-warn";
  }
  return "is-error";
}

function transitSyncTriggerLabel(triggerType) {
  return triggerType === "MANUAL" ? "手动同步" : "自动同步";
}

let expressSearchTimer = null;
let transitSearchTimer = null;
let transitSyncSearchTimer = null;
let captchaSearchTimer = null;
let shippingSearchTimer = null;
let erpSearchTimer = null;

async function fetchCaptchaConfigs() {
  loading.captcha = true;
  try {
    const response = await getCaptchaPlatformConfigs({ ...captchaQuery });
    captchaConfigs.value = response.items || [];
    captchaTotal.value = Number(response.total || 0);
    emitNotificationChanged();
  } finally {
    loading.captcha = false;
  }
}

async function fetchExpressConfigs() {
  loading.express = true;
  try {
    const response = await getExpressConfigs({ ...expressQuery });
    expressConfigs.value = response.items || [];
    expressTotal.value = Number(response.total || 0);
  } finally {
    loading.express = false;
  }
}

async function fetchTransitConfigs() {
  loading.transit = true;
  try {
    const response = await getTransitWarehouseConfigs({ ...transitQuery });
    transitConfigs.value = response.items || [];
    transitTotal.value = Number(response.total || 0);
  } finally {
    loading.transit = false;
  }
}

async function fetchTransitSyncLogs() {
  loading.transitSyncLogs = true;
  try {
    const response = await getTransitSyncLogs({ ...transitSyncQuery });
    transitSyncLogs.value = response.items || [];
    transitSyncTotal.value = Number(response.total || 0);
  } finally {
    loading.transitSyncLogs = false;
  }
}

async function fetchShippingCompanies() {
  loading.shipping = true;
  try {
    const response = await getShippingCompanyList({ ...shippingQuery });
    shippingCompanies.value = response.items || [];
    shippingTotal.value = Number(response.total || 0);
  } finally {
    loading.shipping = false;
  }
}

async function fetchErpConfigs() {
  loading.erpConfigs = true;
  try {
    const response = await getErpStockSyncConfigs({ ...erpQuery });
    erpConfigs.value = response.items || [];
    erpTotal.value = Number(response.total || 0);
  } finally {
    loading.erpConfigs = false;
  }
}

async function fetchErpJobs() {
  loading.erpJobs = true;
  try {
    const response = await getErpStockSyncJobs({ ...erpJobQuery });
    erpJobs.value = response.items || [];
    erpJobTotal.value = Number(response.total || 0);
  } finally {
    loading.erpJobs = false;
  }
}

async function fetchWarehouseRegions() {
  warehouseRegionOptions.value = await getInventoryWarehouseRegions();
}

function handleCaptchaSearch() {
  captchaQuery.page = 1;
  clearTimeout(captchaSearchTimer);
  captchaSearchTimer = setTimeout(fetchCaptchaConfigs, 250);
}

function handleExpressSearch() {
  expressQuery.page = 1;
  clearTimeout(expressSearchTimer);
  expressSearchTimer = setTimeout(fetchExpressConfigs, 250);
}

function handleTransitSearch() {
  transitQuery.page = 1;
  clearTimeout(transitSearchTimer);
  transitSearchTimer = setTimeout(fetchTransitConfigs, 250);
}

function handleTransitSyncSearch() {
  transitSyncQuery.page = 1;
  clearTimeout(transitSyncSearchTimer);
  transitSyncSearchTimer = setTimeout(fetchTransitSyncLogs, 250);
}

function handleShippingSearch() {
  shippingQuery.page = 1;
  clearTimeout(shippingSearchTimer);
  shippingSearchTimer = setTimeout(fetchShippingCompanies, 250);
}

function handleErpSearch() {
  erpQuery.page = 1;
  clearTimeout(erpSearchTimer);
  erpSearchTimer = setTimeout(fetchErpConfigs, 250);
}

function handleCaptchaPageSizeChange() {
  captchaQuery.page = 1;
  fetchCaptchaConfigs();
}

function handleExpressPageSizeChange() {
  expressQuery.page = 1;
  fetchExpressConfigs();
}

function handleTransitPageSizeChange() {
  transitQuery.page = 1;
  fetchTransitConfigs();
}

function handleTransitSyncPageSizeChange() {
  transitSyncQuery.page = 1;
  fetchTransitSyncLogs();
}

function handleShippingPageSizeChange() {
  shippingQuery.page = 1;
  fetchShippingCompanies();
}

function handleErpPageSizeChange() {
  erpQuery.page = 1;
  fetchErpConfigs();
}

function handleErpJobPageSizeChange() {
  erpJobQuery.page = 1;
  fetchErpJobs();
}

function handleErpJobFilterChange() {
  erpJobQuery.page = 1;
  fetchErpJobs();
}

function openCaptchaDialog(row = null) {
  captchaDialog.visible = true;
  captchaDialog.isEdit = Boolean(row);
  captchaDialog.itemId = row?.id || null;
  captchaDialog.form = row
    ? {
        provider_code: row.provider_code || BINGTOP_PROVIDER_CODE,
        provider_name: row.provider_name || BINGTOP_PROVIDER_NAME,
        api_base_url: row.api_base_url || BINGTOP_API_URL,
        api_key: row.api_key || "",
        api_secret: row.api_secret || "",
        polling_interval_minutes: row.polling_interval_minutes || 30,
        status: row.status,
        remark: row.remark || ""
      }
    : createDefaultCaptchaForm();
}

function openExpressDialog(row = null) {
  expressDialog.visible = true;
  expressDialog.isEdit = Boolean(row);
  expressDialog.itemId = row?.id || null;
  expressDialog.form = row
    ? {
        provider_code: row.provider_code || KUAIDI100_PROVIDER_CODE,
        provider_name: row.provider_name || KUAIDI100_PROVIDER_NAME,
        api_base_url: row.api_base_url || KUAIDI100_QUERY_URL,
        api_key: row.api_key || "",
        api_secret: row.api_secret || "",
        polling_interval_minutes: row.polling_interval_minutes || 30,
        status: row.status,
        remark: row.remark || ""
      }
    : createDefaultExpressForm();
}

function openTransitDialog(row = null) {
  transitDialog.visible = true;
  transitDialog.isEdit = Boolean(row);
  transitDialog.itemId = row?.id || null;
  transitDialog.form = row
    ? {
        provider_code: row.provider_code || MULUPOST_PROVIDER_CODE,
        provider_name: row.provider_name || MULUPOST_PROVIDER_NAME,
        api_key: row.api_key || "",
        api_secret: row.api_secret || "",
        warehouse_regions: parseTransitWarehouseRegions(row.warehouse_regions?.length ? row.warehouse_regions : row.warehouse_region),
        polling_interval_minutes: row.polling_interval_minutes || 30,
        status: row.status,
        remark: row.remark || ""
      }
    : createDefaultTransitForm();
}

function openShippingDialog(row = null) {
  shippingDialog.visible = true;
  shippingDialog.isEdit = Boolean(row);
  shippingDialog.itemId = row?.id || null;
  shippingDialog.form = row
    ? {
        company_name: row.company_name || "",
        company_code: row.company_code || "",
        company_type: row.company_type || "",
        status: row.status
      }
    : createDefaultShippingForm();
}

function openErpDialog(row = null) {
  erpDialog.visible = true;
  erpDialog.isEdit = Boolean(row);
  erpDialog.itemId = row?.id || null;
  erpDialog.form = row
    ? {
        provider_code: row.provider_code,
        provider_name: row.provider_name,
        login_url: row.login_url,
        stock_url: row.stock_url,
        account: row.account,
        password: row.password,
        polling_interval_minutes: row.polling_interval_minutes,
        status: row.status,
        remark: row.remark || ""
      }
    : createDefaultErpForm();
}

function handleProviderChange(providerCode) {
  const provider = ERP_PROVIDER_OPTIONS.find((item) => item.value === providerCode);
  if (!provider) {
    return;
  }
  erpDialog.form.provider_name = provider.provider_name;
  erpDialog.form.login_url = provider.login_url;
  erpDialog.form.stock_url = provider.stock_url;
}

function openMappingDrawer(row) {
  mappingDrawer.visible = true;
  mappingDrawer.configId = row.id;
  mappingDrawer.providerName = row.provider_name;
  fetchMappings();
}

async function fetchMappings() {
  if (!mappingDrawer.configId) {
    return;
  }
  loading.erpMappings = true;
  try {
    const response = await getErpStockSyncMappings(mappingDrawer.configId);
    mappingDrawer.items = response.items || [];
  } finally {
    loading.erpMappings = false;
  }
}

function openMappingDialog(row = null) {
  mappingDialog.visible = true;
  mappingDialog.isEdit = Boolean(row);
  mappingDialog.itemId = row?.id || null;
  mappingDialog.form = row
    ? {
        external_warehouse_name: row.external_warehouse_name,
        internal_warehouse_region: row.internal_warehouse_region,
        status: row.status,
        remark: row.remark || ""
      }
    : createDefaultMappingForm();
}

async function openJobDetailDrawer(row) {
  jobDetailDrawer.visible = true;
  jobDetailDrawer.summary = `${row.provider_name} / ${jobStatusLabel(row.status)} / ${row.started_at || "-"}`;
  loading.erpJobDetails = true;
  try {
    const response = await getErpStockSyncJobDetails(row.id);
    jobDetailDrawer.items = response.items || [];
  } finally {
    loading.erpJobDetails = false;
  }
}

function validateExpressForm() {
  if (!expressDialog.form.api_key) {
    return "请填写快递100授权 key";
  }
  if (!expressDialog.form.api_secret) {
    return "请填写快递100 customer";
  }
  return "";
}

function validateTransitForm() {
  if (!transitDialog.form.provider_code || !transitDialog.form.provider_name) {
    return "请选择中转仓模板";
  }
  if (!transitDialog.form.api_key) {
    return "请输入中转仓账号";
  }
  if (!transitDialog.form.api_secret) {
    return "请输入中转仓密码";
  }
  if (!transitDialog.form.polling_interval_minutes || transitDialog.form.polling_interval_minutes < 1) {
    return "请输入有效的同步时间";
  }
  return "";
}

function validateCaptchaForm() {
  if (!captchaDialog.form.api_key) {
    return "请填写冰拓打码平台账号";
  }
  if (!captchaDialog.form.api_secret) {
    return "请填写冰拓打码平台密码";
  }
  return "";
}

function validateShippingForm() {
  if (!shippingDialog.form.company_name || !shippingDialog.form.company_code || !shippingDialog.form.company_type) {
    return "请完整填写公司名称、公司编码和公司类型";
  }
  return "";
}

function validateErpForm() {
  if (!erpDialog.form.provider_code || !erpDialog.form.provider_name) {
    return "请选择 ERP 类型";
  }
  if (!erpDialog.form.account || !erpDialog.form.password) {
    return "请填写 ERP 登录账号和密码";
  }
  if (!erpDialog.form.login_url || !erpDialog.form.stock_url) {
    return "请填写 ERP 登录地址和库存地址";
  }
  if (!erpDialog.form.polling_interval_minutes || erpDialog.form.polling_interval_minutes < 1) {
    return "同步频率必须大于 0";
  }
  return "";
}

function validateMappingForm() {
  if (!mappingDialog.form.external_warehouse_name || !mappingDialog.form.internal_warehouse_region) {
    return "请完整填写外部仓区和内部仓区";
  }
  return "";
}

async function submitCaptchaDialog() {
  const errorMessage = validateCaptchaForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    const payload = {
      ...captchaDialog.form,
      provider_code: BINGTOP_PROVIDER_CODE,
      provider_name: BINGTOP_PROVIDER_NAME,
      api_base_url: BINGTOP_API_URL
    };
    if (captchaDialog.isEdit && captchaDialog.itemId) {
      await updateCaptchaPlatformConfig(captchaDialog.itemId, payload);
      ElMessage.success("打码平台配置已更新");
    } else {
      await createCaptchaPlatformConfig(payload);
      ElMessage.success("打码平台配置已新增");
    }
    captchaDialog.visible = false;
    await fetchCaptchaConfigs();
  } finally {
    saving.value = false;
  }
}

async function submitExpressDialog() {
  const errorMessage = validateExpressForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    const payload = {
      ...expressDialog.form,
      provider_code: KUAIDI100_PROVIDER_CODE,
      provider_name: KUAIDI100_PROVIDER_NAME,
      api_base_url: KUAIDI100_QUERY_URL
    };
    if (expressDialog.isEdit && expressDialog.itemId) {
      await updateExpressConfig(expressDialog.itemId, payload);
      ElMessage.success("快递100配置已更新");
    } else {
      await createExpressConfig(payload);
      ElMessage.success("快递100配置已新增");
    }
    expressDialog.visible = false;
    await fetchExpressConfigs();
  } finally {
    saving.value = false;
  }
}

async function submitTransitDialog() {
  const errorMessage = validateTransitForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    const payload = {
      ...transitDialog.form,
      warehouse_regions: transitDialog.form.warehouse_regions || [],
      warehouse_region: null
    };
    if (transitDialog.isEdit && transitDialog.itemId) {
      await updateTransitWarehouseConfig(transitDialog.itemId, payload);
      ElMessage.success("中转仓配置已更新");
    } else {
      await createTransitWarehouseConfig(payload);
      ElMessage.success("中转仓配置已新增");
    }
    transitDialog.visible = false;
    await Promise.all([fetchTransitConfigs(), fetchTransitSyncLogs()]);
  } finally {
    saving.value = false;
  }
}

async function submitShippingDialog() {
  const errorMessage = validateShippingForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    if (shippingDialog.isEdit && shippingDialog.itemId) {
      await updateShippingCompany(shippingDialog.itemId, shippingDialog.form);
      ElMessage.success("快递公司已更新");
    } else {
      await createShippingCompany(shippingDialog.form);
      ElMessage.success("快递公司已新增");
    }
    shippingDialog.visible = false;
    await fetchShippingCompanies();
  } finally {
    saving.value = false;
  }
}

async function submitErpDialog() {
  const errorMessage = validateErpForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }

  saving.value = true;
  try {
    if (erpDialog.isEdit && erpDialog.itemId) {
      await updateErpStockSyncConfig(erpDialog.itemId, erpDialog.form);
      ElMessage.success("ERP同步配置已更新");
    } else {
      await createErpStockSyncConfig(erpDialog.form);
      ElMessage.success("ERP同步配置已新增");
    }
    erpDialog.visible = false;
    await Promise.all([fetchErpConfigs(), fetchErpJobs()]);
  } finally {
    saving.value = false;
  }
}

async function submitMappingDialog() {
  const errorMessage = validateMappingForm();
  if (errorMessage) {
    ElMessage.warning(errorMessage);
    return;
  }
  if (!mappingDrawer.configId) {
    ElMessage.warning("缺少 ERP 配置");
    return;
  }

  saving.value = true;
  try {
    if (mappingDialog.isEdit && mappingDialog.itemId) {
      await updateErpStockSyncMapping(mappingDrawer.configId, mappingDialog.itemId, mappingDialog.form);
      ElMessage.success("仓区映射已更新");
    } else {
      await createErpStockSyncMapping(mappingDrawer.configId, mappingDialog.form);
      ElMessage.success("仓区映射已新增");
    }
    mappingDialog.visible = false;
    await fetchMappings();
  } finally {
    saving.value = false;
  }
}

async function handleDeleteCaptcha(row) {
  await ElMessageBox.confirm(`确定删除“${row.provider_name}”吗？`, "删除打码平台配置", {
    confirmButtonText: "删除",
    cancelButtonText: "取消",
    type: "warning"
  });
  await deleteCaptchaPlatformConfig(row.id);
  ElMessage.success("打码平台配置已删除");
  await fetchCaptchaConfigs();
}

async function handleDeleteExpress(row) {
  await ElMessageBox.confirm(`确定删除“${row.provider_name}”吗？`, "删除快递100配置", {
    confirmButtonText: "删除",
    cancelButtonText: "取消",
    type: "warning"
  });
  await deleteExpressConfig(row.id);
  ElMessage.success("快递100配置已删除");
  await fetchExpressConfigs();
}

async function handleDeleteTransit(row) {
  await ElMessageBox.confirm(`确定删除中转仓模板“${row.provider_name}”吗？`, "删除物流中转仓", {
    confirmButtonText: "删除",
    cancelButtonText: "取消",
    type: "warning"
  });
  await deleteTransitWarehouseConfig(row.id);
  ElMessage.success("中转仓配置已删除");
  await Promise.all([fetchTransitConfigs(), fetchTransitSyncLogs()]);
}

async function handleDeleteShipping(row) {
  await ElMessageBox.confirm(`确定删除“${row.company_name}”吗？`, "删除快递公司", {
    confirmButtonText: "删除",
    cancelButtonText: "取消",
    type: "warning"
  });
  await deleteShippingCompany(row.id);
  ElMessage.success("快递公司已删除");
  await fetchShippingCompanies();
}

async function handleDeleteErp(row) {
  await ElMessageBox.confirm(`确定删除“${row.provider_name}”吗？这会同时删除仓区映射和同步日志。`, "删除ERP配置", {
    confirmButtonText: "删除",
    cancelButtonText: "取消",
    type: "warning"
  });
  await deleteErpStockSyncConfig(row.id);
  ElMessage.success("ERP同步配置已删除");
  await Promise.all([fetchErpConfigs(), fetchErpJobs()]);
}

async function handleDeleteMapping(row) {
  await ElMessageBox.confirm(`确定删除外部仓区“${row.external_warehouse_name}”的映射吗？`, "删除仓区映射", {
    confirmButtonText: "删除",
    cancelButtonText: "取消",
    type: "warning"
  });
  await deleteErpStockSyncMapping(mappingDrawer.configId, row.id);
  ElMessage.success("仓区映射已删除");
  await fetchMappings();
}

async function handleManualSync(row) {
  syncingConfigId.value = row.id;
  try {
    const response = await triggerErpStockSync(row.id);
    ElMessage.success(`同步已执行：${jobStatusLabel(response.status)}`);
    erpJobQuery.page = 1;
    erpJobQuery.config_id = row.id;
    await fetchErpJobs();
  } finally {
    syncingConfigId.value = null;
  }
}

async function handleShippingCompanyImportChange(uploadFile) {
  const raw = uploadFile.raw;
  if (!raw) {
    return;
  }
  shippingImporting.value = true;
  try {
    const response = await importShippingCompanies(raw, true);
    ElMessage.success(`导入完成：新增 ${response.created_count} 条，更新 ${response.updated_count} 条，跳过 ${response.skipped_count} 条`);
    await fetchShippingCompanies();
  } finally {
    shippingImporting.value = false;
  }
}

onMounted(async () => {
  await Promise.all([
    fetchExpressConfigs(),
    fetchTransitConfigs(),
    fetchTransitSyncLogs(),
    fetchShippingCompanies(),
    fetchErpConfigs(),
    fetchErpJobs(),
    fetchWarehouseRegions()
  ]);
});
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
  background: radial-gradient(circle at top right, rgba(60, 142, 255, 0.15), transparent 34%), rgba(255, 255, 255, 0.9);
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

.hero__intro p,
.stat-card__label,
.stat-card span,
.table-card__footer,
.section-header p,
.drawer-toolbar p {
  color: #6f7f97;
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
  font-size: 14px;
}

.content-card {
  padding: 18px;
  border-radius: 28px;
  border: 1px solid rgba(219, 230, 247, 0.95);
  background: rgba(255, 255, 255, 0.84);
  box-shadow: 0 20px 44px rgba(71, 104, 156, 0.08);
}

.toolbar,
.drawer-toolbar,
.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.toolbar {
  margin-bottom: 16px;
}

.toolbar__search {
  max-width: 420px;
}

.toolbar__search :deep(.el-input__wrapper),
.toolbar__mini :deep(.el-input__wrapper) {
  min-height: 44px;
  border-radius: 14px;
  box-shadow: none;
  border: 1px solid #dce6f5;
}

.toolbar__mini {
  width: 220px;
}

.toolbar__actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.toolbar__primary {
  min-width: 170px;
}

.erp-layout {
  display: grid;
  gap: 18px;
}

.table-card {
  border: 1px solid #e1eaf8;
  border-radius: 24px;
}

.transit-log-card {
  margin-top: 18px;
}

.table-card :deep(.el-card__body) {
  padding: 0;
}

.table-card :deep(.el-table),
.drawer-table {
  --el-table-border-color: #eef3fb;
  --el-table-header-bg-color: #fbfdff;
  --el-table-row-hover-bg-color: #f6faff;
}

.table-card :deep(.el-table th.el-table__cell),
.drawer-table :deep(th.el-table__cell) {
  color: #6d7d96;
  font-weight: 700;
}

.table-card :deep(.el-table td.el-table__cell),
.table-card :deep(.el-table th.el-table__cell),
.drawer-table :deep(td.el-table__cell),
.drawer-table :deep(th.el-table__cell) {
  padding: 18px 0;
}

.table-card__footer {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px 12px;
  font-size: 14px;
  border-top: 1px solid #eef3fb;
}

.pager {
  display: flex;
  justify-content: flex-end;
  padding: 0 20px 18px;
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

.status-pill.is-warn {
  color: #c97d1c;
  background: rgba(232, 176, 58, 0.16);
}

.status-pill.is-error {
  color: #d14343;
  background: rgba(241, 85, 85, 0.14);
}

.table-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.table-actions--wide {
  flex-wrap: wrap;
}

.balance-fallback {
  color: #8a99ad;
}

.full-width {
  width: 100%;
}

.field-tip {
  margin-left: 12px;
  color: #70829a;
}

.field-inline {
  display: flex;
  align-items: center;
}

.drawer-toolbar {
  margin-bottom: 16px;
}

.drawer-toolbar strong,
.section-header strong {
  color: #17263d;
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

  .toolbar,
  .drawer-toolbar,
  .section-header {
    flex-direction: column;
    align-items: stretch;
  }

  .toolbar__search,
  .toolbar__mini {
    max-width: none;
    width: 100%;
  }

  .toolbar__actions {
    justify-content: flex-end;
    flex-wrap: wrap;
  }

  .table-card__footer,
  .pager {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
