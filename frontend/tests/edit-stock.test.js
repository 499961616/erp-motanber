import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { runInNewContext } from "node:vm";
import { computed, nextTick, reactive, ref, watch } from "vue";
import { buildSkuKey, normalizeSkuKeyPart } from "../src/utils/common.js";

const source = await readFile(new URL("../src/views/OrderListPage.vue", import.meta.url), "utf8");
const section = (start, end) => source.slice(source.indexOf(start), source.indexOf(end, source.indexOf(start)));
const setup = [
  section("function buildInventoryLookupKey", "function resetTrackingForm"),
  section("function handleBatchSkuChange", "function handleSkuChange"),
  section("function requestedPreorderAvailableQty", "async function openFactoryPreorderRequestFromRoute"),
  section("async function openEditDialog", "async function openDetailDrawer"),
  "({openEditDialog, handleCountryWarehousePathChange, handleBatchSkuChange})"
].join("\n");

for (const count of [1, 2]) {
  test(`edit ${count} SKU and switch warehouse`, async t => {
    const form = reactive({});
    const orderItems = ref([]);
    const calls = [];
    const screenshots = count === 1 ? [{ id: 9 }, { id: 4 }] : [];
    const existingScreenshots = ref([{ id: 99 }]);
    let requests = 0;
    const items = Array.from({ length: count }, (_, i) => ({ product_code: String(i), color: "red" }));
    const refs = Object.fromEntries(("requestedPreorder isEdit editingId editingPurchaseConfirmed editingPurchaseSource " +
      "editingRequestedPreorderId editingRequestedPreorderCountry deletingAttachmentId editingItemCount " +
      "selectedCountryWarehousePath editTransferScreenshots productOptionsLoading selectedSkuKey dialogVisible " +
      "formRef singleProductKeyword canManageCommercialFields").split(" ").map(name => [name, ref(null)]));
    const page = runInNewContext(setup, {
      ...refs, existingScreenshots, form, orderItems, formOptions: {}, productOptionsRequestToken: 0,
      watch, reactive, normalizeSkuKeyPart, buildSkuKey,
      isMultiItemEdit: computed(() => refs.isEdit.value && refs.editingItemCount.value > 1),
      getOrderDetail: async () => ({ screenshot_files: screenshots, order_items: items, country: "MY", erp_warehouse_region: "R", erp_warehouse_address: "A" }),
      getInventoryStocks(params) { calls.push(params); return new Promise(() => {}); },
      getOrderAvailableProducts: async () => [],
      getSkuOptionsForItem: () => [{ ...items[0], value: "sku" }],
      resetScreenshotState() {}, syncSkuSelectionFromForm() {},
      async getOrderAttachments() { requests++; return { items: screenshots }; }
    });
    await page.openEditDialog({ id: 1 });
    assert.deepEqual(existingScreenshots.value, screenshots);
    t.diagnostic("Extra screenshot requests: " + requests);
    assert.equal(requests, 0);
    const initial = calls.length;
    page.handleCountryWarehousePathChange(["MY", "R", "B"]);
    await nextTick();
    assert.equal(calls.length, initial);
    assert.equal(orderItems.value[0].product_code, "");
    if (count === 2) {
      page.handleBatchSkuChange(orderItems.value[0], "sku");
      assert.equal(calls.at(-1).external_warehouse_name, "B");
      assert.equal(calls.length, initial + 1);
    }
    t.diagnostic("Cold edit requests: " + initial);
    assert.equal(initial, count === 1 ? 0 : count);
  });
}
