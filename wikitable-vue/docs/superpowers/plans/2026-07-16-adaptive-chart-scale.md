# Adaptive Comparison Chart Scale Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 仅当共享线性坐标把一侧有效柱形或趋势压缩到不可见像素时，自动切换为左右共享的 `log`/`symlog` 压缩刻度，并在预览、单侧完整图和合并图中保留原始值与趋势信息。

**Architecture:** 新增一个 CommonJS 纯函数模块，集中完成像素可见性检测、刻度决策、对数/对称对数变换、共享域计算和趋势变化计算。`CompareTable.vue` 只汇总已经统一归一化的左右数据；`SimpleChart.vue` 使用实际预览高度完成最终检测并用 D3 渲染；`FullChart.vue` 与 `MergedComparisonChart.vue` 复用同一决策和变换，不复制判定规则。普通数据沿用现有线性分支，饼图和堆叠比例图不参与此功能。

**Tech Stack:** Vue 3、D3 7、ECharts 5、CommonJS 纯函数模块、Node `assert` 源文件/函数级测试、Vue CLI production build。

## Global Constraints

- 仅支持桌面网页端；不增加移动端适配代码。
- 不做安全方面的重构或加固。
- 不修改属性提取、单位换算、币种换算或大模型调用流程。
- 不按 `Exchange rates`、GDP 或其他字段名称硬编码分支。
- 不以固定倍率作为唯一触发条件；必须根据共享线性域中的实际像素投影判断。
- 柱形阈值集中为 `MIN_VISIBLE_BAR_PX = 3`；趋势阈值集中为 `MIN_VISIBLE_TREND_PX = 4`；`SYMLOG_CONSTANT = 1`。
- 零值、真实水平线、无效数据和单点序列不能误触发压缩刻度。
- 触发后左右仍共享同一种刻度和同一个域；原始值必须保留在标签或 tooltip 中。
- 单值/分类柱图触发后使用点图，不在普通对数轴上绘制从零开始的柱形，也不伪造最小柱高。
- 普通线性模式不显示新增标识或模式控件。
- 只在触发权衡时显示“压缩刻度”，完整图只在触发时显示“自动优化 / 原始线性 / 趋势指数”。
- 保留 `FullChart.vue` 当前 `requestAnimationFrame` 延迟渲染与取消逻辑。
- 保留 `chartValueDisplay.js` 当前幂等归一化修复，不覆盖工作区中已有未提交修改。
- 除非用户明确要求，否则不执行 `git commit`、`git push` 或合并操作；每个任务结束只运行测试并检查 diff。

---

## File Map

- Create: `wikitable-vue/client/src/js/adaptiveChartScale.js` — 唯一的可见性检测、刻度决策、共享域、symlog 变换和趋势统计实现。
- Create: `wikitable-vue/client/tests/adaptiveChartScale.test.cjs` — 纯函数行为测试，覆盖设计文档列出的十类边界情况及变换可逆性。
- Modify: `wikitable-vue/client/src/components/compoents_base/CompareTable.vue` — 分别基于统一归一化预览值和完整图原始绘图值构建同尺度的左右共享 `scaleContext`。
- Modify: `wikitable-vue/client/src/components/compoents_base/SimpleChart.vue` — 使用实际容器高度完成检测，在线性柱/压缩点图/压缩折线间切换，并显示提示和变化率。
- Create: `wikitable-vue/client/tests/adaptiveChartPreview.test.cjs` — 预览组件接线与“不硬编码字段、不伪造最小柱高”回归测试。
- Modify: `wikitable-vue/client/src/components/compoents_base/FullChart.vue` — 增加触发时的三模式切换；log 使用 ECharts 原生对数轴，symlog 使用预变换值和逆变换格式化。
- Create: `wikitable-vue/client/tests/fullChartAdaptiveScale.test.cjs` — 完整图模式、原始值 tooltip、点图和渲染调度测试。
- Modify: `wikitable-vue/client/src/js/mergedComparisonData.js` — 输出合并图共享刻度上下文，不在数据层假定固定容器高度。
- Modify: `wikitable-vue/client/src/components/compoents_base/MergedComparisonChart.vue` — 按实际完整图高度检测并复用 log/symlog/index 渲染策略。
- Modify: `wikitable-vue/client/tests/mergedComparisonData.test.cjs` — 验证共享上下文由原始数值构成且原有合并数据语义不变。
- Create: `wikitable-vue/client/tests/mergedComparisonAdaptiveScale.test.cjs` — 合并图组件的刻度模式和点图接线测试。

---

### Task 1: 自适应刻度纯函数与边界测试

**Files:**
- Create: `wikitable-vue/client/tests/adaptiveChartScale.test.cjs`
- Create: `wikitable-vue/client/src/js/adaptiveChartScale.js`

**Interfaces:**
- Consumes: 数值数组、共享原始域 `[min, max]`、可绘制高度和图表类型。
- Produces:
  - `detectAdaptiveScale({ leftValues, rightValues, domain, drawableHeight, visualization }) -> ScaleDecision`
  - `adaptiveDomain(values, mode, fallbackDomain) -> [number, number]`
  - `scaleValue(value, mode) -> number | null`
  - `unscaleValue(value, mode) -> number | null`
  - `trendChange(points) -> TrendChange`
  - `trendIndexPoints(points) -> Array<TrendIndexPoint>`
  - 常量 `MIN_VISIBLE_BAR_PX`、`MIN_VISIBLE_TREND_PX`、`SYMLOG_CONSTANT`、`PREVIEW_DRAWABLE_HEIGHT`

`ScaleDecision` 的固定结构：

```js
{
  mode: "linear" | "log" | "symlog",
  constrainedSide: "left" | "right" | null,
  reason: "bar-below-visible-threshold" | "trend-below-visible-threshold" | null,
  diagnostics: {
    drawableHeight: number,
    leftMinPixels: number | null,
    rightMinPixels: number | null,
    leftTrendPixels: number | null,
    rightTrendPixels: number | null
  }
}
```

- [ ] **Step 1: 写入纯函数失败测试**

创建 `wikitable-vue/client/tests/adaptiveChartScale.test.cjs`：

