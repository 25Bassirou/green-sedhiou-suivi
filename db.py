from contextlib import contextmanager
import psycopg2
from psycopg2.extras import RealDictCursor
from config import Config


def get_connection():
    return psycopg2.connect(Config.DATABASE_URL)


@contextmanager
def db_cursor(dict_cursor: bool = True, commit: bool = False):
    conn = get_connection()
    try:
        cur_factory = RealDictCursor if dict_cursor else None
        with conn.cursor(cursor_factory=cur_factory) as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) UNIQUE NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    password_hash TEXT NOT NULL,
    password_plain TEXT,
    role VARCHAR(30) NOT NULL CHECK (role IN ('admin', 'coordinateur', 'raf', 'resp_programme', 'resp_projet', 'equipe', 'partenaire')),
    organization VARCHAR(150) DEFAULT 'Association Green Sédhiou',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    id SERIAL PRIMARY KEY,
    code VARCHAR(60) UNIQUE NOT NULL,
    title VARCHAR(255) NOT NULL,
    year INTEGER NOT NULL,
    phase_or_program VARCHAR(150),
    status VARCHAR(40) NOT NULL DEFAULT 'Clôturé' CHECK (status IN ('Planifié', 'En cours', 'Clôturé')),
    start_date VARCHAR(40),
    end_date VARCHAR(40),
    duration_months NUMERIC(5, 1),
    region_scope VARCHAR(255),
    zones_text TEXT,
    description TEXT,
    budget_planned_fcfa NUMERIC(14, 2),
    budget_disbursed_fcfa NUMERIC(14, 2),
    budget_eur NUMERIC(12, 2),
    own_contribution_fcfa NUMERIC(14, 2) DEFAULT 0,
    execution_rate_pct NUMERIC(6, 2),
    budget_note TEXT,
    beneficiaries_total INTEGER,
    women_count INTEGER,
    men_count INTEGER,
    youth_count INTEGER,
    women_pct NUMERIC(5, 2),
    youth_pct NUMERIC(5, 2),
    mangroves_ha NUMERIC(10, 2) DEFAULT 0,
    propagules_count INTEGER DEFAULT 0,
    plants_count INTEGER DEFAULT 0,
    improved_stoves_count INTEGER DEFAULT 0,
    eco_bins_count INTEGER DEFAULT 0,
    partners_financial TEXT,
    partners_technical TEXT,
    partners_local TEXT,
    source_report VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS activities (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    category VARCHAR(80) NOT NULL,
    activity_date VARCHAR(80),
    locality VARCHAR(150),
    commune VARCHAR(120),
    target_value NUMERIC(12, 2),
    achieved_value NUMERIC(12, 2),
    unit VARCHAR(60),
    participants_count INTEGER,
    women_count INTEGER,
    men_count INTEGER,
    youth_count INTEGER,
    execution_pct NUMERIC(6, 2),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS project_partners (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    partner_name VARCHAR(180) NOT NULL,
    partner_type VARCHAR(60) NOT NULL CHECK (partner_type IN ('Financier', 'Technique', 'Institutionnel', 'OCB / Local')),
    contribution_fcfa NUMERIC(14, 2),
    notes TEXT
);

CREATE TABLE IF NOT EXISTS project_links (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    platform VARCHAR(40) NOT NULL DEFAULT 'Facebook',
    activity_label VARCHAR(255) NOT NULL,
    url TEXT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS annual_summaries (
    year INTEGER PRIMARY KEY,
    report_title VARCHAR(255) NOT NULL,
    zones_count_label VARCHAR(120),
    beneficiaries_official INTEGER,
    women_pct NUMERIC(5, 2),
    youth_pct NUMERIC(5, 2),
    budget_official_fcfa NUMERIC(14, 2),
    budget_official_eur NUMERIC(12, 2),
    mangroves_ha_official NUMERIC(10, 2),
    propagules_official INTEGER,
    partners_count_label VARCHAR(120),
    notes TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) NOT NULL,
    full_name VARCHAR(150),
    user_role VARCHAR(30),
    action VARCHAR(40) NOT NULL,
    entity_type VARCHAR(60) NOT NULL,
    entity_id INTEGER,
    entity_label VARCHAR(255),
    details TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sig_limites_regionales (
    id SERIAL PRIMARY KEY,
    reg VARCHAR(120),
    cod_reg VARCHAR(20),
    nom_reg VARCHAR(120),
    sup_reg NUMERIC(14, 4),
    geom GEOMETRY(MultiPolygon, 4326)
);

CREATE TABLE IF NOT EXISTS sig_limites_departementales (
    id SERIAL PRIMARY KEY,
    reg VARCHAR(120),
    dept VARCHAR(120),
    cod_reg VARCHAR(20),
    cod_dept VARCHAR(20),
    sup_dept NUMERIC(14, 4),
    geom GEOMETRY(MultiPolygon, 4326)
);

CREATE TABLE IF NOT EXISTS sig_routes (
    id SERIAL PRIMARY KEY,
    pays VARCHAR(80),
    nom VARCHAR(120),
    class_dtgc VARCHAR(100),
    revet VARCHAR(80),
    importance VARCHAR(100),
    source VARCHAR(80),
    geom GEOMETRY(MultiLineString, 4326)
);

CREATE TABLE IF NOT EXISTS sig_chef_lieux_region (
    id SERIAL PRIMARY KEY,
    reg VARCHAR(120),
    cod_reg VARCHAR(20),
    orig_fid INTEGER,
    geom GEOMETRY(Point, 4326)
);

CREATE TABLE IF NOT EXISTS sig_chef_lieux_dept (
    id SERIAL PRIMARY KEY,
    reg VARCHAR(120),
    cod_reg VARCHAR(20),
    orig_fid INTEGER,
    geom GEOMETRY(Point, 4326)
);

CREATE TABLE IF NOT EXISTS sig_zones_intervention_2025 (
    id SERIAL PRIMARY KEY,
    reg VARCHAR(120),
    dept VARCHAR(120),
    cav VARCHAR(120),
    ccrca VARCHAR(120),
    cod_reg VARCHAR(20),
    cod_dept VARCHAR(20),
    nb_projets INTEGER DEFAULT 0,
    nb_activites INTEGER DEFAULT 0,
    annees_intervention TEXT,
    projets_associes TEXT,
    activites_menees TEXT,
    geom GEOMETRY(Point, 4326)
);

CREATE TABLE IF NOT EXISTS sig_zones_intervention_2026 (
    id SERIAL PRIMARY KEY,
    region VARCHAR(120),
    departement VARCHAR(120),
    cav VARCHAR(120),
    cacrv VARCHAR(120),
    localite VARCHAR(150),
    x_coord DOUBLE PRECISION,
    y_coord DOUBLE PRECISION,
    nb_projets INTEGER DEFAULT 0,
    nb_activites INTEGER DEFAULT 0,
    annees_intervention TEXT,
    projets_associes TEXT,
    activites_menees TEXT,
    geom GEOMETRY(Point, 4326)
);

CREATE TABLE IF NOT EXISTS sig_zone_bouno (
    id SERIAL PRIMARY KEY,
    feature_id INTEGER,
    surface_ha NUMERIC(10, 2),
    geom GEOMETRY(MultiPolygon, 4326)
);

CREATE INDEX IF NOT EXISTS idx_sig_reg_geom ON sig_limites_regionales USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_sig_dept_geom ON sig_limites_departementales USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_sig_routes_geom ON sig_routes USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_sig_z2025_geom ON sig_zones_intervention_2025 USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_sig_z2026_geom ON sig_zones_intervention_2026 USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_sig_bouno_geom ON sig_zone_bouno USING GIST (geom);

ALTER TABLE sig_zones_intervention_2025 ADD COLUMN IF NOT EXISTS nb_projets INTEGER DEFAULT 0;
ALTER TABLE sig_zones_intervention_2025 ADD COLUMN IF NOT EXISTS nb_activites INTEGER DEFAULT 0;
ALTER TABLE sig_zones_intervention_2025 ADD COLUMN IF NOT EXISTS annees_intervention TEXT;
ALTER TABLE sig_zones_intervention_2025 ADD COLUMN IF NOT EXISTS projets_associes TEXT;
ALTER TABLE sig_zones_intervention_2025 ADD COLUMN IF NOT EXISTS activites_menees TEXT;

ALTER TABLE sig_zones_intervention_2026 ADD COLUMN IF NOT EXISTS nb_projets INTEGER DEFAULT 0;
ALTER TABLE sig_zones_intervention_2026 ADD COLUMN IF NOT EXISTS nb_activites INTEGER DEFAULT 0;
ALTER TABLE sig_zones_intervention_2026 ADD COLUMN IF NOT EXISTS annees_intervention TEXT;
ALTER TABLE sig_zones_intervention_2026 ADD COLUMN IF NOT EXISTS projets_associes TEXT;
ALTER TABLE sig_zones_intervention_2026 ADD COLUMN IF NOT EXISTS activites_menees TEXT;

ALTER TABLE users ADD COLUMN IF NOT EXISTS password_plain TEXT;
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check
    CHECK (role IN ('admin', 'coordinateur', 'raf', 'resp_programme', 'resp_projet', 'equipe', 'partenaire'));
"""


def init_schema():
    with db_cursor(dict_cursor=False, commit=True) as cur:
        cur.execute(SCHEMA_SQL)
