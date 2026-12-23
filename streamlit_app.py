import io
import os
import sqlite3
import sys
from pathlib import Path

_APP_DIR = str(Path(__file__).resolve().parent)
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

import folium
from folium.plugins import HeatMap
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import psycopg2
from psycopg2.extras import RealDictCursor
import streamlit as st
from streamlit_folium import st_folium
from werkzeug.security import check_password_hash, generate_password_hash

from config import BASE_DIR, Config
from geo_utils import compute_heatmap_points, enrich_geojson_points, load_geojson_wgs84
from import_vectors import sync_zone_activities_pg
from seed_projects import ANNUAL_SUMMARIES, PROJECT_LINKS_SEED, PROJECTS_SEED, get_users_seed

st.set_page_config(
    page_title="Green Sédhiou — Suivi des Projets & WebSIG",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

SQLITE_FALLBACK_PATH = Path(BASE_DIR) / "green_cloud.db"

# ---------------------------------------------------------------------------
# Custom CSS Design System (Eco-Modern Green Sédhiou)
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
    background: linear-gradient(180deg, #f0fdf4 0%, #f8fafc 280px, #f8fafc 100%);
}

/* Sidebar Styling */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #052e16 0%, #064e3b 55%, #065f46 100%);
    color: #ecfdf5;
    border-right: 1px solid rgba(52, 211, 153, 0.2);
}
section[data-testid="stSidebar"] * {
    color: #ecfdf5;
}
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] select,
section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
    background-color: rgba(255, 255, 255, 0.95) !important;
    color: #0f172a !important;
    border-radius: 10px !important;
}
section[data-testid="stSidebar"] div[data-baseweb="select"] span,
section[data-testid="stSidebar"] div[data-baseweb="select"] div {
    color: #0f172a !important;
}
section[data-testid="stSidebar"] button {
    background-color: rgba(16, 185, 129, 0.22) !important;
    border: 1px solid rgba(52, 211, 153, 0.45) !important;
    color: #ffffff !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
}
section[data-testid="stSidebar"] button:hover {
    background-color: rgba(16, 185, 129, 0.38) !important;
}

/* Hero Banner */
.gs-hero {
    background: linear-gradient(135deg, #064e3b 0%, #047857 52%, #0d9488 100%);
    border-radius: 18px;
    padding: 24px 28px;
    color: #ffffff;
    box-shadow: 0 12px 30px -10px rgba(6, 78, 59, 0.45);
    margin-bottom: 18px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
}
.gs-hero-badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.24);
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 8px;
}
.gs-hero h1 {
    margin: 0;
    font-size: 1.65rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #ffffff;
}
.gs-hero p {
    margin: 4px 0 0 0;
    font-size: 0.88rem;
    color: #d1fae5;
}
.gs-hero-pills {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
}
.gs-pill {
    background: rgba(6, 78, 59, 0.55);
    border: 1px solid rgba(167, 243, 208, 0.35);
    padding: 8px 14px;
    border-radius: 12px;
    font-size: 12px;
    text-align: right;
}
.gs-pill strong {
    display: block;
    font-size: 14px;
    color: #ffffff;
}