```js
const assert = require("assert");
const {
  MIN_VISIBLE_BAR_PX,
  MIN_VISIBLE_TREND_PX,
  SYMLOG_CONSTANT,
  PREVIEW_DRAWABLE_HEIGHT,
  adaptiveDomain,
  detectAdaptiveScale,
  scaleValue,
  trendChange,
  trendIndexPoints,
  unscaleValue,
} = require("../src/js/adaptiveChartScale");

assert.strictEqual(MIN_VISIBLE_BAR_PX, 3);
assert.strictEqual(MIN_VISIBLE_TREND_PX, 4);
assert.strictEqual(SYMLOG_CONSTANT, 1);
assert.strictEqual(PREVIEW_DRAWABLE_HEIGHT, 58);

const visibleDespiteLargeRatio = detectAdaptiveScale({
  leftValues: [5],
  rightValues: [100],
  domain: [0, 100],
  drawableHeight: 84,
  visualization: "bar-chart",
});
assert.strictEqual(visibleDespiteLargeRatio.mode, "linear");
assert.strictEqual(visibleDespiteLargeRatio.reason, null);

const hiddenPositiveBar = detectAdaptiveScale({
  leftValues: [1],
  rightValues: [100],
  domain: [0, 100],
  drawableHeight: 84,
  visualization: "bar-chart",
});
assert.strictEqual(hiddenPositiveBar.mode, "log");
assert.strictEqual(hiddenPositiveBar.constrainedSide, "left");
assert.strictEqual(hiddenPositiveBar.reason, "bar-below-visible-threshold");
assert(hiddenPositiveBar.diagnostics.leftMinPixels < MIN_VISIBLE_BAR_PX);

const zeroIsNotHiddenData = detectAdaptiveScale({
  leftValues: [0],
  rightValues: [100],
  domain: [0, 100],
  drawableHeight: 84,
  visualization: "bar-chart",
});
assert.strictEqual(zeroIsNotHiddenData.mode, "linear");

const signedHiddenBar = detectAdaptiveScale({
  leftValues: [-1],
  rightValues: [1000],
  domain: [-1, 1000],
  drawableHeight: 84,
  visualization: "bar-chart",
});
assert.strictEqual(signedHiddenBar.mode, "symlog");
assert.strictEqual(signedHiddenBar.constrainedSide, "left");

const flatLineIsDataFact = detectAdaptiveScale({
  leftValues: [5, 5, 5],
  rightValues: [10, 500, 1000],
  domain: [0, 1000],
  drawableHeight: 58,
  visualization: "line-chart",
});
assert.strictEqual(flatLineIsDataFact.mode, "linear");

const compressedTrend = detectAdaptiveScale({
  leftValues: [1, 2, 3],
  rightValues: [10, 500, 1000],
  domain: [0, 1000],
  drawableHeight: 58,
  visualization: "line-chart",
});
assert.strictEqual(compressedTrend.mode, "log");
assert.strictEqual(compressedTrend.reason, "trend-below-visible-threshold");
assert(compressedTrend.diagnostics.leftTrendPixels < MIN_VISIBLE_TREND_PX);

const bothVisible = detectAdaptiveScale({
  leftValues: [10, 40],
  rightValues: [60, 100],
  domain: [0, 100],
  drawableHeight: 58,
  visualization: "line-chart",
});
assert.strictEqual(bothVisible.mode, "linear");

const invalidAndSinglePoint = detectAdaptiveScale({
  leftValues: [NaN, Infinity, 2],
  rightValues: [null, undefined, 3],
  domain: [0, 3],
  drawableHeight: 58,
  visualization: "line-chart",
});
assert.strictEqual(invalidAndSinglePoint.mode, "linear");

const sortedChange = trendChange([
  { year: 2024, value: 150 },
  { year: 2020, value: 100 },
  { year: 2022, value: 120 },
]);
assert.deepStrictEqual(sortedChange, {
  firstValue: 100,
  lastValue: 150,
  absoluteChange: 50,
  percentChange: 50,
  firstYear: 2020,
  lastYear: 2024,
});

const zeroStartChange = trendChange([
  { year: 2020, value: 0 },
  { year: 2024, value: 10 },
]);
assert.strictEqual(zeroStartChange.absoluteChange, 10);
assert.strictEqual(zeroStartChange.percentChange, null);

assert.deepStrictEqual(
  trendIndexPoints([
    { year: 2024, value: 150, display: "150" },
    { year: 2020, value: 100, display: "100" },
  ]).map(point => ({ year: point.year, value: point.value, originalValue: point.originalValue })),
  [
    { year: 2020, value: 100, originalValue: 100 },
    { year: 2024, value: 150, originalValue: 150 },
  ]
);
assert.deepStrictEqual(
  trendIndexPoints([{ year: 2020, value: 0 }, { year: 2024, value: 10 }]),
  []
);

const logDomain = adaptiveDomain([1, 1000], "log", [0, 1000]);
assert(logDomain[0] > 0);
assert(logDomain[0] < 1);
assert(logDomain[1] > 1000);

for (const value of [-1000, -1, 0, 1, 1000]) {
  const transformed = scaleValue(value, "symlog");
  const restored = unscaleValue(transformed, "symlog");
  assert(Math.abs(restored - value) < 1e-9);
}

console.log("adaptiveChartScale tests passed");
```

- [ ] **Step 2: 运行测试并确认模块尚不存在**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/adaptiveChartScale.test.cjs
```

Expected: FAIL，错误包含 `Cannot find module '../src/js/adaptiveChartScale'`。

- [ ] **Step 3: 实现完整纯函数模块**

创建 `wikitable-vue/client/src/js/adaptiveChartScale.js`：

```js
const MIN_VISIBLE_BAR_PX = 3;
const MIN_VISIBLE_TREND_PX = 4;
const SYMLOG_CONSTANT = 1;
const PREVIEW_DRAWABLE_HEIGHT = 58;
const LOG_PADDING_FACTOR = 1.2;

function finiteNumbers(values = []) {
  return (Array.isArray(values) ? values : [])
    .filter(value => value !== null && value !== undefined && value !== "")
    .map(value => Number(value))
    .filter(Number.isFinite);
}

function validDomain(domain) {
  if (!Array.isArray(domain) || domain.length !== 2) return null;
  const start = Number(domain[0]);
  const end = Number(domain[1]);
  if (!Number.isFinite(start) || !Number.isFinite(end) || start === end) return null;
  return start < end ? [start, end] : [end, start];
}

function projectedY(value, domain, drawableHeight) {
  const safeDomain = validDomain(domain);
  const height = Math.max(0, Number(drawableHeight) || 0);
  if (!safeDomain || height === 0 || !Number.isFinite(Number(value))) return null;
  const [min, max] = safeDomain;
  return height - ((Number(value) - min) / (max - min)) * height;
}

function mainNonZeroBarPixels(values, domain, drawableHeight) {
  const zeroY = projectedY(0, domain, drawableHeight);
  if (zeroY === null) return null;
  const pixels = finiteNumbers(values)
    .filter(value => value !== 0)
    .map(value => projectedY(value, domain, drawableHeight))
    .filter(Number.isFinite)
    .map(valueY => Math.abs(valueY - zeroY));
  return pixels.length ? Math.max(...pixels) : null;
}

function trendPixels(values, domain, drawableHeight) {
  const numbers = finiteNumbers(values);
  if (numbers.length < 2 || new Set(numbers).size < 2) return null;
  const minY = projectedY(Math.min(...numbers), domain, drawableHeight);
  const maxY = projectedY(Math.max(...numbers), domain, drawableHeight);
  if (!Number.isFinite(minY) || !Number.isFinite(maxY)) return null;
  return Math.abs(maxY - minY);
}

function compressedMode(leftValues, rightValues) {
  const values = [...finiteNumbers(leftValues), ...finiteNumbers(rightValues)];
  return values.length && values.every(value => value > 0) ? "log" : "symlog";
}

function linearDecision(drawableHeight, diagnostics = {}) {
  return {
    mode: "linear",
    constrainedSide: null,
    reason: null,
    diagnostics: {
      drawableHeight: Math.max(0, Number(drawableHeight) || 0),
      leftMinPixels: null,
      rightMinPixels: null,
      leftTrendPixels: null,
      rightTrendPixels: null,
      ...diagnostics,
    },
  };
}

function detectAdaptiveScale({
  leftValues = [],
  rightValues = [],
  domain,
  drawableHeight,
  visualization,
} = {}) {
  const height = Math.max(0, Number(drawableHeight) || 0);
  if (!validDomain(domain) || height === 0) return linearDecision(height);

  if (visualization === "bar-chart") {
    const leftMinPixels = mainNonZeroBarPixels(leftValues, domain, height);
    const rightMinPixels = mainNonZeroBarPixels(rightValues, domain, height);
    const diagnostics = {
      leftMinPixels,
      rightMinPixels,
      leftTrendPixels: null,
      rightTrendPixels: null,
    };
    const leftHidden =
      leftMinPixels !== null &&
      leftMinPixels < MIN_VISIBLE_BAR_PX &&
      rightMinPixels !== null &&
      rightMinPixels >= MIN_VISIBLE_BAR_PX;
    const rightHidden =
      rightMinPixels !== null &&
      rightMinPixels < MIN_VISIBLE_BAR_PX &&
      leftMinPixels !== null &&
      leftMinPixels >= MIN_VISIBLE_BAR_PX;
    if (!leftHidden && !rightHidden) return linearDecision(height, diagnostics);
    return {
      mode: compressedMode(leftValues, rightValues),
      constrainedSide: leftHidden ? "left" : "right",
      reason: "bar-below-visible-threshold",
      diagnostics: { drawableHeight: height, ...diagnostics },
    };
  }

  if (visualization === "line-chart") {
    const leftTrendPixels = trendPixels(leftValues, domain, height);
    const rightTrendPixels = trendPixels(rightValues, domain, height);
    const diagnostics = {
      leftMinPixels: null,
      rightMinPixels: null,
      leftTrendPixels,
      rightTrendPixels,
    };
    const leftHidden = leftTrendPixels !== null && leftTrendPixels < MIN_VISIBLE_TREND_PX;
    const rightHidden = rightTrendPixels !== null && rightTrendPixels < MIN_VISIBLE_TREND_PX;
    if (leftHidden === rightHidden) return linearDecision(height, diagnostics);
    return {
      mode: compressedMode(leftValues, rightValues),
      constrainedSide: leftHidden ? "left" : "right",
      reason: "trend-below-visible-threshold",
      diagnostics: { drawableHeight: height, ...diagnostics },
    };
  }

  return linearDecision(height);
}

