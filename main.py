# home.py

import dash
import dash_bootstrap_components as dbc
from dash import html

# Initialize Dash with Bootstrap
app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
)

# -------------------------------------------------------------------
# 1) Site definitions (with your real filenames in /assets)
# -------------------------------------------------------------------
sections = [
    {
        "title": "ZH Article Selection",
        "sites": [
            {"name": "Database Filtering System",
             "url": "https://filemanager.hcresearch.ltd",
             "img": "dbf.png"},
            {"name": "Filtered Articles",
             "url": "https://internal.hcresearch.ltd",
             "img": "internal.png"},
        ],
    },
    {
        "title": "Tearsheet Generator",
        "sites": [
            {"name": "TKP Tearsheet",
             "url": "https://tkp-ts.hcresearch.ltd",
             "img": "tkp.png"},
            {"name": "Y&Q Tearsheet",
             "url": "https://yq-ts.hcresearch.ltd",
             "img": "yq.png"},
            {"name": "TGM Tearsheet",
             "url": "https://tgm-ts.hcresearch.ltd",
             "img": "tgm.png"},
            {"name": "TCP Tearsheet",
             "url": "https://tcp-ts.hcresearch.ltd",
             "img": "tkp.png"},
            {"name": "Compare Tearsheets",
             "url": "https://compare-ts.hcresearch.ltd",
             "img": "compare.png"},
            {"name": "Gold Maker",
             "url": "https://gold.hcresearch.ltd",
             "img": "tgm.png"},  # Reuse TGM image or create gold.png
        ],
    },
    {
        "title": "Trading Dashboards",
        "sites": [
            {"name": "Price Dashboard",
             "url": "https://price.hcresearch.ltd",
             "img": "options.png"},  # Reuse options image or create price.png
            {"name": "QuantLab Monitor",
             "url": "https://quantlab.hcresearch.ltd",
             "img": "optimizer.png"},  # Reuse optimizer image or create quantlab.png
            {"name": "Sector RRG",
             "url": "https://sector.hcresearch.ltd",
             "img": "almanac.png"},  # Reuse almanac image or create sector.png
        ],
    },
    {
        "title": "Other Tools",
        "sites": [
            {"name": "ES Options",
             "url": "https://options.hcresearch.ltd",
             "img": "options.png"},
            {"name": "ES Historical Data",
             "url": "https://es-historical.hcresearch.ltd",
             "img": "options.png"},  # Reuse options image
            {"name": "Almanac",
             "url": "https://almanac.hcresearch.ltd",
             "img": "almanac.png"},
            {"name": "Strategy Optimizer",
             "url": "https://optimizer.hcresearch.ltd",
             "img": "optimizer.png"},
            {"name": "Sector Ratio",
             "url": "https://secratio.hcresearch.ltd",
             "img": "gsr.png"},
            {"name": "TWIFO Sharing",
             "url": "https://twifo.hcresearch.ltd",
             "img": "dbf.png"},  # Reuse dbf image or create twifo.png
        ],
    },
    {
        "title": "AI Tools",
        "sites": [
            {"name": "Agent Control Center",
             "url": "https://agents.hcresearch.ltd",
             "img": "optimizer.png"},  # Reuse optimizer image or create agent.png
            {"name": "AI Professor",
             "url": "https://aiprof.hcresearch.ltd",
             "img": "optimizer.png"},  # Reuse optimizer image or create ai-professor.png
            {"name": "Summary Engine",
             "url": "https://summary.hcresearch.ltd",
             "img": "optimizer.png"},  # Reuse optimizer image or create summary.png
            {"name": "VizLab",
             "url": "https://vizlab.hcresearch.ltd",
             "img": "optimizer.png"},  # Reuse optimizer image or create vizlab.png
        ],
    },
]

# Map # cards → Bootstrap column width
col_width = {2: 5, 3: 4, 4: 3}


# -------------------------------------------------------------------
# 2) Helper to build a centered row of cards
# -------------------------------------------------------------------
def make_row(sites):
    n = len(sites)
    w = col_width.get(n, 3)
    cols = []
    for site in sites:
        cols.append(
            dbc.Col(
                html.A(
                    dbc.Card(
                        [
                            dbc.CardImg(
                                src=app.get_asset_url(site["img"]),
                                top=True,
                                style={
                                    "width": "100%",
                                    "height": "auto",
                                    "objectFit": "contain",
                                    "maxHeight": "120px",
                                },
                            ),
                            dbc.CardBody(
                                html.P(
                                    site["name"],
                                    className="card-title text-center mb-0",
                                ),
                                className="py-2",
                            ),
                        ],
                        className="h-100 shadow-sm",
                        style={"width": "200px", "margin": "0 auto", "backgroundColor": "white"},
                    ),
                    href=site["url"],
                    target="_blank",
                    style={"textDecoration": "none"},
                ),
                width=w,
                className="d-flex justify-content-center",
            )
        )
    return dbc.Row(cols, justify="center", className="gy-4")


# -------------------------------------------------------------------
# 3) App layout
# -------------------------------------------------------------------
app.layout = dbc.Container(
    fluid=True,
    children=[
        # --- Blue header ---
        html.Div(
            style={"backgroundColor": "#0d6efd", "padding": "2rem"},
            children=[
                html.H1(
                    "Hughes & Company Websites",
                    className="text-center text-white mb-0",
                ),
            ],
        ),

        # --- Light-blue page body ---
        html.Div(
            style={"backgroundColor": "#e9f2fe", "padding": "2rem 1rem"},
            children=[
                # Each section
                *[
                    html.Div(
                        [
                            html.H2(
                                sec["title"],
                                className="text-center mt-4 mb-3 text-primary",
                            ),
                            make_row(sec["sites"]),
                        ]
                    )
                    for sec in sections
                ]
            ],
        ),
    ],
)


# -------------------------------------------------------------------
# 4) Run
# -------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True, port=8005)
