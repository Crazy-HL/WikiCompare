const MATERIAL_PRESETS = Object.freeze([
	{
		id: "economy-korea-japan",
		label: "South Korea vs Japan",
		type: "High-structure similarity",
		domain: "economy",
		description: "South Korea and Japan have similar economy-page structures, with GDP data, infoboxes, and body-text economic facts, making them a stable baseline material.",
		left: {
			title: "Economy of South Korea",
			pageTitle: "Economy_of_South_Korea",
			revision: "1273871505",
		},
		right: {
			title: "Economy of Japan",
			pageTitle: "Economy_of_Japan",
			revision: "1297943898",
		},
	},
	{
		id: "openfactbook-india-indonesia",
		label: "India vs Indonesia OpenFactBook profile (2026)",
		type: "Real-web multi-metric country profile",
		domain: "development",
		description: "The OpenFactBook country profile page contains many field-style body data points such as population, birth rate, death rate, health expenditure, religions, and ethnic groups, making it suitable for 10+ comparable visual attributes and multiple chart types.",
		left: {
			title: "India OpenFactBook profile (2026)",
			url: "https://openfactbook.org/countries/india/",
		},
		right: {
			title: "Indonesia OpenFactBook profile (2026)",
			url: "https://openfactbook.org/countries/indonesia/",
		},
	},
]);

const materialUrl = article =>
	article.url ||
	`https://en.wikipedia.org/w/index.php?title=${article.pageTitle}&oldid=${article.revision}`;

module.exports = {
	MATERIAL_PRESETS,
	materialUrl,
};