function adaptiveDomain(values, mode, fallbackDomain) {
  const numbers = finiteNumbers(values);
  const fallback = validDomain(fallbackDomain) || [0, 1];
  if (mode === "linear" || !numbers.length) return fallback;
  if (mode === "log") {
    const positives = numbers.filter(value => value > 0);
    if (!positives.length) return fallback;
    const min = Math.min(...positives);
    const max = Math.max(...positives);
    if (min === max) return [min / LOG_PADDING_FACTOR, max * LOG_PADDING_FACTOR];
    return [min / LOG_PADDING_FACTOR, max * LOG_PADDING_FACTOR];
  }
  const min = Math.min(...numbers, fallback[0]);
  const max = Math.max(...numbers, fallback[1]);
  if (min === max) {
    const padding = Math.max(1, Math.abs(min) * 0.12);
    return [min - padding, max + padding];
  }
  return [min, max];
}

function scaleValue(value, mode) {
  const number = Number(value);
  if (!Number.isFinite(number)) return null;
  if (mode !== "symlog") return number;
  return Math.sign(number) * Math.log1p(Math.abs(number) / SYMLOG_CONSTANT);
}

function unscaleValue(value, mode) {
  const number = Number(value);
  if (!Number.isFinite(number)) return null;
  if (mode !== "symlog") return number;
  return Math.sign(number) * SYMLOG_CONSTANT * Math.expm1(Math.abs(number));
}

function orderedTrendPoints(points = []) {
  const valid = (Array.isArray(points) ? points : [])
    .map((point, index) => ({
      ...point,
      value: Number(point?.value),
      __index: index,
      __year: Number(point?.year),
    }))
    .filter(point => Number.isFinite(point.value));
  const hasComparableYears = valid.length > 1 && valid.every(point => Number.isFinite(point.__year));
  return [...valid]
    .sort((left, right) =>
      hasComparableYears ? left.__year - right.__year : left.__index - right.__index
    )
    .map(({ __index, __year, ...point }) => point);
}

function trendChange(points = []) {
  const ordered = orderedTrendPoints(points);
  if (!ordered.length) {
    return {
      firstValue: null,
      lastValue: null,
      absoluteChange: null,
      percentChange: null,
      firstYear: null,
      lastYear: null,
    };
  }
  const first = ordered[0];
  const last = ordered[ordered.length - 1];
  const absoluteChange = last.value - first.value;
  return {
    firstValue: first.value,
    lastValue: last.value,
    absoluteChange,
    percentChange: first.value === 0 ? null : (absoluteChange / Math.abs(first.value)) * 100,
    firstYear: Number.isFinite(Number(first.year)) ? Number(first.year) : null,
    lastYear: Number.isFinite(Number(last.year)) ? Number(last.year) : null,
  };
}

function trendIndexPoints(points = []) {
  const ordered = orderedTrendPoints(points);
  if (!ordered.length || ordered[0].value === 0) return [];
  const baseline = ordered[0].value;
  return ordered.map(point => ({
    ...point,
    originalValue: point.value,
    value: (point.value / baseline) * 100,
  }));
}

module.exports = {
  MIN_VISIBLE_BAR_PX,
  MIN_VISIBLE_TREND_PX,
  SYMLOG_CONSTANT,
  PREVIEW_DRAWABLE_HEIGHT,
  adaptiveDomain,
  detectAdaptiveScale,
  scaleValue,
  trendChange,
  trendIndexPoints,
  unscaleValue,
};
```

- [ ] **Step 4: 运行纯函数测试**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/adaptiveChartScale.test.cjs
```

Expected: PASS，最后一行是 `adaptiveChartScale tests passed`。

- [ ] **Step 5: 检查本任务 diff，不提交**

Run:

```bash
cd /Users/hl/Documents/wikiCompare
git diff -- wikitable-vue/client/src/js/adaptiveChartScale.js wikitable-vue/client/tests/adaptiveChartScale.test.cjs
git status --short
```

Expected: 只出现新纯函数模块和测试；原有 `SimpleChart.vue`、`chartValueDisplay.js`、`chartValueDisplay.test.cjs` 的未提交修改仍存在且内容未被回退。

---

### Task 2: 三栏预览接入实际像素检测与压缩点图

**Files:**
- Modify: `wikitable-vue/client/src/components/compoents_base/CompareTable.vue:71-77,154-160,202-212,263-302,434-455,564-607`
- Modify: `wikitable-vue/client/src/components/compoents_base/SimpleChart.vue:1-74,78-128,132-286,487-641,974-996,1002-1083`
- Create: `wikitable-vue/client/tests/adaptiveChartPreview.test.cjs`

**Interfaces:**
- Consumes: Task 1 的 `detectAdaptiveScale`、`adaptiveDomain`、`trendChange` 和 `PREVIEW_DRAWABLE_HEIGHT`。
- Produces:
  - `CompareTable.adaptiveScaleContext(row, { compactPreview })` 返回与调用方绘图值处于同一数值尺度的 `{ leftValues, rightValues, domain, visualization, decision }`；预览使用统一归一化值，完整图使用原始绘图值。
  - `SimpleChart` 新 props：`side: "left" | "right" | ""`、`scaleContext: Object | null`。
  - `SimpleChart` 内部 `activeScaleDecision`、`isCompressedScale`、`compressedTrendText`。

- [ ] **Step 1: 写入预览组件失败测试**

创建 `wikitable-vue/client/tests/adaptiveChartPreview.test.cjs`：

```js
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const componentDir = path.join(__dirname, "..", "src", "components", "compoents_base");
const compareTableSource = fs.readFileSync(path.join(componentDir, "CompareTable.vue"), "utf8");
const simpleChartSource = fs.readFileSync(path.join(componentDir, "SimpleChart.vue"), "utf8");

assert(compareTableSource.includes("const adaptiveScaleContext = (row, { compactPreview = true } = {}) =>"));
assert(compareTableSource.includes(':side="\'left\'"'));
assert(compareTableSource.includes(':side="\'right\'"'));
assert(compareTableSource.includes(':scaleContext="adaptiveScaleContext(row)"'));
assert(compareTableSource.includes("normalizedRowPreviewValues(row)"));
assert(!compareTableSource.includes("Exchange rates"));

assert(simpleChartSource.includes("detectAdaptiveScale"));
assert(simpleChartSource.includes("adaptiveDomain"));
assert(simpleChartSource.includes("d3.scaleLog()"));
assert(simpleChartSource.includes("d3.scaleSymlog()"));
assert(simpleChartSource.includes('class="compressed-scale-badge"'));
assert(simpleChartSource.includes("由于共享线性坐标会使一侧图形不可见"));
assert(simpleChartSource.includes('.attr("class", "compressed-point")'));
assert(simpleChartSource.includes("trendChange(lineData.value"));
assert(!simpleChartSource.includes("min-height: 3px"));
assert(!simpleChartSource.includes("Math.max(3, Math.abs(y(d.value) - y(0)))"));

const barStart = simpleChartSource.indexOf("const renderBarChart = () => {");
const barEnd = simpleChartSource.indexOf("const renderLineChart = () => {", barStart);
const barBody = simpleChartSource.slice(barStart, barEnd);
assert(barBody.includes("if (isCompressedScale.value)"));
assert(barBody.includes("renderCompressedPoints"));
assert(barBody.includes(".append(\"rect\")"));

console.log("adaptiveChartPreview tests passed");
```

- [ ] **Step 2: 运行测试并确认接线尚未实现**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/adaptiveChartPreview.test.cjs
```

Expected: FAIL，第一条失败信息来自缺少 `adaptiveScaleContext` 或 `scaleContext` prop。

- [ ] **Step 3: 在 CompareTable 汇总共享刻度上下文**

在 `CompareTable.vue` 的 `chartValueDisplay` import 后加入：

```js
const {
  PREVIEW_DRAWABLE_HEIGHT,
  detectAdaptiveScale,
} = require("@/js/adaptiveChartScale");
```

在 `lineChartDomain` 后加入。`compactPreview: true` 时复用统一 divisor 的预览值；`false` 时直接使用传给 `FullChart` 的原始 `value`，防止完整图数据与共享域处于不同数量级：

```js
const sharedDomainForValues = (values, visualization) => {
  const numbers = values.map(Number).filter(Number.isFinite);
  if (!numbers.length) return null;
  return visualization === "line-chart"
    ? lineChartDomain(numbers)
    : barChartDomain(numbers);
};

