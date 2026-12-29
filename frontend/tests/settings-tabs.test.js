import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { runInNewContext } from "node:vm";
import { computed, reactive, ref } from "vue";

const source = await readFile(new URL("../src/views/BasicSettingsPage.vue", import.meta.url), "utf8");
const setup = source.split("<script setup>")[1].split("</script>")[0].replace(/^import [^;]+;/gm, "");

function page(tab, requests, getItems = async () => ({ items: [] })) {
  let switchTab, initial, mount;
  const state = runInNewContext(setup + "\n({loading, fetchConfigOptions})", {
    computed, reactive, ref, useRoute: () => ({ query: { tab } }), useRouter: () => ({}),
    watch(source, callback, options) {
      if (options?.immediate) {
        switchTab = callback;
        initial = callback(source());
      }
    },
    onMounted(fn) { mount = fn; },
    getProductCatalogList() { requests.push("product-catalog"); return getItems(); },
    getSettingConfigOptions(key) { requests.push(key); return getItems(); }
  });
  return { ...state, switchTab, ready: Promise.all([initial, mount?.()]) };
}

for (const tab of ["product-catalog", "supplier", "country_type", "warehouse_region"]) {
  test(`settings first load: ${tab}`, async (t) => {
    const requests = [];
    const current = page(tab, requests);
    await current.ready;
    t.diagnostic(JSON.stringify(requests));
    assert.deepEqual(requests, tab === "warehouse_region" ? [tab, "country_type"] : [tab]);
    await current.switchTab("warehouse_region");
    await current.switchTab("country_type");
    await current.switchTab(tab);
    assert.equal(requests.filter(key => key === "country_type").length, 1);
    assert.equal(requests.filter(key => key === "warehouse_region").length, 1);
    await current.fetchConfigOptions("country_type");
    assert.equal(requests.filter(key => key === "country_type").length, 2);
  });
}

test("settings retries failed requests and reuses a pending country request", async () => {
  const requests = [];
  const current = page("country_type", requests, async () => {
    if (requests.length === 1) throw new Error("offline");
    return { items: [] };
  });
  await assert.rejects(current.ready, /offline/);
  assert.equal(current.loading.country_type, false);
  const warehouse = current.switchTab("warehouse_region");
  assert.equal(current.loading.country_type, true);
  await current.switchTab("country_type");
  await warehouse;
  assert.deepEqual(requests, ["country_type", "warehouse_region", "country_type"]);
});
