# Progress

## 2026-08-14

- Read existing order, order item, inventory stock, inventory transaction models.
- Confirmed purchase confirmation flow in `apply_order_action`.
- Confirmed inventory adjustment flow has row lock and insufficient stock guard.
- Wrote first-pass implementation plan for adding factory existing stock deduction to the order flow.
- Updated plan after user clarified factory stock is SKU-level only and comes from product management claim/selection.
- Updated plan after user clarified order creation should freeze stock even before purchase confirmation.

## 2026-08-15

- Added backend supplier stock models, schemas, service, and API routes.
- Added SQL patch for `biz_supplier_stock` and `biz_supplier_stock_txn`.
- Added frontend supplier stock API and `SupplierStockPage.vue`.
- Updated sidebar inventory menu to include ERP库存管理 and 供货商现货库存管理.
- Added ERP inventory row action to claim a SKU into supplier spot stock for a selected supplier.
- Verification passed: `python -m compileall backend\app` and `npm run build`.
- Moved supplier spot stock claim entry from ERP inventory to product management after user clarified supplier stock is domestic supplier-side stock without country/warehouse dimensions.
- Verification passed after moving claim entry: `python -m compileall backend\app` and `npm run build`.
- Added supplier stock summaries to product catalog responses so one SKU can show multiple supplier-specific stock rows in product management.
- Updated product management table to display each supplier's current, frozen, and available stock; search now also matches supplier names.
- Verification passed after supplier summary update: `python -m compileall backend\app` and `npm run build`.
- Added product images to supplier spot stock list rows, sourced from product management by product id or SKU/color lookup.
- Verification passed after supplier stock image update: `python -m compileall backend\app` and `npm run build`.
- Added order supplier stock selection to the new-order item cards and auto-locks the order supplier when spot stock is selected.
- Added `biz_order_item.supplier_stock_id` and `biz_order_supplier_stock_deduction` locally and in SQL scripts.
- Added backend order creation freeze, purchase-confirm deduction, and cancel/void release flows for supplier spot stock.
- Verification passed after order supplier stock flow: `python -m compileall backend\app` and `npm run build`.
- Fixed purchase confirmation/edit save Network Error caused by multi-item update permission checks treating dumped item dicts as objects.
- Restarted local backend container and verified `/health` returns ok.
- Fixed Network Error on supplier-spot-stock orders when order detail save attempted to delete order items referenced by supplier stock freeze records.
- Added supplier spot stock display in order detail item rows, showing supplier name, frozen/deducted/released status, and quantity.
- Changed supplier-spot-stock purchase confirmation flow to jump directly to `FACTORY_SHIPPED` after deduction instead of entering scheduling/production.
- Corrected existing local supplier-spot-stock order `ORD202608152356280697068` from `IN_PRODUCTION` to `FACTORY_SHIPPED`.

## 2026-08-16

- Smoke-tested supplier spot stock order flow through backend service layer.
- Passed: order creation freezes stock, purchase confirmation deducts stock and jumps to `FACTORY_SHIPPED`.
- Passed: cancel before purchase confirmation releases frozen stock.
- Passed: insufficient available supplier stock blocks order creation with `SUPPLIER_STOCK_AVAILABLE_NOT_ENOUGH`.
- Passed: one order mixing supplier spot stock from different suppliers is blocked with `SUPPLIER_STOCK_SUPPLIER_CONFLICT`.
- Passed: supplier-stock order detail item amount/remark edits do not break existing freeze rows; quantity/SKU changes remain blocked.
- Verified: backend compile, frontend build, and `/health` all pass.
- Optimized supplier-stock reversals and edits: `VOID_ORDER` now reverses deducted supplier stock with `ORDER_REVERSE`, and unconfirmed frozen supplier-stock orders can change item quantity/stock by releasing and refreezing.
- Optimized Excel import: template now includes supplier spot stock columns plus a supplier stock reference sheet; import parsing can carry `supplier_stock_id` into order items.
- Smoke-tested optimized paths: edit refreeze, confirm deduct, void reverse, template generation, and import parsing all pass.
- Starting production sync to Portainer server `192.168.50.143:9000`; backup required before any deploy changes.
- Created production backup directory `backups/server_sync_20260816_101333` with container inspect files, image list, Portainer stack file, local compose files, and `logistics_system_before.sql`.
- Created clean production database backup `backups/server_sync_20260816_101333/logistics_system_before_clean.sql`.
- Applied supplier spot stock schema patches on production MySQL and verified the new tables/columns exist.
- Built and loaded production images `logistics-backend:20260816-supplier-stock` and `logistics-frontend:20260816-supplier-stock` through Portainer Docker API.
- Switched production containers to the new images, keeping old backend/frontend containers as `*-backup-20260816101333`.
- Verified production after sync: backend `/health` returns ok, frontend returns HTTP 200, MySQL remains healthy, and supplier stock schema is present.
- Synced production database back to local: backed up local DB to `backups/server_to_local_20260816_104342/local_before_import.sql`, imported `server_latest.sql`, and verified local backend health plus key table counts.
- Fixed local order visibility bug where country-permission users could see orders in the list that failed detail access with `Order not found`; the list SQL now correlates permission checks to the current order item, and regression script shows zero list/detail mismatches for user `林良峰`.
- Deployed the order visibility permission fix to server backend as `logistics-backend:20260816-permission-fix`; kept previous backend as `logistics-backend-backup-20260816110930` and verified server health plus zero list/detail permission mismatches.
- Updated local data-permission rules so purchasers have the same full order/inventory/product data visibility as admins, while normal users remain filtered by assigned country/SKU scopes; verified purchaser accounts see 33/33 orders and 101/101 inventory rows locally.
- Deployed purchaser full data visibility to server backend as `logistics-backend:20260816-purchaser-full-access`; kept previous backend as `logistics-backend-backup-20260816113648` and verified purchasers see 33/33 orders plus 101/101 inventory rows while normal user `林良峰` remains filtered.