const adaptiveScaleContext = (row, { compactPreview = true } = {}) => {
  const visualization = chartVisualization(row);
  if (!["bar-chart", "line-chart"].includes(visualization)) return null;
  const normalized = compactPreview ? normalizedRowPreviewValues(row) : null;
  const valuesForSide = side => {
    const source = compactPreview
      ? normalized.filter(value => value.side === side)
      : chartField(row, side, false);
    return (Array.isArray(source) ? source : [source])
      .map(value => Number(value?.value ?? value))
      .filter(Number.isFinite);
  };
  const leftValues = valuesForSide("left");
  const rightValues = valuesForSide("right");
  const domain = sharedDomainForValues(
    [...leftValues, ...rightValues],
    visualization
  );
  if (!domain) return null;
  return {
    leftValues,
    rightValues,
    domain,
    visualization,
    decision: detectAdaptiveScale({
      leftValues,
      rightValues,
      domain,
      drawableHeight: PREVIEW_DRAWABLE_HEIGHT,
      visualization,
    }),
  };
};
```

同时把 `chartDomain` 的末尾改为复用同一域 helper：

```js
return sharedDomainForValues(values, visualization);
```

将左右两个 `SimpleChart` 调用分别补成：

```vue
<SimpleChart
  v-else
  :field="chartField(row, 'left', true)"
  :type="chartDataType(row)"
  :visualization="chartVisualization(row)"
  :fieldKey="row.label"
  :yDomain="chartDomain(row)"
  :side="'left'"
  :scaleContext="adaptiveScaleContext(row)" />
```

```vue
<SimpleChart
  v-else
  :field="chartField(row, 'right', true)"
  :type="chartDataType(row)"
  :visualization="chartVisualization(row)"
  :fieldKey="row.label"
  :yDomain="chartDomain(row)"
  :side="'right'"
  :scaleContext="adaptiveScaleContext(row)" />
```

同时扩展 `currentChart`、`emptyChartState`、`showFullChart` 和 `showCombinedChart` 的对象字段：

```js
scaleContext: null,
side: "",
```

单侧完整图赋值：

```js
scaleContext: adaptiveScaleContext(row, { compactPreview: false }),
side,
```

合并图赋值保持：

```js
scaleContext: null,
side: "",
```

合并图会在 `buildMergedComparison` 中基于自己的 series 值构建上下文，避免和单侧完整图混用数值尺度。

并将 `FullChart` 调用补为：

```vue
<FullChart
  v-else
  :field="currentChart.data"
  :type="currentChart.type"
  :visualization="currentChart.visualization"
  :fieldKey="currentChart.fieldKey"
  :side="currentChart.side"
  :scaleContext="currentChart.scaleContext" />
```

- [ ] **Step 4: 在 SimpleChart 增加共享决策状态和模板标识**

在 `SimpleChart.vue` 顶层 `.simple-chart` 内、所有图表分支之前加入：

```vue
<div
  v-if="isCompressedScale"
  class="compressed-scale-badge"
  title="由于共享线性坐标会使一侧图形不可见，当前使用共享压缩刻度。图中标签和悬浮提示仍为原始数值。">
  压缩刻度
</div>
<div v-if="compressedTrendText" class="compressed-trend-change">
  {{ compressedTrendText }}
</div>
```

在 `chartTheme` import 后加入：

```js
const {
  SYMLOG_CONSTANT,
  adaptiveDomain,
  detectAdaptiveScale,
  trendChange,
} = require("@/js/adaptiveChartScale");
```

在 props 中加入：

```js
side: {
  type: String,
  default: ""
},
scaleContext: {
  type: Object,
  default: null
}
```

在 `setup` 的容器 refs 后加入：

```js
const activeScaleDecision = ref({
  mode: "linear",
  constrainedSide: null,
  reason: null,
  diagnostics: {},
});
const isCompressedScale = computed(() => activeScaleDecision.value.mode !== "linear");
const contextValues = computed(() => [
  ...(props.scaleContext?.leftValues || []),
  ...(props.scaleContext?.rightValues || []),
]);
const activeDomain = computed(() =>
  adaptiveDomain(
    contextValues.value,
    activeScaleDecision.value.mode,
    props.scaleContext?.domain || props.yDomain
  )
);
const updateScaleDecision = (height, margin) => {
  const drawableHeight = Math.max(0, height - margin.top - margin.bottom);
  activeScaleDecision.value = props.scaleContext
    ? detectAdaptiveScale({
        leftValues: props.scaleContext.leftValues,
        rightValues: props.scaleContext.rightValues,
        domain: props.scaleContext.domain,
        drawableHeight,
        visualization: props.visualization,
      })
    : {
        mode: "linear",
        constrainedSide: null,
        reason: null,
        diagnostics: { drawableHeight },
      };
};
const compressedTrendText = computed(() => {
  if (!isCompressedScale.value || props.visualization !== "line-chart") return "";
  const change = trendChange(
    lineData.value.map(point => ({ year: point.x, value: point.y }))
  );
  if (change.absoluteChange === null) return "";
  if (change.percentChange === null) {
    return `变化 ${formatNumber(change.absoluteChange)}`;
  }
  const sign = change.percentChange > 0 ? "+" : "";
  return `变化 ${sign}${change.percentChange.toFixed(1)}%`;
});
const createYScale = (domain, range) => {
  if (activeScaleDecision.value.mode === "log") {
    return d3.scaleLog().domain(domain).range(range).clamp(true);
  }
  if (activeScaleDecision.value.mode === "symlog") {
    return d3.scaleSymlog().constant(SYMLOG_CONSTANT).domain(domain).range(range).clamp(true);
  }
  return d3.scaleLinear().domain(domain).range(range);
};
```

把 watch 依赖扩展为：

```js
() => [
  processedField.value,
  props.visualization,
  props.unifiedMax,
  props.yDomain,
  props.scaleContext,
  props.side,
]
```

- [ ] **Step 5: 在柱图中保留线性分支，压缩时改画点图**

在 `renderBarChart` 取得 `width`、`height` 和 `margin` 后立即调用：

```js
updateScaleDecision(height, margin);
```

将原来的线性 scale 构建替换为：

```js
const renderDomain = isCompressedScale.value
  ? activeDomain.value
  : [minYValue, maxYValue];
const y = createYScale(renderDomain, [height - margin.bottom, margin.top]);
```

在绘制 `.bar` 之前定义并调用：

```js
const renderCompressedPoints = () => {
  svg
    .selectAll(".compressed-point")
    .data(simpleBarData.value)
    .enter()
    .append("circle")
    .attr("class", "compressed-point")
    .attr("cx", (d, i) => startX + i * (barWidth + barGap) + barWidth / 2)
    .attr("cy", d => y(d.value))
    .attr("r", 4)
    .attr("fill", (d, i) => colors[i % colors.length])
    .append("title")
    .text(d => d.fullDisplay || d.display || formatNumber(d.value));
};

if (isCompressedScale.value) {
  renderCompressedPoints();
} else {
  svg
    .selectAll(".bar")
    .data(simpleBarData.value)
    .enter()
    .append("rect")
    .attr("x", (d, i) => startX + i * (barWidth + barGap))
    .attr("y", d => y(Math.max(0, d.value)))
    .attr("width", barWidth)
    .attr("height", d => Math.abs(y(d.value) - y(0)))
    .attr("fill", (d, i) => colors[i % colors.length])
    .style("opacity", 0.8);
}
```

保留现有值标签，但压缩模式的标签位置使用点位置：

```js
.attr("y", d =>
  isCompressedScale.value
    ? Math.max(8, y(d.value) - 6)
    : d.value >= 0
      ? Math.max(8, y(d.value) - 5)
      : Math.min(height - 4, y(d.value) + 11)
)
```

- [ ] **Step 6: 在折线图中使用共享 log/symlog scale**

在 `renderLineChart` 取得 `width`、`height` 和 `margin` 后加入：

```js
updateScaleDecision(height, margin);
```

将原有 `d3.scaleLinear()` 代码替换为：

```js
const linearDomain =
  Array.isArray(props.yDomain) && props.yDomain.length === 2
    ? yExtent
    : [yExtent[0] - yPadding, yExtent[1] + yPadding];
