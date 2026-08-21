const assert = require("assert");
const fs = require("fs");
const path = require("path");

const simpleChartSource = fs.readFileSync(
  path.join(__dirname, "..", "src", "components", "compoents_base", "SimpleChart.vue"),
  "utf8"
);
const fullChartSource = fs.readFileSync(
  path.join(__dirname, "..", "src", "components", "compoents_base", "FullChart.vue"),
  "utf8"
);
const compareTableSource = fs.readFileSync(
  path.join(__dirname, "..", "src", "components", "compoents_base", "CompareTable.vue"),
  "utf8"
);
const {
  buildFullChartBarOption,
  buildFullChartLineOption,
  buildFullChartScatterOption,
} = require("../src/js/fullChartAdaptiveOptions");
const {
  buildMergedAdaptiveState,
  buildMergedComparisonOption,
} = require("../src/js/mergedComparisonAdaptiveOptions");

const singleFull = buildFullChartBarOption({
  data: [{ value: 128, display: "128", label: "Spending" }],
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "Spending",
});
assert.strictEqual(
  singleFull.option.series[0].barMaxWidth,
  54,
  "Expanded single-value bars should keep the established readable maximum width; modal width should control axis length"
);

const longLabelFull = buildFullChartBarOption({
  data: [
    { value: 22.5, display: "22.5%", label: "United States import partners" },
    { value: 18.3, display: "18.3%", label: "European Union trade partners" },
  ],
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "Main import partners",
});
assert.strictEqual(
  longLabelFull.option.xAxis.axisLabel.hideOverlap,
  true,
  "Expanded standalone bar charts should follow merged-chart label density by letting ECharts hide overlapping labels"
);
assert.strictEqual(
  Object.prototype.hasOwnProperty.call(longLabelFull.option.xAxis.axisLabel, "overflow"),
  false,
  "Expanded standalone bar charts should not wrap/truncate labels differently from merged charts"
);
assert.strictEqual(
  longLabelFull.option.grid.bottom,
  46,
  "Expanded standalone bar charts should use the merged-chart bottom spacing when few categories are shown"
);

const gdpGrowthLine = buildFullChartLineOption({
  data: [
    { value: 2.7, display: "2.7%", label: "estimate for fiscal year 2024-2025" },
    { value: 1.9, display: "1.9%", label: "forecast for calendar year 2025" },
  ],
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "GDP growth",
  axisType: "percentage",
});
assert.strictEqual(
  gdpGrowthLine.option.xAxis.axisLabel.hideOverlap,
  true,
  "Expanded standalone GDP growth line charts should use the same overlap-hiding label strategy as merged charts"
);
assert.strictEqual(
  Object.prototype.hasOwnProperty.call(gdpGrowthLine.option.xAxis.axisLabel, "overflow"),
  false,
  "Expanded standalone GDP growth line charts should not wrap labels differently from merged charts"
);
assert.strictEqual(
  gdpGrowthLine.option.grid.bottom,
  46,
  "Expanded standalone line charts should use the merged-chart bottom spacing when few categories are shown"
);

const mergedSingle = {
  mode: "single",
  categories: ["Value"],
  yDomain: [0, 200],
  series: [
    { name: "Left", data: [{ value: 120, display: "120" }] },
    { name: "Right", data: [{ value: 160, display: "160" }] },
  ],
};
const mergedState = buildMergedAdaptiveState({ data: mergedSingle });
const mergedOption = buildMergedComparisonOption({ data: mergedSingle, state: mergedState, grid: {} });
assert(
  mergedOption.series.every(series => series.barMaxWidth <= 54),
  "Merged single-value bar charts should keep the readable bar-width cap used by the standalone charts"
);

const manyGdpGrowthPoints = Array.from({ length: 14 }, (_, index) => ({
  value: 1.2 + index * 0.18,
  display: `${(1.2 + index * 0.18).toFixed(1)}%`,
  label: `forecast period ${2012 + index}-${2013 + index}`,
}));
const longGdpGrowthLine = buildFullChartLineOption({
  data: manyGdpGrowthPoints,
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "GDP growth",
  axisType: "percentage",
});
assert.deepStrictEqual(
  longGdpGrowthLine.option.dataZoom,
  [],
  "Expanded standalone line charts should not use a dataZoom slider; label density should match merged charts"
);
assert.strictEqual(
  longGdpGrowthLine.option.xAxis.axisLabel.interval,
  0,
  "Expanded standalone line charts should pass all categories to the axis before overlap hiding, like merged charts"
);
assert.strictEqual(
  longGdpGrowthLine.option.xAxis.axisLabel.hideOverlap,
  true,
  "Expanded standalone line charts should hide overlapping labels the same way merged charts do"
);
assert.strictEqual(
  longGdpGrowthLine.option.xAxis.axisLabel.rotate,
  24,
  "Expanded standalone long GDP growth axes should use the same rotation as merged charts"
);
assert.strictEqual(
  longGdpGrowthLine.option.xAxis.boundaryGap,
  false,
  "Expanded standalone line charts should use the same line-chart boundaryGap as merged charts"
);
assert.strictEqual(
  longGdpGrowthLine.option.grid.bottom,
  72,
  "Expanded standalone long category axes should use the same bottom grid spacing as merged charts"
);

