# 工厂现货库存功能规划

## Goal
在现有下单流程中增加“工厂现货库存”：采购或管理员从产品管理中选择/认领可作为工厂现货的 SKU，并维护该 SKU 的现有库存。运营下单保存订单时先冻结对应现货数量；订单同意/采购确认后，再把冻结数量正式扣减为出库；订单取消或作废时释放冻结库存，避免多个订单抢同一批现货。

## Confirmed Product Decisions
- 工厂库存不按国家、ERP 仓区、工厂/仓库地址区分。
- 工厂库存只按产品 SKU 信息维护。
- 工厂现货 SKU 从产品管理中选择/认领。
- 只有采购和管理员可以新增、认领、更新现有库存。
- 运营可以查看工厂现货库存，并在下单时参考库存。
- 订单未同意时不正式扣库存，但要冻结当前下单数量。
- 订单同意/采购确认时，把冻结库存转为正式扣减。
- 订单取消、作废或确认前删除时，释放冻结库存。
- 任意 SKU 可用库存不足时，下单保存失败，不做部分冻结。

## Factory Stock Table
Status: proposed

建议新增独立表 `biz_factory_stock`，不要复用现有按国家/仓区分维度的 `biz_inventory_stock`。

字段：
- `id`
- `product_id`：关联产品管理表，便于从产品管理认领。
- `product_code`：SKU。
- `product_name`：产品名称，建议冗余快照。
- `color`：颜色。
- `current_qty`：现有库存。
- `frozen_qty`：已冻结库存。
- `available_qty`：可用库存，建议后端返回计算值 `current_qty - frozen_qty`，数据库可不落字段。
- `remark`：备注。
- `status`：启用/停用。
- `created_by`
- `updated_by`
- `created_at`
- `updated_at`

唯一约束：
- `product_code + color`

可选增强字段：
- `last_stock_in_at`：最近入库时间。
- `last_stock_out_at`：最近出库时间。

## Factory Stock Transaction Table
Status: proposed

建议新增流水表 `biz_factory_stock_txn`。

字段：
- `id`
- `stock_id`
- `product_code`
- `product_name`
- `color`
- `change_type`：`INITIAL` / `IN` / `OUT` / `ADJUST` / `ORDER_FREEZE` / `ORDER_UNFREEZE` / `ORDER_DEDUCT` / `ORDER_REVERSE`
- `change_qty`
- `before_qty`
- `after_qty`
- `before_frozen_qty`
- `after_frozen_qty`
- `order_id`
- `order_item_id`
- `biz_remark`
- `operator_id`
- `operator_name`
- `created_at`

## Order Deduction Table
Status: proposed

建议新增订单扣减明细表 `biz_order_factory_stock_deduction`，用于幂等和审计。

字段：
- `id`
- `order_id`
- `order_item_id`
- `stock_id`
- `product_code`
- `product_name`
- `color`
- `deduct_qty`
- `txn_id`
- `deduct_status`：`FROZEN` / `DEDUCTED` / `RELEASED` / `REVERSED`
- `frozen_at`
- `deducted_at`
- `released_at`
- `reversed_at`
- `created_at`
- `updated_at`

唯一约束：
- `order_id + order_item_id + stock_id`

## Product Management Flow
Status: proposed

1. 产品管理中增加“认领为工厂现货”操作。
2. 采购/管理员点击后创建或启用 `biz_factory_stock` 记录。
3. 如果该 SKU + 颜色已存在工厂库存，提示已认领，不重复创建。
4. 工厂库存列表中维护现有库存。
5. 停用工厂现货 SKU 后，运营下单不再展示为可用现货，但历史订单和流水保留。

## Permission Rules
Status: proposed

- 管理员：可认领、编辑库存、调整库存、停用、查看流水。
- 采购：可认领、编辑库存、调整库存、查看流水。
- 运营/普通用户：可查看启用的工厂现货库存；下单时可参考，但不能改库存。