const renderDomain = isCompressedScale.value ? activeDomain.value : linearDomain;
const y = createYScale(renderDomain, [height - margin.bottom, margin.top]);
```

保留 circle 的 `<title>` 原始值逻辑，不把 `display` 替换为变换值。把原有 `if (lineData.value.length <= 5)` 标签分支改为：

```js
if (isCompressedScale.value || lineData.value.length <= 5) {
  const labelData = lineData.value
    .map((item, index) => ({ ...item, index }))
    .filter(item =>
      isCompressedScale.value
        ? item.index === 0 || item.index === lineData.value.length - 1
        : shouldShowPreviewLabel(item.index, lineData.value.length, width, {
            maxVisible: previewMaxLabels(width, 2),
          })
    );
  svg
    .selectAll(".line-value-label")
    .data(labelData)
    .enter()
    .append("text")
    .attr("class", "line-value-label")
    .attr("x", d => x(d.xLabel))
    .attr("y", d => Math.max(8, y(d.y) - 6))
    .attr("text-anchor", d => previewTextAnchor(d.index, lineData.value.length))
    .attr("font-size", "8px")
    .attr("fill", "#1f2937")
    .text(d => compactSvgText(d.display, 12));
}
```

这样压缩时无论年份点数多少，都至少保留首尾原始值标签；普通模式继续沿用现有密度规则。

- [ ] **Step 7: 暴露模板状态并加入桌面样式**

在 `setup` return 对象中加入：

```js
isCompressedScale,
compressedTrendText,
```

在 `.simple-chart` 样式后加入：

```css
.compressed-scale-badge {
  position: absolute;
  top: 2px;
  right: 4px;
  z-index: 2;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.94);
  padding: 1px 5px;
  color: #64748b;
  font-size: 9px;
  font-weight: 600;
  line-height: 1.4;
}

.compressed-trend-change {
  position: absolute;
  left: 4px;
  bottom: 1px;
  z-index: 2;
  color: #475569;
  font-size: 9px;
  font-weight: 600;
}
```

不要新增 media query；本任务只处理桌面网页。

- [ ] **Step 8: 运行预览和既有图表回归测试**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/adaptiveChartScale.test.cjs
node tests/adaptiveChartPreview.test.cjs
node tests/simpleChartVisualizationConsistency.test.cjs
node tests/simpleChartAxisDensity.test.cjs
node tests/chartLabelAxisSemantics.test.cjs
node tests/chartValueDisplay.test.cjs
```

Expected: 六个命令全部退出码为 0；最后分别打印各测试的 `tests passed` 信息。

- [ ] **Step 9: 检查预览 diff，不提交**

Run:

```bash
cd /Users/hl/Documents/wikiCompare
git diff -- wikitable-vue/client/src/components/compoents_base/CompareTable.vue wikitable-vue/client/src/components/compoents_base/SimpleChart.vue wikitable-vue/client/tests/adaptiveChartPreview.test.cjs
git status --short
```

Expected: 普通线性柱图代码仍存在；只有 `isCompressedScale` 分支绘制 `.compressed-point`；没有字段名特判和最小柱高伪造。

---

### Task 3: 单侧完整图三模式切换与 ECharts symlog 映射

**Files:**
- Modify: `wikitable-vue/client/src/components/compoents_base/FullChart.vue:1-12,15-47,124-176,220-433,630-680,689-756`
- Create: `wikitable-vue/client/tests/fullChartAdaptiveScale.test.cjs`

**Interfaces:**
- Consumes: `scaleContext`、`side` props，以及 Task 1 的 `detectAdaptiveScale`、`adaptiveDomain`、`scaleValue`、`unscaleValue`、`trendChange`、`trendIndexPoints`。`CompareTable` 传入的完整图 context 是 `decisionStatus: "pending"`，其 canonical 数值空间为 `valueSpace: "normalized-base"`。
- Produces:
  - `selectedScaleMode: "auto" | "linear" | "index"`
  - `resolvedScaleMode: "linear" | "log" | "symlog" | "index"`
  - `axisForScale(mode, domain)` 和 `renderPoint(item, mode)`，确保 symlog 轴标签与 tooltip 还原原始值。

- [ ] **Step 1: 写入完整图失败测试**

创建 `wikitable-vue/client/tests/fullChartAdaptiveScale.test.cjs`：

```js
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const fullChartSource = fs.readFileSync(
  path.join(__dirname, "..", "src", "components", "compoents_base", "FullChart.vue"),
  "utf8"
);

assert(fullChartSource.includes('class="scale-mode-switch"'));
assert(fullChartSource.includes("自动优化"));
assert(fullChartSource.includes("原始线性"));
assert(fullChartSource.includes("趋势指数"));
assert(fullChartSource.includes("v-if=\"adaptiveTriggered\""));
assert(fullChartSource.includes("selectedScaleMode"));
assert(fullChartSource.includes("resolvedScaleMode"));
assert(fullChartSource.includes("detectAdaptiveScale"));
assert(fullChartSource.includes("drawableHeight"));
assert(fullChartSource.includes("contextValuesForSide"));
assert(fullChartSource.includes("scaleValue"));
assert(fullChartSource.includes("unscaleValue"));
assert(fullChartSource.includes('type: "log"'));
assert(fullChartSource.includes('type: "scatter"'));
assert(fullChartSource.includes("originalValue"));
assert(fullChartSource.includes("scheduleRenderChart"));
assert(fullChartSource.includes("cancelScheduledRender"));
assert(fullChartSource.includes("requestAnimationFrame"));
assert(fullChartSource.includes("cancelAnimationFrame"));
assert(!fullChartSource.includes("props.scaleContext.decision.mode"));
assert(!fullChartSource.includes("nextTick(renderChart);"));

console.log("fullChartAdaptiveScale tests passed");
```

- [ ] **Step 2: 运行测试并确认模式控件尚未实现**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/fullChartAdaptiveScale.test.cjs
```

Expected: FAIL，原因是缺少 `scale-mode-switch`。

- [ ] **Step 3: 增加 props、模式状态和模板控件**

把 `FullChart.vue` 的根模板改为：

```vue
<div class="full-chart">
  <div v-if="adaptiveTriggered" class="scale-mode-switch" role="group" aria-label="图表刻度模式">
    <button
      v-for="option in scaleModeOptions"
      :key="option.value"
      type="button"
      :class="{ active: selectedScaleMode === option.value }"
      :disabled="option.value === 'index' && !canUseTrendIndex"
      @click="selectedScaleMode = option.value">
      {{ option.label }}
    </button>
  </div>
  <div v-if="adaptiveTriggered && chartVisualization === 'line-chart'" class="scale-mode-note">
    {{ fullTrendText }}
  </div>
  <div v-if="isTextMode" class="full-text">
    <div v-for="(item, index) in textRows" :key="index" class="text-item">
      <span class="text-label">{{ item.label }}</span>
      <span class="text-value">{{ item.value }}</span>
    </div>
  </div>
  <div v-else-if="hasNumericData" ref="chartEl" class="chart-container"></div>
  <div v-else class="no-data">无可用数据</div>
