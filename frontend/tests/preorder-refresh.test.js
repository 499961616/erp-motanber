import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { runInNewContext } from "node:vm";

const source = await readFile(new URL("../src/views/FactoryPreorderPage.vue", import.meta.url), "utf8");
const snippet = (start, end) => source.slice(source.indexOf(start), source.indexOf(end, source.indexOf(start)));
const code = [
  snippet("async function refreshDetail(", "async function openDetail("),
  snippet("async function submitRelease(", "function openStopDialog("),
  snippet("async function submitStop(", "function openPaymentDialog("),
  "({submitRelease, submitStop})"
].join("\n");

for (const action of ["submitRelease", "submitStop"]) {
  test(action + " refreshes the list without rereading detail", async t => {
    const detailDrawer = { data: { id: 7 } };
    const dialog = { visible: true, preorder_item_id: 2, quantity: 1, reason: "stop",
      max: 3, available_qty: 2, max_available_qty: 5 };
    const updated = { id: 7, items: [{ id: 2, available_qty: 2 }], remark: null };
    let reads = 0, lists = 0, writes = 0;
    function save(id, item, body) {
      writes++;
      assert.equal(id, 7);
      assert.equal(item, 2);
      assert.deepEqual({ ...body }, action === "submitRelease"
        ? { available_qty: 2, remark: null } : { quantity: 1, reason: "stop", remark: null });
      return updated;
    }
    const submit = runInNewContext(code, {
      detailDrawer, releaseDialog: dialog, stopDialog: dialog,
      releaseFactoryPreorderItem: save, stopFactoryPreorderItem: save,
      ElMessage: { success() {} }, loadList() { lists++; },
      getFactoryPreorder() { reads++; return { id: 7, items: updated.items }; }
    })[action];
    await submit();
    t.diagnostic(JSON.stringify({ writes, lists, reads }));
    assert.deepEqual(detailDrawer.data.items, updated.items);
    assert.equal(dialog.visible, false);
    assert.equal(dialog.saving, false);
    assert.deepEqual([writes, lists, reads], [1, 1, 0]);
    const pending = submit();
    detailDrawer.data = { id: 8 };
    await pending;
    assert.equal(detailDrawer.data.id, 8);
    assert.equal(lists, 2);
  });
}
