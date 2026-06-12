-- ERP 仓库地区历史数据回填所属国家
-- 使用方式：
-- 1. 把下面 mapping 子查询里的示例仓区/国家替换成你自己的实际数据
-- 2. 先执行最下方的 SELECT 预览
-- 3. 确认无误后执行 UPDATE

UPDATE biz_config_option target
JOIN (
  SELECT '马来西亚本土仓' AS warehouse_region, '马来西亚' AS country_value
  UNION ALL
  SELECT '马来西亚跨境仓', '马来西亚'
  UNION ALL
  SELECT '泰国本土仓', '泰国'
  UNION ALL
  SELECT '泰国跨境仓', '泰国'
  UNION ALL
  SELECT '菲律宾本土仓', '菲律宾'
  UNION ALL
  SELECT '菲律宾跨境仓', '菲律宾'
) mapping
  ON mapping.warehouse_region = target.config_value
SET target.country_value = mapping.country_value
WHERE target.config_type = 'warehouse_region';


-- 回填结果预览
SELECT
  id,
  config_value AS warehouse_region,
  country_value,
  status,
  sort_no
FROM biz_config_option
WHERE config_type = 'warehouse_region'
ORDER BY sort_no ASC, id ASC;


-- 检查还有哪些仓区没有补国家
SELECT
  id,
  config_value AS warehouse_region,
  status,
  sort_no
FROM biz_config_option
WHERE config_type = 'warehouse_region'
  AND (country_value IS NULL OR country_value = '')
ORDER BY sort_no ASC, id ASC;
