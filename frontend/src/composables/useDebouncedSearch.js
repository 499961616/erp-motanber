import { watch } from "vue";

/**
 * 为多个筛选字段创建防抖搜索
 * @param {import('vue').Ref[]} sources - 要监听的响应式引用数组
 * @param {Function} fetchFn - 触发时的回调（通常重置页码并拉取数据）
 * @param {number} debounceMs - 防抖延迟（毫秒），默认 300
 */
export function useDebouncedSearch(sources, fetchFn, debounceMs = 300) {
  let timer = null;

  watch(sources, () => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      fetchFn();
    }, debounceMs);
  });

  function cancel() {
    if (timer) {
      clearTimeout(timer);
      timer = null;
    }
  }

  return { cancel };
}
