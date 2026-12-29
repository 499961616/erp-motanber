import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { runInNewContext } from "node:vm";
import { computed, nextTick, reactive, ref, watch } from "vue";
import { buildSkuKey, normalizeSkuKeyPart } from "../src/utils/common.js";

const source = await readFile(new URL("../src/views/InventoryPage.vue", import.meta.url), "utf8");
const setup = source.split("<script setup>")[1].split("</script>")[0].replace(/^import [^;]+;/gm, "");

function inventory(t, options = async () => ({}), stocks = () => ({})) {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const calls = [];
  let mount;
  const state = runInNewContext(setup + "\n({stockFilters, loadStocks, handleStockSearch, resetStockFilters})", {
    computed, nextTick, reactive, ref, watch, buildSkuKey, normalizeSkuKeyPart, setTimeout, clearTimeout,
    onMounted(fn) { mount = fn; },
    useRouter: () => ({}), useRoute: () => ({ name: "inventory", query: { low_stock_threshold: "5" } }),
    getCurrentUser: () => ({}), hasAnyRole: () => true, getOrderFormOptions: options,
    getInventoryStocks(params) { calls.push(params); return stocks(calls.length); }
  });
  return { ...state, mount, calls };
}

test("dashboard inventory filters and manual searches fetch once each", async (t) => {
  const page = inventory(t);
  await page.mount();
  t.mock.timers.tick(300);
  const counts = [page.calls.length];
  assert.equal(page.calls[0].low_stock_threshold, 5);
  for (const action of [page.resetStockFilters, page.resetStockFilters, page.handleStockSearch]) {
    page.calls.length = 0;
    if (action === page.handleStockSearch) page.stockFilters.keyword = "bag";
    await nextTick();
    await action();
    await nextTick();
    t.mock.timers.tick(300);
    counts.push(page.calls.length);
    assert.equal(page.calls[0].low_stock_threshold, undefined);
  }
  assert.equal(page.calls[0].keyword, "bag");
  t.diagnostic("mount, reset, empty reset, Enter: " + counts);
  assert.deepEqual(counts, [1, 1, 1, 1]);
});

test("slow options preserve the first search and pending user input", async (t) => {
  const options = Promise.withResolvers();
  const page = inventory(t, () => options.promise);
  const mounted = page.mount();
  await nextTick();
  t.mock.timers.tick(300);
  assert.equal(page.calls.length, 1);
  page.stockFilters.keyword = "red";
  await nextTick();
  options.resolve({});
  await mounted;
  t.mock.timers.tick(300);
  assert.deepEqual(page.calls.map(p => p.keyword), [undefined, "red"]);
});

test("failed options do not suppress the route filter search", async (t) => {
  const page = inventory(t, async () => { throw new Error("options"); });
  await assert.rejects(page.mount(), /options/);
  t.mock.timers.tick(300);
  assert.equal(page.calls.length, 1);
});

test("options finishing after a failed stock request trigger a retry", async (t) => {
  const options = Promise.withResolvers();
  const page = inventory(t, () => options.promise, async attempt => {
    if (attempt === 1) throw new Error("stocks");
    return {};
  });
  const mounted = page.mount();
  await nextTick();
  await assert.rejects(page.loadStocks(), /stocks/);
  options.resolve({});
  await mounted;
  t.mock.timers.tick(300);
  assert.deepEqual(page.calls.map(p => p.low_stock_threshold), [5, 5]);
});

test("options finishing during a stock request do not duplicate it", async (t) => {
  const options = Promise.withResolvers();
  const stocks = Promise.withResolvers();
  const page = inventory(t, () => options.promise, () => stocks.promise);
  const mounted = page.mount();
  await nextTick();
  t.mock.timers.tick(300);
  options.resolve({});
  await new Promise(resolve => setImmediate(resolve));
  stocks.resolve({});
  await mounted;
  assert.equal(page.calls.length, 1);
});
