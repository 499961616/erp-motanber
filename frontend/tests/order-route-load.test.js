import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { runInNewContext } from "node:vm";
import { reactive, ref, watch, nextTick } from "vue";

const page = await readFile(new URL("../src/views/OrderListPage.vue", import.meta.url), "utf8");
const section = (start, end) => page.slice(page.indexOf(start), page.indexOf(end, page.indexOf(start)));
const code = [
  section("const query = reactive({", "const pendingDetailRequest"),
  section("function applyFiltersFromRouteQuery()", "const form = reactive"),
  section("async function fetchOrders()", "async function refreshDetailState"),
  section("onMounted(async () => {", "</script>"),
  "query"
].join("\n");

for (const filters of [
  {},
  { order_start_date: "2026-12-29", order_end_date: "2026-12-29" },
  { current_status: "WAIT_PURCHASE_CONFIRM", order_no: " A " }
]) {
  test("order list loads once for " + JSON.stringify(filters), async t => {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const calls = [];
    let mount;
    const query = runInNewContext(code, {
      reactive, ref, watch, nextTick, setTimeout, clearTimeout,
      route: { query: filters }, onMounted(fn) { mount = fn; },
      loading: ref(false), orders: ref([]), total: ref(0),
      fetchOrderFormOptions() {}, openFactoryPreorderRequestFromRoute() {},
      openOrderDetailFromRouteQuery() {}, getOrderList(params) { calls.push(params); return {}; }
    });
    await mount();
    t.mock.timers.tick(300);
    t.diagnostic("Initial requests: " + calls.length);
    assert.equal(calls.length, 1);
    assert.equal(calls[0].order_start_date, filters.order_start_date);
    assert.equal(calls[0].order_end_date, filters.order_end_date);
    if (filters.current_status) {
      assert.equal(calls[0].current_status, "CREATED");
      assert.equal(calls[0].purchase_confirm_status, "0");
      assert.equal(calls[0].keyword, "A");
    }
    query.keyword = "bag";
    await nextTick();
    t.mock.timers.tick(299);
    assert.equal(calls.length, 1);
    t.mock.timers.tick(1);
    assert.equal(calls.length, 2);
    assert.equal(calls[1].keyword, "bag");
  });
}
