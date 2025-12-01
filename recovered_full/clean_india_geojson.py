# DV/weather/clean_india_geojson.py
import fiona, json, csv, re, os
from shapely.geometry import shape, mapping

IN = "india.geojson"            # input (correct path)
OUT = "india_districts_clean.geojson"     # output in same DV folder
SIMPLIFY_TOL = 0.01

if not os.path.exists(IN):
    raise SystemExit(f"Input not found: {IN}")

def norm_str(s):
    if s is None:
        return ""
    s = str(s).lower().strip()
    s = re.sub(r"[&/\\\-\.,\']", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.replace(" ", "")

features_out = []
with fiona.open(IN, 'r') as src:
    for feat in src:
        props = dict(feat['properties'])
        geom = shape(feat['geometry'])

        district_raw = None
        state_raw = None

        for k in props.keys():
            lk = k.lower()
            if district_raw is None and ("dist" in lk or "name_2" in lk or "district" in lk or "name" == lk):
                district_raw = props[k]
            if state_raw is None and ("state" in lk or "name_1" in lk):
                state_raw = props[k]

        if district_raw is None:
            district_raw = next(iter(props.values()), "")

        district_norm = norm_str(district_raw)
        state_norm = norm_str(state_raw) if state_raw else ""

        try:
            centroid = geom.centroid
            lon = float(centroid.x)
            lat = float(centroid.y)
        except:
            lon, lat = None, None

        try:
            geom_s = geom.simplify(SIMPLIFY_TOL, preserve_topology=True)
        except:
            geom_s = geom

        clean_props = {k: (v if isinstance(v, (str, int, float, bool)) or v is None else str(v)) 
                       for k, v in props.items()}
        clean_props.update({
            "district_raw": str(district_raw),
            "district_norm": district_norm,
            "state_raw": str(state_raw) if state_raw is not None else "",
            "state_norm": state_norm,
            "centroid_lat": lat,
            "centroid_lon": lon,
            "district_key": (state_norm + "_" + district_norm) if state_norm else district_norm
        })

        features_out.append({
            "type": "Feature",
            "properties": clean_props,
            "geometry": mapping(geom_s)
        })

geojson_out = {"type": "FeatureCollection", "features": features_out}
with open(OUT, "w", encoding="utf8") as f:
    json.dump(geojson_out, f, ensure_ascii=False)

print("Wrote cleaned geojson:", OUT)
