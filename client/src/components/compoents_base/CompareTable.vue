<template>
	<div class="compare-container">
		<div v-if="store.isLoading" class="initial-loading">
			<div class="loading-spinner"></div>
			<p>Preparing comparison data...</p>
		</div>

		<div v-else-if="!store.session" class="empty-state">
			Enter two source page URLs to start comparing.
		</div>

		<div v-else-if="!rows.length" class="empty-state">
			No comparable attributes found.
		</div>

		<div v-else class="comparison-grid" role="table">
			<div class="header left-column" role="columnheader">
				{{ articleTitle("left") }}
			</div>
			<div class="header middle-column" role="columnheader">Comparison attributes</div>
			<div class="header right-column" role="columnheader">
				{{ articleTitle("right") }}
			</div>

			<div
				v-for="(row, index) in rows"
				:key="row.id"
				class="comparison-row"
				v-memo="[row, index]">
				<div
					:class="['cell value-cell left-column', rowDragClass(row)]"
					draggable="true"
					:title="detailText(row, 'left')"
					@dragstart="handleRowDragStart(row, $event)"
					@dragover.prevent="handleRowDragOver(row, $event)"
					@dragenter.prevent="handleRowDragEnter(row)"
					@drop.prevent="handleRowDrop(row, $event)"
					@dragend="handleRowDragEnd"
					@mouseover="highlightSide(row, 'left')"
					@mouseout="clearHighlight"
					@click="showFullChart(row, 'left')">
					<div v-if="isCreditRatingRow(row)" class="credit-rating-list credit-rating-list-left">
						<div
							v-for="pair in creditRatingPairs(row)"
							:key="`left-credit-${pair.agency}`"
							class="credit-agency-card"
							:class="{ 'is-empty': !pair.left.items.length }">
							<div class="credit-agency-name">{{ pair.agency }}</div>
							<div class="credit-chip-grid">
								<div
									v-for="item in pair.left.items"
									:key="`${pair.agency}-left-${item.label}`"
									class="credit-chip">
									<span>{{ item.label }}</span>
									<strong>{{ item.value }}</strong>
								</div>
								<div v-if="!pair.left.items.length" class="credit-empty">—</div>
							</div>
						</div>
					</div>
					<div
						v-else-if="shouldShowDisplayLines(row) && displayItems(row, 'left').length"
						class="comparison-value-list comparison-value-list-left">
						<div
							v-for="item in displayItems(row, 'left')"
							:key="`left-display-${item.key}`"
							class="comparison-value-line"
							:class="displayLineClasses(item)"
							:title="displayLineText(item)">
							<span
								v-if="item.label"
								class="comparison-value-label"
								:class="`color-${item.colorKey}`">{{ item.label }}:</span>
							<span class="comparison-value-text">{{ item.valueText || "—" }}</span>
						</div>
					</div>
					<SimpleChart
						v-else
						:field="chartField(row, 'left', true)"
						:type="chartDataType(row)"
						:visualization="chartVisualization(row)"
						:fieldKey="row.label"
						:yDomain="chartDomain(row)"
						:categoryColors="rowCategoryColorMap(row)"
						:side="'left'"
						:scaleContext="adaptiveScaleContext(row)" />
					<button class="evidence-peek" type="button" @click.stop="showEvidence(row, 'left')">Evidence</button>
					</div>

					<div
						:class="['cell middle-column meta-cell', rowDragClass(row)]"
						draggable="true"
						@dragstart="handleRowDragStart(row, $event)"
						@dragover.prevent="handleRowDragOver(row, $event)"
						@dragenter.prevent="handleRowDragEnter(row)"
						@drop.prevent="handleRowDrop(row, $event)"
						@dragend="handleRowDragEnd"
						@mouseover="highlightBoth(row)"
						@mouseout="clearHighlight"
						@click="togglePinnedHighlight(row, $event)">
					<div class="meta-click-zone">
						<div class="row-number" title="Drag the entire row to reorder">{{ index + 1 }}</div>
						<div class="field-name" :title="row.label">{{ row.label }}</div>
						<div class="meta-compact-line" :title="attributeInfoTitle(row)">
							<span class="type-badge">{{ row.dataType }}</span>
							<span class="source-badge">{{ sourceKindLabel(row.sourceKind) }}</span>
						</div>
					</div>
					<div class="icon-actions">
						<button
							class="icon-btn compare"
							title="Analyze comparison"
							aria-label="Analyze comparison"
							@click.stop="emit('compareAttribute', row)">
							<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
								<path d="M7 7h10" />
								<path d="M14 4l3 3-3 3" />
								<path d="M17 17H7" />
								<path d="M10 14l-3 3 3 3" />
							</svg>
						</button>
						<button
							class="icon-btn merge"
							:class="{ 'is-disabled': !canMergeChart(row) }"
							:disabled="!canMergeChart(row)"
							title="Merged chart"
							aria-label="Merged chart"
							@click.stop="showCombinedChart(row)">
							<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
								<path d="M6 6v12" />
								<path d="M18 6v12" />
								<path d="M9 8h2v8H9z" />
								<path d="M13 10h2v6h-2z" />
								<path d="M6 12h12" />
							</svg>
						</button>
					</div>
				</div>

				<div
					:class="['cell value-cell right-column', rowDragClass(row)]"
					draggable="true"
					:title="detailText(row, 'right')"
					@dragstart="handleRowDragStart(row, $event)"
					@dragover.prevent="handleRowDragOver(row, $event)"
					@dragenter.prevent="handleRowDragEnter(row)"
					@drop.prevent="handleRowDrop(row, $event)"
					@dragend="handleRowDragEnd"
					@mouseover="highlightSide(row, 'right')"
					@mouseout="clearHighlight"
					@click="showFullChart(row, 'right')">
					<div v-if="isCreditRatingRow(row)" class="credit-rating-list credit-rating-list-right">
						<div
							v-for="pair in creditRatingPairs(row)"
							:key="`right-credit-${pair.agency}`"
							class="credit-agency-card"
							:class="{ 'is-empty': !pair.right.items.length }">
							<div class="credit-agency-name">{{ pair.agency }}</div>
							<div class="credit-chip-grid">
								<div
									v-for="item in pair.right.items"
									:key="`${pair.agency}-right-${item.label}`"
									class="credit-chip">
									<span>{{ item.label }}</span>
									<strong>{{ item.value }}</strong>
								</div>
								<div v-if="!pair.right.items.length" class="credit-empty">—</div>
							</div>
						</div>
					</div>
					<div
						v-else-if="shouldShowDisplayLines(row) && displayItems(row, 'right').length"
						class="comparison-value-list comparison-value-list-right">
						<div
							v-for="item in displayItems(row, 'right')"
							:key="`right-display-${item.key}`"
							class="comparison-value-line"
							:class="displayLineClasses(item)"
							:title="displayLineText(item)">
							<span
								v-if="item.label"
								class="comparison-value-label"
								:class="`color-${item.colorKey}`">{{ item.label }}:</span>
							<span class="comparison-value-text">{{ item.valueText || "—" }}</span>
						</div>
					</div>
					<SimpleChart
						v-else
						:field="chartField(row, 'right', true)"
						:type="chartDataType(row)"
						:visualization="chartVisualization(row)"
						:fieldKey="row.label"
						:yDomain="chartDomain(row)"
						:categoryColors="rowCategoryColorMap(row)"
						:side="'right'"
						:scaleContext="adaptiveScaleContext(row)" />
					<button class="evidence-peek" type="button" @click.stop="showEvidence(row, 'right')">Evidence</button>
				</div>
			</div>
		</div>

		<div
			v-if="showFullChartModal"
			class="full-chart-modal"
			@click.self="closeFullChart">
			<div
				class="modal-content"
				:class="{ 'single-full-chart-content': !currentChart.combined }">
				<button class="close-btn" @click="closeFullChart">x</button>
				<h3>{{ currentChart.title }}</h3>
				<div class="chart-container">
					<div
						v-if="isFullChartPending"
						class="chart-loading"
						role="status"
						aria-label="Loading full chart">
						<div class="chart-loading-surface"></div>
					</div>
					<MergedComparisonChart
						v-else-if="currentChart.combined"
						:row="currentChart.row"
						:titles="currentChart.titles" />
					<FullChart
						v-else
						:field="currentChart.data"
						:type="currentChart.type"
						:visualization="currentChart.visualization"
						:fieldKey="currentChart.fieldKey"
						:categoryColors="currentChart.categoryColors"
						:side="currentChart.side"
						:scaleContext="currentChart.scaleContext" />
				</div>
			</div>
		</div>

		<div
			v-if="showEvidenceModal"
			class="evidence-modal"
			@click.self="closeEvidence">
			<div class="evidence-panel">
				<button class="close-btn" @click="closeEvidence">x</button>
				<h3>{{ evidenceState.title }}</h3>
				<p class="evidence-summary">{{ evidenceState.summary }}</p>
				<div class="evidence-columns">
					<section
						v-for="side in evidenceState.sides"
						:key="side.key"
						class="evidence-column">
						<h4>{{ side.title }}</h4>
						<dl>
							<template v-for="item in side.details" :key="`${side.key}-${item.label}`">
								<dt>{{ item.label }}</dt>
								<dd>{{ item.value }}</dd>
							</template>
						</dl>
						<div class="source-id-list">
							<button
								v-for="sourceId in side.sourceIds"
								:key="`${side.key}-${sourceId}`"
								type="button"
								@click="pinSourceId(sourceId)">
								{{ sourceId }}
							</button>
						</div>
						<div v-if="side.sources.length" class="source-snippets">
							<article v-for="source in side.sources" :key="source.id">
								<header>
									<button type="button" @click="pinSourceId(source.id)">{{ source.id }}</button>
									<span>{{ source.kind }}</span>
								</header>
								<p>{{ source.text }}</p>
							</article>
						</div>
						<p v-else class="no-source">No locatable source IDs on this side.</p>
					</section>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
	import { computed, ref, watch } from "vue";
	import SimpleChart from "./SimpleChart.vue";
	import FullChart from "./FullChart.vue";
	import MergedComparisonChart from "./MergedComparisonChart.vue";
	import { sessionStore as store } from "@/js/sessionStore";
	const {
		barChartDomain,
		canonicalBaseChartItems,
		formatValueDisplay,
		normalizePreviewChartItems,
		pieLegendLabelForPoint,
	} = require("@/js/chartValueDisplay");
	const {
		PREVIEW_DRAWABLE_HEIGHT,
		detectAdaptiveScale,
	} = require("@/js/adaptiveChartScale");
	const {
		buildCreditRatingPairs,
		isCreditRatingRow,
	} = require("@/js/creditRatingDisplay");
	const { buildComparisonDisplayPlan } = require("@/js/comparisonDisplayPlan");
	const {
		FALLBACK_CATEGORY_COLORS,
		PAPER_PIE_COLORS,
		STACKED_CHART_COLORS,
		buildCategoryColorMap,
	} = require("@/js/chartTheme");

	defineProps({
		div1RawData: Object,
		div3RawData: Object
	});

	const emit = defineEmits(["compareAttribute"]);

	const rowOrder = ref([]);
	const draggedRowId = ref("");
	const dragOverRowId = ref("");
	const baseRows = computed(() => store.session?.rankedRows || []);
	const rowKey = row => row?.id || `${row?.label || ""}:${row?.leftKey || ""}:${row?.rightKey || ""}`;
	const rows = computed(() => {
		const sourceRows = baseRows.value;
		if (!rowOrder.value.length) return sourceRows;
		const rowMap = new Map(sourceRows.map(row => [rowKey(row), row]));
		const ordered = rowOrder.value.map(id => rowMap.get(id)).filter(Boolean);
		const used = new Set(ordered.map(rowKey));
		return [...ordered, ...sourceRows.filter(row => !used.has(rowKey(row)))];
	});

	watch(
		() => `${store.session?.sessionId || ""}:${baseRows.value.map(rowKey).join("|")}`,
		() => {
			rowOrder.value = baseRows.value.map(rowKey);
			draggedRowId.value = "";
			dragOverRowId.value = "";
		},
		{ immediate: true }
	);
	const showFullChartModal = ref(false);
	const showEvidenceModal = ref(false);
	const isFullChartPending = ref(false);
	const currentChart = ref({
		title: "",
		data: [],
		type: "text",
		visualization: "text-only",
		fieldKey: "",
		details: [],
		combined: false,
		row: null,
		titles: {},
		scaleContext: null,
		side: "",
		categoryColors: {}
	});
	const evidenceState = ref({
		title: "",
		summary: "",
		scoreText: "",
		sides: []
	});
	let fullChartRenderToken = 0;

	const emptyChartState = title => ({
		title,
		data: [],
		type: "text",
		visualization: "text-only",
		fieldKey: "",
		details: [],
		combined: false,
		row: null,
		titles: {},
		scaleContext: null,
		side: "",
		categoryColors: {}
	});

	const deferFullChartRender = callback => {
		if (
			typeof window !== "undefined" &&
			typeof window.requestAnimationFrame === "function"
		) {
			window.requestAnimationFrame(() => {
				window.requestAnimationFrame(callback);
			});
			return;
		}
		setTimeout(callback, 0);
	};

	const articleTitle = side => store.session?.articles?.[side]?.title || side;

	const chartField = (row, side, compactPreview = false) => {
		const sideData = row.visualization?.[side] || {};
		if (Array.isArray(sideData.values) && sideData.values.length) {
			if (compactPreview) {
				return normalizedRowPreviewValues(row)
					.filter(value => value.side === side)
					.map(({ side: _side, sourceIndex: _sourceIndex, ...value }) => value);
			}
			return sideData.values.map(value => ({
				...value,
				display: valueDisplayText(value, sideData.raw, row.dataType),
				raw: value.rawText || value.raw || valueDisplayText(value, sideData.raw, row.dataType),
				label: value.label
			}));
		}
		return sideData.raw || "-";
	};

	const normalizedRowPreviewValues = row => {
		const entries = ["left", "right"].flatMap(side => {
			const sideData = row.visualization?.[side] || {};
			const values = Array.isArray(sideData.values) ? sideData.values : [];
			return values.map((value, sourceIndex) => {
				const display = valueDisplayText(value, sideData.raw, row.dataType);
				return {
					...value,
					side,
					sourceIndex,
					display,
					raw: value.rawText || value.raw || display,
					label: value.label,
				};
			});
		});
		return normalizePreviewChartItems(entries, chartDataType(row));
	};

	const rowCategoryLabel = (row, value, index, total) => {
		if (chartVisualization(row) === "pie-chart") {
			return pieLegendLabelForPoint(value, index, {
				fallback: row.label,
				total
			});
		}
		return value.label || value.raw || value.display || `${row.label || "Item"} ${index + 1}`;
	};

	const rowCategoryColorMap = row => {
		const visualization = chartVisualization(row);
		if (!["pie-chart", "stacked-chart"].includes(visualization)) return {};
		const labels = [];
		const valuesBySide = normalizedRowPreviewValues(row).reduce((groups, value) => {
			const side = value.side || "";
			groups[side] = groups[side] || [];
			groups[side].push(value);
			return groups;
		}, {});
		["left", "right"].forEach(side => {
			const sideValues = valuesBySide[side] || [];
			sideValues.forEach((value, index) => {
				labels.push(rowCategoryLabel(row, value, index, sideValues.length));
			});
		});
		const palette = visualization === "pie-chart"
			? PAPER_PIE_COLORS
			: STACKED_CHART_COLORS;
		return buildCategoryColorMap(labels, palette);
	};

	const canonicalFullChartField = (row, side) => {
		const normalized = normalizedRowPreviewValues(row)
			.filter(value => value.side === side)
			.map(({ side: _side, sourceIndex: _sourceIndex, ...value }) => value);
		return canonicalBaseChartItems(normalized);
	};

	const valueDisplayText = (value, sourceRaw = "", dataType = "") => {
		return formatValueDisplay(value, sourceRaw, dataType);
	};

	const chartVisualization = row => {
		const chartType = String(row.chartType || "").toLowerCase();
		const dataType = String(row.dataType || "").toLowerCase();
		if (dataType === "numerical") {
			return maxValueCount(row) > 3 ? "scatter-chart" : "bar-chart";
		}
		if (chartType === "pie") return "pie-chart";
		if (chartType === "stacked") return "stacked-chart";
		if (dataType === "proportional") {
			if (hasNonPartWholePercentage(row)) {
				return rowHasYearSeries(row) ? "line-chart" : "bar-chart";
			}
			const valueCount = maxValueCount(row);
			if (valueCount <= 1) return "bar-chart";
			return valueCount <= 4 ? "pie-chart" : "stacked-chart";
		}
		const map = {
			bar: "bar-chart",
			scatter: "scatter-chart",
			pie: "pie-chart",
			stacked: "stacked-chart",
			line: "line-chart",
			text: "text-only"
		};
		return map[chartType] || "text-only";
	};

	const creditRatingPairs = row => buildCreditRatingPairs(row);

	const displayPlan = row => buildComparisonDisplayPlan(row);

	const displayItems = (row, side) => displayPlan(row)[side] || [];

	const shouldShowDisplayLines = row => chartVisualization(row) === "text-only";

	const displayLineText = item => {
		if (!item?.label) return item?.valueText || "";
		return `${item.label}: ${item.valueText || "—"}`;
	};

	const displayLineClasses = item => ({
		"is-shared": item.shared,
		"is-single": item.colorKey === "single",
		"is-unmatched": !item.shared && item.colorKey !== "single",
	});

	const maxValueCount = row => {
		return Math.max(
			...["left", "right"].map(side => {
				const values = row.visualization?.[side]?.values;
				return Array.isArray(values) ? values.length : 0;
			})
		);
	};

	const hasNonPartWholePercentage = row => {
		if (String(row.dataType || "").toLowerCase() !== "proportional") return false;
		const sides = ["left", "right"]
			.map(side => row.visualization?.[side]?.values)
			.filter(values => Array.isArray(values) && values.length);
		if (!sides.length) return false;
		return !sides.every(values => isPartWholePercentageValues(values, row));
	};

	const isPartWholePercentageValues = (values, row) => {
		if (!Array.isArray(values) || values.length < 2 || valuesHaveYearSeries(values)) {
			return false;
		}
		if (isNonExhaustiveShareContext(row)) return false;
		const labels = values
			.map(value => normalizeLabel(value?.label))
			.filter(Boolean);
		if (new Set(labels).size < 2) return false;
		const numbers = values.map(value => Number(value?.value));
		if (
			numbers.some(value => !Number.isFinite(value) || value < 0 || value > 100)
		) {
			return false;
		}
		const total = numbers.reduce((sum, value) => sum + value, 0);
		return total >= 95 && total <= 105;
	};

	const normalizeLabel = label =>
		String(label || "")
			.trim()
			.toLowerCase()
			.replace(/\s+/g, " ");

	const isNonExhaustiveShareContext = row => {
		const context = [
			row?.label,
			row?.visualization?.left?.raw,
			row?.visualization?.right?.raw
		].join(" ").toLowerCase();
		if (!/\bpartners?\b/.test(context)) return false;
		const labels = ["left", "right"].flatMap(side => {
			const values = row?.visualization?.[side]?.values;
			return Array.isArray(values)
				? values.map(value => normalizeLabel(value?.label)).filter(Boolean)
				: [];
		});
		return !labels.some(label =>
			["other", "others", "remaining", "rest"].includes(label)
		);
	};

	const rowHasYearSeries = row =>
		["left", "right"].some(side => {
			const values = row.visualization?.[side]?.values;
			return valuesHaveYearSeries(values);
		});

	const valuesHaveYearSeries = values => {
		if (!Array.isArray(values) || values.length < 2) return false;
		const years = values
			.map(value => Number(value?.year))
			.filter(Number.isFinite);
		return new Set(years).size >= 2;
	};

	const chartDataType = row => {
		const dataType = String(row.dataType || "").toLowerCase();
		if (dataType === "proportional") return "percentage";
		if (dataType === "trend" && rowHasPercentValues(row)) return "percentage";
		if (["numerical", "trend", "ordinal"].includes(dataType)) return "number";
		return "text";
	};

	const chartDomain = row => {
		const visualization = chartVisualization(row);
		if (!["bar-chart", "line-chart"].includes(visualization)) return null;
		const values = normalizedRowPreviewValues(row)
			.map(value => Number(value.value))
			.filter(Number.isFinite);
		return sharedDomainForValues(values, visualization);
	};

	const lineChartDomain = values => {
		const nums = values.filter(Number.isFinite);
		if (!nums.length) return null;
		const min = Math.min(...nums);
		const max = Math.max(...nums);
		if (min === max) {
			const padding = Math.max(1, Math.abs(min) * 0.15);
			return [min - padding, max + padding];
		}
		const padding = (max - min) * 0.12;
		return [min - padding, max + padding];
	};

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
		const normalized = normalizedRowPreviewValues(row);
		const valuesForSide = side => {
			return normalized
				.filter(value => value.side === side)
				.map(value =>
					Number(compactPreview ? value.value : value.normalizedBaseValue)
				)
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
			valueSpace: compactPreview ? "compact-preview" : "normalized-base",
			decisionStatus: compactPreview ? "resolved" : "pending",
			requiresActualHeightDecision: !compactPreview,
			decision: compactPreview
				? detectAdaptiveScale({
						leftValues,
						rightValues,
						domain,
						drawableHeight: PREVIEW_DRAWABLE_HEIGHT,
						visualization,
					})
				: null,
		};
	};

	const canMergeChart = row => {
		if (chartVisualization(row) === "text-only") return false;
		return ["left", "right"].every(side => {
			const values = row.visualization?.[side]?.values;
			return Array.isArray(values) && values.some(value => Number.isFinite(Number(value.value)));
		});
	};

	const rowHasPercentValues = row => {
		return ["left", "right"].some(side => {
			const raw = row.visualization?.[side]?.raw;
			return raw !== null && raw !== undefined && String(raw).includes("%");
		});
	};

	const attributeInfoTitle = row => {
		return [
			`Data type: ${row?.dataType || "Unknown"}`,
			`Source type: ${sourceKindLabel(row?.sourceKind)}`,
			"Drag any cell to reorder the row"
		].join("；");
	};

	const rowDragClass = row => ({
		"is-dragging-row": draggedRowId.value === rowKey(row),
		"is-drag-over-row": dragOverRowId.value === rowKey(row) && draggedRowId.value !== rowKey(row)
	});

	const ensureRowOrder = () => {
		const ids = baseRows.value.map(rowKey);
		if (!rowOrder.value.length) {
			rowOrder.value = ids;
			return;
		}
		const known = new Set(ids);
		const kept = rowOrder.value.filter(id => known.has(id));
		const missing = ids.filter(id => !kept.includes(id));
		rowOrder.value = [...kept, ...missing];
	};

	const handleRowDragStart = (row, event) => {
		const id = rowKey(row);
		draggedRowId.value = id;
		dragOverRowId.value = id;
		ensureRowOrder();
		if (event?.dataTransfer) {
			event.dataTransfer.effectAllowed = "move";
			event.dataTransfer.setData("text/plain", id);
		}
	};

	const handleRowDragEnter = row => {
		if (!draggedRowId.value) return;
		dragOverRowId.value = rowKey(row);
	};

	const handleRowDragOver = (row, event) => {
		if (!draggedRowId.value) return;
		dragOverRowId.value = rowKey(row);
		if (event?.dataTransfer) event.dataTransfer.dropEffect = "move";
	};

	const handleRowDrop = (targetRow, event) => {
		const sourceId = draggedRowId.value || event?.dataTransfer?.getData("text/plain");
		const targetId = rowKey(targetRow);
		if (!sourceId || !targetId || sourceId === targetId) {
			handleRowDragEnd();
			return;
		}
		ensureRowOrder();
		const nextOrder = [...rowOrder.value];
		const from = nextOrder.indexOf(sourceId);
		const to = nextOrder.indexOf(targetId);
		if (from >= 0 && to >= 0) {
			nextOrder.splice(from, 1);
			nextOrder.splice(to, 0, sourceId);
			rowOrder.value = nextOrder;
		}
		handleRowDragEnd();
	};

	const handleRowDragEnd = () => {
		draggedRowId.value = "";
		dragOverRowId.value = "";
	};

	const rawText = (row, side) => {
		const raw = row.visualization?.[side]?.raw;
		if (raw === null || raw === undefined || raw === "") return "-";
		return String(raw);
	};

	const extractedValueText = (row, side) => {
		const sideData = row.visualization?.[side] || {};
		if (!Array.isArray(sideData.values) || !sideData.values.length) return "";
		return sideData.values
			.map(value => valueDisplayText(value, sideData.raw, row.dataType))
			.join("\n");
	};

	const detailRows = (row, side) => {
		const rows = [];
		const extracted = extractedValueText(row, side);
		if (extracted) {
			rows.push({ label: "Normalized value", value: extracted });
		}
		const raw = rawText(row, side);
		if (raw !== "-") {
			rows.push({ label: "Raw value", value: raw });
		}
		return rows;
	};

	const detailText = (row, side) => {
		const details = detailRows(row, side);
		return details.map(detail => `${detail.label}: ${detail.value}`).join("\n");
	};

	const highlightSide = (row, side) => {
		const primary = row[`${side}SourceIds`] || [];
		const related = row[`${side}RelatedSourceIds`] || [];
		store.highlight(primary, related);
	};

	const highlightBoth = row => {
		store.highlight(
			[...(row.leftSourceIds || []), ...(row.rightSourceIds || [])],
			[...(row.leftRelatedSourceIds || []), ...(row.rightRelatedSourceIds || [])]
		);
	};

	const rowHighlightKey = row =>
		row?.id || `${row?.label || ""}:${row?.leftKey || ""}:${row?.rightKey || ""}`;

	const rowPrimarySourceIds = row => [
		...(row.leftSourceIds || []),
		...(row.rightSourceIds || [])
	];

	const rowRelatedSourceIds = row => [
		...(row.leftRelatedSourceIds || []),
		...(row.rightRelatedSourceIds || [])
	];

	let pinnedMetaCell = null;

	const setPinnedMetaCell = (cell, pinned) => {
		if (pinnedMetaCell && pinnedMetaCell !== cell) {
			pinnedMetaCell.classList.remove("is-pinned");
		}
		if (!cell) {
			pinnedMetaCell = null;
			return;
		}
		cell.classList.toggle("is-pinned", pinned);
		pinnedMetaCell = pinned ? cell : null;
	};

	const togglePinnedHighlight = (row, event) => {
		const pinned = store.togglePinnedHighlight(
			rowHighlightKey(row),
			rowPrimarySourceIds(row),
			rowRelatedSourceIds(row)
		);
		setPinnedMetaCell(event?.currentTarget || null, pinned);
	};

	const clearHighlight = () => {
		store.clearHighlight();
	};

	const sourceKindLabel = sourceKind => {
		const key = String(sourceKind || "").toLowerCase();
		if (key.includes("infobox") && key.includes("body")) return "Infobox + body";
		if (key.includes("infobox")) return "Infobox";
		if (key.includes("body") || key.includes("text")) return "Body";
		return sourceKind || "Source";
	};

	const scoreExplanation = row => {
		const chartType = chartVisualization(row).replace("-chart", "");
		return [
			`Data type: ${row?.dataType || "Unknown"}`,
			`Chart type: ${chartType || "Text"}`,
			`Source type: ${sourceKindLabel(row?.sourceKind)}`
		].join("\n");
	};

	const sourceRefForId = sourceId => {
		const source = store.session?.sourceMap?.[sourceId] || store.session?.source_map?.[sourceId];
		if (!source) return null;
		return {
			id: sourceId,
			kind: source.sourceType || source.kind || source.sourceKind || source.type || "source",
			text: source.text || source.value || source.htmlText || source.label || source.title || ""
		};
	};

	const uniqueIds = ids => [...new Set((ids || []).filter(Boolean).map(String))];

	const evidenceSide = (row, side) => {
		const sourceIds = uniqueIds([
			...(row?.[`${side}SourceIds`] || []),
			...(row?.[`${side}RelatedSourceIds`] || [])
		]);
		return {
			key: side,
			title: articleTitle(side),
			details: detailRows(row, side),
			sourceIds,
			sources: sourceIds.map(sourceRefForId).filter(Boolean)
		};
	};

	const showEvidence = (row, side = "both") => {
		const sides = side === "both" ? ["left", "right"] : [side];
		evidenceState.value = {
			title: `Evidence source - ${row?.label || "Attribute"}`,
			summary: `This panel shows the raw value, normalized value, source IDs, and traceable evidence for the selected comparison attribute. Click a source ID to jump to and pin the highlighted passage in the original text.`,
			scoreText: scoreExplanation(row).replace(/\n/g, "；"),
			sides: sides.map(item => evidenceSide(row, item))
		};
		showEvidenceModal.value = true;
	};

	const closeEvidence = () => {
		showEvidenceModal.value = false;
	};

	const pinSourceId = sourceId => {
		if (!sourceId) return;
		store.pin([sourceId], [], `evidence:${sourceId}`);
		store.revealSourceIds = [sourceId];
		store.revealBehavior = "smooth";
		store.revealRequestId += 1;
	};

	const showFullChart = (row, side) => {
		const token = ++fullChartRenderToken;
		const title = `${articleTitle(side)} - ${row.label}`;
		currentChart.value = emptyChartState(title);
		showFullChartModal.value = true;
		isFullChartPending.value = true;
		deferFullChartRender(() => {
			if (token !== fullChartRenderToken || !showFullChartModal.value) return;
			const scaleContext = adaptiveScaleContext(row, { compactPreview: false });
			currentChart.value = {
				title,
				data: scaleContext?.valueSpace === "normalized-base"
					? canonicalFullChartField(row, side)
					: chartField(row, side),
				type: chartDataType(row),
				visualization: chartVisualization(row),
				fieldKey: row.label,
				details: detailRows(row, side),
				combined: false,
				row: null,
				titles: {},
				scaleContext,
				side,
				categoryColors: rowCategoryColorMap(row)
			};
			isFullChartPending.value = false;
		});
	};

	const showCombinedChart = row => {
		if (!canMergeChart(row)) return;
		fullChartRenderToken += 1;
		isFullChartPending.value = false;
		currentChart.value = {
			title: `Merged chart - ${row.label}`,
			data: [],
			type: chartDataType(row),
			visualization: "merged-comparison",
			fieldKey: row.label,
			details: [],
			combined: true,
			scaleContext: null,
			side: "",
			row: {
				...row,
				mergeVisualization: chartVisualization(row),
				categoryColors: rowCategoryColorMap(row)
			},
			titles: {
				left: articleTitle("left"),
				right: articleTitle("right")
			}
		};
		showFullChartModal.value = true;
	};

	const closeFullChart = () => {
		fullChartRenderToken += 1;
		isFullChartPending.value = false;
		showFullChartModal.value = false;
	};
