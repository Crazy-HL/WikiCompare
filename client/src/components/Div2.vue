<template>
	<div class="main-container">
		<div class="chat-container">
			<div class="chat-history">
				<div
					v-for="(message, index) in chatHistory"
					:key="index"
					:class="['message', message.role, { error: message.error }]">
					<div v-if="message.source" class="message-source">{{ message.source }}</div>
					<div class="message-content" v-html="message.content"></div>
					<CitationChips :citations="message.citations" />
				</div>
				<div v-if="isLoading" class="loading-indicator">
					<div class="loading-spinner"></div>
					Processing...
				</div>
				<div
					v-if="activeSuggestedQuestion"
					class="chat-suggestion"
					role="button"
					tabindex="0"
					title="Click to fill in; scroll to switch suggestions"
					@wheel.prevent="handleSuggestionWheel"
					@touchstart.passive="handleSuggestionTouchStart"
					@touchend.passive="handleSuggestionTouchEnd"
					@click="applySuggestedQuestion(activeSuggestedQuestion)"
					@keydown.enter.prevent="applySuggestedQuestion(activeSuggestedQuestion)"
					@keydown.space.prevent="applySuggestedQuestion(activeSuggestedQuestion)">
					<span class="chat-suggestion-prefix">Suggested follow-up</span>
					<span class="chat-suggestion-text">{{ activeSuggestedQuestion }}</span>
				</div>
			</div>
		</div>

		<div class="vis-container">
			<CompareTable class="compare-table" @compareAttribute="handleAttributeComparison" />
		</div>


		<div class="input-area">
			<div class="input-container">
				<textarea
					v-model="userQuestion"
					rows="2"
					placeholder="Enter your question..."
					:disabled="isLoading"></textarea>
				<div class="button-container">
					<button @click="askQuestion" :disabled="isLoading">
						{{ isLoading ? "Processing..." : "Send" }}
					</button>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
	import { computed, nextTick, ref, watch } from "vue";
	import CompareTable from "@/components/compoents_base/CompareTable.vue";
	import CitationChips from "@/components/compoents_base/CitationChips.vue";
	import { postJson } from "@/api";
	import { sessionStore } from "@/js/sessionStore";
	const {
		conversationHistoryFromMessages,
	} = require("@/js/conversationHistory");
	const {
		isOfflineNow,
		WIKICOMPARE_OFFLINE_MESSAGE,
	} = require("@/js/offlineSupport");

	const userQuestion = ref("");
	const chatHistory = ref([]);
	const isLoading = ref(false);
	const autoAnalyzedSessionKey = ref("");
	const lastUserQuestion = ref("");
	const suggestionIndex = ref(0);
	const suggestionTouchStartX = ref(0);

	const topRows = computed(() => (sessionStore.session?.rankedRows || []).slice(0, 3));
	const topDifferenceRow = computed(() => topRows.value[0] || null);
	const leftArticleTitle = computed(() => sessionStore.session?.articles?.left?.title || "Left article");
	const rightArticleTitle = computed(() => sessionStore.session?.articles?.right?.title || "Right article");

	const formatScore = value => {
		const number = Number(value);
		if (!Number.isFinite(number)) return "—";
		return number.toFixed(2);
	};

	const suggestedQuestions = computed(() => {
		const row = topDifferenceRow.value;
		const baseQuestion = lastUserQuestion.value.trim();

		if (baseQuestion) {
			return [
				`Continue from the previous question: ${baseQuestion}. What original evidence supports each article?`,
				`Please further check whether the difference in the previous question is affected by other attributes.`,
				`Summarize the previous answer as one verifiable comparison conclusion and list the evidence sources.`
			];
		}

		if (!row) return [];
		const label = row.label;
		return [
			`Compare ${leftArticleTitle.value} and ${rightArticleTitle.value} on "${label}" and explain where the key evidence comes from.`,
			`Verify only from the source text whether the "${label}" row is reliable: what evidence supports each side?`,
			`Around "${label}", suggest two follow-up reading questions for comparing ${leftArticleTitle.value} and ${rightArticleTitle.value}.`
		];
	});

	const visibleSuggestedQuestions = computed(() => {
		if (userQuestion.value.trim()) return [];
		return suggestedQuestions.value;
	});

	const normalizeSuggestionIndex = () => {
		const count = visibleSuggestedQuestions.value.length;
		if (!count) {
			suggestionIndex.value = 0;
			return;
		}
		suggestionIndex.value = ((suggestionIndex.value % count) + count) % count;
	};

	const activeSuggestedQuestion = computed(() => {
		const questions = visibleSuggestedQuestions.value;
		if (!questions.length) return "";
		const index = ((suggestionIndex.value % questions.length) + questions.length) % questions.length;
		return questions[index];
	});

	watch(
		() => suggestedQuestions.value.join("\n"),
		() => {
			suggestionIndex.value = 0;
		}
	);

	watch(
		() => visibleSuggestedQuestions.value.length,
		() => normalizeSuggestionIndex()
	);

	const ensureSessionReadyAndAnalyze = async (sessionId, row) => {
		const restored = await sessionStore.ensureBackendSession();
		if (!restored) return;
		if (sessionStore.session?.sessionId !== sessionId) return;
		nextTick(() => runAutomaticAttributeAnalysis(sessionId, row));
	};

	watch(
		() => sessionStore.session?.sessionId,
		sessionId => {
			if (!sessionId) return;
			chatHistory.value = [];
			lastUserQuestion.value = "";
			suggestionIndex.value = 0;
			const topRow = topDifferenceRow.value;
			if (topRow) {
				void ensureSessionReadyAndAnalyze(sessionId, topRow);
			}
		},
		{ immediate: true }
	);

	const scrollToBottom = () => {
		nextTick(() => {
			const container = document.querySelector(".chat-history");
			if (container) {
				container.scrollTop = container.scrollHeight;
			}
		});
	};

	const formatAnalysisResult = text => {
		if (!text) return "";
		const formatted = String(text)
			.replace(/^# (.*$)/gm, "<h1>$1</h1>")
			.replace(/^## (.*$)/gm, "<h2>$1</h2>")
			.replace(/^### (.*$)/gm, "<h3>$1</h3>")
			.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
			.replace(/\*(.*?)\*/g, "<em>$1</em>")
			.replace(/`(.*?)`/g, "<code>$1</code>")
			.replace(/(?:^|\n)\d+\.\s+(.*)/g, "<li>$1</li>")
			.replace(/(?:^|\n)-\s+(.*)/g, "<li>$1</li>")
			.replace(/(<li>.*<\/li>)/gs, "<ul>$1</ul>")
			.replace(/\n\n/g, "<br><br>")
			.replace(/\n/g, "<br>");
		return `<div class="markdown-content">${formatted}</div>`;
	};

	const pushError = content => {
		chatHistory.value.push({
			role: "assistant",
			content,
			timestamp: new Date().toLocaleString(),
			error: true
		});
		scrollToBottom();
	};

	const requireSession = () => {
		if (sessionStore.session?.sessionId) return true;
		pushError("Please enter two source page URLs and load a comparison session.");
		return false;
	};

	const applySuggestedQuestion = question => {
		if (!question) return;
		userQuestion.value = question;
		nextTick(() => {
			document.querySelector(".input-container textarea")?.focus();
		});
	};

	const nextSuggestion = () => {
		const count = visibleSuggestedQuestions.value.length;
		if (count <= 1) return;
		suggestionIndex.value = (suggestionIndex.value + 1) % count;
	};

	const previousSuggestion = () => {
		const count = visibleSuggestedQuestions.value.length;
		if (count <= 1) return;
		suggestionIndex.value = (suggestionIndex.value - 1 + count) % count;
	};

	const handleSuggestionWheel = event => {
		if (Math.abs(event.deltaY) < Math.abs(event.deltaX)) {
			event.deltaX > 0 ? nextSuggestion() : previousSuggestion();
			return;
		}
		event.deltaY > 0 ? nextSuggestion() : previousSuggestion();
	};

	const handleSuggestionTouchStart = event => {
		suggestionTouchStartX.value = event.changedTouches?.[0]?.clientX || 0;
	};

	const handleSuggestionTouchEnd = event => {
		const endX = event.changedTouches?.[0]?.clientX || 0;
		const distance = endX - suggestionTouchStartX.value;
		if (Math.abs(distance) < 28) return;
		distance < 0 ? nextSuggestion() : previousSuggestion();
	};

	const createAutoQuestion = row => {
		return `Automatically analyze the difference in "${row.label}" between ${leftArticleTitle.value} and ${rightArticleTitle.value}.`;
	};

	const askQuestion = async () => {
		const question = userQuestion.value.trim();
		if (!question) {
			pushError("Question cannot be empty");
			return;
		}
		if (!requireSession()) return;
		if (isOfflineNow()) {
			pushError(`${WIKICOMPARE_OFFLINE_MESSAGE}<br>Offline mode: question answering requires the LLM and will be available again when online.`);
			return;
		}

		const conversationHistory = conversationHistoryFromMessages(chatHistory.value);
		lastUserQuestion.value = question;
		chatHistory.value.push({
			role: "user",
			content: question,
			conversationContent: question,
			timestamp: new Date().toLocaleString()
		});
		userQuestion.value = "";
		isLoading.value = true;

		try {
			const response = await postJson("api/ask", {
				sessionId: sessionStore.session.sessionId,
				question,
				conversationHistory: conversationHistory
			});
			chatHistory.value.push({
				role: "assistant",
				content: formatAnalysisResult(response.answer),
				conversationContent: response.answer,
				source: response.llmUsed ? "LLM" : "Rule fallback",
				citations: response.citations || [],
				timestamp: new Date().toLocaleString()
			});
		} catch (error) {
			const sessionNotFound = error.response?.status === 404 && /Session not found/i.test(error.response?.data?.error || "");
			if (sessionNotFound && await sessionStore.ensureBackendSession(true)) {
				try {
					const retryResponse = await postJson("api/ask", {
						sessionId: sessionStore.session.sessionId,
						question,
						conversationHistory: conversationHistory
					});
					chatHistory.value.push({
						role: "assistant",
						content: formatAnalysisResult(retryResponse.answer),
						conversationContent: retryResponse.answer,
						source: retryResponse.llmUsed ? "LLM" : "Rule fallback",
						citations: retryResponse.citations || [],
						timestamp: new Date().toLocaleString()
					});
					return;
				} catch (retryError) {
					pushError(`Request failed: ${retryError.response?.data?.error || retryError.message || "Unknown error"}`);
				} finally {
					isLoading.value = false;
					scrollToBottom();
				}
				return;
			}
			pushError(`Request failed: ${error.response?.data?.error || error.message || "Unknown error"}`);
		} finally {
			isLoading.value = false;
			scrollToBottom();
		}
	};

	const runAutomaticAttributeAnalysis = (sessionId, row) => {
		const autoKey = `${sessionId}:${row.id}`;
		if (autoAnalyzedSessionKey.value === autoKey) return;
		autoAnalyzedSessionKey.value = autoKey;
		handleAttributeComparison(row, { auto: true, sessionId });
	};

	const handleAttributeComparison = async (row, options = {}) => {
		if (!row) return;
		if (!requireSession()) return;
		if (!await sessionStore.ensureBackendSession()) return;
		if (isOfflineNow()) {
			pushError(`${WIKICOMPARE_OFFLINE_MESSAGE}<br>Offline mode: attribute analysis requires the backend/LLM and will be available again when online.`);
			return;
		}

		const sessionId = options.sessionId || sessionStore.session.sessionId;
		const isAuto = options.auto === true;
		isLoading.value = true;
		if (isAuto) {
			const autoQuestion = createAutoQuestion(row);
			chatHistory.value.push({
				role: "user",
				content: autoQuestion,
				conversationContent: autoQuestion,
				source: "Auto-sent",
				timestamp: new Date().toLocaleString()
			});
		} else {
			chatHistory.value.push({
				role: "assistant",
				content: `Comparing <strong>${row.label}</strong>...`,
				timestamp: new Date().toLocaleString()
			});
		}
		scrollToBottom();

		try {
			const response = await postJson("api/analyze-attribute", {
				sessionId,
				attributeId: row.id
			});
			if (sessionStore.session?.sessionId !== sessionId) return;
			chatHistory.value.push({
				role: "assistant",
				content: formatAnalysisResult(response.summary),
				conversationContent: `Attribute comparison for "${row.label}": ${response.summary}`,
				source: response.llmUsed ? "LLM" : "Rule fallback",
				citations: response.citations || [],
				timestamp: new Date().toLocaleString()
			});
		} catch (error) {
			if (sessionStore.session?.sessionId !== sessionId) return;
			const sessionNotFound = error.response?.status === 404 && /Session not found/i.test(error.response?.data?.error || "");
			if (sessionNotFound && await sessionStore.ensureBackendSession(true)) {
				try {
					const retryResponse = await postJson("api/analyze-attribute", {
						sessionId: sessionStore.session.sessionId,
						attributeId: row.id
					});
					if (sessionStore.session?.sessionId !== sessionId) return;
					chatHistory.value.push({
						role: "assistant",
						content: formatAnalysisResult(retryResponse.summary),
						conversationContent: `Attribute comparison for "${row.label}": ${retryResponse.summary}`,
						source: retryResponse.llmUsed ? "LLM" : "Rule fallback",
						citations: retryResponse.citations || [],
						timestamp: new Date().toLocaleString()
					});
					return;
				} catch (retryError) {
					const retryMessage = `Comparison analysis failed: ${retryError.response?.data?.error || retryError.message || "Unknown error"}`;
					if (isAuto) {
						pushError(`Automatic analysis failed: ${retryMessage}`);
					} else {
						pushError(retryMessage);
					}
				} finally {
					if (sessionStore.session?.sessionId === sessionId) {
						isLoading.value = false;
						scrollToBottom();
					}
				}
				return;
			}
			const message = `Comparison analysis failed: ${error.response?.data?.error || error.message || "Unknown error"}`;
			if (isAuto) {
				pushError(`Automatic analysis failed: ${message}`);
			} else {
				pushError(message);
			}
		} finally {
			if (sessionStore.session?.sessionId === sessionId) {
				isLoading.value = false;
				scrollToBottom();
			}
		}
	};
</script>

<style scoped>
	.main-container {
		display: flex;
		flex-direction: column;
		height: 100%;
		background: #f8fafc;
		overflow: hidden;
	}

	.chat-container {
		flex: 1 1 clamp(140px, 22vh, 210px);
		min-height: 0;
		overflow: hidden;
		display: flex;
		flex-direction: column;
		margin: 10px 10px 6px;
	}

	.chat-history {
		flex: 1;
		overflow-y: auto;
		padding: 14px;
		background:
			linear-gradient(180deg, #ffffff 0%, #fbfdff 100%);
		border-radius: 8px;
		box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
		scroll-behavior: smooth;
		border: 1px solid #dbe3ee;
	}

	.vis-container {
		flex: 0 0 clamp(330px, 56vh, 400px);
		height: clamp(330px, 56vh, 400px);
		min-height: 330px;
		padding: 0;
		background: #ffffff;
		border-radius: 8px;
		margin: 0 10px 8px;
		box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
		overflow: auto;
		border: 1px solid #dbe3ee;
	}

	.compare-table {
		width: 100%;
		height: 100%;
	}

	.input-area {
		position: relative;
		min-height: 72px;
		padding: 8px 10px 10px;
		background: #f8fafc;
		border-top: 1px solid #dbe3ee;
		flex-shrink: 0;
	}

	.chat-suggestion {
		width: fit-content;
		max-width: min(86%, 760px);
		margin: 2px auto 4px;
		padding: 6px 10px;
		border: 1px dashed rgba(148, 163, 184, 0.42);
		border-radius: 999px;
		background: rgba(248, 250, 252, 0.68);
		color: rgba(36, 52, 71, 0.68);
		font-size: 11.5px;
		line-height: 1.35;
		cursor: pointer;
		display: flex;
		align-items: center;
		gap: 7px;
		opacity: 0.72;
		transition: opacity 0.16s ease, border-color 0.16s ease, background 0.16s ease, color 0.16s ease;
	}

	.chat-suggestion:hover,
	.chat-suggestion:focus {
		opacity: 1;
		border-color: rgba(56, 103, 168, 0.45);
		background: rgba(245, 249, 255, 0.92);
		color: #243447;
		outline: none;
	}

	.chat-suggestion-prefix {
		flex: 0 0 auto;
		color: rgba(56, 103, 168, 0.78);
		font-weight: 650;
	}

	.chat-suggestion-text {
		display: block;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.message {
		margin-bottom: 12px;
		padding: 11px 13px;
		border-radius: 8px;
		line-height: 1.55;
		position: relative;
		max-width: 88%;
		box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
		color: #243447;
		font-size: 13px;
	}

	.message.user {
		background: #eaf2fb;
		margin-left: auto;
		border: 1px solid #c8d8ec;
	}

	.message.assistant {
		background: #ffffff;
		margin-right: auto;
		border: 1px solid #dbe3ee;
	}

	.message.error {
		background: #fff5f5;
		border-color: #fecaca;
		border-left: 4px solid #c94f45;
	}

	.message-source {
		display: inline-flex;
		width: fit-content;
		margin-bottom: 6px;
		border: 1px solid #cbd5e1;
		border-radius: 999px;
		background: #ffffff;
		padding: 2px 8px;
		color: #475569;
		font-size: 11px;
		font-weight: 600;
	}

	.message-content {
		word-wrap: break-word;
	}

	.input-container {
		display: flex;
		flex-direction: column;
		background: #ffffff;
		border-radius: 8px;
		box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
		height: 100%;
		border: 1px solid #d2dbe8;
		transition: border-color 0.16s ease, box-shadow 0.16s ease;
	}

	.input-container:focus-within {
		border-color: #3867a8;
		box-shadow: 0 0 0 3px rgba(56, 103, 168, 0.14);
	}

	.input-container textarea {
		width: 100%;
		padding: 11px 12px 8px;
		border: none;
		border-radius: 8px;
		resize: none;
		font-size: 13px;
		outline: none;
		background: #ffffff;
		color: #172033;
		line-height: 1.45;
	}

	.button-container {
		display: flex;
		justify-content: flex-end;
		padding: 8px;
	}

	.button-container button {
		background: #243447;
		color: white;
		border: none;
		padding: 8px 18px;
		border-radius: 7px;
		cursor: pointer;
		font-size: 13px;
		font-weight: 650;
		transition: transform 0.16s ease, background 0.16s ease, box-shadow 0.16s ease;
	}

	.button-container button:hover:not(:disabled) {
		background: #1b2a3a;
		box-shadow: 0 4px 10px rgba(15, 23, 42, 0.16);
		transform: translateY(-1px);
	}

	.button-container button:disabled {
		background: #aab8c7;
		cursor: not-allowed;
	}

	.loading-indicator {
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 15px;
		color: #64748b;
		font-size: 13px;
	}

	.loading-spinner {
		border: 3px solid rgba(56, 103, 168, 0.18);
		border-radius: 50%;
		border-top: 3px solid #3867a8;
		width: 20px;
		height: 20px;
		animation: spin 1s linear infinite;
		margin-right: 10px;
	}

	@keyframes spin {
		to {
			transform: rotate(360deg);
		}
	}

	.markdown-content {
		line-height: 1.7;
		font-size: 13px;
		color: #243447;
	}

	.markdown-content h1,
	.markdown-content h2,
	.markdown-content h3 {
		margin: 10px 0 8px;
		color: #1e293b;
	}

	@media (max-height: 700px) {
		.chat-container {
			flex-basis: 112px;
			margin-top: 8px;
		}

		.vis-container {
			flex-basis: clamp(310px, 51vh, 370px);
			height: clamp(310px, 51vh, 370px);
			min-height: 310px;
		}

		.input-area {
			min-height: 78px;
			padding-top: 7px;
		}
	}

	@media (max-width: 900px) {
		.chat-container {
			flex-basis: 116px;
		}

		.vis-container {
			flex-basis: clamp(350px, 56vh, 410px);
			height: clamp(350px, 56vh, 410px);
			min-height: 350px;
		}
	}
</style>
