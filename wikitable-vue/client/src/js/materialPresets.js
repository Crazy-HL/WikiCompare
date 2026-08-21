const MATERIAL_PRESETS = Object.freeze([
	{
		id: "economy-korea-japan",
		label: "South Korea vs Japan",
		type: "High-similarity structure",
		domain: "economy",
		description: "The South Korea and Japan economy pages have similar structures and include GDP data, infoboxes, and body economy data, making them a stable benchmark pair.",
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
		type: "Real-world multi-metric country profile",
		domain: "development",
		description: "The OpenFactBook country profile pages include many field-style body data items such as population, birth rate, death rate, health expenditure, religions, and ethnic groups, making them suitable for 10+ visual comparison attributes and multiple chart types.",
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