</script>

<style scoped>
	.compare-container {
		width: 100%;
		height: 100%;
		padding: 0;
		box-sizing: border-box;
		position: relative;
		background: #ffffff;
		color: #1f2937;
	}

	.initial-loading,
	.empty-state {
		display: flex;
		min-height: 220px;
		align-items: center;
		justify-content: center;
		color: #64748b;
		font-size: 13px;
		text-align: center;
	}

	.initial-loading {
		flex-direction: column;
	}

	.loading-spinner {
		width: 30px;
		height: 30px;
		border: 3px solid #e2e8f0;
		border-top: 3px solid #2563eb;
		border-radius: 50%;
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		to {
			transform: rotate(360deg);
		}
	}

	.comparison-grid {
		display: grid;
		grid-template-columns: minmax(150px, 1fr) minmax(82px, 96px) minmax(150px, 1fr);
		width: 100%;
		min-height: 100%;
		border: 0;
		background: #dfe7f1;
		gap: 1px;
	}

	.comparison-row {
		display: contents;
	}

	.header {
		position: sticky;
		top: 0;
		z-index: 5;
		background: linear-gradient(180deg, #fbfdff 0%, #f1f5f9 100%);
		padding: 10px 8px;
		border-bottom: 1px solid #cfd8e5;
		box-shadow: 0 1px 0 rgba(255, 255, 255, 0.82) inset;
		font-weight: 750;
		text-align: center;
		color: #243447;
		font-size: 11px;
		line-height: 1.25;
		overflow-wrap: anywhere;
		min-width: 0;
		word-break: normal;
	}

	.cell {
		min-width: 0;
		min-height: 96px;
		padding: 4px;
		display: flex;
		align-items: center;
		justify-content: center;
		overflow: hidden;
		background: #ffffff;
		transition: background 0.16s ease, box-shadow 0.16s ease, opacity 0.16s ease;
	}

	.cell[draggable="true"] {
		cursor: grab;
	}

	.cell[draggable="true"]:active {
		cursor: grabbing;
	}

	.cell.is-dragging-row {
		opacity: 0.48;
		background: #eef5ff;
	}

	.cell.is-drag-over-row {
		box-shadow: inset 0 3px 0 rgba(56, 103, 168, 0.82);
		background: #f5f9ff;
	}

	.value-cell {
		flex-direction: column;
		gap: 4px;
		background: #ffffff;
		padding: 4px;
		justify-content: center;
	}

	.value-cell:hover {
		background: #fbfdff;
		box-shadow: inset 0 0 0 2px rgba(56, 103, 168, 0.12);
	}

	.middle-column {
		position: relative;
		flex-direction: column;
		align-items: center;
		gap: 6px;
		text-align: center;
		background: #f7fafc;
	}

	.meta-cell {
		padding: 6px 4px;
		border-left: 1px solid rgba(226, 232, 240, 0.7);
		border-right: 1px solid rgba(226, 232, 240, 0.7);
		justify-content: center;
	}

	.meta-cell:hover {
		background: #f1f6fb;
	}

	.meta-cell.is-pinned {
		background: #edf5ff;
		box-shadow: inset 0 0 0 2px rgba(56, 103, 168, 0.24);
	}

	.meta-click-zone {
		display: contents;
	}

	.row-number {
		position: absolute;
		top: 5px;
		left: 5px;
		display: grid;
		width: 16px;
		height: 16px;
		place-items: center;
		border-radius: 3px;
		background: #e8eef6;
		color: #4b5f76;
		font-size: 9px;
		font-weight: 750;
	}

	.field-name {
		max-width: 100%;
		padding: 0 10px;
		color: #172033;
		font-size: 10.5px;
		font-weight: 750;
		line-height: 1.25;
		overflow-wrap: anywhere;
	}

	.meta-compact-line {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		justify-content: center;
		align-items: center;
		max-width: 100%;
	}

	.type-badge,
	.source-badge {
		padding: 1px 4px;
		border-radius: 3px;
		font-size: 9px;
		line-height: 1.25;
		border: 1px solid transparent;
		font-weight: 650;
		max-width: 100%;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.type-badge {
		background: #eaf2fb;
		border-color: #c9d9eb;
		color: #2c5b8f;
	}

	.source-badge {
		background: #eef7ef;
		border-color: #cfe2d2;
		color: #4d783d;
	}
		.icon-actions {
			display: flex;
			width: 100%;
			gap: 5px;
			justify-content: center;
			align-items: center;
			flex-wrap: nowrap;
		}

		.icon-btn {
			display: inline-flex;
			align-items: center;
			justify-content: center;
			width: 22px;
			height: 20px;
			border: 1px solid rgba(56, 103, 168, 0.34);
			border-radius: 5px;
			background: #f8fbff;
			color: #3867a8;
			line-height: 1;
			padding: 0;
			cursor: pointer;
			box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85);
			transition: transform 0.16s ease, background 0.16s ease, border-color 0.16s ease, color 0.16s ease;
		}

		.icon-btn svg {
			width: 13px;
			height: 13px;
			display: block;
			fill: none;
			stroke: currentColor;
			stroke-width: 1.9;
			stroke-linecap: round;
			stroke-linejoin: round;
		}

		.icon-btn:hover {
		background: #edf5ff;
		border-color: rgba(56, 103, 168, 0.68);
		color: #254d82;
		transform: translateY(-1px);
	}

	.icon-btn.merge {
		border-color: rgba(126, 87, 194, 0.34);
		background: #fbf9ff;
		color: #6d4db2;
	}

	.icon-btn.merge:hover {
		background: #f3efff;
		border-color: rgba(126, 87, 194, 0.68);
		color: #5d3fa3;
	}

	.icon-btn.is-disabled,
	.icon-btn:disabled {
		cursor: not-allowed;
		opacity: 0.38;
		transform: none;
		box-shadow: none;
	}

	.evidence-peek {
		position: absolute;
		right: 5px;
		bottom: 5px;
		border: 1px solid rgba(148, 163, 184, 0.55);
		border-radius: 999px;
		background: rgba(255, 255, 255, 0.9);
		color: #3867a8;
		font-size: 10px;
		font-weight: 760;
		padding: 2px 7px;
		cursor: pointer;
		opacity: 0;
		transition: opacity 0.16s ease, background 0.16s ease, transform 0.16s ease;
	}

	.value-cell:hover .evidence-peek {
		opacity: 1;
	}

	.evidence-peek:hover {
		background: #eff6ff;
		transform: translateY(-1px);
	}

	.full-chart-modal,
	.evidence-modal {
		position: fixed;
		inset: 0;
		background: rgba(15, 23, 42, 0.5);
		z-index: 3000;
		display: flex;
		align-items: center;
		justify-content: center;
		backdrop-filter: blur(3px);
	}

	.modal-content {
		background: white;
		border: 1px solid rgba(226, 232, 240, 0.9);
		border-radius: 10px;
		width: min(980px, 92vw);
		max-height: 86vh;
		padding: 20px;
		position: relative;
		overflow: auto;
		box-shadow:
			0 18px 45px rgba(15, 23, 42, 0.22),
			0 2px 8px rgba(15, 23, 42, 0.1);
	}

	.modal-content.single-full-chart-content {
		width: min(980px, 92vw);
	}

	.single-full-chart-content .chart-container {
		width: min(760px, 100%);
		max-width: 760px;
		margin: 0 auto;
	}

	.modal-content h3 {
		margin: 0 36px 16px 0;
		color: #172033;
		font-size: 18px;
		line-height: 1.3;
		font-weight: 750;
	}

	.close-btn {
		position: absolute;
		right: 12px;
		top: 12px;
		border: 0;
		background: #f1f5f9;
		color: #334155;
		border-radius: 999px;
		width: 30px;
		height: 30px;
		cursor: pointer;
		font-size: 13px;
		font-weight: 700;
		transition: background 0.16s ease, transform 0.16s ease;
	}

	.close-btn:hover {
		background: #e2e8f0;
		transform: scale(1.04);
	}

	.evidence-panel {
		background: #ffffff;
		border: 1px solid rgba(226, 232, 240, 0.95);
		border-radius: 12px;
		width: min(920px, 92vw);
		max-height: 86vh;
		padding: 20px;
		position: relative;
		overflow: auto;
		box-shadow: 0 18px 45px rgba(15, 23, 42, 0.22);
	}

	.evidence-panel h3 {
		margin: 0 36px 8px 0;
		font-size: 18px;
		color: #172033;
	}

	.evidence-summary {
		margin: 0 0 12px;
		color: #64748b;
		font-size: 13px;
		line-height: 1.5;
	}

	.evidence-columns {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
		gap: 12px;
	}

	.evidence-column {
		border: 1px solid #dbe3ee;
		border-radius: 10px;
		padding: 12px;
		background: #fbfdff;
	}

	.evidence-column h4 {
		margin: 0 0 10px;
		font-size: 14px;
		color: #243447;
	}

	.evidence-column dl {
		display: grid;
		grid-template-columns: 74px 1fr;
		gap: 6px 8px;
		margin: 0 0 10px;
		font-size: 12px;
	}

	.evidence-column dt {
		color: #64748b;
		font-weight: 760;
	}

	.evidence-column dd {
		margin: 0;
		color: #1f2937;
		overflow-wrap: anywhere;
	}

	.source-id-list {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin-bottom: 10px;
	}

	.source-id-list button,
	.source-snippets header button {
		border: 1px solid #93c5fd;
		background: #eff6ff;
		color: #1d4ed8;
		border-radius: 999px;
		padding: 3px 8px;
		font-size: 11px;
		font-weight: 720;
		cursor: pointer;
	}

	.source-snippets {
		display: grid;
		gap: 8px;
	}

	.source-snippets article {
		border-left: 3px solid #93c5fd;
		background: #ffffff;
		border-radius: 6px;
		padding: 8px 9px;
	}

	.source-snippets header {
		display: flex;
		align-items: center;
		gap: 8px;
		margin-bottom: 5px;
	}

	.source-snippets header span {
		font-size: 11px;
		color: #64748b;
	}

	.source-snippets p,
	.no-source {
		margin: 0;
		font-size: 12px;
		line-height: 1.48;
		color: #334155;
	}

	.chart-container {
		min-height: 360px;
	}

	.chart-loading {
		display: flex;
		align-items: stretch;
		justify-content: stretch;
		min-height: 420px;
		border: 1px solid #dbe3ee;
		border-radius: 8px;
		background: #fbfdff;
		overflow: hidden;
	}

	.chart-loading-surface {
		width: 100%;
		background:
			linear-gradient(90deg, rgba(241, 245, 249, 0.3), rgba(226, 232, 240, 0.75), rgba(241, 245, 249, 0.3)),
			repeating-linear-gradient(0deg, transparent 0, transparent 51px, rgba(148, 163, 184, 0.18) 52px),
			repeating-linear-gradient(90deg, transparent 0, transparent 87px, rgba(148, 163, 184, 0.14) 88px);
		background-size: 220px 100%, auto, auto;
		animation: chartLoadingSweep 1s ease-in-out infinite;
	}

	@keyframes chartLoadingSweep {
		from { background-position: -220px 0, 0 0, 0 0; }
		to { background-position: 100% 0, 0 0, 0 0; }
	}

	.comparison-value-list {
		display: grid;
		width: 100%;
		gap: 5px;
		align-content: start;
	}

	.comparison-value-line {
		display: block;
		width: 100%;
		padding: 5px 7px;
		border-left: 2px solid #d5dfeb;
		border-radius: 5px;
		background: #fbfdff;
		color: #1f2937;
		font-size: 12px;
		font-weight: 560;
		line-height: 1.38;
		overflow-wrap: anywhere;
		box-sizing: border-box;
	}

	.comparison-value-line.is-single {
		border-left-color: transparent;
		background: transparent;
		padding-left: 1px;
		font-size: 13px;
		font-weight: 650;
	}

	.comparison-value-line.is-unmatched {
		background: #fcfcfd;
		color: #334155;
	}

	.comparison-value-label {
		margin-right: 4px;
		font-weight: 820;
	}

	.comparison-value-label[class*="color-shared-"] { color: #375f8f; }
	.comparison-value-label[class*="color-unmatched"] { color: #64748b; }
	.comparison-value-label.color-shared-0 { color: #2f6f9f; }
	.comparison-value-label.color-shared-1 { color: #7a5a12; }
	.comparison-value-label.color-shared-2 { color: #6b4fa3; }
	.comparison-value-label.color-shared-3 { color: #23745a; }
	.comparison-value-label.color-shared-4 { color: #9a4f54; }

	.comparison-value-text {
		font-weight: 610;
	}

	.comparison-value-list-left .comparison-value-line {
		border-left-color: rgba(56, 103, 168, 0.28);
	}

	.comparison-value-list-right .comparison-value-line {
		border-left-color: rgba(95, 143, 63, 0.28);
	}

	.credit-rating-list {
		display: grid;
		width: 100%;
		gap: 6px;
		align-content: center;
	}

	.credit-agency-card {
		display: grid;
		gap: 6px;
		padding: 7px;
		border: 1px solid #d9e2ee;
		border-radius: 7px;
		background: #ffffff;
		box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
	}

	.credit-rating-list-left .credit-agency-card {
		border-left: 3px solid #3867a8;
	}

	.credit-rating-list-right .credit-agency-card {
		border-left: 3px solid #5f8f3f;
	}

	.credit-agency-name {
		color: #334155;
		font-size: 11px;
		font-weight: 800;
		line-height: 1.1;
		white-space: nowrap;
	}

	.credit-chip-grid {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}

	.credit-chip {
		display: inline-flex;
		max-width: 100%;
		align-items: center;
		gap: 4px;
		padding: 3px 5px;
		border: 1px solid #dbe4ef;
		border-radius: 5px;
		background: #f8fafc;
		line-height: 1;
	}

	.credit-chip span {
		color: #64748b;
		font-size: 9px;
		font-weight: 750;
	}

	.credit-chip strong {
		color: #111827;
		font-size: 11px;
		font-weight: 800;
		white-space: nowrap;
	}

	.credit-empty {
		color: #94a3b8;
		font-size: 12px;
		font-weight: 700;
	}

	:deep(.simple-chart) {
		width: 100%;
		min-height: 84px;
	}

	:deep(.simple-text) {
		font-size: 12px;
		line-height: 1.35;
	}

	@media (max-width: 1180px) {
		.comparison-grid {
			grid-template-columns: minmax(0, 1fr) minmax(72px, 82px) minmax(0, 1fr);
		}

		.header {
			padding: 8px 6px;
			font-size: 10.5px;
			line-height: 1.2;
		}

		.cell {
			padding: 4px;
		}

		.field-name {
			padding: 0 12px;
			font-size: 10.5px;
		}
	}

	@media (max-width: 760px) {
		.comparison-grid {
			grid-template-columns: minmax(0, 1fr) minmax(62px, 72px) minmax(0, 1fr);
		}

		.header {
			padding: 7px 4px;
			font-size: 10px;
		}

		.value-cell {
			padding: 4px;
		}

	}
</style>
