import os
import json
import logging
from datetime import datetime
import requests
from flask import Flask, render_template, jsonify

app = Flask(__name__, template_folder=os.path.join(os.path.dirname(__file__), 'templates'))

logging.basicConfig(
    filename=os.path.join(os.path.dirname(__file__), "web_app.log"),
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# -------------------------------------------------------------------
# Websites to monitor
# -------------------------------------------------------------------
sites = [
     {"name": "Homepage",                   "url": "https://home.hcresearch.ltd"},
    {"name": "Database Filtering System",   "url": "https://filemanager.hcresearch.ltd"},
    {"name": "Filtered Articles",           "url": "https://internal.hcresearch.ltd"},
    {"name": "TKP Tearsheet",               "url": "https://tkp-ts.hcresearch.ltd"},
    {"name": "TGM Tearsheet",               "url": "https://tgm-ts.hcresearch.ltd"},
    {"name": "Compare Tearsheets",          "url": "https://compare-ts.hcresearch.ltd"},
    {"name": "ES Options",                  "url": "https://options.hcresearch.ltd"},
    {"name": "Almanac",                     "url": "https://almanac.hcresearch.ltd"},
    {"name": "Strategy Optimizer",          "url": "https://optimizer.hcresearch.ltd"},
    {"name": "GSR",                         "url": "https://gsr.hcresearch.ltd"},
]

def check_status(url: str, timeout: float = 1.5) -> str:
    try:
        r = requests.head(url, timeout=timeout, allow_redirects=True)
        logging.debug(f"HEAD {url} → {r.status_code}")
        return "Online" if r.status_code < 400 else "Offline"
    except Exception as e:
        logging.error(f"Status check failed for {url}: {e}")
        return "Offline"


@app.route('/')
def index():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    table_data = []
    for idx, site in enumerate(sites):
        table_data.append({
          'bat_index': idx,
          'name':      site['name'],
          'url':       site['url'],
          'status':    check_status(site['url']),
          'since':     now
        })

    # build the JS-safe JSON string
    sites_config = json.dumps(
      [{'index': row['bat_index'], 'url': row['url']} for row in table_data]
    )

    return render_template(
      'index.html',
      sites=table_data,
      sites_config=sites_config    # <- pass it here
    )

@app.route('/check_site/<int:idx>')
def check_site(idx):
    if not (0 <= idx < len(sites)):
        return jsonify({'bat_index': idx, 'status': 'Offline'})
    return jsonify({
        'bat_index': idx,
        'status':    check_status(sites[idx]['url'])
    })

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=8056, debug=False, use_reloader=False)
