import requests
import json
import urllib3
urllib3.disable_warnings()

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Origin": "https://agmarknet.gov.in",
    "Referer": "https://agmarknet.gov.in/",
    "Content-Type": "application/json"
}

r = requests.get("https://api.agmarknet.gov.in/v1/daily-price-arrival/filters", headers=headers, verify=False, timeout=15)
d = r.json().get("data", {})
states = d.get("state_data", [])
ap_state = [s for s in states if "andhra" in str(s).lower()]
print("AP State:", ap_state)

districts = d.get("district_data", [])
# Filter for AP districts
ap_id = ap_state[0].get("state_id") if ap_state else None
print("AP state_id:", ap_id)
ap_districts = [dst for dst in districts if dst.get("state_id") == ap_id]
print(f"AP Districts count: {len(ap_districts)}")
for dst in ap_districts[:10]:
    print("  ", dst)