</div>
```

把 props 扩展为：

```js
const props = defineProps({
  field: [Object, Array, String, Number],
  type: String,
  visualization: String,
  fieldKey: String,
  side: {
    type: String,
    default: "",
  },
  scaleContext: {
    type: Object,
    default: null,
  },
});
```

在 `chartTheme` import 后加入：

```js
const {
  adaptiveDomain,
  detectAdaptiveScale,
  scaleValue,
  trendChange,
  trendIndexPoints,
  unscaleValue,
} = require("@/js/adaptiveChartScale");
```

在常量区加入：

```js
const selectedScaleMode = ref("auto");
const scaleModeOptions = [
  { value: "auto", label: "自动优化" },
  { value: "linear", label: "原始线性" },
  { value: "index", label: "趋势指数" },
];
const linearScaleDecision = () => ({
  mode: "linear",
  constrainedSide: null,
  reason: null,
  diagnostics: {},
});
const scaleDecision = ref(linearScaleDecision());
const contextValuesForSide = computed(() => {
  const key = props.side === "right" ? "rightValues" : "leftValues";
  const values = props.scaleContext?.[key];
  return Array.isArray(values) ? values.map(Number).filter(Number.isFinite) : [];
});
const sharedValues = computed(() => [
  ...(props.scaleContext?.leftValues || []),
  ...(props.scaleContext?.rightValues || []),
].map(Number).filter(Number.isFinite));
const plotData = computed(() =>
  numericData.value.map((item, index) => {
    const canonicalValue = Number(contextValuesForSide.value[index]);
    const value = Number.isFinite(canonicalValue) ? canonicalValue : item.value;
    return { ...item, value, originalValue: value };
  })
);
const adaptiveTriggered = computed(() =>
  ["log", "symlog"].includes(scaleDecision.value.mode)
);
const canUseTrendIndex = computed(() =>
  chartVisualization.value === "line-chart" && trendIndexPoints(plotData.value).length > 0
);
const resolvedScaleMode = computed(() => {
  if (!adaptiveTriggered.value) return "linear";
  if (selectedScaleMode.value === "linear") return "linear";
  if (selectedScaleMode.value === "index") return "index";
  return scaleDecision.value.mode;
});
const sharedDomain = computed(() =>
  adaptiveDomain(
    sharedValues.value,
    resolvedScaleMode.value,
    props.scaleContext?.domain || [0, 1]
  )
);
const fullTrendText = computed(() => {
  const change = trendChange(plotData.value);
  if (change.absoluteChange === null) return "";
  if (change.percentChange === null) {
    return `首值为 0，绝对变化 ${formatChartNumber(change.absoluteChange, axisType.value)}`;
  }
  const sign = change.percentChange > 0 ? "+" : "";
  return `${change.firstYear || "起点"} 至 ${change.lastYear || "终点"}：${sign}${change.percentChange.toFixed(1)}%`;
});
```

完整图 context 的 `decisionStatus` 是 `pending`，禁止直接读取 `props.scaleContext.decision.mode`。在图表容器完成布局后，用实际可绘制高度重算：

```js
const updateScaleDecisionForActualHeight = grid => {
  const context = props.scaleContext;
  if (
    !chartEl.value ||
    context?.decisionStatus !== "pending" ||
    context?.valueSpace !== "normalized-base" ||
    !["bar-chart", "line-chart"].includes(chartVisualization.value)
  ) {
    scaleDecision.value = linearScaleDecision();
    return;
  }
  const drawableHeight = Math.max(
    0,
    chartEl.value.clientHeight - Number(grid.top || 0) - Number(grid.bottom || 0)
  );
  scaleDecision.value = detectAdaptiveScale({
    leftValues: context.leftValues,
    rightValues: context.rightValues,
    domain: context.domain,
    drawableHeight,
    visualization: chartVisualization.value,
  });
};
```

`grid` 必须是本次 option 实际使用的 grid；不能复用 `PREVIEW_DRAWABLE_HEIGHT`，也不能把 compact preview 的 decision 当作完整图权威结果。`plotData` 必须按 `side` 使用对应的 `leftValues` 或 `rightValues`，保证完整图绘图点与 shared context 处于同一 canonical value space；`display`/tooltip 继续使用生产者保留的原始文本。

- [ ] **Step 4: 增加 ECharts 轴与数据映射 helpers**

在 `baseGrid` 后加入：

```js
const axisForScale = (mode, rawDomain) => {
  if (mode === "log") {
    return {
      type: "log",
      min: rawDomain[0],
      max: rawDomain[1],
      axisLabel: {
        color: "#475569",
        formatter: value => formatAxisValue(value, { min: rawDomain[0], max: rawDomain[1] }),
      },
    };
  }
  if (mode === "symlog") {
    const transformedDomain = rawDomain.map(value => scaleValue(value, "symlog"));
    return {
      type: "value",
      min: transformedDomain[0],
      max: transformedDomain[1],
      axisLabel: {
        color: "#475569",
        formatter: value => {
          const original = unscaleValue(value, "symlog");
          return formatAxisValue(original, { min: rawDomain[0], max: rawDomain[1] });
        },
      },
    };
  }
  return {
    type: "value",
    min: rawDomain[0],
    max: rawDomain[1],
    axisLabel: {
      color: "#475569",
      formatter: value => formatAxisValue(value, { min: rawDomain[0], max: rawDomain[1] }),
    },
  };
};

const renderValueForMode = (value, mode) =>
  mode === "symlog" ? scaleValue(value, "symlog") : value;

const renderDataForMode = (data, mode) => {
  if (mode === "index") return trendIndexPoints(data);
  return data.map(item => ({
    ...item,
    originalValue: item.value,
    value: renderValueForMode(item.value, mode),
  }));
};
```

- [ ] **Step 5: 修改 barOption，自动压缩时使用 scatter 点图**

在 `barOption` 开头使用：

```js
const mode = resolvedScaleMode.value;
const data = renderDataForMode(plotData.value, mode);
const rawDomain = adaptiveTriggered.value
  ? sharedDomain.value
  : barChartDomain(data.map(item => item.originalValue ?? item.value));
const axis = axisForScale(mode, rawDomain);
const compressed = ["log", "symlog"].includes(mode);
```

`yAxis` 使用：

```js
yAxis: {
  ...axis,
  splitNumber: AXIS_SPLIT_NUMBER,
  name: axisUnitLabel.value,
  nameLocation: "middle",
  nameGap: 42,
  nameTextStyle: {
    color: "#475569",
    fontSize: 11,
    fontWeight: 600,
  },
  axisLine: { show: false },
  splitLine: { lineStyle: { color: "#e5eaf1" } },
},
```

series 使用点图/柱图二选一，且 tooltip 始终读取 `display`：

```js
series: [
  {
    type: compressed ? "scatter" : "bar",
    symbolSize: compressed ? 12 : undefined,
    barMaxWidth: compressed ? undefined : 54,
    data: data.map((item, index) => ({
      value: item.value,
      originalValue: item.originalValue ?? item.value,
      display: item.display,
      shortDisplay: shortValueDisplay({
        ...item,
        value: item.originalValue ?? item.value,
      }),
      itemStyle: {
        color: COLORS[index % COLORS.length],
        borderRadius: compressed ? 0 : item.value >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4],
      },
    })),
    label: {
      show: true,
      position: "top",
      color: "#1f2937",
      fontSize: 11,
      formatter: params => params.data?.shortDisplay || params.data?.display || "-",
    },
  },
],
```

删除压缩模式中的零基线 `markLine`；仅在线性模式保留原有正负零线逻辑。

- [ ] **Step 6: 修改 lineOption，支持 log、symlog、linear 和 index**

在 `lineOption` 排序后使用：

```js
const mode = resolvedScaleMode.value;
const data = plotData.value;
const rendered = renderDataForMode(data, mode);
const indexDomain = mode === "index"
  ? paddedDomain(rendered.map(item => item.value))
  : null;
const rawDomain = mode === "index"
  ? indexDomain
  : adaptiveTriggered.value
    ? sharedDomain.value
    : paddedDomain(data.map(item => item.value));
const axis = axisForScale(mode === "index" ? "linear" : mode, rawDomain);
```

series data 使用：

```js
data: rendered.map(item => ({
  value: item.value,
  originalValue: item.originalValue ?? item.value,
  display: item.display,
  shortDisplay: mode === "index"
    ? `${Number(item.value).toFixed(1)}`
    : shortValueDisplay({
        ...item,
        value: item.originalValue ?? item.value,
      }),
})),
```

tooltip 保持：

```js
formatter: params =>
  params
    .map(param => `${param.marker}${param.name}: ${param.data.display}`)
    .join("<br/>")
```

折线 label 改为只在普通短序列显示全部点，压缩长序列至少显示首尾端点：

```js
label: {
  show: data.length <= 8 || ["log", "symlog"].includes(mode),
  position: "top",
  color: "#1f2937",
  fontSize: 11,
  formatter: params => {
    if (
      ["log", "symlog"].includes(mode) &&
      params.dataIndex !== 0 &&
      params.dataIndex !== rendered.length - 1
    ) {
      return "";
    }
    return params.data?.shortDisplay || params.data?.display || "-";
  },
},
```

趋势指数的 `indexDomain` 必须只从当前 side 的 `trendIndexPoints(plotData.value)` 结果独立计算，不能沿用共享 canonical raw domain，也不能调用 `adaptiveDomain(..., "index")`。这样 symlog/index 的渲染值不会替代用户看到的原始数值，压缩折线仍能直接看到首尾原始值。

- [ ] **Step 7: 保持延迟渲染并响应模式切换**

把 watch 依赖改为：

```js
() => [
  props.field,
  props.type,
  props.visualization,
  props.fieldKey,
  props.side,
  props.scaleContext,
  selectedScaleMode.value,
]
```

仍调用 `scheduleRenderChart()`，不要改成直接 `renderChart()` 或 `nextTick(renderChart)`。实际高度检测必须发生在 `scheduleRenderChart` 的 RAF 延迟布局完成之后、`chart.setOption` 之前；每次新调度和卸载都继续调用 `cancelScheduledRender()`，并对尚未执行的两个 RAF id 使用 `cancelAnimationFrame`，不得用新的同步渲染路径绕开现有取消逻辑。

在监听 props 的 watch 后加入：

```js
watch(
  () => props.scaleContext,
  () => {
    selectedScaleMode.value = "auto";
    scaleDecision.value = linearScaleDecision();
  },
  { deep: true }
);
```

- [ ] **Step 8: 加入桌面完整图控件样式**

在 `.full-chart` 后加入：

```css
.scale-mode-switch {
  display: flex;
  justify-content: center;
  gap: 6px;
  margin-bottom: 8px;
}

