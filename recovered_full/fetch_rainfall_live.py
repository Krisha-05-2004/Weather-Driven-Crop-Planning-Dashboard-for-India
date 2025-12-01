# fetch_rainfall_live_fast.py
import os
import time
import requests
import pandas as pd
import unicodedata
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from tqdm import tqdm

load_dotenv()
API_KEY = os.getenv("OPENWEATHER_API_KEY")
OUT_CSV = "rainfall_live.csv"

# toggle for diagnosing TLS issues: set to "False" only to test, not for production
VERIFY_CERT = os.getenv("VERIFY_CERT", "True").lower() in ("1", "true", "yes")

# helper functions
def normalize_text(s):
    if pd.isna(s):
        return ""
    s = str(s).strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = " ".join(s.split())
    return s.lower()

def find_latlon_cols(df):
    lat_col = None
    lon_col = None
    for c in df.columns:
        cn = c.lower().replace(" ", "_")
        if ("lat" in cn or "latitude" in cn) and lat_col is None:
            lat_col = c
        if ("lon" in cn or "long" in cn or "longitude" in cn) and lon_col is None:
            lon_col = c
    return lat_col, lon_col

# load districts
districts_df = pd.read_csv("districts_list.csv")
districts_df["district_norm"] = districts_df.get("district", districts_df.columns[0]).astype(str).apply(normalize_text)
districts_df["state_norm"] = districts_df.get("state", "") .astype(str).apply(normalize_text)

lat_col, lon_col = find_latlon_cols(districts_df)

# load cache of already fetched locations (skip them)
existing = {}
if os.path.exists(OUT_CSV):
    try:
        df_existing = pd.read_csv(OUT_CSV)
        # create a quick lookup by normalized district + state if those columns exist
        if "district_norm" in df_existing.columns and "state_norm" in df_existing.columns:
            for _, r in df_existing.iterrows():
                key = (str(r.get("state_norm","")), str(r.get("district_norm","")))
                existing[key] = True
        else:
            # fallback: mark rows by district/state raw
            for _, r in df_existing.iterrows():
                key = (str(r.get("state","")), str(r.get("district","")))
                existing[key] = True
        print(f"Loaded cache with {len(existing)} saved rows; script will skip those.")
    except Exception as e:
        print("Could not read existing cache:", e)

# requests session with retries
session = requests.Session()
retries = Retry(total=3, backoff_factor=0.6, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=frozenset(["GET"]))
adapter = HTTPAdapter(max_retries=retries)
session.mount("https://", adapter)
session.mount("http://", adapter)

results_buffer = []
PARTIAL_SAVE_EVERY = 100
REQUEST_TIMEOUT = 8
SLEEP_BETWEEN_REQUESTS = 0.05

def save_partial(buffer):
    if not buffer:
        return
    df_new = pd.DataFrame(buffer)
    if os.path.exists(OUT_CSV):
        df_existing = pd.read_csv(OUT_CSV)
        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        df_combined.drop_duplicates(subset=["state", "district"], inplace=True)
        df_combined.to_csv(OUT_CSV, index=False)
    else:
        df_new.to_csv(OUT_CSV, index=False)
    print(f"Saved {len(buffer)} rows to {OUT_CSV}")

# main loop
for idx, row in enumerate(tqdm(districts_df.to_dict(orient="records"), desc="districts")):
    state_raw = row.get("state", "")
    district_raw = row.get("district", "")

    state_norm = normalize_text(state_raw)
    district_norm = normalize_text(district_raw)
    key = (state_norm, district_norm)
    if key in existing:
        continue  # skip already fetched

    rainfall = temp = humidity = wind_speed = clouds = pressure = None
    api_status = None
    error_msg = ""

    # prefer lat/lon if available
    if lat_col and lon_col and not pd.isna(row.get(lat_col)) and not pd.isna(row.get(lon_col)):
        lat = row.get(lat_col)
        lon = row.get(lon_col)
        url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={API_KEY}&units=metric"
        tries = 0
        while tries < 3:
            try:
                resp = session.get(url, timeout=REQUEST_TIMEOUT, verify=VERIFY_CERT)
                data = resp.json()
                if resp.status_code != 200:
                    api_status = f"http_{resp.status_code}"
                    error_msg = data.get("message", str(data))
                    tries += 1
                    time.sleep(1 + tries * 0.5)
                    continue
                rainfall = data.get("rain", {}).get("1h", data.get("rain", {}).get("3h", 0))
                temp = data.get("main", {}).get("temp")
                humidity = data.get("main", {}).get("humidity")
                wind_speed = data.get("wind", {}).get("speed")
                clouds = data.get("clouds", {}).get("all")
                pressure = data.get("main", {}).get("pressure")
                api_status = "success"
                break
            except requests.exceptions.RequestException as e:
                api_status = "error"
                error_msg = str(e)
                tries += 1
                time.sleep(1 + tries * 0.5)
    else:
        name_variants = []
        d = str(district_raw).strip()
        s = str(state_raw).strip()
        name_variants.append(f"{d},{s},IN")
        name_variants.append(f"{d},IN")
        name_variants.append(f"{d} {s},IN")
        name_variants.append(f"{d.title()},IN")
        name_variants.append(f"{d.replace(' ', '')},IN")
        name_variants.append(f"{d.title().replace(' ', '')},IN")

        found = False
        for loc in name_variants:
            url = f"https://api.openweathermap.org/data/2.5/weather?q={loc}&appid={API_KEY}&units=metric"
            try:
                resp = session.get(url, timeout=REQUEST_TIMEOUT, verify=VERIFY_CERT)
                data = resp.json()
                if resp.status_code != 200 or "main" not in data:
                    api_status = f"no_main_or_http_{resp.status_code}"
                    error_msg = data.get("message", str(data))
                    time.sleep(0.25)
                    continue
                rainfall = data.get("rain", {}).get("1h", data.get("rain", {}).get("3h", 0))
                temp = data["main"].get("temp")
                humidity = data["main"].get("humidity")
                wind_speed = data.get("wind", {}).get("speed")
                clouds = data.get("clouds", {}).get("all")
                pressure = data["main"].get("pressure")
                api_status = "success"
                found = True
                break
            except requests.exceptions.RequestException as e:
                api_status = "error"
                error_msg = str(e)
                time.sleep(0.5)
                continue
        if not found and api_status is None:
            api_status = "no_result"
            error_msg = "no successful response for name variants"

    results_buffer.append({
        "state": state_raw,
        "state_norm": state_norm,
        "district": district_raw,
        "district_norm": district_norm,
        "rainfall_mm": rainfall if rainfall is not None else 0,
        "temperature_c": temp,
        "humidity_percent": humidity,
        "wind_speed_mps": wind_speed,
        "cloud_cover_percent": clouds,
        "pressure_hpa": pressure,
        "api_status": api_status,
        "error_msg": error_msg
    })

    # persist periodically
    if len(results_buffer) >= PARTIAL_SAVE_EVERY:
        save_partial(results_buffer)
        # mark cached keys so a restart won't re-fetch
        for r in results_buffer:
            existing[(normalize_text(r["state_norm"]), normalize_text(r["district_norm"]))] = True
        results_buffer = []

    time.sleep(SLEEP_BETWEEN_REQUESTS)

# final save
if results_buffer:
    save_partial(results_buffer)

print("Done. Results saved to", OUT_CSV)
