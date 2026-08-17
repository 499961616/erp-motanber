# Progress

## 2026-08-14

- Created dedicated plan for SKU data permissions.
- Captured requirement that authorized SKU orders should appear in order list even if created by another user.
- Captured first-batch coverage: product selection, Excel template/import, order creation, order list/detail, and inventory query.
- Added `sys_user_data_permission` model and SQL patch.
- Added runtime schema creation for `sys_user_data_permission` on backend startup.
- Added central `user_data_permission_service`.
- Added admin APIs and user management UI for assigning data permissions.
- Connected permission filtering to order-available products, order import template, order import parsing, order creation, order list/detail visibility, and inventory stock query.
- Verification passed: `python -m compileall backend\app`, `npm run build`, and direct import of the new permission/runtime services.
- Full API import smoke test is blocked in the local Python environment because `email_validator` is not installed for existing `EmailStr` schemas.
- Fixed order creation/edit form location options: `/configs/order-form-options` now filters countries, ERP warehouse regions, and warehouse addresses by the current user's data permissions, while admins still receive all locations.
- Fixed single-item edit SKU options to use the currently selected warehouse's authorized product tree instead of the global product tree.
- Verification passed after the location-filter fix: `python -m compileall backend\app`, `npm run build`, `docker compose up -d --build backend frontend`, and direct API smoke test for user 7 showed filtered order form options plus authorized products for a selected warehouse.
- Ran a full smoke test for the SKU data-permission module. The first run found that `POST /orders/batch` could create an order with a non-existent SKU when the user had broad location-level permission.
- Fixed order create/update validation so SKU + color must both exist in the selected country/ERP warehouse/address inventory and pass user data permission filtering. Removed the temporary test order created by the failing smoke run.
- Re-ran the full smoke test after rebuilding Docker: permission tree, user permissions, order form locations, available SKUs, import template, import parsing, invalid SKU rejection, order list/detail filtering, commercial field hiding, and inventory filtering all passed (`31 pass / 0 fail`).
