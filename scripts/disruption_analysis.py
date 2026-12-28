"""
scripts/disruption_analysis.py — TerraPulse Agricultural Disruption Intelligence Pipeline.

Integrates:
  1. Weather anomalies (drought, excess rain, heat waves)
  2. Market anomalies (price spikes, arrival drops)
  3. Crop production calendar and district vulnerability

Outputs:
  reports/disruptions/disruption_events.csv
  reports/disruptions/disruption_summary.md

Usage:
  python scripts/disruption_analysis.py
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from terrapulse.disruptions.analyzer import analyze_disruption_events

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_ANOMALIES_DIR = ROOT / "reports" / "anomalies"
DEFAULT_OUTPUT_DIR = ROOT / "reports" / "disruptions"


def run_disruption_analysis(
    anomalies_dir: Path = DEFAULT_ANOMALIES_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = {}

    w_path = anomalies_dir / "weather_anomalies.csv"
    m_path = anomalies_dir / "market_anomalies.csv"

    if not w_path.exists() or not m_path.exists():
        logger.info("Anomaly files missing; running anomaly detection first...")
        from scripts.anomaly_detection import run_anomaly_detection
        run_anomaly_detection(output_dir=anomalies_dir)

    w_df = pd.read_csv(w_path)
    m_df = pd.read_csv(m_path)

    logger.info("Integrating weather and market signals into disruption events...")
    events_df = analyze_disruption_events(weather_anom_df=w_df, market_anom_df=m_df)

    csv_path = output_dir / "disruption_events.csv"
    events_df.to_csv(csv_path, index=False)
    results["disruption_events"] = csv_path
    logger.info("Saved %d disruption events -> %s", len(events_df), csv_path)

    # Generate Markdown Summary Report
    tier_counts = events_df["signal_tier"].value_counts().to_dict()
    multi_signal = events_df[events_df["signal_tier"] == "MULTI_SIGNAL_OBSERVED"]

    md_content = f"""# TerraPulse — Agricultural Disruption Intelligence Summary
> Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}
> Methodology: Cross-domain signal integration across 10 Andhra Pradesh districts (2020–2025).

---

## 1. Executive Summary

Total Disruption Events Categorized: **{len(events_df):,}**

| Signal Tier | Count | Description |
|---|---:|---|
| `MULTI_SIGNAL_OBSERVED` | **{tier_counts.get('MULTI_SIGNAL_OBSERVED', 0)}** | Co-occurring local weather shock + APMC price/arrival shock in same district/window |
| `WEATHER_CROP_VULNERABILITY` | **{tier_counts.get('WEATHER_CROP_VULNERABILITY', 0)}** | Severe weather shock during active crop growth season (Kharif/Rabi) |
| `MARKET_ONLY_SIGNAL` | **{tier_counts.get('MARKET_ONLY_SIGNAL', 0)}** | Price/arrival shock without concurrent local weather anomaly (external trade/demand) |
| `WEATHER_ONLY_SIGNAL` | **{tier_counts.get('WEATHER_ONLY_SIGNAL', 0)}** | Severe weather shock outside active cropping calendar |

---

## 2. Verified Multi-Signal Disruption Events (Weather + Market Confluence)

These events represent correlated meteorological stress and APMC market volatility in the same district and temporal window:

| Event ID | District | Commodity | Market | Period | Weather Anomaly | Market Anomaly | Severity |
|---|---|---|---|---|---|---|:---:|
"""
    for _, r in multi_signal.iterrows():
        md_content += f"| `{r['event_id']}` | {r['district_id']} | {r['commodity']} | {r['market_name']} | {r['period']} | {r['weather_anomaly_type']} | {r['market_anomaly_type']} | **{r['composite_severity']}** |\n"

    md_content += """
---

## 3. Methodological Disclaimers

1. **Correlation vs. Causation**: Co-occurrence of a weather anomaly and a market price surge suggests stress but does not prove exclusive causality. Pests, fertilizer availability, interstate shipments, and government procurement floors also dictate APMC price realization.
2. **Coverage Heterogeneity**: Weather data covers all 10 in-scope districts continuously (2020–2025). Market prices are currently available for 4 districts across 5 APMCs. Districts marked under `WEATHER_CROP_VULNERABILITY` lack local APMC price tracking in the warehouse.
3. **Baseline Constraints**: Weather departures are computed against the 2020–2025 empirical baseline, not 30-year IMD climatological normals.
"""
    md_path = output_dir / "disruption_summary.md"
    md_path.write_text(md_content, encoding="utf-8")
    results["disruption_summary"] = md_path
    logger.info("Saved disruption summary report -> %s", md_path)

    # Print summary to stdout
    print("\n=== Agricultural Disruption Intelligence Summary ===")
    print(f"Total Disruption Events: {len(events_df)}")
    print("\nBreakdown by Signal Tier:")
    for tier, count in tier_counts.items():
        print(f"  - {tier:<28}: {count}")

    print(f"\nMulti-Signal Observed Disruption Events ({len(multi_signal)}):")
    for _, r in multi_signal.iterrows():
        print(f"  * [{r['composite_severity']}] {r['district_id']} - {r['commodity']} ({r['period']}): {r['weather_anomaly_type']} + {r['market_anomaly_type']}")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="TerraPulse Disruption Analysis")
    parser.add_argument("--anomalies-dir", type=Path, default=DEFAULT_ANOMALIES_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    run_disruption_analysis(anomalies_dir=args.anomalies_dir, output_dir=args.output_dir)


if __name__ == "__main__":
    main()
