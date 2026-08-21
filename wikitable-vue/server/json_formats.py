# chart_formats.py

def get_bar_chart_format():
    return [{
        "type": "bar",
        "data": {
            "labels": ["Category 1", "Category 2", "Category 3", "Category 4"],  # Category or group
            "datasets": [{
                "label": "Dataset 1",
                "data": [12, 19, 3, 5],  # Value for each category
                "backgroundColor": "#FF6384",  # Bar fill color
                "borderColor": "#FF6384",  # Border color
                "borderWidth": 1  # Border width
            }]
        },
        "options": {
            "scales": {
                "x": {
                    "title": {
                        "display": True,
                        "text": "Category"
                    }
                },
                "y": {
                    "title": {
                        "display": True,
                        "text": "Value"
                    },
                    "beginAtZero": True  # Y-axis starts at 0
                }
            }
        }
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
        "type": "bar",
        "data": {
            "labels": ["Category 1", "Category 2", "Category 3", "Category 4"],
            "datasets": [{
                "label": "Dataset 1",
                "data": [12, 19, 3, 5],
                "backgroundColor": "#FF6384"
            }, {
                "label": "Dataset 2",
                "data": [7, 11, 5, 8],
                "backgroundColor": "#36A2EB"
            }]
        },
        "options": {
            "scales": {
                "x": {
                    "title": {
                        "display": True,
                        "text": "Category"
                    }
                },
                "y": {
                    "title": {
                        "display": True,
                        "text": "Value"
                    },
                    "beginAtZero": True
                }
            },
            "plugins": {
                "legend": {
                    "position": "top"
                }
            }
        }
    }]

def get_scatter_plot_format():
    return [{
        "type": "scatter",
        "data": {
            "datasets": [{
                "label": "Dataset 1",
                "data": [{"x": 10, "y": 20}, {"x": 15, "y": 25}, {"x": 20, "y": 30}],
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
                        "text": "X axis"
                    }
                },
                "y": {
                    "title": {
                        "display": True,
                        "text": "Y axis"
                    }
                }
            }
        }
    }]


