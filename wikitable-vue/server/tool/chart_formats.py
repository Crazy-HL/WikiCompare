# chart_formats.py

def get_bar_chart_format():
    return [{
				"chartType": "bar",
				"title": "AAAA",
				"xAxis": { "label": "Year", "data": ["2021", "2023", "2024"] },
				"yAxis": { "label": "Value" },
				"datasets": [
					{ "label": "PPG", "data": [22.0, 30.0, 23.0] },
					{ "label": "RPG", "data": [11.0, 10.0, 9.0] }
				]
			}]

def get_pie_chart_format():
    return [{
        "type": "pie",
        "data": {
            "labels": ["Category 1", "Category 2", "Category 3", "Category 4"],  # Category
            "datasets": [{
                "data": [12, 19, 3, 5],  # Value for each category
                "backgroundColor": ["#FF6384", "#36A2EB", "#FFCE56", "#4BC0C0"],  # Color for each segment
                "hoverBackgroundColor": ["#FF6384", "#36A2EB", "#FFCE56", "#4BC0C0"]
            }]
        },
        "options": {
            "responsive": True,
            "plugins": {
                "legend": {
                    "position": "top"
                },
                "tooltip": {
                    "enabled": True
                }
            }
        }
    }]

def get_line_chart_format():
    return [{
        "type": "line",
        "data": {
            "labels": ["Jan", "Feb", "Mar", "Apr"],  # Continuous data such as time or other sequences
            "datasets": [{
                "label": "Dataset 1",
                "data": [65, 59, 80, 81],  # Value for each data point
                "borderColor": "#FF6384",  # Line color
                "fill": False  # Whether to fill the area
            }]
        },
        "options": {
            "scales": {
                "x": {
                    "title": {
                        "display": True,
                        "text": "Month"
                    }
                },
                "y": {
                    "title": {
                        "display": True,
                        "text": "Value"
                    },
                    "beginAtZero": True
                }
            }
        }
    }]

def get_horizontal_bar_chart_format():
    return [{
        "type": "bar",
        "data": {
            "labels": ["Category 1", "Category 2", "Category 3", "Category 4"],
            "datasets": [{
                "label": "Dataset 1",
                "data": [12, 19, 3, 5],
                "backgroundColor": "#FF6384",
                "borderColor": "#FF6384",
                "borderWidth": 1
            }]
        },
        "options": {
            "indexAxis": "y",  # Horizontal bar chart
            "scales": {
                "x": {
                    "title": {
                        "display": True,
                        "text": "Value"
                    }
                },
                "y": {
                    "title": {
                        "display": True,
                        "text": "Category"
                    }
                }
            }
        }
    }]

def get_histogram_format():
    return [{
        "type": "bar",
        "data": {
            "labels": ["0-10", "10-20", "20-30", "30-40"],  # Data groups (bins)
            "datasets": [{
                "label": "Dataset 1",
                "data": [12, 19, 3, 5],
                "backgroundColor": "#FF6384",
                "borderColor": "#FF6384",
                "borderWidth": 1
            }]
        },
        "options": {
            "scales": {
                "x": {
                    "title": {
                        "display": True,
                        "text": "Data range"
                    }
                },
                "y": {
                    "title": {
                        "display": True,
                        "text": "Frequency"
                    },
                    "beginAtZero": True
                }
            }
        }
    }]

def get_stacked_bar_chart_format():
    return [{
    "type": "stackedBar",
    "data": {
        "labels": ["Label1", "Label2", "Label3"],
        "values": [
            { "key1": 10, "key2": 15 },
            { "key1": 20, "key2": 25 },
            { "key1": 30, "key2": 35 }
        ]
    },
    "options": {
        "colors": ["#ff5733", "#33ff57"]
    }
}]

def get_scatter_plot_format():
    return [{
    "xAxis": {
        "label": "X-axis label",
        "data": [1, 2, 3, 4, 5] 
    },
    "yAxis": {
        "label": "Y-axis label",
        "data": [10, 20, 30, 40, 50] 
    },
    "datasets": [
        {
            "label": "Dataset 1",
            "data": [
                { "x": 1, "y": 10 },
                { "x": 2, "y": 20 },
                { "x": 3, "y": 30 },
                { "x": 4, "y": 40 },
                { "x": 5, "y": 50 }
            ]
        },
        {
            "label": "Dataset 2",
            "data": [
                { "x": 1, "y": 15 },
                { "x": 2, "y": 25 },
                { "x": 3, "y": 35 },
                { "x": 4, "y": 45 },
                { "x": 5, "y": 55 }
            ]
        }
    ]
}]

def get_radar_chart_format():
    return [{
				"metrics": [
					"GP",
					"GS",
					"MPG",
					"FG%",
					"3P%",
					"FT%",
					"RPG",
					"APG",
					"SPG",
					"BPG"
				],
				"datasets": [
					{
						"label": "2021",
						"data": [1, 1, 34.9, 0.412, 0.5, 0.667, 11, 10, 2, 1]
					},
					{ "label": "2023", "data": [1, 1, 45.3, 0.571, 0.5, 1.0, 10, 6, 1, 2] },
					{ "label": "2024", "data": [1, 1, 40.9, 0.3, 0.2, 1.0, 9, 9, 3, 2] },
					{
						"label": "Career",
						"data": [3, 3, 40.4, 0.431, 0.4, 0.864, 10, 8.3, 2, 1.7]
					}
				]
			}]



def get_table_format():
    return[{
  "title": "Table title",
  "rows": ["Attribute 1", "Attribute 2"], 
  "columns": [
    { "name": "Record 1", "data": {"Attribute 1": "Value1", "Attribute 2": "Value1"} },
    { "name": "Record 2", "data": {"Attribute 1": "Value2", "Attribute 2": "Value2"} },
  ]
}]