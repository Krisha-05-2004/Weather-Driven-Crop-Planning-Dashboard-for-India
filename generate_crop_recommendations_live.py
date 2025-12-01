import pandas as pd
import numpy as np
from pathlib import Path

# INPUT FILES (adjust path if needed)
CROP_REQ = Path("crop_requirements.csv")
RAIN_LIVE = Path("rainfall_live.csv")   # or "/mnt/data/rainfall_live.csv"
OUT = Path("crop_recommendations_live.csv")

# Load
crops = pd.read_csv(CROP_REQ, dtype=str).fillna("")
# ensure numeric columns
crops["min_rain_mm"] = pd.to_numeric(crops.get("min_rain_mm", 0), errors="coerce").fillna(0)
crops["max_rain_mm"] = pd.to_numeric(crops.get("max_rain_mm", 1e9), errors="coerce").fillna(1e9)

rain = pd.read_csv(RAIN_LIVE, dtype=str).fillna("")
# normalize column names if different
# expected rain columns: state, district, rainfall_mm, temperature_c, humidity_percent
if "rainfall_mm" not in rain.columns:
    # try common alternatives
    for alt in ["rain_mm","precip_mm","precipitation_mm","rain_1h","rain_3h"]:
        if alt in rain.columns:
            rain = rain.rename(columns={alt:"rainfall_mm"})
            break

rain["rainfall_mm"] = pd.to_numeric(rain["rainfall_mm"], errors="coerce")

results = []
for _, r in rain.iterrows():
    state = str(r.get("state","")).strip()
    district = str(r.get("district","")).strip()
    rainfall = r["rainfall_mm"]
    temp = r.get("temperature_c", np.nan)
    humidity = r.get("humidity_percent", np.nan)

    # find crops for that state (case-insensitive)
    state_crops = crops[crops["state"].str.strip().str.lower() == state.lower()]
    # fallback: if no state matches, try matching all crops
    if state_crops.empty:
        state_crops = crops

    for _, crop in state_crops.iterrows():
        min_r = float(crop["min_rain_mm"])
        max_r = float(crop["max_rain_mm"])
        notes = str(crop.get("notes","")).lower()
        crop_name = crop["crop"]

        if pd.isna(rainfall):
            data_status = "missing"
        elif rainfall == 0:
            data_status = "zero"
        else:
            data_status = "ok"

        # decide suitability
        if data_status in ("missing","zero"):
            if ("drought" in notes) or ("dry" in notes) or ("millet" in crop_name.lower()):
                suitability = "low chance (data missing/zero)"
            else:
                suitability = "unknown (no reliable rainfall)"
        else:
            if rainfall >= min_r and rainfall <= max_r:
                suitability = "suitable"
            elif rainfall >= (0.8 * min_r):
                suitability = "low chance"
            else:
                # if rainfall > max_r it's too wet -> not recommended
                suitability = "not recommended" if rainfall < min_r else "not recommended (too wet)"

        results.append({
            "state": state,
            "district": district,
            "crop": crop_name,
            "rainfall_mm": rainfall,
            "temperature_c": temp,
            "humidity_percent": humidity,
            "suitability": suitability,
            "data_status": data_status,
            "notes": crop.get("notes","")
        })

out = pd.DataFrame(results)
out.to_csv(OUT, index=False)
print("Wrote:", OUT)
