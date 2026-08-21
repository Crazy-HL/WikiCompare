const WIKICOMPARE_OFFLINE_MESSAGE =
	"Offline mode: cached articles and charts are still available, but backend or LLM features are currently unavailable.";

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
		navigator.serviceWorker.register("/offline-sw.js", { updateViaCache: "none" }).catch(error => {
			console.warn("WikiCompare offline cache registration failed", error);
		});
	});
};

module.exports = {
	isOfflineNow,
	registerOfflineCache,
	WIKICOMPARE_OFFLINE_MESSAGE,
};
