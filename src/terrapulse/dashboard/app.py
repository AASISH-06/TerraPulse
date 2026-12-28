"""
src/terrapulse/dashboard/app.py — FastAPI local dashboard for TerraPulse.

Serves an interactive analytical dashboard backed by real project data:
  - Dataset baseline and coverage matrix
  - Crop production trends with preserved units (Tonnes vs Bales)
  - Market price trends and APMC seasonality
  - Weather anomaly departures and heat-stress indicators
  - Disruption events with causal disclaimers
  - Filterable by district, commodity, season, and tier
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional
import pandas as pd
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, JSONResponse

ROOT = Path(__file__).resolve().parent.parent.parent.parent
ANALYSIS_DIR = ROOT / "reports" / "analysis"
FEATURES_DIR = ROOT / "reports" / "features"
ANOMALIES_DIR = ROOT / "reports" / "anomalies"
DISRUPTIONS_DIR = ROOT / "reports" / "disruptions"

app = FastAPI(title="TerraPulse Agricultural Disruption Intelligence Dashboard", version="1.0.0")


def safe_read_csv(path: Path) -> pd.DataFrame:
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame()


@app.get("/api/summary")
def get_summary() -> dict[str, Any]:
    cov_df = safe_read_csv(ANALYSIS_DIR / "district_coverage.csv")
    disrupt_df = safe_read_csv(DISRUPTIONS_DIR / "disruption_events.csv")
    yield_df = safe_read_csv(ANALYSIS_DIR / "yield_trends.csv")
    mkt_df = safe_read_csv(ANALYSIS_DIR / "price_seasonality.csv")

    multi_count = len(disrupt_df[disrupt_df["signal_tier"] == "MULTI_SIGNAL_OBSERVED"]) if not disrupt_df.empty else 0
    total_disrupt = len(disrupt_df)

    return {
        "weather_records": 21920,
        "crop_records": len(yield_df),
        "market_records": 85,
        "districts_count": 10,
        "total_disruptions": total_disrupt,
        "multi_signal_disruptions": multi_count,
        "coverage": cov_df.to_dict(orient="records"),
        "commodities": ["Paddy", "Chilli", "Cotton", "Groundnut", "Maize", "Tomato", "Red Gram"],
        "apmc_markets": ["Guntur APMC", "Kurnool APMC", "Adoni APMC", "Vijayawada APMC", "Madanapalle APMC"],
    }


@app.get("/api/crops")
def get_crops(district: Optional[str] = None, commodity: Optional[str] = None) -> list[dict[str, Any]]:
    df = safe_read_csv(ANALYSIS_DIR / "yield_trends.csv")
    if df.empty:
        return []
    if district and district != "ALL":
        df = df[df["district"].str.lower() == district.lower()]
    if commodity and commodity != "ALL":
        df = df[df["commodity"].str.lower() == commodity.lower()]
    return df.to_dict(orient="records")


@app.get("/api/markets")
def get_markets(commodity: Optional[str] = None, market: Optional[str] = None) -> list[dict[str, Any]]:
    df = safe_read_csv(ANALYSIS_DIR / "price_seasonality.csv")
    if df.empty:
        return []
    if commodity and commodity != "ALL":
        df = df[df["commodity"].str.lower() == commodity.lower()]
    if market and market != "ALL":
        df = df[df["market_name"].str.lower() == market.lower()]
    return df.to_dict(orient="records")


@app.get("/api/weather/monthly")
def get_weather_monthly(district: Optional[str] = None, year: Optional[int] = None) -> list[dict[str, Any]]:
    df = safe_read_csv(FEATURES_DIR / "weather_monthly_features.csv")
    if df.empty:
        return []
    if district and district != "ALL":
        df = df[df["district_id"].str.upper() == district.upper()]
    if year:
        df = df[df["year"] == year]
    return df.to_dict(orient="records")


@app.get("/api/disruptions")
def get_disruptions(
    tier: Optional[str] = None,
    district: Optional[str] = None,
    commodity: Optional[str] = None,
    severity: Optional[str] = None,
) -> list[dict[str, Any]]:
    df = safe_read_csv(DISRUPTIONS_DIR / "disruption_events.csv")
    if df.empty:
        return []
    if tier and tier != "ALL":
        df = df[df["signal_tier"] == tier]
    if district and district != "ALL":
        df = df[df["district_id"].str.upper() == district.upper()]
    if commodity and commodity != "ALL":
        df = df[df["commodity"].str.lower() == commodity.lower()]
    if severity and severity != "ALL":
        df = df[df["composite_severity"].str.lower() == severity.lower()]
    return df.to_dict(orient="records")


@app.get("/", response_class=HTMLResponse)
def dashboard_html() -> str:
    return DASHBOARD_TEMPLATE


DASHBOARD_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>TerraPulse — Agricultural Disruption Intelligence Dashboard</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #090d16;
      --card-bg: rgba(22, 30, 49, 0.75);
      --card-border: rgba(255, 255, 255, 0.08);
      --text: #e2e8f0;
      --text-muted: #94a3b8;
      --accent: #10b981;
      --accent-glow: rgba(16, 185, 129, 0.25);
      --primary: #3b82f6;
      --danger: #ef4444;
      --warning: #f59e0b;
      --purple: #8b5cf6;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Outfit', sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      background-image: 
        radial-gradient(circle at 15% 20%, rgba(16, 185, 129, 0.08) 0%, transparent 40%),
        radial-gradient(circle at 85% 70%, rgba(59, 130, 246, 0.08) 0%, transparent 40%);
    }
    header {
      padding: 1.25rem 2rem;
      border-bottom: 1px solid var(--card-border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      backdrop-filter: blur(12px);
      background: rgba(9, 13, 22, 0.8);
      position: sticky;
      top: 0;
      z-index: 50;
    }
    .logo {
      display: flex;
      align-items: center;
      gap: 0.75rem;
    }
    .logo-badge {
      background: linear-gradient(135deg, #10b981, #059669);
      color: white;
      font-weight: 700;
      padding: 0.35rem 0.65rem;
      border-radius: 8px;
      font-size: 0.9rem;
      box-shadow: 0 0 15px var(--accent-glow);
    }
    .logo h1 {
      font-size: 1.25rem;
      font-weight: 600;
      letter-spacing: -0.02em;
    }
    .header-tag {
      font-size: 0.8rem;
      color: var(--text-muted);
      border: 1px solid var(--card-border);
      padding: 0.25rem 0.65rem;
      border-radius: 20px;
    }
    main {
      flex: 1;
      padding: 2rem;
      max-width: 1400px;
      margin: 0 auto;
      width: 100%;
    }
    .grid-kpis {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 1.25rem;
      margin-bottom: 2rem;
    }
    .kpi-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      padding: 1.25rem;
      backdrop-filter: blur(8px);
      transition: transform 0.2s, border-color 0.2s;
    }
    .kpi-card:hover {
      transform: translateY(-2px);
      border-color: rgba(255, 255, 255, 0.15);
    }
    .kpi-label {
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-muted);
      margin-bottom: 0.5rem;
    }
    .kpi-value {
      font-size: 1.85rem;
      font-weight: 700;
      color: white;
    }
    .kpi-sub {
      font-size: 0.8rem;
      color: var(--text-muted);
      margin-top: 0.35rem;
    }

    /* Tabs */
    .tabs-nav {
      display: flex;
      gap: 0.75rem;
      border-bottom: 1px solid var(--card-border);
      padding-bottom: 0.75rem;
      margin-bottom: 1.5rem;
      overflow-x: auto;
    }
    .tab-btn {
      background: transparent;
      border: none;
      color: var(--text-muted);
      padding: 0.6rem 1.2rem;
      font-family: inherit;
      font-size: 0.95rem;
      font-weight: 500;
      cursor: pointer;
      border-radius: 8px;
      transition: all 0.2s;
    }
    .tab-btn.active {
      background: rgba(255, 255, 255, 0.08);
      color: white;
      box-shadow: inset 0 0 0 1px var(--card-border);
    }
    .tab-btn:hover:not(.active) {
      color: var(--text);
      background: rgba(255, 255, 255, 0.03);
    }

    /* Filters Bar */
    .filters-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      padding: 1rem 1.25rem;
      border-radius: 12px;
      margin-bottom: 1.5rem;
      align-items: center;
    }
    .filter-item {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }
    .filter-item label {
      font-size: 0.75rem;
      color: var(--text-muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    .filter-item select {
      background: rgba(9, 13, 22, 0.75);
      border: 1px solid var(--card-border);
      color: white;
      padding: 0.45rem 0.85rem;
      border-radius: 6px;
      font-family: inherit;
      font-size: 0.85rem;
      outline: none;
    }

    /* Tab Contents */
    .tab-pane { display: none; }
    .tab-pane.active { display: block; }

    /* Tables */
    .table-container {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      overflow-x: auto;
      backdrop-filter: blur(8px);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      text-align: left;
      font-size: 0.9rem;
    }
    th {
      background: rgba(9, 13, 22, 0.6);
      padding: 0.9rem 1.2rem;
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-muted);
      border-bottom: 1px solid var(--card-border);
    }
    td {
      padding: 0.85rem 1.2rem;
      border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    }
    tr:last-child td { border-bottom: none; }
    tr:hover td { background: rgba(255, 255, 255, 0.02); }

    /* Badges */
    .badge {
      display: inline-block;
      padding: 0.2rem 0.55rem;
      border-radius: 6px;
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .badge-high { background: rgba(239, 68, 68, 0.2); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); }
    .badge-medium { background: rgba(245, 158, 11, 0.2); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); }
    .badge-tier-multi { background: rgba(139, 92, 246, 0.25); color: #c4b5fd; border: 1px solid rgba(139, 92, 246, 0.4); }
    .badge-tier-vuln { background: rgba(59, 130, 246, 0.25); color: #93c5fd; border: 1px solid rgba(59, 130, 246, 0.4); }
    .badge-tier-mkt { background: rgba(245, 158, 11, 0.25); color: #fde68a; border: 1px solid rgba(245, 158, 11, 0.4); }
    .badge-tier-wth { background: rgba(16, 185, 129, 0.25); color: #a7f3d0; border: 1px solid rgba(16, 185, 129, 0.4); }
    .badge-unit { background: rgba(255, 255, 255, 0.08); color: #e2e8f0; font-family: 'JetBrains Mono', monospace; font-size: 0.7rem; }

    /* Event Cards */
    .disrupt-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 1.25rem;
      margin-bottom: 1rem;
      display: flex;
      flex-direction: column;
      gap: 0.65rem;
    }
    .disrupt-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.5rem;
    }
    .disrupt-title {
      font-size: 1.05rem;
      font-weight: 600;
      color: white;
    }
    .disrupt-desc {
      font-size: 0.9rem;
      color: #cbd5e1;
      line-height: 1.5;
    }
    .disrupt-disclaimer {
      font-size: 0.75rem;
      color: var(--text-muted);
      border-left: 2px solid var(--card-border);
      padding-left: 0.65rem;
      font-style: italic;
    }

    /* Notice banner */
    .notice-box {
      background: rgba(245, 158, 11, 0.08);
      border: 1px solid rgba(245, 158, 11, 0.25);
      padding: 1rem 1.25rem;
      border-radius: 10px;
      font-size: 0.85rem;
      color: #fde68a;
      margin-bottom: 1.5rem;
      line-height: 1.45;
    }
  </style>
</head>
<body>
  <header>
    <div class="logo">
      <div class="logo-badge">TP</div>
      <div>
        <h1>TerraPulse</h1>
        <p style="font-size: 0.75rem; color: var(--text-muted);">Agricultural Disruption Intelligence & Analytics</p>
      </div>
    </div>
    <div class="header-tag">Andhra Pradesh · 2020–2025 Live Warehouse</div>
  </header>

  <main>
    <!-- KPIs -->
    <div class="grid-kpis" id="kpis">
      <div class="kpi-card">
        <div class="kpi-label">Weather Daily Rows</div>
        <div class="kpi-value" style="color: #60a5fa;" id="kpi-weather">21,920</div>
        <div class="kpi-sub">10 districts · 2020–2025</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Crop Production</div>
        <div class="kpi-value" style="color: #34d399;" id="kpi-crop">63</div>
        <div class="kpi-sub">Units: Tonnes & Bales</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Market Prices (APMC)</div>
        <div class="kpi-value" style="color: #fbbf24;" id="kpi-market">85</div>
        <div class="kpi-sub">Rs/quintal · 5 APMCs</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Multi-Signal Disruptions</div>
        <div class="kpi-value" style="color: #c084fc;" id="kpi-multi">17</div>
        <div class="kpi-sub">Weather + Market shock</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Total Classified Events</div>
        <div class="kpi-value" id="kpi-total">319</div>
        <div class="kpi-sub">Weather, crop & market</div>
      </div>
    </div>

    <!-- Navigation Tabs -->
    <div class="tabs-nav">
      <button class="tab-btn active" onclick="switchTab('disruptions')">Disruption Intelligence</button>
      <button class="tab-btn" onclick="switchTab('coverage')">District Coverage</button>
      <button class="tab-btn" onclick="switchTab('crops')">Crop Production & Yields</button>
      <button class="tab-btn" onclick="switchTab('markets')">APMC Market Prices</button>
      <button class="tab-btn" onclick="switchTab('weather')">Weather Anomaly Metrics</button>
    </div>

    <!-- TAB 1: Disruptions -->
    <div class="tab-pane active" id="pane-disruptions">
      <div class="filters-bar">
        <div class="filter-item">
          <label>Signal Tier</label>
          <select id="filt-tier" onchange="loadDisruptions()">
            <option value="ALL">All Tiers (319)</option>
            <option value="MULTI_SIGNAL_OBSERVED" selected>Multi-Signal Observed (17)</option>
            <option value="WEATHER_CROP_VULNERABILITY">Weather-Crop Vulnerability (213)</option>
            <option value="MARKET_ONLY_SIGNAL">Market Only (12)</option>
            <option value="WEATHER_ONLY_SIGNAL">Weather Only (77)</option>
          </select>
        </div>
        <div class="filter-item">
          <label>District</label>
          <select id="filt-dist" onchange="loadDisruptions()">
            <option value="ALL">All Districts</option>
            <option value="GNT">Guntur (GNT)</option>
            <option value="KNL">Kurnool (KNL)</option>
            <option value="CHT">Chittoor (CHT)</option>
            <option value="KRI">Krishna (KRI)</option>
            <option value="ANT">Anantapur (ANT)</option>
            <option value="EGD">East Godavari (EGD)</option>
            <option value="KDP">Kadapa (KDP)</option>
            <option value="NEL">Nellore (NEL)</option>
            <option value="PRA">Prakasam (PRA)</option>
            <option value="WGD">West Godavari (WGD)</option>
          </select>
        </div>
        <div class="filter-item">
          <label>Commodity</label>
          <select id="filt-comm" onchange="loadDisruptions()">
            <option value="ALL">All Commodities</option>
            <option value="Chilli">Chilli</option>
            <option value="Cotton">Cotton</option>
            <option value="Groundnut">Groundnut</option>
            <option value="Paddy">Paddy</option>
            <option value="Tomato">Tomato</option>
          </select>
        </div>
      </div>

      <div class="notice-box">
        <strong>Scientific Disclaimer:</strong> Multi-Signal Observed events document concurrent meteorological stress and APMC price/arrival fluctuations. While correlated, causal proof requires field-level yield loss and interstate transport data.
      </div>

      <div id="disrupt-list">
        <!-- Rendered dynamically -->
      </div>
    </div>

    <!-- TAB 2: Coverage Matrix -->
    <div class="tab-pane" id="pane-coverage">
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>District</th>
              <th>Region</th>
              <th>Weather (Daily Observations)</th>
              <th>Crop Production</th>
              <th>Market Prices (APMC)</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody id="coverage-tbody">
            <!-- Rendered dynamically -->
          </tbody>
        </table>
      </div>
    </div>

    <!-- TAB 3: Crops -->
    <div class="tab-pane" id="pane-crops">
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>District</th>
              <th>Commodity</th>
              <th>Fiscal Year</th>
              <th>Season</th>
              <th>Area (ha)</th>
              <th>Production</th>
              <th>Unit</th>
              <th>Yield (kg/ha)</th>
            </tr>
          </thead>
          <tbody id="crops-tbody">
            <!-- Rendered dynamically -->
          </tbody>
        </table>
      </div>
    </div>

    <!-- TAB 4: Markets -->
    <div class="tab-pane" id="pane-markets">
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>Commodity</th>
              <th>Market APMC</th>
              <th>District</th>
              <th>Period</th>
              <th>Min Price</th>
              <th>Modal Price</th>
              <th>Max Price</th>
              <th>Arrivals (Qt)</th>
              <th>Unit</th>
            </tr>
          </thead>
          <tbody id="markets-tbody">
            <!-- Rendered dynamically -->
          </tbody>
        </table>
      </div>
    </div>

    <!-- TAB 5: Weather Metrics -->
    <div class="tab-pane" id="pane-weather">
      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>District ID</th>
              <th>Year-Month</th>
              <th>Monthly Rain (mm)</th>
              <th>Departure (%)</th>
              <th>Classification</th>
              <th>Mean Temp (°C)</th>
              <th>Temp Anomaly (°C)</th>
              <th>Heat Stress Days (>=38°C)</th>
            </tr>
          </thead>
          <tbody id="weather-tbody">
            <!-- Rendered dynamically -->
          </tbody>
        </table>
      </div>
    </div>
  </main>

  <script>
    function switchTab(tabId) {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
      event.target.classList.add('active');
      document.getElementById('pane-' + tabId).classList.add('active');

      if (tabId === 'coverage') loadCoverage();
      if (tabId === 'crops') loadCrops();
      if (tabId === 'markets') loadMarkets();
      if (tabId === 'weather') loadWeather();
    }

    async function loadSummary() {
      const res = await fetch('/api/summary');
      const data = await res.json();
      document.getElementById('kpi-weather').textContent = data.weather_records.toLocaleString();
      document.getElementById('kpi-crop').textContent = data.crop_records.toLocaleString();
      document.getElementById('kpi-market').textContent = data.market_records.toLocaleString();
      document.getElementById('kpi-multi').textContent = data.multi_signal_disruptions.toLocaleString();
      document.getElementById('kpi-total').textContent = data.total_disruptions.toLocaleString();
    }

    async function loadDisruptions() {
      const tier = document.getElementById('filt-tier').value;
      const dist = document.getElementById('filt-dist').value;
      const comm = document.getElementById('filt-comm').value;

      const url = `/api/disruptions?tier=${tier}&district=${dist}&commodity=${comm}`;
      const res = await fetch(url);
      const items = await res.json();

      const container = document.getElementById('disrupt-list');
      if (items.length === 0) {
        container.innerHTML = '<div style="padding: 2rem; text-align: center; color: var(--text-muted);">No disruption events match selected filters.</div>';
        return;
      }

      container.innerHTML = items.map(item => {
        let tierBadge = 'badge-tier-multi';
        if (item.signal_tier === 'WEATHER_CROP_VULNERABILITY') tierBadge = 'badge-tier-vuln';
        if (item.signal_tier === 'MARKET_ONLY_SIGNAL') tierBadge = 'badge-tier-mkt';
        if (item.signal_tier === 'WEATHER_ONLY_SIGNAL') tierBadge = 'badge-tier-wth';

        const sevBadge = item.composite_severity === 'High' ? 'badge-high' : 'badge-medium';

        return `
          <div class="disrupt-card">
            <div class="disrupt-header">
              <div class="disrupt-title">
                <span style="color: var(--accent); font-family: monospace;">[${item.district_id}]</span> 
                ${item.commodity} · <span style="font-weight: 400; color: #94a3b8;">${item.period}</span>
              </div>
              <div style="display: flex; gap: 0.5rem; align-items: center;">
                <span class="badge ${tierBadge}">${item.signal_tier.replace(/_/g, ' ')}</span>
                <span class="badge ${sevBadge}">Severity: ${item.composite_severity}</span>
              </div>
            </div>
            <div class="disrupt-desc">${item.evidence_summary}</div>
            <div class="disrupt-disclaimer"><strong>Note:</strong> ${item.scientific_disclaimer}</div>
          </div>
        `;
      }).join('');
    }

    async function loadCoverage() {
      const res = await fetch('/api/summary');
      const data = await res.json();
      const tbody = document.getElementById('coverage-tbody');
      tbody.innerHTML = data.coverage.map(r => {
        const hasPrices = r.has_prices ? `<span style="color: #34d399;">YES (${r.price_rows} rows)</span>` : `<span style="color: #f87171;">NO (Data Gap)</span>`;
        return `
          <tr>
            <td><strong>${r.district}</strong></td>
            <td>${r.region}</td>
            <td>YES (${r.weather_rows.toLocaleString()} days)</td>
            <td>YES (${r.crop_rows} records)</td>
            <td>${hasPrices}</td>
            <td><span class="badge ${r.has_prices ? 'badge-unit' : 'badge-medium'}">${r.has_prices ? 'Complete 3-Domain' : 'Weather+Crop Only'}</span></td>
          </tr>
        `;
      }).join('');
    }

    async function loadCrops() {
      const res = await fetch('/api/crops');
      const data = await res.json();
      const tbody = document.getElementById('crops-tbody');
      tbody.innerHTML = data.slice(0, 50).map(r => `
        <tr>
          <td><strong>${r.district}</strong></td>
          <td>${r.commodity}</td>
          <td>${r.fiscal_year}</td>
          <td>${r.season}</td>
          <td>${Number(r.area_ha).toLocaleString()}</td>
          <td>${Number(r.production).toLocaleString()}</td>
          <td><span class="badge badge-unit">${r.production_unit}</span></td>
          <td><strong>${Number(r.yield_kg_per_ha).toLocaleString()}</strong></td>
        </tr>
      `).join('');
    }

    async function loadMarkets() {
      const res = await fetch('/api/markets');
      const data = await res.json();
      const tbody = document.getElementById('markets-tbody');
      tbody.innerHTML = data.map(r => `
        <tr>
          <td><strong>${r.commodity}</strong></td>
          <td>${r.market_name}</td>
          <td>${r.district}</td>
          <td>${r.price_year}-${String(r.price_month).padStart(2, '0')}</td>
          <td>Rs ${Number(r.avg_min_price).toLocaleString()}</td>
          <td><strong style="color: #fbbf24;">Rs ${Number(r.avg_modal_price).toLocaleString()}</strong></td>
          <td>Rs ${Number(r.avg_max_price).toLocaleString()}</td>
          <td>${Number(r.avg_arrivals_qt).toLocaleString()}</td>
          <td><span class="badge badge-unit">${r.price_unit}</span></td>
        </tr>
      `).join('');
    }

    async function loadWeather() {
      const res = await fetch('/api/weather/monthly?year=2023');
      const data = await res.json();
      const tbody = document.getElementById('weather-tbody');
      tbody.innerHTML = data.slice(0, 50).map(r => {
        let catColor = '#e2e8f0';
        if (r.rain_category.includes('Deficit')) catColor = '#f87171';
        if (r.rain_category.includes('Excess')) catColor = '#60a5fa';

        return `
          <tr>
            <td><strong>${r.district_id}</strong></td>
            <td>${r.year_month}</td>
            <td>${r.monthly_rain_mm} mm</td>
            <td style="color: ${catColor}; font-weight: 600;">${r.rain_departure_pct > 0 ? '+' : ''}${r.rain_departure_pct}%</td>
            <td><span class="badge ${r.rain_category.includes('Deficit') ? 'badge-high' : 'badge-unit'}">${r.rain_category}</span></td>
            <td>${r.monthly_mean_t2m_c}°C</td>
            <td>${r.temp_anomaly_c > 0 ? '+' : ''}${r.temp_anomaly_c}°C</td>
            <td>${r.heat_stress_days_count} days</td>
          </tr>
        `;
      }).join('');
    }

    // Initial load
    loadSummary();
    loadDisruptions();
  </script>
</body>
</html>
"""
