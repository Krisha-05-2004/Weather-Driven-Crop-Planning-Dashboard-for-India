import pandas as pd
import numpy as np
from pathlib import Path

# INPUT FILES
CROP_REQ = Path("crop_requirements.csv")
RAIN_LIVE = Path("rainfall_live.csv")
OUT = Path("crop_recommendations.csv")

# Load files
crops = pd.read_csv(CROP_REQ).fillna("")
rain = pd.read_csv(RAIN_LIVE).fillna("")

# Convert numeric columns
crops["min_rain_mm"] = pd.to_numeric(crops["min_rain_mm"], errors="coerce").fillna(0)
crops["max_rain_mm"] = pd.to_numeric(crops["max_rain_mm"], errors="coerce").fillna(0)

rain["rainfall_mm"] = pd.to_numeric(rain.get("rainfall_mm", 0), errors="coerce").fillna(0)
rain["temperature_c"] = pd.to_numeric(rain.get("temperature_c", 0), errors="coerce")
rain["humidity_percent"] = pd.to_numeric(rain.get("humidity_percent", 0), errors="coerce")

rows = []

for _, live in rain.iterrows():
    state = live["state"].strip().lower()
    district = live["district"].strip()
    rainfall = live["rainfall_mm"]
    temp = live["temperature_c"]
    humidity = live["humidity_percent"]

    # Match crop requirements for the same state
    state_crops = crops[crops["state"].str.lower() == state]

    # Fallback: include all crops if no exact match
    if state_crops.empty:
        state_crops = crops

    for _, crop in state_crops.iterrows():

        crop_name = crop["crop"]
        min_r = crop["min_rain_mm"]
        max_r = crop["max_rain_mm"]

        # Suitability
        if rainfall == 0:
            suitability = "unknown (no reliable rainfall)"
        elif rainfall >= min_r and rainfall <= max_r:
            suitability = "suitable"
        elif rainfall >= 0.8 * min_r:
            suitability = "low chance"
        else:
            suitability = "not recommended"

        rows.append({
            "state": live["state"],
            "district": district,
            "crop": crop_name,

            # live values
            "rainfall_mm": rainfall,
            "temperature_c": temp,
            "humidity_percent": humidity,

            # REQUIRED VALUES (from crop_requirements)
            "required_min_rain_mm": min_r,
            "required_max_rain_mm": max_r,

            "suitability": suitability
        })

df = pd.DataFrame(rows)
df.to_csv(OUT, index=False)

print("Saved updated crop recommendations to:", OUT)
