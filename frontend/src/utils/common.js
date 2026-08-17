/**
 * 公共工具函数
 * 提取自 OrderListPage、InventoryPage、BasicSettingsPage 等页面的重复代码
 */

/**
 * 格式化日期时间字符串，将 ISO 格式转为 "YYYY-MM-DD HH:mm:ss"
 */
export function formatDateTime(value) {
  if (!value) return "-";
  return String(value).replace("T", " ").slice(0, 19);
}

/**
 * 将后端相对路径转为完整可访问的 URL
 * 自动处理 VITE_API_BASE_URL（如 http://localhost:8000/api/v1 → http://localhost:8000）
 */
export function getPublicFileUrl(fileUrl) {
  if (!fileUrl) return "";
  if (/^https?:\/\//i.test(fileUrl)) return fileUrl;
  const fileBase = import.meta.env.VITE_FILE_BASE_URL;
  if (fileBase) return `${fileBase}${fileUrl}`;
  const apiBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
  const root = apiBase.replace(/\/api\/v1\/?$/, "");
  return `${root}${fileUrl}`;
}

/**
 * 触发浏览器下载 Blob 文件
 */
export function downloadBlob(blob, fileName) {
  const link = document.createElement("a");
  const objectUrl = URL.createObjectURL(blob);
  link.href = objectUrl;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(objectUrl);
}

/**
 * 标准化 SKU 标识的单个部分
 */
export function normalizeSkuKeyPart(value) {
  return String(value || "").trim().replace(/\s+/g, " ");
}

/**
 * 构建 SKU 唯一标识键：产品编码::颜色
 */
export function buildSkuKey(productCode, color = "") {
  const pc = normalizeSkuKeyPart(productCode);
  const c = normalizeSkuKeyPart(color);
  if (!pc && !c) return "";
  return `${pc}::${c}`;
}

/**
 * 解析多行/多分隔符的仓库地址字符串为数组
 * 支持换行、中英文逗号、中英文分号、竖线、斜杠等分隔符
 */
export function parseWarehouseAddresses(value) {
  return String(value || "")
    .split(/[\r\n,，;；/|]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}