.scale-mode-switch button {
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  background: #ffffff;
  padding: 5px 11px;
  color: #475569;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
}

.scale-mode-switch button.active {
  border-color: #2563eb;
  background: #eff6ff;
  color: #1d4ed8;
}

.scale-mode-switch button:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.scale-mode-note {
  margin: -2px 0 8px;
  color: #64748b;
  font-size: 12px;
  text-align: center;
}
```

不增加新的移动端样式。

- [ ] **Step 9: 运行完整图测试和性能回归**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/fullChartAdaptiveScale.test.cjs
node tests/fullChartPolish.test.cjs
node tests/fullChartModalPerformance.test.cjs
node tests/chartLabelAxisSemantics.test.cjs
node tests/adaptiveChartScale.test.cjs
```

Expected: 五个测试全部退出码为 0；`fullChartModalPerformance tests passed` 仍出现。

- [ ] **Step 10: 检查完整图 diff，不提交**

Run:

```bash
cd /Users/hl/Documents/wikiCompare
git diff -- wikitable-vue/client/src/components/compoents_base/FullChart.vue wikitable-vue/client/tests/fullChartAdaptiveScale.test.cjs wikitable-vue/client/src/components/compoents_base/CompareTable.vue
git status --short
```

Expected: `scheduleRenderChart`、`cancelScheduledRender`、双 `requestAnimationFrame` 与 `cancelAnimationFrame` 取消链路仍保留；pending context 在实际 drawable height 下调用 `detectAdaptiveScale`，按 `side` 使用 `leftValues`/`rightValues`，趋势指数使用独立 domain；普通数据没有 `scale-mode-switch`。

---

### Task 4: 合并比较图复用共享决策和模式切换

**Files:**
- Modify: `wikitable-vue/client/src/js/mergedComparisonData.js:1-46,253-257`
- Modify: `wikitable-vue/client/src/components/compoents_base/MergedComparisonChart.vue:1-5,9-34,47-159,230-245,248-273`
- Modify: `wikitable-vue/client/tests/mergedComparisonData.test.cjs`
- Create: `wikitable-vue/client/tests/mergedComparisonAdaptiveScale.test.cjs`

**Interfaces:**
- Consumes: `buildMergedComparison` 的现有 categories/series，Task 1 的检测、域和变换 helpers。
- Produces:
  - `buildMergedComparison(...).scaleContext = { leftValues, rightValues, domain, visualization }`
  - 合并图使用实际 `chartEl.clientHeight - gridTop - gridBottom` 调用 `detectAdaptiveScale`。
  - 合并图本地 `selectedScaleMode` 与单侧完整图使用同样的三个值。

- [ ] **Step 1: 扩展 mergedComparisonData 测试**

在 `wikitable-vue/client/tests/mergedComparisonData.test.cjs` 的 `uses a line comparison for shared yearly series` 测试内，紧接现有四条断言加入：

```js
assert.deepStrictEqual(merged.scaleContext.leftValues, [1.4, 2, 1]);
assert.deepStrictEqual(merged.scaleContext.rightValues, [1.5, 0.8, 0.6]);
assert.deepStrictEqual(merged.scaleContext.domain, merged.yDomain);
assert.strictEqual(merged.scaleContext.visualization, "line-chart");
```

在 `keeps single negative values readable on a symmetric axis` 测试内，紧接 `merged.series[1].data[0].display` 断言加入：

```js
assert.deepStrictEqual(merged.scaleContext.leftValues, [-2.7]);
assert.deepStrictEqual(merged.scaleContext.rightValues, [-6.2]);
assert.deepStrictEqual(merged.scaleContext.domain, merged.yDomain);
assert.strictEqual(merged.scaleContext.visualization, "bar-chart");
```

在 `preserves stacked source semantics for proportional comparisons` 测试内，紧接现有 categories 断言加入：

```js
assert.strictEqual(merged.scaleContext.visualization, "stacked-chart");
```

- [ ] **Step 2: 写入合并组件失败测试**

创建 `wikitable-vue/client/tests/mergedComparisonAdaptiveScale.test.cjs`：

```js
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const source = fs.readFileSync(
  path.join(__dirname, "..", "src", "components", "compoents_base", "MergedComparisonChart.vue"),
  "utf8"
);

assert(source.includes("detectAdaptiveScale"));
assert(source.includes("chartEl.value.clientHeight"));
assert(source.includes("selectedScaleMode"));
assert(source.includes("自动优化"));
assert(source.includes("原始线性"));
assert(source.includes("趋势指数"));
assert(source.includes('type: compressedSingle ? "scatter"'));
assert(source.includes("scaleValue"));
assert(source.includes("unscaleValue"));
assert(source.includes("originalValue"));
assert(source.includes("mergedTrendText"));
assert(source.includes("trendChange"));

console.log("mergedComparisonAdaptiveScale tests passed");
```

- [ ] **Step 3: 运行两个失败测试**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/mergedComparisonData.test.cjs
node tests/mergedComparisonAdaptiveScale.test.cjs
```

Expected: 两个命令至少一个 FAIL；数据测试缺少 `scaleContext`，组件测试缺少 `detectAdaptiveScale`。

- [ ] **Step 4: 让 mergedComparisonData 输出原始共享上下文**

在 `buildMergedComparison` 中 `numericValues` 后加入：

```js
const leftValues = series[0]?.data
  ?.map(point => Number(point.value))
  .filter(Number.isFinite) || [];
const rightValues = series[1]?.data
  ?.map(point => Number(point.value))
  .filter(Number.isFinite) || [];
const yDomain = numericValues.length ? barChartDomain(numericValues) : [0, 1];
const visualization =
  mode === "line"
    ? "line-chart"
    : mode === "stacked"
      ? "stacked-chart"
      : "bar-chart";
```

返回对象中的 `yDomain` 和新增字段写为：

```js
yDomain,
scaleContext: {
  leftValues,
  rightValues,
  domain: yDomain,
  visualization,
},
```

不要在该数据模块写固定像素高度；实际高度由组件决定。

- [ ] **Step 5: 在合并图加入实际高度检测和控件**

在模板顶部加入：

```vue
<div v-if="adaptiveTriggered" class="merged-scale-controls">
  <button
    v-for="option in scaleModeOptions"
    :key="option.value"
    type="button"
    :class="{ active: selectedScaleMode === option.value }"
    :disabled="option.value === 'index' && !canUseMergedTrendIndex"
    @click="selectScaleMode(option.value)">
    {{ option.label }}
  </button>
</div>
<div v-if="mergedTrendText" class="merged-scale-note">
  {{ mergedTrendText }}
