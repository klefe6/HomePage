# home.py — Hughes & Company internal homepage (Dash)

import dash
import dash_bootstrap_components as dbc
from dash import html

app = dash.Dash(
    __name__,
    external_stylesheets=[
        dbc.themes.BOOTSTRAP,
        "https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,600;0,8..60,700&family=Source+Sans+3:ital,wght@0,400;0,500;0,600;0,700&display=swap",
    ],
)
app.title = "Hughes & Company — Websites"

# -------------------------------------------------------------------
# Site tiles: each `img` is a PNG under /assets (see scripts/capture_homepage_thumbnails.py)
# -------------------------------------------------------------------
sections = [
    {
        "title": "ZH Article Selection",
        "sites": [
            {
                "name": "Database Filtering System",
                "url": "https://filemanager.hcresearch.ltd",
                "img": "thumb_filemanager.png",
            },
            {
                "name": "Filtered Articles",
                "url": "https://articles.hcresearch.ltd",
                "img": "thumb_filtered_articles.png",
            },
        ],
    },
    {
        "title": "Tearsheet Generator",
        "sites": [
            {"name": "TKP Tearsheet", "url": "https://tkp-ts.hcresearch.ltd", "img": "thumb_tkp_ts.png"},
            {"name": "Y&Q Tearsheet", "url": "https://yq-ts.hcresearch.ltd", "img": "thumb_yq_ts.png"},
            {"name": "TGM Tearsheet", "url": "https://tgm-ts.hcresearch.ltd", "img": "thumb_tgm_ts.png"},
            {"name": "TCP Tearsheet", "url": "https://tcp-ts.hcresearch.ltd", "img": "thumb_tcp_ts.png"},
            {"name": "Compare Tearsheets", "url": "https://compare-ts.hcresearch.ltd", "img": "thumb_compare_ts.png"},
            {"name": "Gold Maker", "url": "https://gold.hcresearch.ltd", "img": "thumb_gold.png"},
        ],
    },
    {
        "title": "Trading Dashboards",
        "sites": [
            {"name": "Price Dashboard", "url": "https://price.hcresearch.ltd", "img": "thumb_price.png"},
            {"name": "QuantLab Monitor", "url": "https://quantlab.hcresearch.ltd", "img": "thumb_quantlab.png"},
            {"name": "Sector RRG", "url": "https://sector.hcresearch.ltd", "img": "thumb_sector_rrg.png"},
        ],
    },
    {
        "title": "Other Tools",
        "sites": [
            {"name": "ES Options", "url": "https://options.hcresearch.ltd", "img": "thumb_es_options.png"},
            {"name": "ES Historical Data", "url": "https://es-historical.hcresearch.ltd", "img": "thumb_es_historical.png"},
            {"name": "Almanac", "url": "https://almanac.hcresearch.ltd", "img": "thumb_almanac.png"},
            {"name": "Strategy Optimizer", "url": "https://optimizer.hcresearch.ltd", "img": "thumb_optimizer.png"},
            {"name": "Sector Ratio", "url": "https://secratio.hcresearch.ltd", "img": "thumb_sector_ratio.png"},
            {"name": "TWIFO Sharing", "url": "https://twifo.hcresearch.ltd", "img": "thumb_twifo.png"},
        ],
    },
    {
        "title": "AI Tools",
        "sites": [
            {"name": "Agent Control Center", "url": "https://agents.hcresearch.ltd", "img": "thumb_agents.png"},
            {"name": "AI Professor", "url": "https://aiprof.hcresearch.ltd", "img": "thumb_aiprof.png"},
            {"name": "Summary Engine", "url": "https://summary.hcresearch.ltd", "img": "thumb_summary.png"},
            {"name": "VizLab", "url": "https://vizlab.hcresearch.ltd", "img": "thumb_vizlab.png"},
        ],
    },
]


def make_row(sites: list[dict]) -> dbc.Row:
    cols = []
    for site in sites:
        cols.append(
            dbc.Col(
                html.A(
                    dbc.Card(
                        [
                            html.Div(
                                html.Img(
                                    src=app.get_asset_url(site["img"]),
                                    alt=f"Screenshot: {site['name']}",
                                ),
                                className="hc-thumb-wrap",
                            ),
                            dbc.CardBody(
                                html.P(
                                    site["name"],
                                    className="card-title text-center mb-0",
                                ),
                                className="py-2",
                            ),
                        ],
                        className="hc-site-card h-100 border-0",
                    ),
                    href=site["url"],
                    target="_blank",
                    rel="noopener noreferrer",
                    className="hc-site-link",
                ),
                xs=12,
                sm=6,
                md=6,
                lg=4,
                xl=3,
                className="d-flex justify-content-center",
            )
        )
    return dbc.Row(cols, justify="center", className="g-4 hc-site-row")


app.layout = dbc.Container(
    fluid=True,
    className="px-0",
    children=[
        html.Div(
            className="hc-header",
            children=[
                html.H1(
                    "Hughes & Company Websites",
                    className="text-center text-white mb-0",
                ),
                html.P(
                    "Internal tools — opens in a new tab",
                    className="text-center small mb-0 mt-2",
                    style={"color": "rgba(255,255,255,0.82)", "fontWeight": "500"},
                ),
            ],
        ),
        html.Div(
            className="hc-main",
            children=[
                *[
                    html.Div(
                        [
                            html.H2(sec["title"], className="hc-section-title"),
                            make_row(sec["sites"]),
                        ],
                        className="hc-section",
                    )
                    for sec in sections
                ],
            ],
        ),
    ],
)


if __name__ == "__main__":
    app.run(debug=True, port=8005)
