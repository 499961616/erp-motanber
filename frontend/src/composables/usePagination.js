import { ref } from "vue";

/**
 * 通用分页组合式函数
 * @param {Function} fetchFn - 数据获取函数
 * @param {number} defaultPageSize - 默认每页条数
 */
export function usePagination(fetchFn, defaultPageSize = 50) {
  const page = ref(1);
  const pageSize = ref(defaultPageSize);
  const total = ref(0);

  function handlePageChange(newPage) {
    page.value = newPage;
    fetchFn();
  }

  function handleSizeChange(newSize) {
    pageSize.value = newSize;
    page.value = 1;
    fetchFn();
  }

  function reset() {
    page.value = 1;
  }

  return { page, pageSize, total, handlePageChange, handleSizeChange, reset };
}
