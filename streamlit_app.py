import io
import os
import sqlite3
import sys
from pathlib import Path

_APP_DIR = str(Path(__file__).resolve().parent)
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

import folium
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
from geo_utils import load_geojson_wgs84
from seed_projects import ANNUAL_SUMMARIES, PROJECTS_SEED, USERS_SEED

st.set_page_config(
    page_title="Green Sédhiou — Suivi des Projets & WebSIG",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

SQLITE_FALLBACK_PATH = Path(BASE_DIR) / "green_cloud.db"


def _get_db_url() -> str:
    try:
        if "DATABASE_URL" in st.secrets:
            u = st.secrets["DATABASE_URL"]
            return u.replace("postgres://", "postgresql://", 1) if u.startswith("postgres://") else u
    except Exception:
        pass
    return Config.DATABASE_URL


@st.cache_resource
def detect_backend() -> str:
    url = _get_db_url()
    try:
        conn = psycopg2.connect(url, connect_timeout=3)
        conn.close()
        return "postgres"
    except Exception:
        _init_sqlite_fallback()
        return "sqlite"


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
            role TEXT NOT NULL,
            organization TEXT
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
        """
    )
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        for u, fn, pwd, role, org in USERS_SEED:
            cur.execute(
                "INSERT INTO users (username, full_name, password_hash, role, organization) VALUES (?, ?, ?, ?, ?)",
                (u, fn, generate_password_hash(pwd), role, org),
            )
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


@st.cache_data(ttl=600)
def get_sig_geojson(layer_name: str):
    backend = detect_backend()
    if backend == "postgres":
        import json
        queries = {
            "limites_regionales": "SELECT id, reg, cod_reg, nom_reg, ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.004))::text AS g FROM sig_limites_regionales",
            "limites_departementales": "SELECT id, reg, dept, ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.003))::text AS g FROM sig_limites_departementales",
            "routes": """
                SELECT r.id, r.nom, r.class_dtgc, r.revet, ST_AsGeoJSON(ST_SimplifyPreserveTopology(r.geom, 0.002))::text AS g
                FROM sig_routes r
                WHERE EXISTS (
                    SELECT 1 FROM sig_limites_regionales reg
                    WHERE reg.reg IN ('Sédhiou', 'Ziguinchor', 'Kolda') AND ST_Intersects(r.geom, reg.geom)
                )
            """,
            "zones_2025": "SELECT id, reg, dept, cav, ccrca, ST_AsGeoJSON(geom)::text AS g FROM sig_zones_intervention_2025",
            "zones_2026": "SELECT id, region, departement, cav, cacrv, localite, ST_AsGeoJSON(geom)::text AS g FROM sig_zones_intervention_2026",
            "zone_bouno": "SELECT id, feature_id, surface_ha, ROUND((ST_Area(geom::geography)/10000.0)::numeric, 2) AS area_postgis_ha, ST_AsGeoJSON(geom)::text AS g FROM sig_zone_bouno",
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

    mapping = {
        "limites_regionales": "Limite_regionale.geojson",
        "limites_departementales": "Limite_departementale.geojson",
        "routes": "Routes.geojson",
        "zones_2025": "Zones_interventions_2025.geojson",
        "zones_2026": "Zones_interventions_2026.geojson",
        "zone_bouno": "Zone_Bouno.geojson",
    }
    return load_geojson_wgs84(mapping[layer_name])


def fmt_fcfa(v) -> str:
    if v is None or pd.isna(v):
        return "Non mentionné"
    return f"{int(round(float(v))):,} FCFA".replace(",", " ")


def build_excel_bytes(df_ann, df_proj, df_act, df_part) -> bytes:
    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        df_ann.to_excel(writer, sheet_name="Bilans Annuels", index=False)
        df_proj.to_excel(writer, sheet_name="Projets", index=False)
        df_act.to_excel(writer, sheet_name="Activités", index=False)
        df_part.to_excel(writer, sheet_name="Partenaires", index=False)
    return bio.getvalue()


# ---------------------------------------------------------------------------
# Session & Auth Sidebar
# ---------------------------------------------------------------------------
backend_mode = detect_backend()

if "auth_user" not in st.session_state:
    st.session_state.auth_user = {
        "username": "partenaire",
        "full_name": "Portail Partenaires (Lecture)",
        "role": "partenaire",
    }

with st.sidebar:
    st.markdown("### 🌿 Association Green Sédhiou")
    st.caption("Plateforme de Suivi des Projets & WebSIG (2022–2026)")

    if backend_mode == "postgres":
        st.success("Base active : PostgreSQL / PostGIS (`green`)", icon="🗄️")
    else:
        st.info("Mode Cloud autonome : SQLite + GeoJSON intégrés", icon="☁️")

    st.divider()
    u = st.session_state.auth_user
    st.markdown(f"**Profil actif :** `{u['role'].upper()}`  \n{u['full_name']}")

    with st.expander("🔐 Changer de compte / Connexion"):
        with st.form("login_form"):
            in_user = st.text_input("Identifiant", placeholder="admin / equipe / partenaire")
            in_pwd = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter", use_container_width=True):
                found = run_query(
                    "SELECT id, username, full_name, password_hash, role FROM users WHERE username = %s",
                    (in_user.strip(),),
                )
                if found and check_password_hash(found[0]["password_hash"], in_pwd):
                    st.session_state.auth_user = {
                        "username": found[0]["username"],
                        "full_name": found[0]["full_name"],
                        "role": found[0]["role"],
                    }
                    st.rerun()
                else:
                    st.error("Identifiant ou mot de passe incorrect.")
        st.caption("Démo : `admin / Green2026!` · `equipe / Equipe2026!` · `partenaire / Partenaire2026!`")

    st.divider()
    year_filter = st.selectbox(
        "📅 Filtrer par année",
        ["Toutes (2022–2026)", "2026", "2025", "2024", "2023", "2022"],
    )

can_edit = st.session_state.auth_user["role"] in ("admin", "equipe")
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

if year_filter != "Toutes (2022–2026)":
    yr = int(year_filter)
    df_proj_view = df_proj[df_proj["year"] == yr] if not df_proj.empty else df_proj
    df_ann_view = df_ann[df_ann["year"] == yr] if not df_ann.empty else df_ann
else:
    df_proj_view = df_proj
    df_ann_view = df_ann

st.title("🌿 Suivi des Projets & WebSIG — Association Green Sédhiou")

tab_dash, tab_map, tab_proj, tab_part, tab_exp = st.tabs(
    [
        "📊 Tableau de bord",
        "🗺️ Carte WebSIG",
        "📁 Projets & Activités",
        "🤝 Partenaires",
        "📤 Exports",
    ]
)

# ---------------------------------------------------------------------------
# TAB 1: DASHBOARD
# ---------------------------------------------------------------------------
with tab_dash:
    c1, c2, c3, c4, c5 = st.columns(5)
    total_proj = len(df_proj_view)
    off_benef = int(df_ann_view["beneficiaries_official"].fillna(0).sum()) if not df_ann_view.empty else 0
    sum_plan = float(df_proj_view["budget_planned_fcfa"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_disb = float(df_proj_view["budget_disbursed_fcfa"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_ha = float(df_proj_view["mangroves_ha"].fillna(0).sum()) if not df_proj_view.empty else 0
    sum_prop = int(df_proj_view["propagules_count"].fillna(0).sum()) if not df_proj_view.empty else 0

    c1.metric("Projets suivis", f"{total_proj}", f"{int((df_proj_view['status'] == 'En cours').sum()) if total_proj else 0} en cours")
    c2.metric("Bénéficiaires officiels", f"{off_benef:,}".replace(",", " "), "Bilans consolidés")
    c3.metric("Budget projets prévu", f"{int(round(sum_plan)):,}".replace(",", " ") + " F", f"Décaissé : {int(round(sum_disb)):,} F".replace(",", " "))
    c4.metric("Mangroves (fiches)", f"{sum_ha:.2f} ha", f"{sum_prop:,} propagules".replace(",", " "))
    c5.metric("Partenaires distincts", f"{df_part['partner_name'].nunique() if not df_part.empty else 0}", f"{len(df_act)} activités")

    col_g1, col_g2 = st.columns(2)
    with col_g1:
        by_y = df_proj.groupby("year", as_index=False)[["budget_planned_fcfa", "budget_disbursed_fcfa"]].sum()
        fig_b = px.bar(
            by_y,
            x="year",
            y=["budget_planned_fcfa", "budget_disbursed_fcfa"],
            barmode="group",
            title="Budgets projets par année (FCFA)",
            labels={"year": "Année", "value": "FCFA", "variable": "Indicateur"},
            color_discrete_sequence=["#047857", "#34d399"],
        )
        fig_b.update_layout(height=360, legend_title_text="")
        st.plotly_chart(fig_b, use_container_width=True)

    with col_g2:
        by_m = df_proj.groupby("year", as_index=False)[["mangroves_ha", "propagules_count"]].sum()
        fig_m = make_subplots(specs=[[{"secondary_y": True}]])
        fig_m.add_trace(go.Bar(x=by_m["year"], y=by_m["mangroves_ha"], name="Surface (ha)", marker_color="#0f766e"), secondary_y=False)
        fig_m.add_trace(go.Scatter(x=by_m["year"], y=by_m["propagules_count"], name="Propagules", line=dict(color="#f59e0b", width=3)), secondary_y=True)
        fig_m.update_layout(title="Restauration mangrove par année (fiches projets)", height=360)
        fig_m.update_yaxes(title_text="Hectares", secondary_y=False)
        fig_m.update_yaxes(title_text="Propagules", secondary_y=True)
        st.plotly_chart(fig_m, use_container_width=True)

    st.subheader("Bilans annuels officiels (synthèse des rapports 2022–2026)")
    st.dataframe(
        df_ann_view[["year", "zones_count_label", "beneficiaries_official", "budget_official_fcfa", "mangroves_ha_official", "propagules_official", "notes"]],
        use_container_width=True,
        hide_index=True,
    )

# ---------------------------------------------------------------------------
# TAB 2: WEBSIG MAP
# ---------------------------------------------------------------------------
with tab_map:
    col_ctrl, col_map = st.columns([1, 3])
    with col_ctrl:
        st.subheader("Couches vectorielles")
        show_z26 = st.checkbox("🟢 Zones intervention 2026 (17)", value=True)
        show_z25 = st.checkbox("🟠 Zones intervention 2025 (21)", value=True)
        show_bouno = st.checkbox("🟦 Zone Bouno (polygone)", value=True)
        show_dept = st.checkbox("Limites départementales", value=True)
        show_reg = st.checkbox("Limites régionales", value=True)
        show_routes = st.checkbox("🛣️ Routes Casamance", value=False)
        focus_zone = st.radio("Centrer la carte :", ["Région de Sédhiou", "Zone Bouno", "Sénégal complet"], index=0)

    with col_map:
        if focus_zone == "Zone Bouno":
            center, zoom = [12.593, -15.588], 15
        elif focus_zone == "Sénégal complet":
            center, zoom = [14.4, -14.5], 7
        else:
            center, zoom = [12.71, -15.55], 9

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
                    "weight": 2 if f["properties"].get("revet") == "Bitume" else 1,
                },
            ).add_to(m)

        if show_bouno:
            gj_b = get_sig_geojson("zone_bouno")
            folium.GeoJson(
                gj_b,
                name="Zone Bouno",
                style_function=lambda _: {"color": "#0f766e", "weight": 3, "fillColor": "#14b8a6", "fillOpacity": 0.45},
                popup=folium.GeoJsonPopup(fields=["surface_ha"], aliases=["Surface déclarée (ha) :"]),
            ).add_to(m)

        if show_z25:
            for feat in get_sig_geojson("zones_2025")["features"]:
                lon, lat = feat["geometry"]["coordinates"]
                p = feat["properties"]
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=6,
                    color="#78350f",
                    weight=1.5,
                    fill=True,
                    fill_color="#f59e0b",
                    fill_opacity=0.85,
                    popup=f"<b>Zone 2025 : {p.get('ccrca') or p.get('CCRCA')}</b><br>Dépt : {p.get('dept') or p.get('DEPT')} ({p.get('reg') or p.get('REG')})",
                ).add_to(m)

        if show_z26:
            for feat in get_sig_geojson("zones_2026")["features"]:
                lon, lat = feat["geometry"]["coordinates"]
                p = feat["properties"]
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=7,
                    color="#ffffff",
                    weight=2,
                    fill=True,
                    fill_color="#059669",
                    fill_opacity=0.92,
                    popup=f"<b>Site 2026 : {p.get('localite') or p.get('LOCALITE')}</b><br>Commune : {p.get('cacrv') or p.get('CACRV')}<br>Dépt : {p.get('departement') or p.get('DEPARTEMEN')}",
                ).add_to(m)

        folium.LayerControl().add_to(m)
        st_folium(m, width=None, height=560, returned_objects=[])

# ---------------------------------------------------------------------------
# TAB 3: PROJECTS & ACTIVITIES
# ---------------------------------------------------------------------------
with tab_proj:
    f1, f2 = st.columns([2, 1])
    search_q = f1.text_input("🔎 Rechercher (titre, code, commune, partenaire)")
    status_f = f2.selectbox("Statut", ["Tous", "En cours", "Clôturé", "Planifié"])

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
        st.divider()
        sel_label = st.selectbox(
            "📄 Consulter la fiche détaillée d'un projet :",
            df_p.apply(lambda r: f"[{r['year']}] {r['code']} — {r['title']}", axis=1).tolist(),
        )
        sel_code = sel_label.split("] ")[1].split(" — ")[0]
        proj = df_p[df_p["code"] == sel_code].iloc[0]
        pid = int(proj["id"])

        d1, d2 = st.columns(2)
        d1.markdown(f"**Zones d'intervention :** {proj['zones_text'] or proj['region_scope']}")
        d1.markdown(f"**Description :** {proj['description'] or '—'}")
        d2.markdown(f"**Budget prévu :** {fmt_fcfa(proj['budget_planned_fcfa'])} | **Décaissé :** {fmt_fcfa(proj['budget_disbursed_fcfa'])} ({proj['execution_rate_pct']}%)")
        d2.markdown(f"**Partenaires :** {proj['partners_financial'] or ''} | {proj['partners_technical'] or ''}")
        if proj["budget_note"]:
            st.caption(f"ℹ️ {proj['budget_note']}")

        sub_act = df_act[df_act["project_id"] == pid] if not df_act.empty else pd.DataFrame()
        st.markdown(f"**Activités enregistrées ({len(sub_act)})**")
        if not sub_act.empty:
            st.dataframe(
                sub_act[["title", "category", "activity_date", "locality", "achieved_value", "target_value", "unit", "participants_count"]],
                use_container_width=True,
                hide_index=True,
            )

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
                            st.success("Activité ajoutée !")
                            st.rerun()

    if can_edit:
        with st.expander("➕ Ajouter un nouveau projet"):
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
                        st.success("Projet créé !")
                        st.rerun()

# ---------------------------------------------------------------------------
# TAB 4: PARTNERS
# ---------------------------------------------------------------------------
with tab_part:
    if not df_part.empty:
        ptype = st.selectbox("Filtrer par type :", ["Tous", "Financier", "Technique", "Institutionnel", "OCB / Local"])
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
with tab_exp:
    st.subheader("Téléchargement des données consolidées")
    ec1, ec2 = st.columns(2)
    xlsx_data = build_excel_bytes(df_ann, df_proj_view, df_act, df_part)
    ec1.download_button(
        "⬇ Télécharger Excel complet (.xlsx)",
        data=xlsx_data,
        file_name=f"green_sedhiou_{year_filter}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
    csv_bytes = ("\ufeff" + df_proj_view.to_csv(index=False, sep=";")).encode("utf-8")
    ec2.download_button(
        "⬇ Télécharger Projets (.csv)",
        data=csv_bytes,
        file_name=f"green_sedhiou_projets_{year_filter}.csv",
        mime="text/csv",
        use_container_width=True,
    )
