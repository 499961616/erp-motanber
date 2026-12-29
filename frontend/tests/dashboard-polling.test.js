import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { runInNewContext } from "node:vm";
import { computed, reactive, ref } from "vue";

const source = await readFile(new URL("../src/views/DashboardPage.vue", import.meta.url), "utf8");
const setup = source.split("<script setup>")[1].split("</script>")[0].replace(/^import [^;]+;/gm, "");

for (const leaveEarly of [true, false]) {
  test(`dashboard stops polling when leaving ${leaveEarly ? "before" : "after"} initial load`, async (t) => {
    t.mock.timers.enable({ apis: ["setInterval"] });
    const requests = { overview: 0, notifications: 0, options: 0 };
    let mount, unmount, finish;
    const options = new Promise((resolve) => { finish = resolve; });
    runInNewContext(setup, {
      computed, reactive, ref,
      onMounted(fn) { mount = fn; },
      onBeforeUnmount(fn) { unmount = fn; },
      useRouter: () => ({}),
      hasAnyRole: () => true,
      window: { localStorage: { getItem: () => null }, setInterval, clearInterval },
      getDashboardOverview() { requests.overview++; return {}; },
      getNotifications() { requests.notifications++; return {}; },
      getOrderFormOptions() { requests.options++; return options; }
    });

    const loading = mount();
    if (leaveEarly) unmount();
    finish({});
    await loading;
    if (!leaveEarly) {
      t.mock.timers.tick(60_000);
      assert.deepEqual(requests, { overview: 2, notifications: 2, options: 1 });
      unmount();
    }
    const atExit = { ...requests };
    t.mock.timers.tick(180_000);
    t.diagnostic(`At exit ${JSON.stringify(atExit)}, three minutes later ${JSON.stringify(requests)}`);
    assert.deepEqual(requests, atExit);
  });
}