</div>
```

在 imports 后加入：

```js
const {
  adaptiveDomain,
  detectAdaptiveScale,
  scaleValue,
  trendChange,
  trendIndexPoints,
  unscaleValue,
} = require("@/js/adaptiveChartScale");
```

在 chart 状态后加入：

```js
const selectedScaleMode = ref("auto");
const scaleDecision = ref({ mode: "linear", constrainedSide: null, reason: null, diagnostics: {} });
const scaleModeOptions = [
  { value: "auto", label: "自动优化" },
  { value: "linear", label: "原始线性" },
  { value: "index", label: "趋势指数" },
];
const adaptiveTriggered = computed(() => ["log", "symlog"].includes(scaleDecision.value.mode));
const canUseMergedTrendIndex = computed(() =>
  merged.value.mode === "line" &&
  merged.value.series.every(series => trendIndexPoints(series.data).length > 0)
);
const resolvedScaleMode = computed(() => {
  if (!adaptiveTriggered.value) return "linear";
  if (selectedScaleMode.value === "linear") return "linear";
  if (selectedScaleMode.value === "index") return "index";
  return scaleDecision.value.mode;
});
const mergedTrendText = computed(() => {
  if (!adaptiveTriggered.value || merged.value.mode !== "line") return "";
  return merged.value.series
    .map(series => {
      const change = trendChange(series.data);
      if (change.absoluteChange === null) return "";
      if (change.percentChange === null) {
        return `${series.name}：绝对变化 ${formatAxis(change.absoluteChange, merged.value)}`;
      }
      const sign = change.percentChange > 0 ? "+" : "";
      return `${series.name}：${sign}${change.percentChange.toFixed(1)}%`;
    })
    .filter(Boolean)
    .join("；");
});
const selectScaleMode = value => {
  selectedScaleMode.value = value;
  nextTick(renderChart);
};
```

在 `renderChart` 的 `chart.setOption` 前加入：

```js
const data = merged.value;
const drawableHeight = Math.max(1, chartEl.value.clientHeight - 118);
scaleDecision.value = detectAdaptiveScale({
  ...data.scaleContext,
  drawableHeight,
});
chart.setOption(chartOption(data, resolvedScaleMode.value), true);
```

并删除原来的 `chart.setOption(chartOption(merged.value), true)`。

- [ ] **Step 6: 将 chartOption 和 series 映射为共享模式**

把签名改为：

```js
const chartOption = (data, scaleMode) => {
```

在函数开头加入：

```js
const isLine = data.mode === "line";
const isSingle = data.mode === "single";
const isStacked = data.mode === "stacked";
const compressedSingle = isSingle && ["log", "symlog"].includes(scaleMode);
const allValues = [
  ...(data.scaleContext?.leftValues || []),
  ...(data.scaleContext?.rightValues || []),
];
const rawDomain = adaptiveDomain(
  allValues,
  scaleMode === "index" ? "linear" : scaleMode,
  data.yDomain
);
const transformedDomain = scaleMode === "symlog"
  ? rawDomain.map(value => scaleValue(value, "symlog"))
  : rawDomain;
```

`yAxis` 改为：

```js
yAxis: {
  type: scaleMode === "log" ? "log" : "value",
  min: isStacked ? 0 : transformedDomain[0],
  max: isStacked ? 100 : transformedDomain[1],
  splitNumber: AXIS_SPLIT_NUMBER,
  name: scaleMode === "index" ? "趋势指数（首值=100）" : axisMeasureLabel(data),
  nameLocation: "middle",
  nameGap: 42,
  nameTextStyle: {
    color: "#475569",
    fontSize: 11,
    fontWeight: 600,
  },
  axisLabel: {
    color: "#475569",
    formatter: value => {
      if (isStacked) return `${value}%`;
      if (scaleMode === "index") return Number(value).toFixed(0);
      const original = scaleMode === "symlog" ? unscaleValue(value, "symlog") : value;
      return formatAxis(original, { ...data, yDomain: rawDomain });
    },
  },
  splitLine: { lineStyle: { color: "#e5eaf1" } },
  axisLine: { show: false },
},
```

将 `standardSeries` 签名改为：

```js
const standardSeries = (data, colors, isLine, isSingle, scaleMode, compressedSingle) =>
```

并把 series type 和 data 映射改为：

```js
type: compressedSingle ? "scatter" : isLine ? "line" : "bar",
symbol: isLine || compressedSingle ? "circle" : "none",
symbolSize: compressedSingle ? 12 : 8,
data: (() => {
  const source = scaleMode === "index" ? trendIndexPoints(item.data) : item.data;
  return source.map(point => ({
    value: scaleMode === "symlog" ? scaleValue(point.value, "symlog") : point.value,
    originalValue: point.originalValue ?? point.value,
    display: point.display,
    raw: point.raw,
  }));
})(),
```

调用 `standardSeries` 时传入：

```js
standardSeries(data, colors, isLine, isSingle, scaleMode, compressedSingle)
```

tooltip 继续只显示 `param.data.display`，不显示变换后的 `param.value`。

- [ ] **Step 7: 让 resize 和数据 watch 重新检测**

把 resize 改为：

```js
const resize = () => {
  chart?.resize();
  renderChart();
};
```

在 props watch 回调中先重置模式：

```js
selectedScaleMode.value = "auto";
nextTick(renderChart);
```

保留 `onUnmounted` 的 dispose 逻辑。

- [ ] **Step 8: 加入合并图桌面控件样式**

在 scoped style 中加入：

```css
.merged-scale-controls {
  display: flex;
  justify-content: center;
  gap: 6px;
  margin-bottom: 8px;
}

.merged-scale-controls button {
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  background: #ffffff;
  padding: 5px 11px;
  color: #475569;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
}

.merged-scale-controls button.active {
  border-color: #2563eb;
  background: #eff6ff;
  color: #1d4ed8;
}

.merged-scale-controls button:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.merged-scale-note {
  margin: -2px 0 8px;
  color: #64748b;
  font-size: 12px;
  text-align: center;
}
```

- [ ] **Step 9: 运行合并图与共享模块测试**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
node tests/mergedComparisonData.test.cjs
node tests/mergedComparisonAdaptiveScale.test.cjs
node tests/adaptiveChartScale.test.cjs
node tests/chartLabelAxisSemantics.test.cjs
node tests/chartThemeConsistency.test.cjs
```

Expected: 五个测试全部退出码为 0。

- [ ] **Step 10: 检查合并图 diff，不提交**

Run:

```bash
cd /Users/hl/Documents/wikiCompare
git diff -- wikitable-vue/client/src/js/mergedComparisonData.js wikitable-vue/client/src/components/compoents_base/MergedComparisonChart.vue wikitable-vue/client/tests/mergedComparisonData.test.cjs wikitable-vue/client/tests/mergedComparisonAdaptiveScale.test.cjs
git status --short
```

Expected: stacked 模式仍固定 0–100，不参与压缩刻度；单值大跨度模式使用 scatter；tooltip 仍读取原始 display。

---

### Task 5: 全量回归、构建和桌面人工验收

**Status:** completed（未提交；最终审查 Approved；34/34 tests、28 SFCs、build 与桌面验收通过）

**Files:**
- Verify only: `wikitable-vue/client/tests/*.test.cjs`
- Verify only: `wikitable-vue/client/src/**`

**Interfaces:**
- Consumes: Tasks 1–4 的全部实现。
- Produces: 可复现的测试、构建和人工验收证据；不提交代码。

- [x] **Step 1: 运行全部 Node 测试**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
for test in tests/*.test.cjs; do
  echo "==> $test"
  node "$test" || exit 1
done
```

Expected: 所有测试退出码为 0；循环完整执行到最后一个测试，没有提前 `exit 1`。

- [x] **Step 2: 运行 production build**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
npm run build
```

Expected: `DONE  Build complete.`，无编译错误。

- [x] **Step 3: 启动桌面网页进行人工验收**

Run:

```bash
cd /Users/hl/Documents/wikiCompare/wikitable-vue/client
npm run serve
```

Expected: Vue CLI 输出本地桌面网页地址；保持进程运行以完成以下检查。

- [x] **Step 4: 验收普通数据保持线性**

在桌面浏览器打开一个左右数值都能清晰显示的数值属性，确认：

```text
预览没有“压缩刻度”标识；柱形/折线与修改前一致；完整图没有模式切换控件。
```

- [x] **Step 5: 验收 Exchange rates 类正值大跨度数据**

打开会让一侧柱高低于 3px 或趋势跨度低于 4px 的正值属性，确认：

```text
左右预览同时显示“压缩刻度”；小侧图形可见；单值图为点图而非从零开始的 log 柱；标签/tooltip 仍显示原始值；左右使用相同 log 域。
```

- [x] **Step 6: 验收零值/负值大跨度数据**

打开包含零或负值且确实触发不可见条件的属性，确认：

```text
没有把零/负数传给普通 log 轴；使用 symlog 预变换；轴标签和 tooltip 显示逆变换后的原始值；零值本身不会单独触发压缩。
```

- [x] **Step 7: 验收真实水平线和趋势变化率**

打开一侧为真实恒定值的时序属性以及一侧有微小变化的时序属性，确认：

```text
恒定序列不因水平线而触发；有真实变化但共享域投影不足 4px 时触发；变化率按年份首尾计算；首值为零时只显示绝对变化。
```

- [x] **Step 8: 验收完整图模式切换**

对已触发的时序属性依次选择：

```text
自动优化：log/symlog 压缩显示；原始线性：恢复共享线性差距；趋势指数：首个有效值为 100，tooltip 仍显示原始值。
```

对单值/分类属性确认“趋势指数”不可用；普通属性完全不显示三个按钮。

- [x] **Step 9: 检查最终 diff 与工作区保护**

Run:

```bash
cd /Users/hl/Documents/wikiCompare
git diff --check
git status --short
git diff --stat
git diff -- wikitable-vue/client/src/js/chartValueDisplay.js wikitable-vue/client/tests/chartValueDisplay.test.cjs
```

Expected:

```text
git diff --check 无输出；自适应刻度文件与既有幂等归一化修复同时存在；没有 .env、构建产物或无关文件进入 diff；未创建 commit。
```

- [x] **Step 10: 停止开发服务器并记录结果**

在运行 `npm run serve` 的终端按 `Ctrl-C`。

Expected: 开发服务器正常退出；向用户报告全量测试数、build 结果、人工验收场景和仍存在的未提交文件列表，不宣称已经 commit/push。
