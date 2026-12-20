import json
from pathlib import Path
from config import DATA_DIR
from db import db_cursor, init_schema
from geo_utils import compute_locality_links


def _load_geojson(filename: str):
    path = Path(DATA_DIR) / filename
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def import_all_vectors(force: bool = False) -> dict:
    init_schema()
    stats = {}

    with db_cursor(dict_cursor=False, commit=True) as cur:
        def should_skip(table: str) -> bool:
            if force:
                cur.execute(f"TRUNCATE TABLE {table} RESTART IDENTITY;")
                return False
            cur.execute(f"SELECT COUNT(*) FROM {table};")
            cnt = cur.fetchone()[0]
            if cnt > 0:
                stats[table] = f"déjà présent ({cnt})"
                return True
            return False

        # 1. Limites régionales
        if not should_skip("sig_limites_regionales"):
            data = _load_geojson("Limite_regionale.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_limites_regionales (reg, cod_reg, nom_reg, sup_reg, geom)
                    VALUES (%s, %s, %s, %s,
                        ST_Multi(ST_MakeValid(ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326)))
                    )
                    """,
                    (p.get("REG"), p.get("COD_REG"), p.get("Nom_REG"), p.get("Sup_REG"), geom_json),
                )
            stats["sig_limites_regionales"] = len(data.get("features", []))

        # 2. Limites départementales
        if not should_skip("sig_limites_departementales"):
            data = _load_geojson("Limite_departementale.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_limites_departementales (reg, dept, cod_reg, cod_dept, sup_dept, geom)
                    VALUES (%s, %s, %s, %s, %s,
                        ST_Multi(ST_MakeValid(ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326)))
                    )
                    """,
                    (p.get("REG"), p.get("DEPT"), p.get("COD_REG"), p.get("COD_DEPT"), p.get("SUP_DEPT"), geom_json),
                )
            stats["sig_limites_departementales"] = len(data.get("features", []))

        # 3. Routes
        if not should_skip("sig_routes"):
            data = _load_geojson("Routes.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_routes (pays, nom, class_dtgc, revet, importance, source, geom)
                    VALUES (%s, %s, %s, %s, %s, %s,
                        ST_Multi(ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326))
                    )
                    """,
                    (
                        p.get("Pays"),
                        p.get("Nom"),
                        p.get("CLASS_DTGC"),
                        p.get("REVET"),
                        p.get("Importance"),
                        p.get("Source"),
                        geom_json,
                    ),
                )
            stats["sig_routes"] = len(data.get("features", []))

        # 4. Chefs-lieux région
        if not should_skip("sig_chef_lieux_region"):
            data = _load_geojson("Chef_lieux_region.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_chef_lieux_region (reg, cod_reg, orig_fid, geom)
                    VALUES (%s, %s, %s, ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326))
                    """,
                    (p.get("REG"), p.get("COD_REG"), p.get("ORIG_FID"), geom_json),
                )
            stats["sig_chef_lieux_region"] = len(data.get("features", []))

        # 5. Chefs-lieux département
        if not should_skip("sig_chef_lieux_dept"):
            data = _load_geojson("Chef_lieux_dept.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_chef_lieux_dept (reg, cod_reg, orig_fid, geom)
                    VALUES (%s, %s, %s, ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326))
                    """,
                    (p.get("REG"), p.get("COD_REG"), p.get("ORIG_FID"), geom_json),
                )
            stats["sig_chef_lieux_dept"] = len(data.get("features", []))

        # 6. Zones d'intervention 2025
        if not should_skip("sig_zones_intervention_2025"):
            data = _load_geojson("Zones_interventions_2025.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_zones_intervention_2025 (reg, dept, cav, ccrca, cod_reg, cod_dept, geom)
                    VALUES (%s, %s, %s, %s, %s, %s, ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326))
                    """,
                    (p.get("REG"), p.get("DEPT"), p.get("CAV"), p.get("CCRCA"), p.get("COD_REG"), p.get("COD_DEPT"), geom_json),
                )
            stats["sig_zones_intervention_2025"] = len(data.get("features", []))

        # 7. Zones d'intervention 2026
        if not should_skip("sig_zones_intervention_2026"):
            data = _load_geojson("Zones_interventions_2026.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_zones_intervention_2026 (region, departement, cav, cacrv, localite, x_coord, y_coord, geom)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326))
                    """,
                    (
                        p.get("REGION"),
                        p.get("DEPARTEMEN"),
                        p.get("CAV"),
                        p.get("CACRV"),
                        p.get("LOCALITE"),
                        p.get("X_COORD"),
                        p.get("Y_COORD"),
                        geom_json,
                    ),
                )
            stats["sig_zones_intervention_2026"] = len(data.get("features", []))

        # 8. Zone Bouno (polygone 2.6 ha)
        if not should_skip("sig_zone_bouno"):
            data = _load_geojson("Zone_Bouno.geojson")
            for feat in data.get("features", []):
                p = feat.get("properties", {})
                geom_json = json.dumps(feat["geometry"])
                cur.execute(
                    """
                    INSERT INTO sig_zone_bouno (feature_id, surface_ha, geom)
                    VALUES (%s, %s, ST_Multi(ST_MakeValid(ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%s), 32628), 4326))))
                    """,
                    (p.get("id"), p.get("Surface_ha"), geom_json),
                )
            stats["sig_zone_bouno"] = len(data.get("features", []))

    return stats


def sync_zone_activities_pg() -> dict:
    """Synchronize attribute table columns (projets/activites) on PostGIS point tables."""
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("SELECT id, code, title, year, zones_text, description FROM projects ORDER BY year DESC, id ASC;")
        projects = cur.fetchall()
        cur.execute("SELECT id, project_id, title, category, locality, commune, notes FROM activities ORDER BY id ASC;")
        activities = cur.fetchall()

        cur.execute("SELECT id, ccrca FROM sig_zones_intervention_2025;")
        z25 = cur.fetchall()
        for row in z25:
            links = compute_locality_links([row["ccrca"]], projects, activities)
            cur.execute(
                """
                UPDATE sig_zones_intervention_2025
                SET nb_projets = %s,
                    nb_activites = %s,
                    annees_intervention = %s,
                    projets_associes = %s,
                    activites_menees = %s
                WHERE id = %s;
                """,
                (
                    links["nb_projets"],
                    links["nb_activites"],
                    links["annees_intervention"],
                    links["projets_associes"],
                    links["activites_menees"],
                    row["id"],
                ),
            )

        cur.execute("SELECT id, localite FROM sig_zones_intervention_2026;")
        z26 = cur.fetchall()
        for row in z26:
            links = compute_locality_links([row["localite"]], projects, activities)
            cur.execute(
                """
                UPDATE sig_zones_intervention_2026
                SET nb_projets = %s,
                    nb_activites = %s,
                    annees_intervention = %s,
                    projets_associes = %s,
                    activites_menees = %s
                WHERE id = %s;
                """,
                (
                    links["nb_projets"],
                    links["nb_activites"],
                    links["annees_intervention"],
                    links["projets_associes"],
                    links["activites_menees"],
                    row["id"],
                ),
            )
    return {"z25_updated": len(z25), "z26_updated": len(z26)}


if __name__ == "__main__":
    import sys
    force_flag = "--force" in sys.argv
    res = import_all_vectors(force=force_flag)
    sync_res = sync_zone_activities_pg()
    print("Import PostGIS terminé :", res)
    print("Synchronisation table attributaire :", sync_res)
