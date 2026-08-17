# SKU Data Permissions Plan

## Goal

Add fine-grained user data permissions by country, ERP warehouse region, warehouse address, SKU, and color. These permissions must control product selection, Excel import/export flows, order creation, order list/detail visibility, and inventory queries.

## Core Rule

- `admin` users have full data access by default.
- Non-admin users are limited by assigned data permissions.
- Order visibility is based on assigned SKU data permissions, not only on `submit_user_id`.
- A user should see orders containing SKUs they are authorized to access, even when those orders were created by another user.
- Editing permissions remain separate from viewing permissions unless changed later.

## Permission Dimensions

- `country`
- `erp_warehouse_region`
- `erp_warehouse_address`
- `product_code`
- `color`

Because SKU can have multiple colors, permission matching must include both `product_code` and `color`.

## Permission Levels

- Country-level: all warehouse regions, warehouse addresses, and SKUs under one country.
- Warehouse-region-level: all warehouse addresses and SKUs under one country + ERP warehouse region.
- Warehouse-address-level: all SKUs under one country + ERP warehouse region + warehouse address.
- SKU-level: exact country + ERP warehouse region + warehouse address + SKU + color.

## Phase 1: Data Model
Status: complete

- Add table `sys_user_data_permission`.
- Suggested columns:
  - `id`
  - `user_id`
  - `country`
  - `erp_warehouse_region`
  - `erp_warehouse_address`
  - `product_code`
  - `color`
  - `status`
  - `created_at`
  - `updated_at`
- Use nullable lower-level fields to represent broad permissions, or add `permission_type` if explicit scope names are preferred.
- Add SQLAlchemy model and include it in model imports.
- Add SQL migration patch.

## Phase 2: Permission Service
Status: complete

- Add central service, suggested file: `backend/app/services/user_data_permission_service.py`.
- Required functions:
  - List a user's permissions.
  - Check whether a user can access a specific country + warehouse + SKU/color.
  - Apply permission filters to product queries.
  - Apply permission filters to order queries.
  - Apply permission filters to inventory queries.
  - Build a permission assignment tree for admin UI.
- Business modules should call this service instead of duplicating permission predicates.

## Phase 3: Admin Management API
Status: complete

- Add admin-only APIs:
  - `GET /users/{user_id}/data-permissions`
  - `PUT /users/{user_id}/data-permissions`
  - `GET /users/data-permission-tree`
- The permission tree should group data as:
  - country
  - ERP warehouse region
  - warehouse address
  - SKU/color

## Phase 4: Admin Management UI
Status: complete

- Add a "Data Permissions" action in user management.
- Use a tree selector grouped by country -> ERP warehouse region -> warehouse address -> SKU/color.
- Selecting a parent node grants all children.
- Admin users should show a clear "full access by default" state.

## Phase 5: Product Selection Permissions
Status: complete

- `GET /configs/order-available-products` must return only SKUs allowed for the current user.
- If the current user has no matching permissions, return an empty product tree.
- Admin users keep the current full result.

## Phase 6: Excel Import Permissions
Status: complete

- `GET /orders/import-template` must include only SKUs allowed for the current user.
- `POST /orders/import` must validate each parsed row against the current user's permissions.
- Unauthorized rows must return row-level errors and must not be accepted into the parsed item list.

## Phase 7: Order Creation Permissions
Status: complete

- `POST /orders/batch` must validate every submitted order item against current user permissions.
- Unauthorized SKUs must be rejected by the backend even if the frontend request is manually crafted.
- Admin users keep current behavior.

## Phase 8: Order List and Detail Permissions
Status: complete

- Replace the current non-admin list filter `submit_user_id = current_user.id`.
- Order list must show orders where at least one order item matches the user's assigned data permissions.
- Order detail must use the same visibility rule as the list.
- For multi-SKU orders, non-admin users should only see authorized order item rows in detail unless the product decision later requires showing the full order.
- Sensitive purchasing fields should continue to follow existing role-based hiding rules.

## Phase 9: Inventory Permissions
Status: complete

- `GET /inventory` must filter rows by country + ERP warehouse region + warehouse address + SKU/color permissions.
- Any inventory export or template exposed to restricted users must use the same filter.
- Admin users keep full inventory visibility.

## Phase 10: Verification
Status: partial

- Verify product selection hides unauthorized SKUs.
- Verify import template contains only authorized SKUs.
- Verify Excel import returns row-level errors for unauthorized SKUs.
- Verify order creation rejects unauthorized SKUs.
- Verify order list shows orders matching assigned SKU permissions, including orders created by other users.
- Verify order detail opens for authorized orders and hides unauthorized item rows if partial visibility is implemented.
- Verify inventory query hides unauthorized rows.