/* KPI Cards */
.gs-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px;
    margin-bottom: 20px;
}
.gs-kpi {
    background: #ffffff;
    border-radius: 16px;
    padding: 18px 18px 16px 18px;
    border: 1px solid #e2e8f0;
    border-top: 4px solid var(--accent, #047857);
    box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.06);
    transition: transform 0.18s ease, box-shadow 0.18s ease;
}
.gs-kpi:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 22px -6px rgba(15, 23, 42, 0.10);
}
.gs-kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
}
.gs-kpi-label {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #64748b;
}
.gs-kpi-icon {
    width: 32px;
    height: 32px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    background: var(--icon-bg, #ecfdf5);
}
.gs-kpi-val {
    font-size: 1.48rem;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.2;
}
.gs-kpi-sub {
    margin-top: 6px;
    font-size: 11.5px;
    color: #475569;
}

/* Section Card */
.gs-card {
    background: #ffffff;
    border-radius: 16px;
    padding: 18px 20px;
    border: 1px solid #e2e8f0;
    box-shadow: 0 4px 14px -4px rgba(15, 23, 42, 0.05);
    margin-bottom: 14px;
}
.gs-badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
}
.gs-badge-open { background: #fef3c7; color: #92400e; }
.gs-badge-closed { background: #d1fae5; color: #065f46; }
.gs-badge-plan { background: #e2e8f0; color: #334155; }

/* Tabs Styling */
div[data-baseweb="tab-list"] {
    gap: 8px;
    background: #ffffff;
    padding: 6px;
    border-radius: 14px;
    border: 1px solid #e2e8f0;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}
button[data-baseweb="tab"] {
    border-radius: 10px !important;
    padding: 8px 16px !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    color: #475569 !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    background: linear-gradient(135deg, #065f46, #047857) !important;
    color: #ffffff !important;
}
div[data-baseweb="tab-highlight"] {
    display: none !important;
}

/* Sidebar Brand Card */
.gs-sb-brand {
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(167, 243, 208, 0.22);
    border-radius: 14px;
    padding: 14px;
    margin-bottom: 12px;
    display: flex;
    align-items: center;
    gap: 12px;
}
.gs-sb-logo {
    width: 42px;
    height: 42px;
    border-radius: 12px;
    background: linear-gradient(135deg, #10b981, #059669);
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    font-size: 17px;
    color: #ffffff;
    box-shadow: 0 4px 10px rgba(0, 0, 0, 0.2);
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _get_db_url() -> str:
    try:
        if "DATABASE_URL" in st.secrets:
            u = st.secrets["DATABASE_URL"]
            return u.replace("postgres://", "postgresql://", 1) if u.startswith("postgres://") else u
    except Exception:
        pass
    return Config.DATABASE_URL


_SQLITE_READY = False


@st.cache_resource
def detect_backend() -> str:
    url = _get_db_url()
    try:
        conn = psycopg2.connect(url, connect_timeout=3)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    ALTER TABLE users ADD COLUMN IF NOT EXISTS password_plain TEXT;
                    ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
                    ALTER TABLE users ADD CONSTRAINT users_role_check
                        CHECK (role IN ('admin', 'coordinateur', 'raf', 'resp_programme', 'resp_projet', 'equipe', 'partenaire'));
                    """
                )
            conn.commit()
        except Exception:
            conn.rollback()
        finally:
            conn.close()
        return "postgres"
    except Exception:
        return "sqlite"


def ensure_sqlite_ready():
    global _SQLITE_READY
    if not _SQLITE_READY:
        _init_sqlite_fallback()
        _SQLITE_READY = True


def _init_sqlite_fallback():
    conn = sqlite3.connect(SQLITE_FALLBACK_PATH)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            password_plain TEXT,
            role TEXT NOT NULL,
            organization TEXT,
            is_active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS annual_summaries (
            year INTEGER PRIMARY KEY,
            report_title TEXT,
            zones_count_label TEXT,
            beneficiaries_official INTEGER,
            women_pct REAL,
            youth_pct REAL,
            budget_official_fcfa REAL,
            budget_official_eur REAL,
            mangroves_ha_official REAL,
            propagules_official INTEGER,
            partners_count_label TEXT,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            year INTEGER NOT NULL,
            phase_or_program TEXT,
            status TEXT DEFAULT 'Clôturé',
            region_scope TEXT,
            zones_text TEXT,
            description TEXT,
            budget_planned_fcfa REAL,
            budget_disbursed_fcfa REAL,
            budget_eur REAL,
            own_contribution_fcfa REAL DEFAULT 0,
            execution_rate_pct REAL,
            budget_note TEXT,
            beneficiaries_total INTEGER,
            mangroves_ha REAL DEFAULT 0,
            propagules_count INTEGER DEFAULT 0,
            plants_count INTEGER DEFAULT 0,
            improved_stoves_count INTEGER DEFAULT 0,
            eco_bins_count INTEGER DEFAULT 0,
            partners_financial TEXT,
            partners_technical TEXT,
            partners_local TEXT,
            source_report TEXT
        );
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            category TEXT,
            activity_date TEXT,
            locality TEXT,
            commune TEXT,
            target_value REAL,
            achieved_value REAL,
            unit TEXT,
            participants_count INTEGER,
            execution_pct REAL,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS project_partners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            partner_name TEXT NOT NULL,
            partner_type TEXT NOT NULL,
            contribution_fcfa REAL,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS project_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            platform TEXT NOT NULL,
            activity_label TEXT NOT NULL,
            url TEXT NOT NULL,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS sig_zones_2026 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT,
            departement TEXT,
            cav TEXT,
            cacrv TEXT,
            localite TEXT NOT NULL,
            lon REAL NOT NULL,
            lat REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            full_name TEXT,
            user_role TEXT,
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id INTEGER,
            entity_label TEXT,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    if cur.execute("SELECT COUNT(*) FROM sig_zones_2026").fetchone()[0] == 0:
        fc26 = load_geojson_wgs84("Zones_interventions_2026.geojson")
        for feat in fc26["features"]:
            p = feat["properties"]
            lon, lat = feat["geometry"]["coordinates"]
            cur.execute(
                "INSERT INTO sig_zones_2026 (region, departement, cav, cacrv, localite, lon, lat) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (p.get("region"), p.get("departement"), p.get("cav"), p.get("cacrv"), p.get("localite"), lon, lat),
            )
    cols = [r[1] for r in cur.execute("PRAGMA table_info(users);").fetchall()]
    if "is_active" not in cols:
        cur.execute("ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1;")
    if "password_plain" not in cols:
        cur.execute("ALTER TABLE users ADD COLUMN password_plain TEXT;")
    for key in ("ADMIN_INITIAL_PASSWORD", "PARTENAIRE_INITIAL_PASSWORD"):
        try:
            if key in st.secrets and key not in os.environ:
                os.environ[key] = str(st.secrets[key])
        except Exception:
            pass
    for u, fn, pwd, role, org in get_users_seed():
        row_u = cur.execute("SELECT id, password_hash, password_plain FROM users WHERE username = ?", (u,)).fetchone()
        if not row_u:
            cur.execute(
                "INSERT INTO users (username, full_name, password_hash, password_plain, role, organization, is_active) VALUES (?, ?, ?, ?, ?, ?, 1)",
                (u, fn, generate_password_hash(pwd), pwd, role, org),
            )
        elif row_u[2] is None and check_password_hash(row_u[1], pwd):
            cur.execute("UPDATE users SET password_plain = ? WHERE id = ?", (pwd, row_u[0]))
    if cur.execute("SELECT COUNT(*) FROM annual_summaries").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO annual_summaries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ANNUAL_SUMMARIES,
        )
    if cur.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
        for p in PROJECTS_SEED:
            cur.execute(
                """
                INSERT INTO projects (
                    code, title, year, phase_or_program, status, region_scope, zones_text,
                    description, budget_planned_fcfa, budget_disbursed_fcfa, budget_eur,
                    own_contribution_fcfa, execution_rate_pct, budget_note, beneficiaries_total,
                    mangroves_ha, propagules_count, plants_count, improved_stoves_count, eco_bins_count,
                    partners_financial, partners_technical, partners_local, source_report
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["code"], p["title"], p["year"], p["phase_or_program"], p["status"],
                    p["region_scope"], p["zones_text"], p["description"], p["budget_planned_fcfa"],
                    p["budget_disbursed_fcfa"], p["budget_eur"], p["own_contribution_fcfa"],
                    p["execution_rate_pct"], p["budget_note"], p["beneficiaries_total"],
                    p["mangroves_ha"], p["propagules_count"], p["plants_count"],
                    p["improved_stoves_count"], p["eco_bins_count"], p["partners_financial"],
                    p["partners_technical"], p["partners_local"], p["source_report"],
                ),
            )
            pid = cur.lastrowid
            for act in p["activities"]:
                cur.execute(
                    """
                    INSERT INTO activities (
                        project_id, title, category, activity_date, locality, commune,
                        target_value, achieved_value, unit, participants_count, execution_pct, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (pid, act[0], act[1], act[2], act[3], act[4], act[5], act[6], act[7], act[8], act[12], act[13]),
                )
            for pt in p["partners"]:
                cur.execute(
                    "INSERT INTO project_partners (project_id, partner_name, partner_type, contribution_fcfa, notes) VALUES (?, ?, ?, ?, ?)",
                    (pid, *pt),
                )
    for p in PROJECTS_SEED:
        if p["code"] in {"SENEYA_OH_2026", "CLIMAT_ELLES_2025", "ECO_CUISSON_2025", "COMMUNITY_2025", "SENEYA_OH_2025", "RACINES_RES_2025"}:
            row_s = cur.execute("SELECT id FROM projects WHERE code = ?", (p["code"],)).fetchone()
            if row_s:
                pid_s = row_s[0]
                cur.execute(
                    "UPDATE projects SET zones_text = ?, description = ?, plants_count = MAX(COALESCE(plants_count, 0), ?), eco_bins_count = MAX(COALESCE(eco_bins_count, 0), ?), partners_technical = ?, partners_local = ?, source_report = ? WHERE id = ?",
                    (p["zones_text"], p["description"], p["plants_count"], p["eco_bins_count"], p["partners_technical"], p["partners_local"], p["source_report"], pid_s),
                )
                for act in p["activities"]:
                    if not cur.execute("SELECT id FROM activities WHERE project_id = ? AND title = ?", (pid_s, act[0])).fetchone():
                        cur.execute(
                            "INSERT INTO activities (project_id, title, category, activity_date, locality, commune, target_value, achieved_value, unit, participants_count, execution_pct, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (pid_s, act[0], act[1], act[2], act[3], act[4], act[5], act[6], act[7], act[8], act[12], act[13]),
                        )
                for pt in p["partners"]:
                    if not cur.execute("SELECT id FROM project_partners WHERE project_id = ? AND partner_name = ?", (pid_s, pt[0])).fetchone():
                        cur.execute("INSERT INTO project_partners (project_id, partner_name, partner_type, contribution_fcfa, notes) VALUES (?, ?, ?, ?, ?)", (pid_s, *pt))
    cur.execute("SELECT id, code FROM projects")
    code_map = {r[1]: r[0] for r in cur.fetchall()}
    for code, lnks in PROJECT_LINKS_SEED.items():
        pid_lnk = code_map.get(code)
        if pid_lnk:
            for plat, lbl, url_v, note_v in lnks:
                if not cur.execute("SELECT id FROM project_links WHERE project_id = ? AND url = ?", (pid_lnk, url_v)).fetchone():
                    cur.execute(
                        "INSERT INTO project_links (project_id, platform, activity_label, url, notes) VALUES (?, ?, ?, ?, ?)",
                        (pid_lnk, plat, lbl, url_v, note_v),
                    )
    conn.commit()
    conn.close()


def run_query(sql: str, params=(), fetch=True, commit=False):
    backend = detect_backend()
    if backend == "postgres":
        conn = psycopg2.connect(_get_db_url())
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(sql, params)
                rows = [dict(r) for r in cur.fetchall()] if fetch else None
            if commit:
                conn.commit()
            return rows
        finally:
            conn.close()
    else:
        ensure_sqlite_ready()
        sql_lite = sql.replace("%s", "?")
        conn = sqlite3.connect(SQLITE_FALLBACK_PATH)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.cursor()
            cur.execute(sql_lite, params)
            rows = [dict(r) for r in cur.fetchall()] if fetch else None
            if commit:
                conn.commit()
            return rows
        finally:
            conn.close()


def log_audit_st(action: str, entity_type: str, entity_id=None, entity_label: str = None, details: str = None):
    u = st.session_state.get("auth_user") or {"username": "system", "full_name": "Système", "role": "system"}
    run_query(
        """
        INSERT INTO audit_logs (username, full_name, user_role, action, entity_type, entity_id, entity_label, details)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            u.get("username") or "inconnu",
            u.get("full_name"),
            u.get("role"),
            action,
            entity_type,
            entity_id,
            entity_label,
            details,
        ),
        fetch=False,
        commit=True,
    )


@st.cache_data(ttl=600)
def get_sig_geojson(layer_name: str):
    backend = detect_backend()
    if backend == "postgres":
        import json
        queries = {
            "limites_regionales": "SELECT id, reg, cod_reg, nom_reg, ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.012))::text AS g FROM sig_limites_regionales",
            "limites_departementales": "SELECT id, reg, dept, ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.009))::text AS g FROM sig_limites_departementales",
            "routes": """
                SELECT r.id, r.nom, r.class_dtgc, r.revet, ST_AsGeoJSON(ST_SimplifyPreserveTopology(r.geom, 0.004))::text AS g
                FROM sig_routes r
                WHERE EXISTS (
                    SELECT 1 FROM sig_limites_regionales reg
                    WHERE reg.reg IN ('Sédhiou', 'Ziguinchor', 'Kolda') AND ST_Intersects(r.geom, reg.geom)
                )
            """,
            "zones_2025": "SELECT id, reg, dept, cav, ccrca, nb_projets, nb_activites, annees_intervention, projets_associes, activites_menees, ST_AsGeoJSON(geom)::text AS g FROM sig_zones_intervention_2025 ORDER BY id ASC",
            "zones_2026": "SELECT id, region, departement, cav, cacrv, localite, nb_projets, nb_activites, annees_intervention, projets_associes, activites_menees, ST_AsGeoJSON(geom)::text AS g FROM sig_zones_intervention_2026 ORDER BY id ASC",
        }
        rows = run_query(queries[layer_name])
        feats = []
        for r in rows:
            g = r.pop("g", None)
            if g:
                for k, v in list(r.items()):
                    if type(v).__name__ == "Decimal":
                        r[k] = float(v)
                feats.append({"type": "Feature", "geometry": json.loads(g), "properties": r})
        return {"type": "FeatureCollection", "features": feats}

    if layer_name == "zones_2026":
        rows = run_query("SELECT id, region, departement, cav, cacrv, localite, lon, lat FROM sig_zones_2026 ORDER BY id ASC")
        feats = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                "properties": {
                    "id": r["id"],
                    "region": r["region"],
                    "departement": r["departement"],
                    "cav": r["cav"],
                    "cacrv": r["cacrv"],
                    "localite": r["localite"],
                },
            }
            for r in rows
        ]
        projs = run_query("SELECT id, code, title, year, zones_text, description FROM projects ORDER BY year DESC")
        acts = run_query("SELECT id, project_id, title, category, locality, commune, notes FROM activities ORDER BY id ASC")
        return {"type": "FeatureCollection", "features": enrich_geojson_points(feats, "zones_2026", projs, acts)}

    if layer_name == "zones_2025":
        fc = load_geojson_wgs84("Zones_interventions_2025.geojson")
        projs = run_query("SELECT id, code, title, year, zones_text, description FROM projects ORDER BY year DESC")
        acts = run_query("SELECT id, project_id, title, category, locality, commune, notes FROM activities ORDER BY id ASC")
        fc["features"] = enrich_geojson_points(fc["features"], "zones_2025", projs, acts)
        return fc

    mapping = {
        "limites_regionales": ("Limite_regionale.geojson", 8),
        "limites_departementales": ("Limite_departementale.geojson", 8),
        "routes": ("Routes.geojson", 5),
    }
    fname, stride = mapping[layer_name]
    return load_geojson_wgs84(fname, simplify_stride=stride)


def fmt_fcfa(v) -> str:
    if v is None or pd.isna(v):
        return "Non mentionné"
    return f"{int(round(float(v))):,} FCFA".replace(",", " ")


def fmt_int(v) -> str:
    if v is None or pd.isna(v):
        return "—"
    return f"{int(round(float(v))):,}".replace(",", " ")


def build_excel_bytes(df_ann, df_proj, df_act, df_part) -> bytes:
    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        df_ann.to_excel(writer, sheet_name="Bilans Annuels", index=False)
        df_proj.to_excel(writer, sheet_name="Projets", index=False)
        df_act.to_excel(writer, sheet_name="Activités", index=False)
        df_part.to_excel(writer, sheet_name="Partenaires", index=False)
    return bio.getvalue()


# ---------------------------------------------------------------------------
# Session & Mandatory Authentication Gate
# ---------------------------------------------------------------------------
backend_mode = detect_backend()
if backend_mode == "sqlite":
    ensure_sqlite_ready()

if "auth_user" not in st.session_state:
    st.session_state.auth_user = None

if not st.session_state.auth_user:
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"] { display: none; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    _, col_mid, _ = st.columns([1, 1.5, 1])
    with col_mid:
        logo_path = Path(BASE_DIR) / "static" / "logo_green_sedhiou.jpg"
        c_logo, c_txt = st.columns([1, 3])
        if logo_path.exists():
            c_logo.image(str(logo_path), width=86)
        c_txt.markdown(
            """
            <div style="padding-top:6px;">
              <div style="font-size:11px;font-weight:700;color:#047857;text-transform:uppercase;letter-spacing:0.06em;">Association Green Sédhiou</div>
              <h2 style="margin:2px 0 4px 0;color:#064e3b;font-weight:800;">Plateforme Suivi &amp; WebSIG</h2>
              <p style="margin:0;font-size:13px;color:#475569;">Connexion obligatoire avant d'accéder à la plateforme.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("---")
        login_ok = False
        with st.form("gate_login_form"):
            in_user = st.text_input("Identifiant", placeholder="Votre identifiant")
            in_pwd = st.text_input("Mot de passe", type="password", placeholder="••••••••")
            submitted = st.form_submit_button("🔐 Se connecter", use_container_width=True)
            if submitted:
                found = run_query(
                    "SELECT id, username, full_name, password_hash, role, organization, is_active FROM users WHERE username = %s",
                    (in_user.strip(),),
                )
                if found and found[0].get("is_active", 1) and check_password_hash(found[0]["password_hash"], in_pwd):
                    st.session_state.auth_user = {
                        "id": found[0]["id"],
                        "username": found[0]["username"],
                        "full_name": found[0]["full_name"],
                        "role": found[0]["role"],
                        "organization": found[0].get("organization"),
                    }
                    login_ok = True
                else:
                    st.error("Identifiant incorrect, mot de passe invalide ou compte désactivé.")
        st.info("ℹ️ Les comptes des utilisateurs (Équipe et Partenaires) sont créés par l'Administrateur dans l'espace Administration.")
    if login_ok:
        st.rerun()
    st.stop()

with st.sidebar:
    logo_path = Path(BASE_DIR) / "static" / "logo_green_sedhiou.jpg"
    if logo_path.exists():
        col_l1, col_l2 = st.columns([1, 2.2])
        col_l1.image(str(logo_path), width=64)
        col_l2.markdown(
            """
            <div style="padding-top:6px;">
              <div style="font-weight:800;font-size:15px;letter-spacing:0.03em;">GREEN SÉDHIOU</div>
              <div style="font-size:11px;color:#a7f3d0;">Observatoire Projets & WebSIG</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class="gs-sb-brand">
              <div class="gs-sb-logo">GS</div>
              <div>
                <div style="font-weight:800;font-size:15px;letter-spacing:0.03em;">GREEN SÉDHIOU</div>
                <div style="font-size:11px;color:#a7f3d0;">Observatoire Projets & WebSIG</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    u = st.session_state.auth_user
    ROLE_META = {
        "admin": ("🔑 Admin SIG (Accès total)", "Administrateur SIG (Accès total)"),
        "coordinateur": ("👁️ Coordinateur (Lecture)", "Coordinateur (Lecture seule)"),
        "raf": ("👁️ Resp. Admin & Fin. (Lecture)", "Responsable Admin et financier (Lecture seule)"),
        "resp_programme": ("👁️ Resp. Programme (Lecture)", "Responsable programme (Lecture seule)"),
        "resp_projet": ("✏️ Resp. Projet (Ajout)", "Responsable projet (Ajout projets & zones, sans suppression)"),
        "equipe": ("✏️ Équipe (Ajout)", "Équipe Suivi-Éval (Ajout sans suppression)"),
        "partenaire": ("👁️ Partenaire (Lecture)", "Partenaire (Lecture seule)"),
    }
    ASSIGNABLE_ROLES = ["partenaire", "coordinateur", "raf", "resp_programme", "resp_projet", "admin"]
    st.markdown(
        f"""
        <div style="background:rgba(0,0,0,0.22);padding:10px 12px;border-radius:12px;margin-bottom:10px;font-size:12px;">
          <div style="color:#6ee7b7;font-size:10px;font-weight:700;text-transform:uppercase;">Session active</div>
          <div style="font-weight:700;font-size:13px;margin-top:2px;">{u['full_name']}</div>
          <div style="color:#d1fae5;font-size:11px;margin-top:2px;">{ROLE_META.get(u['role'], ('Lecture seule', u['role']))[1]}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("🚪 Déconnexion", use_container_width=True):
        st.session_state.auth_user = None
        st.session_state.active_section = "dashboard"
        st.rerun()

    if u.get("role") == "admin":
        st.markdown("---")
        if st.button("🕵️ Audit SIG", key="sb_audit_btn", use_container_width=True, type="primary"):
            st.session_state.active_section = "audit"
            st.rerun()

    st.markdown("---")
    year_filter = st.selectbox(
        "📅 Période d'analyse",
        ["Toutes (2022–2026)", "2026", "2025", "2024", "2023", "2022"],
    )
    st.markdown("---")
    db_label = "Base de données Green Sédhiou" if backend_mode == "postgres" else "Mode Cloud autonome"
    st.caption(f"🗄️ Source : {db_label}")

can_edit = st.session_state.auth_user["role"] in ("admin", "resp_projet", "equipe")
is_admin = st.session_state.auth_user["role"] == "admin"

# Load tables
ann_rows = run_query("SELECT * FROM annual_summaries ORDER BY year ASC")
proj_rows = run_query("SELECT * FROM projects ORDER BY year DESC, id ASC")
act_rows = run_query(
    """
    SELECT a.*, p.code AS project_code, p.year AS project_year, p.title AS project_title
    FROM activities a JOIN projects p ON p.id = a.project_id
    ORDER BY p.year DESC, a.id ASC
    """
)
part_rows = run_query(
    """
    SELECT pp.*, p.code AS project_code, p.year AS project_year, p.title AS project_title
    FROM project_partners pp JOIN projects p ON p.id = pp.project_id
    ORDER BY p.year DESC, pp.partner_name ASC
    """
)

df_ann = pd.DataFrame(ann_rows)
df_proj = pd.DataFrame(proj_rows)
df_act = pd.DataFrame(act_rows)
df_part = pd.DataFrame(part_rows)
try:
    links_rows = run_query("SELECT * FROM project_links ORDER BY id ASC")
except Exception:
    links_rows = []
df_links = pd.DataFrame(links_rows)

if year_filter != "Toutes (2022–2026)":
    yr = int(year_filter)
    df_proj_view = df_proj[df_proj["year"] == yr] if not df_proj.empty else df_proj
    df_ann_view = df_ann[df_ann["year"] == yr] if not df_ann.empty else df_ann
    df_part_view = df_part[df_part["project_year"] == yr] if not df_part.empty else df_part
    df_act_view = df_act[df_act["project_year"] == yr] if not df_act.empty else df_act
else:
    df_proj_view = df_proj
    df_ann_view = df_ann
    df_part_view = df_part
    df_act_view = df_act

# ---------------------------------------------------------------------------
# Hero Header
# ---------------------------------------------------------------------------
db_badge_text = "WebSIG Actif" if backend_mode == "postgres" else "Cloud Autonome"
role_pill_text = ROLE_META.get(st.session_state.auth_user["role"], ("👁️ Lecture seule", "Lecture seule"))[0]

st.markdown(
    f"""
    <div class="gs-hero">
      <div>
        <div class="gs-hero-badge">🌿 Association Green Sédhiou • Casamance, Sénégal</div>
        <h1>Plateforme de Suivi des Projets &amp; WebSIG</h1>
        <p>Pilotage stratégique, impact écologique, budgets et cartographie des interventions (2022–2026)</p>
      </div>
      <div class="gs-hero-pills">
        <div class="gs-pill"><span>Profil actif</span><strong>{role_pill_text}</strong></div>
        <div class="gs-pill"><span>Période affichée</span><strong>{year_filter}</strong></div>
        <div class="gs-pill"><span>Moteur SIG</span><strong>{db_badge_text}</strong></div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

nav_items = [
    ("dashboard", "📊 Tableau de bord"),
    ("map", "🗺️ WebSIG"),
    ("projects", "📁 Projets"),
    ("partners", "🤝 Partenaires"),
    ("exports", "📤 Exports"),
]
if is_admin:
    nav_items.extend([("audit", "🕵️ Audit SIG"), ("admin", "⚙️ Admin")])

allowed_keys = [item[0] for item in nav_items]
if st.session_state.get("active_section") not in allowed_keys:
    st.session_state.active_section = "dashboard"

nav_cols = st.columns(len(nav_items))
for idx_nav, (sec_key, sec_label) in enumerate(nav_items):
    is_curr = st.session_state.active_section == sec_key
    if nav_cols[idx_nav].button(
        sec_label,
        key=f"top_nav_{sec_key}",
        use_container_width=True,
        type="primary" if is_curr else "secondary",
    ):
        st.session_state.active_section = sec_key
        st.rerun()

active_section = st.session_state.active_section

# ---------------------------------------------------------------------------
# TAB 1: DASHBOARD
# ---------------------------------------------------------------------------
if active_section == "dashboard":
    total_proj = len(df_proj_view)
    active_proj = int((df_proj_view["status"] == "En cours").sum()) if total_proj else 0
    closed_proj = int((df_proj_view["status"] == "Clôturé").sum()) if total_proj else 0
    off_benef = int(df_ann_view["beneficiaries_official"].fillna(0).sum()) if not df_ann_view.empty else 0
    sum_plan = float(df_proj_view["budget_planned_fcfa"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_disb = float(df_proj_view["budget_disbursed_fcfa"].fillna(0).sum()) if not df_proj_view.empty else 0
    exec_rate = (sum_disb / sum_plan * 100.0) if sum_plan > 0 else 0.0
    sum_ha = float(df_proj_view["mangroves_ha"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_prop = int(df_proj_view["propagules_count"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_plants = int(df_proj_view["plants_count"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_stoves = int(df_proj_view["improved_stoves_count"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_bins = int(df_proj_view["eco_bins_count"].fillna(0).sum()) if not df_proj_view.empty else 0
    distinct_partners = int(df_part_view["partner_name"].nunique()) if not df_part_view.empty else 0
    has_mang_act = bool((df_act_view["category"] == "Reboisement Mangrove").any()) if not df_act_view.empty else False
    has_eq_act = bool(df_act_view["category"].isin(["Reboisement Terrestre", "Éco-cuisson / Équipements"]).any()) if not df_act_view.empty else False
    mang_val = f"{sum_ha:.2f} ha" if sum_ha > 0 else ("Réalisé (non chiffré)" if has_mang_act else "0.00 ha")
    mang_sub = f"{fmt_int(sum_prop)} propagules (fiches)" if sum_prop > 0 else ("Actions réalisées (quantités non chiffrées au rapport)" if has_mang_act else "0 propagule")
    eq_sub = (
        f"{sum_plants} plants • {sum_stoves} foyers • {sum_bins} poubelles • {len(df_act_view)} act."
        if (sum_plants > 0 or sum_stoves > 0 or sum_bins > 0)
        else (f"Reboisement, foyers & poubelles réalisés (non chiffré) • {len(df_act_view)} act." if has_eq_act else f"0 plant • 0 foyer • 0 poubelle • {len(df_act_view)} act.")
    )

    st.markdown(
        f"""
        <div class="gs-kpi-grid">
          <div class="gs-kpi" style="--accent:#047857;--icon-bg:#d1fae5;">
            <div class="gs-kpi-top"><span class="gs-kpi-label">Portefeuille Projets</span><span class="gs-kpi-icon">📁</span></div>
            <div class="gs-kpi-val">{total_proj} projets</div>
            <div class="gs-kpi-sub">{active_proj} en cours • {closed_proj} clôturés</div>
          </div>
          <div class="gs-kpi" style="--accent:#0d9488;--icon-bg:#ccfbf1;">
            <div class="gs-kpi-top"><span class="gs-kpi-label">Bénéficiaires Directs</span><span class="gs-kpi-icon">👥</span></div>
            <div class="gs-kpi-val">{fmt_int(off_benef)}</div>
            <div class="gs-kpi-sub">Total consolidé bilans officiels</div>
          </div>
          <div class="gs-kpi" style="--accent:#d97706;--icon-bg:#fef3c7;">
            <div class="gs-kpi-top"><span class="gs-kpi-label">Budgets Mobilisés</span><span class="gs-kpi-icon">💰</span></div>
            <div class="gs-kpi-val">{fmt_int(sum_plan)} F</div>
            <div class="gs-kpi-sub">Décaissé : {fmt_int(sum_disb)} F ({exec_rate:.1f}%)</div>
          </div>
          <div class="gs-kpi" style="--accent:#15803d;--icon-bg:#dcfce7;">
            <div class="gs-kpi-top"><span class="gs-kpi-label">Mangroves Restaurées</span><span class="gs-kpi-icon">🌱</span></div>
            <div class="gs-kpi-val">{mang_val}</div>
            <div class="gs-kpi-sub">{mang_sub}</div>
          </div>
          <div class="gs-kpi" style="--accent:#0284c7;--icon-bg:#e0f2fe;">
            <div class="gs-kpi-top"><span class="gs-kpi-label">Équipements &amp; Partenaires</span><span class="gs-kpi-icon">🤝</span></div>
            <div class="gs-kpi-val">{distinct_partners} partenaires</div>
            <div class="gs-kpi-sub">{eq_sub}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    def _is_sel_yr(y_str: str) -> bool:
        return year_filter == "Toutes (2022–2026)" or str(y_str) == str(year_filter)

    col_g1, col_g2 = st.columns(2)
    with col_g1:
        by_y = df_proj.groupby("year", as_index=False)[["budget_planned_fcfa", "budget_disbursed_fcfa"]].sum()
        by_y["annee"] = by_y["year"].astype(str)
        fig_b = go.Figure()
        fig_b.add_trace(
            go.Bar(
                x=by_y["annee"],
                y=by_y["budget_planned_fcfa"],
                name="Prévu",
                marker_color=["#064e3b" if _is_sel_yr(y) else "rgba(4, 120, 87, 0.20)" for y in by_y["annee"]],
            )
        )
        fig_b.add_trace(
            go.Bar(
                x=by_y["annee"],
                y=by_y["budget_disbursed_fcfa"],
                name="Décaissé",
                marker_color=["#10b981" if _is_sel_yr(y) else "rgba(52, 211, 153, 0.20)" for y in by_y["annee"]],
            )
        )
        fig_b.update_layout(
            barmode="group",
            title="Budgets projets par année (FCFA)",
            height=360,
            paper_bgcolor="rgba(255,255,255,0.9)",
            plot_bgcolor="rgba(255,255,255,0)",
            margin=dict(l=20, r=20, t=50, b=20),
            xaxis_type="category",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_b, use_container_width=True)

    with col_g2:
        by_m = df_proj.groupby("year", as_index=False)[["mangroves_ha", "propagules_count"]].sum()
        by_m["annee"] = by_m["year"].astype(str)
        fig_m = make_subplots(specs=[[{"secondary_y": True}]])
        fig_m.add_trace(
            go.Bar(
                x=by_m["annee"],
                y=by_m["mangroves_ha"],
                name="Surface (ha)",
                marker_color=["#064e3b" if _is_sel_yr(y) else "rgba(15, 118, 110, 0.20)" for y in by_m["annee"]],
            ),
            secondary_y=False,
        )
        fig_m.add_trace(
            go.Scatter(
                x=by_m["annee"],
                y=by_m["propagules_count"],
                name="Propagules",
                mode="lines+markers",
                line=dict(color="#f59e0b" if year_filter == "Toutes (2022–2026)" else "rgba(245, 158, 11, 0.35)", width=3),
                marker=dict(
                    size=[11 if _is_sel_yr(y) else 6 for y in by_m["annee"]],
                    color=["#d97706" if _is_sel_yr(y) else "rgba(245, 158, 11, 0.28)" for y in by_m["annee"]],
                ),
            ),
            secondary_y=True,
        )
        fig_m.update_layout(
            title="Restauration mangrove par année (fiches projets)",
            height=360,
            paper_bgcolor="rgba(255,255,255,0.9)",
            plot_bgcolor="rgba(255,255,255,0)",
            margin=dict(l=20, r=20, t=50, b=20),
            xaxis_type="category",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        fig_m.update_yaxes(title_text="Hectares", secondary_y=False)
        fig_m.update_yaxes(title_text="Propagules", secondary_y=True)
        st.plotly_chart(fig_m, use_container_width=True)

    col_b1, col_b2 = st.columns(2)
    with col_b1:
        df_ben_p = df_proj_view[df_proj_view["beneficiaries_total"].notna() & (df_proj_view["beneficiaries_total"].fillna(0) > 0)].copy()
        if not df_ben_p.empty:
            df_ben_p["label"] = df_ben_p.apply(
                lambda r: f"[{r['year']}] {r['title'][:36]}…" if len(str(r["title"])) > 36 else f"[{r['year']}] {r['title']}",
                axis=1,
            )
            df_ben_p = df_ben_p.sort_values("beneficiaries_total", ascending=True)
            fig_bp = px.bar(
                df_ben_p,
                x="beneficiaries_total",
                y="label",
                orientation="h",
                text="beneficiaries_total",
                title="👥 Bénéficiaires directs par projet (effectifs ventilés)",
                labels={"beneficiaries_total": "Bénéficiaires", "label": ""},
                color="year",
                color_discrete_sequence=px.colors.sequential.Emrld_r,
            )
            fig_bp.update_traces(texttemplate="%{text:,}", textposition="outside")
            fig_bp.update_layout(
                height=380,
                paper_bgcolor="rgba(255,255,255,0.9)",
                plot_bgcolor="rgba(255,255,255,0)",
                margin=dict(l=10, r=45, t=50, b=20),
                showlegend=False,
            )
            st.plotly_chart(fig_bp, use_container_width=True)
            st.caption("ℹ️ Les 5 projets 2025 (20 750 bénéficiaires) et SENEYA 2026 (inclus dans les 8 136 bénéficiaires 2026) figurent au bilan annuel consolidé ci-contre.")
        else:
            st.info("ℹ️ Pour la période sélectionnée, les bénéficiaires sont consolidés au bilan annuel ci-contre (sans ventilation par projet dans les rapports).")

    with col_b2:
        df_ba = df_ann.sort_values("year").copy()
        df_ba["annee"] = df_ba["year"].astype(str)
        df_ba["benef_val"] = df_ba["beneficiaries_official"].fillna(0).astype(int)
        df_ba["benef_lbl"] = df_ba["benef_val"].apply(lambda v: f"{v:,}".replace(",", " "))
        fig_ba = go.Figure(
            data=[
                go.Bar(
                    x=df_ba["annee"],
                    y=df_ba["benef_val"],
                    text=df_ba["benef_lbl"],
                    textposition="outside",
                    cliponaxis=False,
                    marker_color=["#064e3b" if _is_sel_yr(y) else "rgba(13, 148, 136, 0.20)" for y in df_ba["annee"]],
                    textfont=dict(
                        size=12,
                        color=["#064e3b" if _is_sel_yr(y) else "rgba(15, 23, 42, 0.38)" for y in df_ba["annee"]],
                    ),
                )
            ]
        )
        max_b = max(int(df_ba["benef_val"].max()), 1) if not df_ba.empty else 1
        fig_ba.update_layout(
            title="👥 Bénéficiaires de chaque année (2022–2026)",
            height=380,
            showlegend=False,
            paper_bgcolor="rgba(255,255,255,0.9)",
            plot_bgcolor="rgba(255,255,255,0)",
            margin=dict(l=20, r=20, t=55, b=20),
            xaxis_type="category",
            yaxis=dict(range=[0, int(max_b * 1.18)]),
        )
        st.plotly_chart(fig_ba, use_container_width=True)
        total_5y = int(df_ba["benef_val"].sum()) if not df_ba.empty else 0
        if year_filter == "Toutes (2022–2026)":
            st.caption(f"Total consolidé (2022–2026) : {total_5y:,} bénéficiaires directs.".replace(",", " "))
        else:
            sel_val = int(df_ba[df_ba["annee"] == str(year_filter)]["benef_val"].sum())
            st.caption(f"Année {year_filter} sélectionnée : {sel_val:,} bénéficiaires directs (sur {total_5y:,} au total 2022–2026).".replace(",", " "))

    col_g3, col_g4 = st.columns([2, 1])
    with col_g3:
        st.markdown("#### 📋 Bilans annuels officiels (rapports 2022–2026)")
        st.dataframe(
            df_ann_view[["year", "zones_count_label", "beneficiaries_official", "budget_official_fcfa", "mangroves_ha_official", "propagules_official", "notes"]],
            use_container_width=True,
            hide_index=True,
        )
    with col_g4:
        if not df_part_view.empty:
            fin_top = (
                df_part_view[df_part_view["contribution_fcfa"].fillna(0) > 0]
                .groupby("partner_name", as_index=False)["contribution_fcfa"]
                .sum()
                .sort_values("contribution_fcfa", ascending=True)
                .tail(7)
            )
            if not fin_top.empty:
                fig_p = px.bar(
                    fin_top,
                    x="contribution_fcfa",
                    y="partner_name",
                    orientation="h",
                    title="Top Contributions Financières (FCFA)",
                    color_discrete_sequence=["#047857"],
                )
                fig_p.update_layout(
                    height=300,
                    paper_bgcolor="rgba(255,255,255,0.9)",
                    plot_bgcolor="rgba(255,255,255,0)",
                    margin=dict(l=10, r=15, t=45, b=10),
                    xaxis_title="",
                    yaxis_title="",
                )
                st.plotly_chart(fig_p, use_container_width=True)
            else:
                st.info("Aucune contribution financière chiffrée enregistrée pour cette période.")

def build_site_popup_html(p: dict, layer_type: str = "zones_2026") -> str:
    is25 = layer_type == "zones_2025"
    title_name = p.get("ccrca", "—") if is25 else p.get("localite", "—")
    sub_admin = (
        f"{p.get('cav', '—')} • Dépt : {p.get('dept', '—')} ({p.get('reg', '')})"
        if is25
        else f"{p.get('cacrv', '—')} • Dépt : {p.get('departement', '—')} ({p.get('region', '')})"
    )
    grad = "linear-gradient(135deg,#92400e,#d97706)" if is25 else "linear-gradient(135deg,#064e3b,#047857)"
    badge = "Green Sédhiou • Zone d'intervention 2025" if is25 else "Green Sédhiou • Zone d'intervention 2026"
    projs = "".join(
        f'<span style="display:inline-block;background:#ecfdf5;color:#065f46;border:1px solid #a7f3d0;border-radius:6px;padding:2px 6px;font-size:10.5px;margin:2px 3px 0 0;">{pr}</span>'
        for pr in (p.get("projets_associes") or "Aucun projet associé").split(" | ")
    )
    acts = "".join(
        f'<li style="padding:4px 0;border-bottom:1px dashed #e2e8f0;">• {a}</li>'
        for a in (p.get("activites_menees") or "—").split(" | ")
    )
    return f"""
    <div style="width:320px;font-family:sans-serif;">
      <div style="background:{grad};color:#fff;padding:10px 12px;border-radius:8px 8px 0 0;">
        <div style="font-size:10px;text-transform:uppercase;letter-spacing:0.05em;color:#fef3c7;font-weight:700;">{badge}</div>
        <div style="font-size:14px;font-weight:800;margin-top:2px;">📍 {title_name}</div>
        <div style="font-size:11px;color:#fffbeb;">{sub_admin}</div>
      </div>
      <div style="padding:10px 12px;background:#fff;border:1px solid #e2e8f0;border-top:none;border-radius:0 0 8px 8px;">
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:8px;">
          <div style="background:#f0fdf4;padding:5px;border-radius:6px;"><div style="font-size:13px;font-weight:800;color:#065f46;">{p.get('nb_projets', 0)}</div><div style="font-size:10px;color:#64748b;">Projets</div></div>
          <div style="background:#f0fdfa;padding:5px;border-radius:6px;"><div style="font-size:13px;font-weight:800;color:#0f766e;">{p.get('nb_activites', 0)}</div><div style="font-size:10px;color:#64748b;">Activités</div></div>
          <div style="background:#fffbeb;padding:5px;border-radius:6px;"><div style="font-size:11px;font-weight:700;color:#92400e;margin-top:2px;">{p.get('annees_intervention', '—')}</div><div style="font-size:10px;color:#64748b;">Années</div></div>
        </div>
        <div style="font-size:10.5px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:3px;">Projets associés</div>
        <div style="margin-bottom:8px;">{projs}</div>
        <div style="font-size:10.5px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:3px;">Activités menées</div>
        <ul style="margin:0;padding:0;list-style:none;max-height:140px;overflow-y:auto;font-size:11px;color:#1e293b;">{acts}</ul>
      </div>
    </div>
    """


# ---------------------------------------------------------------------------
# TAB 2: WEBSIG MAP
# ---------------------------------------------------------------------------
if active_section == "map":
    col_ctrl, col_map = st.columns([1, 3.2])
    with col_ctrl:
        st.markdown(
            """
            <div class="gs-card">
              <div style="font-weight:800;font-size:14px;color:#064e3b;margin-bottom:6px;">🛰️ Couches SIG</div>
              <div style="font-size:11.5px;color:#475569;">Zones d'intervention et limites territoriales interactives.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        z26_feats = get_sig_geojson("zones_2026")["features"]
        z25_feats = get_sig_geojson("zones_2025")["features"]
        show_heat = st.checkbox("🔥 Carte de chaleur (densité)", value=True)
        heat_scope_label = st.selectbox(
            "Source densité :",
            ["Globale (2025 + 2026)", "2026 uniquement", "2025 uniquement"],
        )
        show_z26 = st.checkbox(f"🟢 Zones d'intervention 2026 ({len(z26_feats)})", value=True)
        show_z25 = st.checkbox(f"🟠 Zones d'intervention 2025 ({len(z25_feats)})", value=True)
        show_reg = st.checkbox("Limites régionales (optionnel)", value=False)
        show_dept = st.checkbox("Limites départementales (optionnel)", value=False)
        show_routes = st.checkbox("🛣️ Réseau routier Casamance", value=False)
        st.markdown("---")
        focus_zone = st.radio(
            "📍 Centrage rapide :",
            ["Région de Sédhiou", "Commune de Diendé", "Goudomp / Djibanar", "Sénégal complet"],
            index=0,
        )

        if can_edit:
            st.markdown("---")
            with st.expander("➕ Ajouter une zone d'intervention"):
                with st.form("add_zone_st_form"):
                    az_loc = st.text_input("Localité / Site *")
                    az_cacrv = st.text_input("Commune / CACRV")
                    az_dept = st.text_input("Département", value="SEDHIOU")
                    az_reg = st.text_input("Région", value="SEDHIOU")
                    az_lat = st.number_input("Latitude *", value=12.708000, format="%.6f")
                    az_lon = st.number_input("Longitude *", value=-15.556000, format="%.6f")
                    proj_opts = ["— Liaison automatique par nom —"] + [
                        f"{int(r['id'])} — [{r['year']}] {r['code']}" for r in proj_rows
                    ]
                    az_proj = st.selectbox("Projet associé (optionnel)", proj_opts)
                    az_act = st.text_input("Activité menée (optionnel)")
                    if st.form_submit_button("Enregistrer la zone", use_container_width=True):
                        if az_loc.strip():
                            cacrv_val = az_cacrv.strip() or az_loc.strip()
                            if detect_backend() == "postgres":
                                run_query(
                                    """
                                    INSERT INTO sig_zones_intervention_2026 (region, departement, cav, cacrv, localite, x_coord, y_coord, geom)
                                    VALUES (
                                        %s, %s, %s, %s, %s,
                                        ST_X(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32628)),
                                        ST_Y(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32628)),
                                        ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                                    )
                                    """,
                                    (az_reg.strip(), az_dept.strip(), cacrv_val, cacrv_val, az_loc.strip(), az_lon, az_lat, az_lon, az_lat, az_lon, az_lat),
                                    fetch=False,
                                    commit=True,
                                )
                            else:
                                run_query(
                                    "INSERT INTO sig_zones_2026 (region, departement, cav, cacrv, localite, lon, lat) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                                    (az_reg.strip(), az_dept.strip(), cacrv_val, cacrv_val, az_loc.strip(), az_lon, az_lat),
                                    fetch=False,
                                    commit=True,
                                )
                            if az_act.strip() and az_proj != "— Liaison automatique par nom —":
                                pid_sel = int(az_proj.split(" — ")[0])
                                run_query(
                                    "INSERT INTO activities (project_id, title, category, locality, commune) VALUES (%s, %s, %s, %s, %s)",
                                    (pid_sel, az_act.strip(), "Reboisement Mangrove", az_loc.strip(), cacrv_val),
                                    fetch=False,
                                    commit=True,
                                )
                            if detect_backend() == "postgres":
                                sync_zone_activities_pg()
                            log_audit_st("AJOUT", "Zone SIG", None, az_loc.strip(), f"Commune : {cacrv_val} | {az_lat:.4f}, {az_lon:.4f}" + (f" | Act : {az_act.strip()}" if az_act.strip() else ""))
                            st.cache_data.clear()
                            st.success(f"Zone '{az_loc.strip()}' ajoutée !")
                            st.rerun()

    with col_map:
        centers = {
            "Région de Sédhiou": ([12.82, -15.55], 8),
            "Commune de Diendé": ([12.75, -15.55], 12),
            "Goudomp / Djibanar": ([12.56, -15.84], 11),
            "Sénégal complet": ([14.4, -14.5], 7),
        }
        center, zoom = centers[focus_zone]

        m = folium.Map(location=center, zoom_start=zoom, tiles="OpenStreetMap")
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri World Imagery",
            name="Satellite (Esri)",
        ).add_to(m)

        if show_reg:
            folium.GeoJson(
                get_sig_geojson("limites_regionales"),
                name="Limites régionales",
                style_function=lambda _: {"color": "#064e3b", "weight": 2, "fillOpacity": 0.03},
                tooltip=folium.GeoJsonTooltip(fields=["reg"], aliases=["Région :"]),
            ).add_to(m)

        if show_dept:
            folium.GeoJson(
                get_sig_geojson("limites_departementales"),
                name="Limites départementales",
                style_function=lambda _: {"color": "#64748b", "weight": 1, "dashArray": "4 4", "fillOpacity": 0},
                tooltip=folium.GeoJsonTooltip(fields=["dept", "reg"], aliases=["Département :", "Région :"]),
            ).add_to(m)

        if show_routes:
            folium.GeoJson(
                get_sig_geojson("routes"),
                name="Routes Casamance",
                style_function=lambda f: {
                    "color": "#ea580c" if f["properties"].get("revet") == "Bitume" else "#94a3b8",
                    "weight": 2.2 if f["properties"].get("revet") == "Bitume" else 1.2,
                },
            ).add_to(m)

        if show_z25:
            for feat in z25_feats:
                lon, lat = feat["geometry"]["coordinates"]
                p = feat["properties"]
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=7,
                    color="#ffffff",
                    weight=2,
                    fill=True,
                    fill_color="#f59e0b",
                    fill_opacity=0.92,
                    tooltip=f"🟠 2025 : {p.get('ccrca')} ({p.get('nb_activites', 0)} act.)",
                    popup=folium.Popup(build_site_popup_html(p, "zones_2025"), max_width=360),
                ).add_to(m)

        if show_z26:
            for feat in z26_feats:
                lon, lat = feat["geometry"]["coordinates"]
                p = feat["properties"]
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=7,
                    color="#ffffff",
                    weight=2,
                    fill=True,
                    fill_color="#059669",
                    fill_opacity=0.96,
                    tooltip=f"📍 {p.get('localite')} ({p.get('nb_activites', 0)} act.)",
                    popup=folium.Popup(build_site_popup_html(p, "zones_2026"), max_width=360),
                ).add_to(m)

        if show_heat:
            scope_map = {
                "Globale (2025 + 2026)": "all",
                "2026 uniquement": "2026",
                "2025 uniquement": "2025",
            }
            hdata = compute_heatmap_points(z25_feats, z26_feats, proj_rows, scope=scope_map[heat_scope_label])
            if hdata["points"]:
                HeatMap(
                    hdata["points"],
                    name="Carte de chaleur (densité)",
                    radius=34,
                    blur=22,
                    min_opacity=0.42,
                    max_zoom=11,
                    gradient={"0.2": "#10b981", "0.45": "#facc15", "0.72": "#f97316", "1.0": "#dc2626"},
                ).add_to(m)

        folium.LayerControl().add_to(m)
        st_folium(m, width=None, height=580, returned_objects=[])

    st.markdown("---")
    st.subheader("📋 Table attributaire des points SIG (Localités ↔ Projets & Activités)")
    attr_choice = st.selectbox(
        "Couche à inspecter :",
        [f"Zones d'intervention 2026 ({len(z26_feats)} points)", f"Zones d'intervention 2025 ({len(z25_feats)} points)"],
    )
    is_25_attr = "2025" in attr_choice
    active_feats = z25_feats if is_25_attr else z26_feats
    active_key = "zones_2025" if is_25_attr else "zones_2026"
    attr_rows = []
    for f in active_feats:
        p = f["properties"]
        attr_rows.append(
            {
                "Localité / Zone": p.get("ccrca") if is_25_attr else p.get("localite"),
                "Commune / CAV": p.get("cav") if is_25_attr else p.get("cacrv"),
                "Département": p.get("dept") if is_25_attr else p.get("departement"),
                "Années": p.get("annees_intervention"),
                "Nb Projets": p.get("nb_projets"),
                "Nb Activités": p.get("nb_activites"),
                "Projets associés": p.get("projets_associes"),
                "Activités menées": p.get("activites_menees"),
            }
        )
    st.dataframe(pd.DataFrame(attr_rows), use_container_width=True, hide_index=True)

    if active_feats:
        loc_names = [f["properties"].get("ccrca") if is_25_attr else f["properties"].get("localite") for f in active_feats]
        sel_loc = st.selectbox("🔍 Inspecter la fiche Popup complète d'une localité :", loc_names)
        sel_props = next(
            f["properties"] for f in active_feats
            if (f["properties"].get("ccrca") if is_25_attr else f["properties"].get("localite")) == sel_loc
        )
        st.markdown(build_site_popup_html(sel_props, active_key), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# TAB 3: PROJECTS & ACTIVITIES
# ---------------------------------------------------------------------------
if active_section == "projects":
    if is_admin:
        st.success("🔑 **Mode Administrateur SIG actif** : accès complet (projets, zones SIG, gestion des comptes, audit et suppressions).")
    elif can_edit:
        st.info("✏️ **Mode Responsable projet actif** : vous pouvez ajouter et modifier des projets, activités et zones d'intervention (la suppression est réservée à l'Admin SIG).")
    else:
        st.warning("👁️ **Mode Lecture seule** : consultation du tableau de bord, de la carte WebSIG et exports autorisés (modifications réservées au Responsable projet et à l'Admin SIG).")
    f1, f2 = st.columns([2.5, 1])
    search_q = f1.text_input("🔎 Rechercher un projet, code, commune ou partenaire")
    status_f = f2.selectbox("Filtrer par statut", ["Tous", "En cours", "Clôturé", "Planifié"])

    df_p = df_proj_view.copy()
    if status_f != "Tous" and not df_p.empty:
        df_p = df_p[df_p["status"] == status_f]
    if search_q.strip() and not df_p.empty:
        q = search_q.strip().lower()
        mask = (
            df_p["title"].fillna("").str.lower().str.contains(q)
            | df_p["code"].fillna("").str.lower().str.contains(q)
            | df_p["zones_text"].fillna("").str.lower().str.contains(q)
            | df_p["partners_financial"].fillna("").str.lower().str.contains(q)
        )
        df_p = df_p[mask]

    st.dataframe(
        df_p[["year", "code", "title", "status", "zones_text", "budget_planned_fcfa", "execution_rate_pct", "mangroves_ha", "partners_financial"]],
        use_container_width=True,
        hide_index=True,
    )

    if not df_p.empty:
        st.markdown("---")
        sel_label = st.selectbox(
            "📄 Fiche détaillée du projet :",
            df_p.apply(lambda r: f"[{r['year']}] {r['code']} — {r['title']}", axis=1).tolist(),
        )
        sel_code = sel_label.split("] ")[1].split(" — ")[0]
        proj = df_p[df_p["code"] == sel_code].iloc[0]
        pid = int(proj["id"])
        badge_cls = "gs-badge-open" if proj["status"] == "En cours" else ("gs-badge-closed" if proj["status"] == "Clôturé" else "gs-badge-plan")

        st.markdown(
            f"""
            <div class="gs-card">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
                <div>
                  <span style="font-size:11px;font-weight:700;color:#047857;text-transform:uppercase;">{proj['code']} • {proj['year']} • {proj['phase_or_program'] or ''}</span>
                  <h3 style="margin:4px 0;font-size:1.15rem;font-weight:800;color:#0f172a;">{proj['title']}</h3>
                  <div style="font-size:12.5px;color:#475569;">📍 <b>Zones :</b> {proj['zones_text'] or proj['region_scope']}</div>
                </div>
                <span class="gs-badge {badge_cls}">{proj['status']}</span>
              </div>
              <div style="margin-top:12px;font-size:13px;color:#334155;">{proj['description'] or ''}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Budget prévu", fmt_fcfa(proj["budget_planned_fcfa"]))
        m2.metric("Budget décaissé", fmt_fcfa(proj["budget_disbursed_fcfa"]))
        m3.metric("Mangroves", f"{proj['mangroves_ha'] or 0} ha", f"{fmt_int(proj['propagules_count'])} propagules")
        m4.metric("Bénéficiaires fiche", fmt_int(proj["beneficiaries_total"]) if pd.notna(proj["beneficiaries_total"]) else "Consolidé annuel")

        exec_val = float(proj["execution_rate_pct"] or 0)
        st.progress(min(max(int(exec_val), 0), 100), text=f"Taux d'exécution budgétaire / physique : {exec_val:.1f}%")
        if proj["budget_note"]:
            st.caption(f"ℹ️ {proj['budget_note']}")

        sub_act = df_act[df_act["project_id"] == pid] if not df_act.empty else pd.DataFrame()
        sub_pt = df_part[df_part["project_id"] == pid] if not df_part.empty else pd.DataFrame()

        c_a, c_p = st.columns([2, 1])
        with c_a:
            st.markdown(f"**Activités menées ({len(sub_act)})**")
            if not sub_act.empty:
                st.dataframe(sub_act[["title", "category", "locality", "achieved_value", "unit", "participants_count"]], use_container_width=True, hide_index=True)
        with c_p:
            st.markdown(f"**Partenaires associés ({len(sub_pt)})**")
            if not sub_pt.empty:
                st.dataframe(sub_pt[["partner_name", "partner_type", "contribution_fcfa"]], use_container_width=True, hide_index=True)

        sub_links = df_links[df_links["project_id"] == pid] if not df_links.empty else pd.DataFrame()
        st.markdown(f"**🌐 Liens des activités partagées ({len(sub_links)})**")
        if not sub_links.empty:
            for _, lnk in sub_links.iterrows():
                st.markdown(f"- **{lnk['platform']}** — {lnk['activity_label']} : [{lnk['url']}]({lnk['url']})")
        else:
            st.caption("Aucun lien Facebook / LinkedIn / YouTube renseigné pour ce projet.")

        if can_edit:
            with st.expander("🔗 Ajouter un lien Facebook / LinkedIn / YouTube à ce projet"):
                with st.form(f"add_lnk_{pid}"):
                    lc1, lc2 = st.columns([1, 2])
                    l_plat = lc1.selectbox("Plateforme", ["Facebook", "LinkedIn", "X (Twitter)", "YouTube", "Site Web / Presse"])
                    l_lbl = lc2.text_input("Intitulé de l'activité publiée *")
                    l_url = st.text_input("Lien URL (https://...) *")
                    if st.form_submit_button("Enregistrer le lien"):
                        if l_lbl.strip() and l_url.strip().startswith(("http://", "https://")):
                            run_query(
                                "INSERT INTO project_links (project_id, platform, activity_label, url, notes) VALUES (%s, %s, %s, %s, %s)",
                                (pid, l_plat, l_lbl.strip(), l_url.strip(), "Saisie plateforme"),
                                fetch=False,
                                commit=True,
                            )
                            log_audit_st("AJOUT", "Lien réseau social", None, f"{l_plat} — {l_lbl.strip()}", l_url.strip())
                            st.success("Lien ajouté !")
                            st.rerun()
                        else:
                            st.error("Renseignez un intitulé et une URL valide commençant par http:// ou https://.")

        if can_edit:
            with st.expander("➕ Ajouter une activité à ce projet"):
                with st.form(f"add_act_{pid}"):
                    a_title = st.text_input("Intitulé de l'activité")
                    ac1, ac2, ac3 = st.columns(3)
                    a_cat = ac1.selectbox("Catégorie", ["Reboisement Mangrove", "Reboisement Terrestre", "Sensibilisation / VADI", "Formation / Plaidoyer", "Éco-cuisson / Équipements", "Suivi / SIG"])
                    a_loc = ac2.text_input("Localité / Commune")
                    a_part = ac3.number_input("Participants", min_value=0, step=1)
                    if st.form_submit_button("Enregistrer l'activité"):
                        if a_title.strip():
                            run_query(
                                "INSERT INTO activities (project_id, title, category, locality, participants_count) VALUES (%s, %s, %s, %s, %s)",
                                (pid, a_title.strip(), a_cat, a_loc.strip(), int(a_part) if a_part else None),
                                fetch=False,
                                commit=True,
                            )
                            if detect_backend() == "postgres":
                                sync_zone_activities_pg()
                            log_audit_st("AJOUT", "Activité", None, a_title.strip(), f"Projet #{pid} | Localité : {a_loc.strip() or '—'}")
                            st.cache_data.clear()
                            st.success("Activité ajoutée !")
                            st.rerun()

            with st.expander("✏️ Modifier ce projet (statut / budget / zones)"):
                with st.form(f"edit_proj_{pid}"):
                    ep1, ep2 = st.columns(2)
                    st_opts = ["En cours", "Clôturé", "Planifié"]
                    ep_status = ep1.selectbox("Statut", st_opts, index=st_opts.index(proj["status"]) if proj["status"] in st_opts else 0)
                    ep_bud = ep2.number_input("Budget prévu (FCFA)", value=float(proj["budget_planned_fcfa"] or 0), step=10000.0)
                    ep_zones = st.text_input("Zones d'intervention", value=proj["zones_text"] or "")
                    if st.form_submit_button("Enregistrer les modifications"):
                        run_query(
                            "UPDATE projects SET status = %s, budget_planned_fcfa = %s, zones_text = %s WHERE id = %s",
                            (ep_status, ep_bud or None, ep_zones.strip(), pid),
                            fetch=False,
                            commit=True,
                        )
                        if detect_backend() == "postgres":
                            sync_zone_activities_pg()
                        log_audit_st("MODIFICATION", "Projet", pid, f"[{proj['year']}] {proj['code']}", f"Statut : {ep_status} | Budget : {ep_bud}")
                        st.cache_data.clear()
                        st.success("Projet mis à jour !")
                        st.rerun()

    if can_edit:
        with st.expander("➕ Créer un nouveau projet"):
            with st.form("new_proj_form"):
                np1, np2, np3 = st.columns(3)
                np_code = np1.text_input("Code projet *")
                np_year = np2.number_input("Année *", min_value=2020, max_value=2035, value=2026)
                np_status = np3.selectbox("Statut", ["En cours", "Clôturé", "Planifié"])
                np_title = st.text_input("Intitulé du projet *")
                np_zones = st.text_input("Zones d'intervention")
                npb1, npb2, npb3 = st.columns(3)
                np_bud = npb1.number_input("Budget prévu (FCFA)", min_value=0.0, step=10000.0)
                np_ben = npb2.number_input("Bénéficiaires directs", min_value=0, step=10)
                np_ha = npb3.number_input("Mangroves (ha)", min_value=0.0, step=0.5)
                np_part = st.text_input("Partenaires financiers / techniques")
                if st.form_submit_button("Créer le projet"):
                    if np_code.strip() and np_title.strip():
                        run_query(
                            """
                            INSERT INTO projects (code, title, year, status, zones_text, budget_planned_fcfa, beneficiaries_total, mangroves_ha, partners_financial, source_report)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            (np_code.strip(), np_title.strip(), int(np_year), np_status, np_zones.strip(), np_bud or None, int(np_ben) or None, np_ha, np_part.strip(), "Saisie Streamlit"),
                            fetch=False,
                            commit=True,
                        )
                        if detect_backend() == "postgres":
                            sync_zone_activities_pg()
                        log_audit_st("AJOUT", "Projet", None, f"[{int(np_year)}] {np_code.strip()} — {np_title.strip()}", f"Zones : {np_zones.strip() or '—'}")
                        st.cache_data.clear()
                        st.success("Projet créé !")
                        st.rerun()

# ---------------------------------------------------------------------------
# TAB 4: PARTNERS
# ---------------------------------------------------------------------------
if active_section == "partners":
    if not df_part.empty:
        ptype = st.selectbox("Filtrer par type de partenaire :", ["Tous", "Financier", "Technique", "Institutionnel", "OCB / Local"])
        df_pt = df_part if ptype == "Tous" else df_part[df_part["partner_type"] == ptype]
        grouped = (
            df_pt.groupby(["partner_name", "partner_type"], as_index=False)
            .agg(
                projets=("project_id", "nunique"),
                contribution_fcfa=("contribution_fcfa", "sum"),
                liste_projets=("project_title", lambda s: " | ".join(sorted(set(s)))),
            )
            .sort_values(["contribution_fcfa", "projets"], ascending=False)
        )
        st.dataframe(grouped, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# TAB 5: EXPORTS
# ---------------------------------------------------------------------------
if active_section == "exports":
    st.markdown(
        """
        <div class="gs-card">
          <h3 style="margin:0 0 4px 0;color:#064e3b;">📤 Centre d'exportation des données</h3>
          <p style="margin:0;font-size:13px;color:#475569;">Téléchargez les bilans annuels, fiches projets, activités et annuaire des partenaires filtrés selon la période active.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    ec1, ec2 = st.columns(2)
    xlsx_data = build_excel_bytes(df_ann, df_proj_view, df_act, df_part)
    ec1.download_button(
        "⬇ Télécharger le classeur Excel complet (.xlsx)",
        data=xlsx_data,
        file_name=f"green_sedhiou_{year_filter}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
    csv_bytes = ("\ufeff" + df_proj_view.to_csv(index=False, sep=";")).encode("utf-8")
    ec2.download_button(
        "⬇ Télécharger la table Projets (.csv UTF-8)",
        data=csv_bytes,
        file_name=f"green_sedhiou_projets_{year_filter}.csv",
        mime="text/csv",
        use_container_width=True,
    )

# ---------------------------------------------------------------------------
# TAB 6: AUDIT SIG (ADMIN ONLY)
# ---------------------------------------------------------------------------
if is_admin and active_section == "audit":
    with st.container():
        st.markdown(
            """
            <div class="gs-card">
              <h3 style="margin:0 0 4px 0;color:#064e3b;">🕵️ Journal d'audit SIG &amp; Équipe projet</h3>
              <p style="margin:0;font-size:13px;color:#475569;">Suivez toutes les actions de l'équipe (ajouts, modifications) et les suppressions réservées à l'Admin SIG.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        audit_rows = run_query("SELECT created_at, username, full_name, user_role, action, entity_type, entity_label, details FROM audit_logs ORDER BY id DESC LIMIT 200")
        df_aud = pd.DataFrame(audit_rows)

        ac1, ac2, ac3, ac4 = st.columns(4)
        ac1.metric("Total actions", len(df_aud))
        ac2.metric("Ajouts", int((df_aud["action"] == "AJOUT").sum()) if not df_aud.empty else 0)
        ac3.metric("Modifications", int((df_aud["action"] == "MODIFICATION").sum()) if not df_aud.empty else 0)
        ac4.metric("Suppressions", int((df_aud["action"] == "SUPPRESSION").sum()) if not df_aud.empty else 0)

        af1, af2, af3 = st.columns([1, 2, 0.8])
        audit_act_f = af1.selectbox("Filtrer par action :", ["Toutes", "AJOUT", "MODIFICATION", "SUPPRESSION"])
        audit_txt_f = af2.text_input("Filtrer par utilisateur ou élément...")
        if af3.button("↻ Actualiser", use_container_width=True):
            st.rerun()

        if not df_aud.empty:
            if audit_act_f != "Toutes":
                df_aud = df_aud[df_aud["action"] == audit_act_f]
            if audit_txt_f.strip():
                aq = audit_txt_f.strip().lower()
                df_aud = df_aud[
                    df_aud["username"].fillna("").str.lower().str.contains(aq)
                    | df_aud["full_name"].fillna("").str.lower().str.contains(aq)
                    | df_aud["entity_label"].fillna("").str.lower().str.contains(aq)
                    | df_aud["details"].fillna("").str.lower().str.contains(aq)
                ]
            st.dataframe(df_aud, use_container_width=True, hide_index=True)
        else:
            st.info("Aucune action enregistrée pour le moment.")

# ---------------------------------------------------------------------------
# TAB 7: ADMINISTRATION (ADMIN ONLY)
# ---------------------------------------------------------------------------
if is_admin and active_section == "admin":
    with st.container():
        st.markdown(
            """
            <div class="gs-card">
              <h3 style="margin:0 0 4px 0;color:#064e3b;">⚙️ Espace Administration SIG (Réservé à l'Admin)</h3>
              <p style="margin:0;font-size:13px;color:#475569;">Gérez les comptes utilisateurs, les rôles et effectuez les suppressions autorisées.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        users_list = run_query("SELECT id, username, full_name, role, organization, is_active, password_plain FROM users ORDER BY id ASC")
        st.subheader(f"Utilisateurs enregistrés ({len(users_list)})")
        show_pwds = st.checkbox("👁️ Afficher les mots de passe des accès", value=False)
        df_u = pd.DataFrame(users_list)
        if not df_u.empty:
            df_u["role_libelle"] = df_u["role"].map(lambda r: ROLE_META.get(r, (r, r))[1])
            df_u["mot_de_passe"] = df_u["password_plain"].apply(
                lambda p: (p if show_pwds else "••••••••") if p else "À réinitialiser"
            )
            df_u = df_u.drop(columns=["password_plain"], errors="ignore")
        st.dataframe(df_u, use_container_width=True, hide_index=True)

        with st.expander("➕ Accorder un nouvel accès (créer un utilisateur)", expanded=True):
            with st.form("admin_create_user"):
                uc1, uc2, uc3 = st.columns(3)
                nu_user = uc1.text_input("Identifiant *")
                nu_name = uc2.text_input("Nom complet *")
                nu_pwd = uc3.text_input("Mot de passe *", type="password")
                uc4, uc5 = st.columns(2)
                nu_role = uc4.selectbox(
                    "Rôle & Niveau d'accès *",
                    ASSIGNABLE_ROLES,
                    format_func=lambda r: ROLE_META[r][1],
                )
                nu_org = uc5.text_input("Organisation", value="Association Green Sédhiou")
                if st.form_submit_button("Créer cet accès"):
                    if nu_user.strip() and nu_name.strip() and nu_pwd:
                        existing = run_query("SELECT id FROM users WHERE username = %s", (nu_user.strip(),))
                        if existing:
                            st.error("Cet identifiant existe déjà.")
                        else:
                            run_query(
                                "INSERT INTO users (username, full_name, password_hash, password_plain, role, organization, is_active) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                                (nu_user.strip(), nu_name.strip(), generate_password_hash(nu_pwd), nu_pwd, nu_role, nu_org.strip() or "Association Green Sédhiou", 1 if backend_mode == "sqlite" else True),
                                fetch=False,
                                commit=True,
                            )
                            log_audit_st("AJOUT", "Utilisateur", None, f"{nu_user.strip()} ({nu_role})", nu_name.strip())
                            st.success(f"Accès créé pour `{nu_user.strip()}` : {ROLE_META[nu_role][1]}")
                            st.rerun()

        other_users = [usr for usr in users_list if usr["username"] != st.session_state.auth_user["username"]]
        if other_users:
            with st.expander("✏️ Modifier les accès d'un utilisateur existant", expanded=True):
                sel_u = st.selectbox(
                    "Choisir l'utilisateur à modifier :",
                    [f"{usr['id']} — {usr['username']} ({ROLE_META.get(usr['role'], (usr['role'], usr['role']))[1]}) [{'Actif' if usr.get('is_active', 1) else 'Désactivé'}]" for usr in other_users],
                )
                uid_sel = int(sel_u.split(" — ")[0])
                curr_obj = next(usr for usr in other_users if usr["id"] == uid_sel)
                role_choices = ASSIGNABLE_ROLES if curr_obj["role"] in ASSIGNABLE_ROLES else ASSIGNABLE_ROLES + [curr_obj["role"]]
                with st.form("admin_edit_user"):
                    ec1, ec2 = st.columns(2)
                    eu_name = ec1.text_input("Nom complet *", value=curr_obj.get("full_name") or "")
                    eu_org = ec2.text_input("Organisation", value=curr_obj.get("organization") or "Association Green Sédhiou")
                    ec3, ec4, ec5 = st.columns(3)
                    eu_role = ec3.selectbox(
                        "Nouveau rôle *",
                        role_choices,
                        index=role_choices.index(curr_obj["role"]),
                        format_func=lambda r: ROLE_META.get(r, (r, r))[1],
                    )
                    eu_active = ec4.selectbox("Statut du compte", ["Actif", "Désactivé"], index=0 if bool(curr_obj.get("is_active", 1)) else 1)
                    eu_pwd = ec5.text_input("Nouveau mot de passe (optionnel)", type="password", placeholder="Laisser vide")
                    if st.form_submit_button("💾 Enregistrer les modifications", type="primary"):
                        if not eu_name.strip():
                            st.error("Le nom complet est obligatoire.")
                        else:
                            active_val = (1 if eu_active == "Actif" else 0) if backend_mode == "sqlite" else (eu_active == "Actif")
                            if eu_pwd.strip():
                                run_query(
                                    "UPDATE users SET full_name = %s, organization = %s, role = %s, is_active = %s, password_hash = %s, password_plain = %s WHERE id = %s",
                                    (eu_name.strip(), eu_org.strip() or "Association Green Sédhiou", eu_role, active_val, generate_password_hash(eu_pwd.strip()), eu_pwd.strip(), uid_sel),
                                    fetch=False,
                                    commit=True,
                                )
                            else:
                                run_query(
                                    "UPDATE users SET full_name = %s, organization = %s, role = %s, is_active = %s WHERE id = %s",
                                    (eu_name.strip(), eu_org.strip() or "Association Green Sédhiou", eu_role, active_val, uid_sel),
                                    fetch=False,
                                    commit=True,
                                )
                            pwd_note = " | Mot de passe modifié" if eu_pwd.strip() else ""
                            log_audit_st(
                                "MODIFICATION",
                                "Utilisateur",
                                uid_sel,
                                curr_obj["username"],
                                f"Rôle : {eu_role} | Statut : {eu_active}{pwd_note}",
                            )
                            st.success(f"Accès mis à jour pour `{curr_obj['username']}` ({ROLE_META.get(eu_role, (eu_role, eu_role))[1]}).")
                            st.rerun()

            with st.expander("🗑️ Supprimer définitivement un accès utilisateur", expanded=False):
                del_u_lbl = st.selectbox(
                    "Choisir l'accès à supprimer :",
                    [f"{usr['id']} — {usr['username']} ({ROLE_META.get(usr['role'], (usr['role'], usr['role']))[1]})" for usr in other_users],
                    key="del_user_sel",
                )
                uid_del = int(del_u_lbl.split(" — ")[0])
                del_u_obj = next(usr for usr in other_users if usr["id"] == uid_del)
                if st.button(f"🗑️ Supprimer l'accès « {del_u_obj['username']} »", key="btn_del_user", type="secondary"):
                    run_query("DELETE FROM users WHERE id = %s", (uid_del,), fetch=False, commit=True)
                    log_audit_st(
                        "SUPPRESSION",
                        "Utilisateur",
                        uid_del,
                        f"{del_u_obj['username']} ({del_u_obj['role']})",
                        del_u_obj.get("full_name"),
                    )
                    st.success(f"Accès `{del_u_obj['username']}` supprimé.")
                    st.rerun()

        if not df_proj.empty:
            st.divider()
            st.subheader("🗑️ Supprimer un projet (Admin uniquement)")
            del_choice = st.selectbox(
                "Sélectionner le projet à supprimer :",
                df_proj.apply(lambda r: f"{int(r['id'])} — [{r['year']}] {r['code']} ({r['title']})", axis=1).tolist(),
            )
            if st.button("Supprimer définitivement ce projet", type="secondary"):
                del_id = int(del_choice.split(" — ")[0])
                del_lbl = del_choice.split(" — ", 1)[1]
                run_query("DELETE FROM projects WHERE id = %s", (del_id,), fetch=False, commit=True)
                if detect_backend() == "postgres":
                    sync_zone_activities_pg()
                log_audit_st("SUPPRESSION", "Projet", del_id, del_lbl)
                st.cache_data.clear()
                st.success("Projet supprimé.")
                st.rerun()
