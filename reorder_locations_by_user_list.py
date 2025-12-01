import pandas as pd
import re
from pathlib import Path

# INPUT FILES
ORDER_FILE = Path("districts_list.csv") 
LOC_FILE   = Path("locations_all_districts.csv")  
OUT_FILE   = Path("locations_ordered.csv")

def norm(s):
    if pd.isna(s):
        return ""
    s = str(s).lower()
    s = re.sub(r"[^\w\s]", "", s)       # remove punctuation (& etc.)
    s = re.sub(r"\s+", " ", s).strip()  # collapse spaces
    return s.replace(" ", "")           # remove spaces

# Load district order file (state,district)
order = pd.read_csv(ORDER_FILE, dtype=str)
order["state_n"] = order["state"].apply(norm)
order["district_n"] = order["district"].apply(norm)

# Load centroid file
locs = pd.read_csv(LOC_FILE, dtype=str)
locs["name_n"] = locs["name"].apply(norm)

merged_rows = []

for _, r in order.iterrows():
    s_n = r["state_n"]
    d_n = r["district_n"]

    # try exact district match
    cand = locs[locs["name_n"] == d_n]

    if len(cand) == 0:
        # partial match
        cand = locs[locs["name_n"].str.contains(d_n, na=False)]

    if len(cand) == 0:
        # combined state+district
        combo = s_n + d_n
        cand = locs[(locs["name_n"] == combo) | (locs["name_n"].str.contains(combo, na=False))]

    if len(cand) == 0:
        print(f"⚠️ No centroid found for: {r['state']} - {r['district']}")
        merged_rows.append({
            "state": r["state"],
            "district": r["district"],
            "name": "",
            "lat": "",
            "lon": ""
        })
    else:
        chosen = cand.iloc[0]
        merged_rows.append({
            "state": r["state"],
            "district": r["district"],
            "name": chosen["name"],
            "lat": chosen.get("lat", ""),
            "lon": chosen.get("lon", "")
        })

out = pd.DataFrame(merged_rows, columns=["state","district","name","lat","lon"])
out.to_csv(OUT_FILE, index=False)

print("✅ Wrote ordered locations to:", OUT_FILE)