const longBarFull = buildFullChartBarOption({
  data: manyGdpGrowthPoints,
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "GDP growth",
  axisType: "percentage",
});
const longScatterFull = buildFullChartScatterOption({
  data: manyGdpGrowthPoints,
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "GDP growth",
  axisType: "percentage",
});
assert.deepStrictEqual(
  longBarFull.option.dataZoom,
  [],
  "Expanded standalone bar charts should not use a dataZoom slider for long category axes"
);
assert.deepStrictEqual(
  longScatterFull.option.dataZoom,
  [],
  "Expanded standalone scatter charts should not use a dataZoom slider for long category axes"
);

const decimalHeavyBar = buildFullChartBarOption({
  data: [
    { value: 12.34567, display: "12.34567", label: "Alpha" },
    { value: 34.98765, display: "34.98765", label: "Beta" },
  ],
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "Precision check",
  axisType: "number",
});
assert(
  !/\.\d{3,}/.test(decimalHeavyBar.option.yAxis.axisLabel.formatter(12.34567)),
  "Expanded standalone bar chart y-axis labels should not show excessive decimal places"
);
assert.strictEqual(
  decimalHeavyBar.option.yAxis.axisLabel.formatter(12.34567),
  "12.35",
  "Expanded standalone bar chart y-axis labels should match the merged-chart style of trimmed decimals"
);
const percentageHeavyBar = buildFullChartBarOption({
  data: [
    { value: 12.34567, display: "12.34567%", label: "Alpha" },
    { value: 34.98765, display: "34.98765%", label: "Beta" },
  ],
  drawableHeight: 320,
  chartHeight: 420,
  fieldKey: "Precision check",
  axisType: "percentage",
});
assert.strictEqual(
  percentageHeavyBar.option.yAxis.axisLabel.formatter(12.34567),
  "12.3%",
  "Percentage axes should keep only one decimal place like the merged charts"
);

assert(
  compareTableSource.includes("single-full-chart-content") &&
    compareTableSource.includes("!currentChart.combined") &&
    compareTableSource.includes("width: min(980px, 92vw)") &&
    compareTableSource.includes("width: min(760px, 100%)") &&
    compareTableSource.includes("max-width: 760px"),
  "Standalone expanded charts should keep the merged-chart modal width"
);
const chartContainerBlock = fullChartSource.slice(
  fullChartSource.indexOf(".chart-container {"),
  fullChartSource.indexOf(".full-text {", fullChartSource.indexOf(".chart-container {") )
);
assert(
  chartContainerBlock.includes("background: #ffffff") &&
    !chartContainerBlock.includes("border: 1px solid #dbe3ee") &&
    !chartContainerBlock.includes("box-shadow: inset 0 1px 0"),
  "Standalone expanded charts should not draw an extra border line around the chart canvas"
);
assert(
  singleFull.option.grid.left >= 72 && singleFull.option.grid.right >= 40,
  "Expanded standalone charts should reserve enough left/right grid space for complete axis labels"
);

assert(
  simpleChartSource.includes("const previewSingleBarFill = 0.42") &&
    simpleChartSource.includes("const previewBarMaxWidth = 54"),
  "Thumbnail single-value bars should be capped to a narrow width rather than using most of the cell"
);

assert(
  fullChartSource.includes("const pieLegendNames = seriesData.filter(item => !item.silent).map(item => item.name)") &&
    fullChartSource.includes("legend: [") &&
    fullChartSource.includes('orient: "vertical"') &&
    fullChartSource.includes("left: 14") &&
    fullChartSource.includes("right: 14") &&
    fullChartSource.includes("top: 12") &&
    !fullChartSource.includes('orient: "horizontal",\n\t\t\t\t\tleft: "center",\n\t\t\t\t\tbottom: 0'),
  "Expanded pie charts should move legends to upper-left/upper-right corners so bottom legends are not clipped and side legends do not squeeze the pie"
);

assert(
  simpleChartSource.includes("const cornerPieLegendGroups") &&
    simpleChartSource.includes("corner-pie-legend") &&
    simpleChartSource.includes("const topLegendReservedHeight = hasCornerPieLegend") &&
    simpleChartSource.includes("containerWidth * (hasCornerPieLegend ? 0.38 : 0.42)") &&
    simpleChartSource.includes("Math.max(topLegendReservedHeight + radius + 2, containerHeight * 0.6)") &&
    !simpleChartSource.includes("const sideLegendColumnWidth = hasSidePieLegend"),
  "Pie thumbnails should place legends in the upper-left/upper-right empty corners so the pie can stay large"
);

assert(
  fullChartSource.includes("const topLegendReservedHeight = isSingle") &&
    fullChartSource.includes("const pieOuterRadius = isSingle") &&
    fullChartSource.includes("(chartHeight - topLegendReservedHeight - 28) / 2") &&
    fullChartSource.includes("const pieCenterY = isSingle") &&
    fullChartSource.includes('center: isSingle ? ["50%", "50%"] : [chartWidth / 2, pieCenterY]'),
  "Expanded pie charts should reserve top corner legend space and place the larger pie underneath it"
);

console.log("chartLayoutPolish tests passed");
