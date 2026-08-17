<template>
  <div class="pagination-bar">
    <el-pagination
      v-model:current-page="currentPage"
      v-model:page-size="currentPageSize"
      layout="total, sizes, prev, pager, next"
      :page-sizes="pageSizes"
      :total="total"
      @current-change="$emit('change')"
      @size-change="$emit('change')"
    />
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  page: { type: Number, required: true },
  pageSize: { type: Number, default: 50 },
  total: { type: Number, default: 0 },
  pageSizes: { type: Array, default: () => [10, 20, 50, 100] }
});

const emit = defineEmits(["update:page", "update:pageSize", "change"]);

const currentPage = computed({
  get: () => props.page,
  set: (val) => emit("update:page", val)
});
const currentPageSize = computed({
  get: () => props.pageSize,
  set: (val) => emit("update:pageSize", val)
});
</script>

<style scoped>
.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
