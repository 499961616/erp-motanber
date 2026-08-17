# Findings

## 2026-08-14

- Current user permissions are role-based only: `user`, `purchaser`, `admin`.
- Current order list restricts non-admin/non-purchaser users by `submit_user_id = current_user.id`.
- New requirement: order list/detail must be based on assigned SKU data permissions, not only self-created orders.
- First batch must cover product selection, order Excel template, Excel parse validation, order creation, order list/detail, and inventory query.
- Permission matching must include `country`, `erp_warehouse_region`, `erp_warehouse_address`, `product_code`, and `color`.
