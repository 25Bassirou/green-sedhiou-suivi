import json
import math
from pathlib import Path
import unicodedata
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


def _reproject_coords(coords, stride: int = 1):
    if not coords:
        return coords
    if isinstance(coords[0], (int, float)):
        return list(utm28n_to_wgs84(coords[0], coords[1]))
    # If this is a coordinate ring/linestring (list of [x, y] pairs) and stride > 1, decimate vertices cleanly
    if stride > 1 and isinstance(coords[0], list) and coords[0] and isinstance(coords[0][0], (int, float)):
        sampled = coords[::stride]
        if sampled[-1] != coords[-1]:
            sampled.append(coords[-1])
        if len(sampled) < 4 and len(coords) >= 4:
            sampled = coords
        return [_reproject_coords(c, 1) for c in sampled]
    return [_reproject_coords(c, stride) for c in coords]


def load_geojson_wgs84(filename: str, simplify_stride: int = 1) -> dict:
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
                    "coordinates": _reproject_coords(geom["coordinates"], stride=simplify_stride),
                },
            }
        )
    return {"type": "FeatureCollection", "features": out_features}


def compute_heatmap_points(z25_features: list, z26_features: list, projects: list, scope: str = "all") -> dict:
    """Build normalized weighted [lat, lon, intensity] heatmap points from intervention zones."""
    proj_texts = [
        _norm(f"{p.get('zones_text') or ''} {p.get('title') or ''} {p.get('description') or ''}")
        for p in (projects or [])
    ]

    def _raw_weight(props: dict, names: list) -> float:
        nb_p = int(props.get("nb_projets") or 0)
        nb_a = int(props.get("nb_activites") or 0)
        if nb_p > 0 or nb_a > 0:
            return float(1 + nb_p * 2 + nb_a)
        search_terms = set()
        for n in names:
            normed = _norm(n)
            if not normed or len(normed) < 3:
                continue
            search_terms.add(normed)
            for alias in LOCALITY_ALIASES.get(normed, []):
                search_terms.add(alias)
        hits = sum(1 for txt in proj_texts if any(tok in txt for tok in search_terms))
        return float(1 + hits * 2)

    raw_points = []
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
            w = _raw_weight(p, [loc, cacrv])
            raw_points.append([lat, lon, w])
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
            w = _raw_weight(p, [ccrca, dept if _norm(ccrca) == _norm(dept) else ""])
            raw_points.append([lat, lon, w])
            label = ccrca or dept or "Zone 2025"
            hotspots[label] = max(hotspots.get(label, 0.0), w)

    raw_max = max((pt[2] for pt in raw_points), default=1.0)
    points = [
        [lat, lon, round(0.35 + 0.65 * (w / raw_max), 3)]
        for lat, lon, w in raw_points
    ]
    top_spots = sorted(hotspots.items(), key=lambda x: x[1], reverse=True)[:5]
    return {
        "points": points,
        "count": len(points),
        "max_intensity": 1.0,
        "raw_max": raw_max,
        "top_hotspots": [{"name": k, "weight": int(v)} for k, v in top_spots],
    }


def _norm(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFKD", str(text))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.lower().strip()


LOCALITY_ALIASES = {
    "simbandi balante": ["simbandi balante", "simbadi balante"],
    "medina wandifa": ["medina wandifa", "madina wandifa"],
    "ile de carabane": ["carabane", "iles de carabane"],
    "ile du diable": ["ile du diable", "ile aux diables"],
    "kounayan manding": ["kounayan manding", "kounayan mandingue", "kounayan"],
    "kounayan diola": ["kounayan diola", "kounayan"],
    "kounayan mancagne": ["kounayan mancagne", "kounayan"],
    "madina findifeto": ["madina findifeto", "findifeto"],
    "bouno": ["bouno", "bambali"],
}


def compute_locality_links(locality_tokens: list, projects: list, activities: list) -> dict:
    """Match projects and activities to a spatial point using normalized names and aliases."""
    search_terms = set()
    for raw in locality_tokens:
        n = _norm(raw)
        if not n or len(n) < 3:
            continue
        search_terms.add(n)
        for alias in LOCALITY_ALIASES.get(n, []):
            search_terms.add(alias)

    matched_proj_ids = set()
    matched_proj_labels = []
    matched_years = set()
    matched_act_labels = []
    seen_acts = set()

    proj_by_id = {p["id"]: p for p in projects if "id" in p}

    for p in projects:
        # Search zones_text, title, description (avoid region_scope 'Région de Sédhiou' false positives)
        haystack = _norm(f"{p.get('zones_text') or ''} {p.get('title') or ''} {p.get('description') or ''}")
        if any(term in haystack for term in search_terms):
            pid = p["id"]
            matched_proj_ids.add(pid)
            matched_proj_labels.append(f"[{p['year']}] {p['code']} — {p['title']}")
            if p.get("year"):
                matched_years.add(str(p["year"]))

    for a in activities:
        a_hay = _norm(f"{a.get('locality') or ''} {a.get('commune') or ''} {a.get('title') or ''} {a.get('notes') or ''}")
        pid = a.get("project_id")
        proj_obj = proj_by_id.get(pid)
        direct_match = any(term in a_hay for term in search_terms)
        commune_norm = _norm(a.get("commune") or "")
        loc_norm = _norm(a.get("locality") or "")
        proj_match_multi = (
            pid in matched_proj_ids
            and (
                "multi" in commune_norm
                or "multi" in loc_norm
                or any(term in commune_norm for term in search_terms)
            )
        )
        if direct_match or proj_match_multi:
            if pid and pid not in matched_proj_ids and proj_obj:
                matched_proj_ids.add(pid)
                matched_proj_labels.append(f"[{proj_obj['year']}] {proj_obj['code']} — {proj_obj['title']}")
                if proj_obj.get("year"):
                    matched_years.add(str(proj_obj["year"]))
            yr = proj_obj.get("year") if proj_obj else ""
            label = f"[{yr}] {a.get('title')}" + (f" ({a.get('category')})" if a.get("category") else "")
            if label not in seen_acts:
                seen_acts.add(label)
                matched_act_labels.append(label)

    proj_unique = list(dict.fromkeys(matched_proj_labels))
    years_sorted = ", ".join(sorted(matched_years)) if matched_years else "—"

    return {
        "nb_projets": len(proj_unique),
        "nb_activites": len(matched_act_labels),
        "annees_intervention": years_sorted,
        "projets_associes": " | ".join(proj_unique) if proj_unique else "Aucun projet associé",
        "activites_menees": " | ".join(matched_act_labels) if matched_act_labels else "Couverture territoriale du programme",
    }


def enrich_geojson_points(features: list, layer_type: str, projects: list, activities: list) -> list:
    """Attach attribute table fields (nb_projets, nb_activites, annees_intervention, projets_associes, activites_menees) to GeoJSON points."""
    out = []
    for feat in features:
        p = dict(feat.get("properties") or {})
        if layer_type == "zones_2025":
            tokens = [p.get("ccrca")]
        else:
            tokens = [p.get("localite")]
        links = compute_locality_links(tokens, projects, activities)
        p.update(links)
        out.append({"type": "Feature", "geometry": feat.get("geometry"), "properties": p})
    return out
