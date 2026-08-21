const WIKICOMPARE_OFFLINE_MESSAGE =
	"Offline: cached articles and charts are still available, but backend/LLM features are temporarily unavailable.";

const isOfflineNow = () =>
	typeof navigator !== "undefined" && navigator.onLine === false;

const registerOfflineCache = () => {
	if (
		typeof window === "undefined" ||
		!("serviceWorker" in navigator)
	) {
		return;
	}

	window.addEventListener("load", () => {
		navigator.serviceWorker.register("/offline-sw.js").catch(error => {
			console.warn("WikiCompare offline cache registration failed", error);
		});
	});
};

module.exports = {
	isOfflineNow,
	registerOfflineCache,
	WIKICOMPARE_OFFLINE_MESSAGE,
};