## Order Flow
Status: proposed

1. 运营新建订单，选择商品 SKU、颜色、数量。
2. 前端展示该 SKU + 颜色的工厂现货库存。
3. 如果运营选择“使用工厂现货”，订单明细保存 `factory_stock_id` 或 `use_factory_stock`。
   - 选择供货商现货后，整单 `supplier_name` 自动设置为该现货对应供货商。
   - 自动设置后的“供应商/工厂”字段禁止手动修改。
   - 如果多商品订单选择了不同供货商的现货，第一版应阻止保存并提示需拆单，除非后续把供应商字段下沉到订单明细。
4. 保存订单时冻结库存：
   - 按 `factory_stock_id` 聚合数量。
   - 对对应 `biz_factory_stock` 行加锁。
   - 校验 `current_qty - frozen_qty >= order_qty`。
   - 增加 `frozen_qty`。
   - 写 `ORDER_FREEZE` 流水。
   - 写 `biz_order_factory_stock_deduction`，状态为 `FROZEN`。
5. 采购确认/订单同意时：
   - 查询订单明细。
   - 查询已冻结的扣减明细。
   - 对对应 `biz_factory_stock` 行加锁。
   - 校验冻结数量是否充足。
   - 减少 `current_qty`。
   - 减少 `frozen_qty`。
   - 写 `ORDER_DEDUCT` 流水。
   - 把扣减明细状态从 `FROZEN` 改为 `DEDUCTED`。
   - 扣减 `current_qty`。
   - 再完成订单确认。
6. 如果保存订单时可用库存不足，整单保存失败，返回具体 SKU、颜色、当前库存、冻结库存、可用库存、需要数量。
7. 如果订单确认前取消/作废：
   - 对已冻结库存执行释放。
   - 减少 `frozen_qty`。
   - 写 `ORDER_UNFREEZE` 流水。
   - 把扣减明细状态改为 `RELEASED`。

## Frontend Plan
Status: partially implemented

### 工厂库存页面
- 表格字段：供货商、SKU、产品名称、颜色、现有库存、冻结库存、可用库存、备注、状态、更新时间。
- 操作：编辑供货商/状态/备注、调整库存、查看流水。
- 入口：左侧“库存管理”下拉中的“供货商现货库存管理”。

### 产品管理页面
- 增加“认领为供货商现货”按钮。
- 管理员/采购从产品 SKU 直接认领到指定供货商。
- 认领时填写初始现货库存和备注。
- 一个 SKU + 颜色可以认领给多个供货商。
- 产品管理列表展示该 SKU + 颜色对应的每个供货商现货库存：现有、冻结、可用。

### ERP库存管理页面
- 不再从 ERP 库存管理认领供货商现货。
- ERP 库存按国家/仓区管理，供货商现货只按供货商 + SKU + 颜色管理。

### 下单页面
- 商品明细行显示“工厂现货库存 / 已冻结 / 可用库存”。
- 使用供货商现货后，下方“供应商/工厂”自动同步为对应供货商并锁定不可改。
- 一个订单多个商品如果选择了不同供货商现货，第一版提示拆单，避免整单供应商字段冲突。
- 保存订单时后端冻结库存；前端展示只作参考，最终以后端锁库存结果为准。
- 采购确认时把已冻结现货转为正式扣减。
- 取消/作废未确认订单时释放已冻结现货。

### 订单详情页
- 未确认：显示已冻结工厂现货。
- 已确认：显示已扣减数量和扣减流水。

## Open Questions
- “订单同意”是否就是当前系统里的 `CONFIRM_PURCHASE`？
- 下单时是否必须显式选择“使用工厂现货”，还是 SKU 有工厂库存就自动冻结？
- 采购确认后订单作废是否需要自动返库？建议第一版只自动释放未确认订单的冻结库存；已确认扣减后的返库单独做。
