import json
import math
from pathlib import Path
from config import DATA_DIR


def utm28n_to_wgs84(easting: float, northing: float):
    """Exact inverse Transverse Mercator conversion from EPSG:32628 (WGS84 / UTM 28N) to (lon, lat)."""
    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = f * (2.0 - f)
    e1 = (1.0 - math.sqrt(1.0 - e2)) / (1.0 + math.sqrt(1.0 - e2))
    ep2 = e2 / (1.0 - e2)
    k0 = 0.9996
    lon0 = math.radians(-15.0)  # Zone 28 central meridian = -15 deg

    x = easting - 500000.0
    y = northing
    m = y / k0
    mu = m / (a * (1.0 - e2 / 4.0 - 3.0 * e2**2 / 64.0 - 5.0 * e2**3 / 256.0))

    phi1 = (
        mu
        + (3.0 * e1 / 2.0 - 27.0 * e1**3 / 32.0) * math.sin(2.0 * mu)
        + (21.0 * e1**2 / 16.0 - 55.0 * e1**4 / 32.0) * math.sin(4.0 * mu)
        + (151.0 * e1**3 / 96.0) * math.sin(6.0 * mu)
        + (1097.0 * e1**4 / 512.0) * math.sin(8.0 * mu)
    )

    sin_phi1 = math.sin(phi1)
    cos_phi1 = math.cos(phi1)
    tan_phi1 = math.tan(phi1)
    c1 = ep2 * (cos_phi1**2)
    t1 = tan_phi1**2
    n1 = a / math.sqrt(1.0 - e2 * (sin_phi1**2))
    r1 = a * (1.0 - e2) / ((1.0 - e2 * (sin_phi1**2)) ** 1.5)
    d = x / (n1 * k0)

    lat = phi1 - (n1 * tan_phi1 / r1) * (
        (d**2) / 2.0
        - (5.0 + 3.0 * t1 + 10.0 * c1 - 4.0 * (c1**2) - 9.0 * ep2) * (d**4) / 24.0
        + (61.0 + 90.0 * t1 + 298.0 * c1 + 45.0 * (t1**2) - 252.0 * ep2 - 3.0 * (c1**2)) * (d**6) / 720.0
    )
    lon = lon0 + (
        d
        - (1.0 + 2.0 * t1 + c1) * (d**3) / 6.0
        + (5.0 - 2.0 * c1 + 28.0 * t1 - 3.0 * (c1**2) + 8.0 * ep2 + 24.0 * (t1**2)) * (d**5) / 120.0
    ) / cos_phi1

    return round(math.degrees(lon), 6), round(math.degrees(lat), 6)


def _reproject_coords(coords):
    if not coords:
        return coords
    if isinstance(coords[0], (int, float)):
        return list(utm28n_to_wgs84(coords[0], coords[1]))
    return [_reproject_coords(c) for c in coords]


def load_geojson_wgs84(filename: str) -> dict:
    path = Path(DATA_DIR) / filename
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    out_features = []
    for feat in data.get("features", []):
        geom = feat.get("geometry")
        if not geom:
            continue
        props = {str(k).lower(): v for k, v in (feat.get("properties") or {}).items()}
        out_features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": {
                    "type": geom["type"],
                    "coordinates": _reproject_coords(geom["coordinates"]),
                },
            }
        )
    return {"type": "FeatureCollection", "features": out_features}


def compute_heatmap_points(z25_features: list, z26_features: list, projects: list, scope: str = "all") -> dict:
    """Build weighted [lat, lon, intensity] heatmap points from intervention zones and project presence."""
    proj_texts = [
        f"{p.get('zones_text') or ''} {p.get('region_scope') or ''}".lower()
        for p in (projects or [])
    ]

    def _weight_for(names):
        tokens = [str(n).strip().lower() for n in names if n and str(n).strip()]
        hits = 0
        for txt in proj_texts:
            if any(tok in txt for tok in tokens):
                hits += 1
        return float(1 + hits)

    points = []
    hotspots = {}

    if scope in ("all", "2026"):
        for feat in z26_features:
            coords = (feat.get("geometry") or {}).get("coordinates")
            if not coords or len(coords) < 2:
                continue
            lon, lat = coords[0], coords[1]
            p = feat.get("properties") or {}
            loc = p.get("localite") or p.get("LOCALITE") or ""
            cacrv = p.get("cacrv") or p.get("CACRV") or ""
            w = _weight_for([loc, cacrv])
            points.append([lat, lon, w])
            label = loc or cacrv or "Site 2026"
            hotspots[label] = max(hotspots.get(label, 0.0), w)

    if scope in ("all", "2025"):
        for feat in z25_features:
            coords = (feat.get("geometry") or {}).get("coordinates")
            if not coords or len(coords) < 2:
                continue
            lon, lat = coords[0], coords[1]
            p = feat.get("properties") or {}
            ccrca = p.get("ccrca") or p.get("CCRCA") or ""
            dept = p.get("dept") or p.get("DEPT") or ""
            w = _weight_for([ccrca, dept if ccrca == dept else ""])
            points.append([lat, lon, w])
            label = ccrca or dept or "Zone 2025"
            hotspots[label] = max(hotspots.get(label, 0.0), w)

    max_intensity = max((pt[2] for pt in points), default=1.0)
    top_spots = sorted(hotspots.items(), key=lambda x: x[1], reverse=True)[:5]
    return {
        "points": points,
        "count": len(points),
        "max_intensity": max_intensity,
        "top_hotspots": [{"name": k, "weight": v} for k, v in top_spots],
    }
