from functools import wraps
import os
from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from config import Config
from db import db_cursor, get_connection, init_schema
from exports import build_excel_workbook, build_projects_csv
from geo_utils import compute_heatmap_points
from import_vectors import import_all_vectors, sync_zone_activities_pg
from seed_projects import seed_all

app = Flask(__name__)
app.config.from_object(Config)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

VALID_ROLES = (
    "admin",
    "coordinateur",
    "raf",
    "resp_programme",
    "resp_projet",
    "equipe",
    "partenaire",
)
EDIT_ROLES = ("admin", "resp_projet", "equipe")

_BOOTSTRAPPED = False


def ensure_bootstrapped():
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED:
        return
    lock_conn = get_connection()
    lock_conn.autocommit = True
    try:
        with lock_conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(987654321);")
        init_schema()
        import_all_vectors(force=False)
        seed_all()
        sync_zone_activities_pg()
        _BOOTSTRAPPED = True
    finally:
        try:
            with lock_conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(987654321);")
        finally:
            lock_conn.close()


@app.before_request
def _auto_bootstrap():
    if request.path != "/health":
        ensure_bootstrapped()


@app.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


def _to_float(val):
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _to_int(val):
    if val is None or val == "":
        return None
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None


def serialize_row(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        elif type(v).__name__ == "Decimal":
            out[k] = float(v)
        else:
            out[k] = v
    return out


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return {
        "id": uid,
        "username": session.get("username"),
        "full_name": session.get("full_name"),
        "role": session.get("role"),
        "organization": session.get("organization"),
    }


def log_audit(action: str, entity_type: str, entity_id=None, entity_label: str = None, details: str = None):
    u = current_user() or {"username": "system", "full_name": "Système", "role": "system"}
    with db_cursor(dict_cursor=False, commit=True) as cur:
        cur.execute(
            """
            INSERT INTO audit_logs (username, full_name, user_role, action, entity_type, entity_id, entity_label, details)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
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
        )


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentification requise"}), 401
            return redirect(url_for("login_page"))
        return fn(*args, **kwargs)
    return wrapper


@app.after_request
def add_no_cache_headers(response):
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                return jsonify({"error": "Authentification requise"}), 401
            if session.get("role") not in roles:
                return jsonify({"error": "Droits insuffisants pour cette action"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Pages HTML
# ---------------------------------------------------------------------------

@app.route("/login")
def login_page():
    if session.get("user_id"):
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/")
@login_required
def index():
    return render_template("index.html", user=current_user())


@app.route("/export/bilan-imprimable")
@login_required
def printable_summary():
    year = request.args.get("year")
    with db_cursor(dict_cursor=True) as cur:
        cur.execute("SELECT * FROM annual_summaries ORDER BY year ASC;")
        summaries = [serialize_row(r) for r in cur.fetchall()]
        sql = "SELECT * FROM projects"
        params = []
        if year and year.isdigit():
            sql += " WHERE year = %s"
            params.append(int(year))
        sql += " ORDER BY year DESC, id ASC;"
        cur.execute(sql, params)
        projects = [serialize_row(r) for r in cur.fetchall()]
    return render_template("print_report.html", summaries=summaries, projects=projects, year_filter=year)


@app.route("/export/projet/<int:pid>")
@login_required
def printable_project(pid: int):
    with db_cursor(dict_cursor=True) as cur:
        cur.execute("SELECT * FROM projects WHERE id = %s;", (pid,))
        proj = cur.fetchone()
        if not proj:
            return "Projet introuvable", 404
        cur.execute("SELECT * FROM activities WHERE project_id = %s ORDER BY id ASC;", (pid,))
        acts = [serialize_row(r) for r in cur.fetchall()]
        cur.execute("SELECT * FROM project_partners WHERE project_id = %s ORDER BY partner_type, partner_name;", (pid,))
        parts = [serialize_row(r) for r in cur.fetchall()]
    return render_template("print_project.html", project=serialize_row(proj), activities=acts, partners=parts)


# ---------------------------------------------------------------------------
# Auth API
# ---------------------------------------------------------------------------

@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"error": "Identifiant et mot de passe requis"}), 400

    with db_cursor(dict_cursor=True) as cur:
        cur.execute(
            "SELECT id, username, full_name, password_hash, role, organization, is_active FROM users WHERE username = %s;",
            (username,),
        )
        user = cur.fetchone()

    if not user or not user["is_active"] or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Identifiants incorrects ou compte désactivé"}), 401

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["full_name"] = user["full_name"]
    session["role"] = user["role"]
    session["organization"] = user["organization"]
    return jsonify({"user": current_user()})


@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.route("/api/auth/me", methods=["GET"])
def api_me():
    u = current_user()
    if not u:
        return jsonify({"authenticated": False}), 401
    return jsonify({"authenticated": True, "user": u})


# ---------------------------------------------------------------------------
# Dashboard & Annual Summaries API
# ---------------------------------------------------------------------------

@app.route("/api/dashboard", methods=["GET"])
@login_required
def api_dashboard():
    year_param = request.args.get("year", "all")
    year_val = int(year_param) if year_param and year_param.isdigit() else None

    with db_cursor(dict_cursor=True) as cur:
        cur.execute("SELECT * FROM annual_summaries ORDER BY year ASC;")
        annual_rows = [serialize_row(r) for r in cur.fetchall()]

        where_sql = " WHERE year = %s" if year_val else ""
        params = [year_val] if year_val else []

        cur.execute(
            f"""
            SELECT
                COUNT(*) AS project_count,
                COUNT(*) FILTER (WHERE status = 'En cours') AS active_count,
                COUNT(*) FILTER (WHERE status = 'Clôturé') AS closed_count,
                COUNT(*) FILTER (WHERE status = 'Planifié') AS planned_count,
                COALESCE(SUM(budget_planned_fcfa), 0) AS sum_planned_fcfa,
                COALESCE(SUM(budget_disbursed_fcfa), 0) AS sum_disbursed_fcfa,
                COALESCE(SUM(mangroves_ha), 0) AS sum_mangroves_ha,
                COALESCE(SUM(propagules_count), 0) AS sum_propagules,
                COALESCE(SUM(plants_count), 0) AS sum_plants,
                COALESCE(SUM(improved_stoves_count), 0) AS sum_stoves,
                COALESCE(SUM(eco_bins_count), 0) AS sum_bins,
                COALESCE(SUM(beneficiaries_total), 0) AS sum_project_beneficiaries
            FROM projects {where_sql};
            """,
            params,
        )
        proj_agg = serialize_row(cur.fetchone())

        cur.execute(
            """
            SELECT year,
                   COUNT(*) AS projects_count,
                   COALESCE(SUM(budget_planned_fcfa), 0) AS planned_fcfa,
                   COALESCE(SUM(budget_disbursed_fcfa), 0) AS disbursed_fcfa,
                   COALESCE(SUM(mangroves_ha), 0) AS mangroves_ha,
                   COALESCE(SUM(propagules_count), 0) AS propagules_count
            FROM projects
            GROUP BY year
            ORDER BY year ASC;
            """
        )
        all_years = [serialize_row(r) for r in cur.fetchall()]
        by_year = [r for r in all_years if (not year_val or r["year"] == year_val)]

        partner_join_where = "JOIN projects p ON p.id = pp.project_id WHERE p.year = %s" if year_val else ""
        act_join_where = "JOIN projects p ON p.id = a.project_id WHERE p.year = %s" if year_val else ""

        cur.execute(
            f"""
            SELECT pp.partner_name,
                   pp.partner_type,
                   COUNT(DISTINCT pp.project_id) AS projects_count,
                   COALESCE(SUM(pp.contribution_fcfa), 0) AS total_fcfa
            FROM project_partners pp
            {partner_join_where}
            GROUP BY pp.partner_name, pp.partner_type
            ORDER BY total_fcfa DESC, projects_count DESC
            LIMIT 12;
            """,
            params,
        )
        top_partners = [serialize_row(r) for r in cur.fetchall()]

        cur.execute(
            f"""
            SELECT code, title, year, beneficiaries_total, women_pct, youth_pct
            FROM projects
            {where_sql}
            ORDER BY COALESCE(beneficiaries_total, -1) DESC, year DESC, id ASC;
            """,
            params,
        )
        benef_by_project = [serialize_row(r) for r in cur.fetchall() if r["beneficiaries_total"] is not None]

        cur.execute(
            f"""
            SELECT COUNT(DISTINCT pp.partner_name) AS total_partners
            FROM project_partners pp
            {partner_join_where};
            """,
            params,
        )
        partner_cnt = cur.fetchone()["total_partners"]

        cur.execute(
            f"""
            SELECT COUNT(*) AS total_activities,
                   BOOL_OR(a.category = 'Reboisement Mangrove') AS has_mangrove_actions,
                   BOOL_OR(a.category IN ('Reboisement Terrestre', 'Éco-cuisson / Équipements')) AS has_equip_tree_actions
            FROM activities a
            {act_join_where};
            """,
            params,
        )
        act_agg = cur.fetchone()
        act_cnt = act_agg["total_activities"]
        has_mangrove_actions = bool(act_agg["has_mangrove_actions"])
        has_equip_tree_actions = bool(act_agg["has_equip_tree_actions"])

    # Official consolidated beneficiaries across selected years (avoids 2025/2026 double-count)
    filtered_annual = [a for a in annual_rows if (not year_val or a["year"] == year_val)]
    official_beneficiaries = sum((a.get("beneficiaries_official") or 0) for a in filtered_annual)
    official_budget_fcfa = sum((a.get("budget_official_fcfa") or 0) for a in filtered_annual)

    return jsonify(
        {
            "annual_summaries": filtered_annual,
            "all_annual_summaries": annual_rows,
            "project_aggregates": proj_agg,
            "official_totals": {
                "beneficiaries": official_beneficiaries,
                "budget_fcfa": official_budget_fcfa,
                "distinct_partners": partner_cnt,
                "total_activities": act_cnt,
                "has_mangrove_actions": has_mangrove_actions,
                "has_equip_tree_actions": has_equip_tree_actions,
            },
            "by_year": by_year,
            "all_years": all_years,
            "beneficiaries_by_project": benef_by_project,
            "top_partners": top_partners,
        }
    )


# ---------------------------------------------------------------------------
# Projects, Activities & Partners CRUD
# ---------------------------------------------------------------------------

@app.route("/api/projects", methods=["GET"])
@login_required
def api_list_projects():
    year = request.args.get("year")
    status = request.args.get("status")
    q = (request.args.get("q") or "").strip()

    clauses = []
    params = []
    if year and year.isdigit():
        clauses.append("p.year = %s")
        params.append(int(year))
    if status and status != "all":
        clauses.append("p.status = %s")
        params.append(status)
    if q:
        like = f"%{q}%"
        clauses.append(
            "(p.title ILIKE %s OR p.code ILIKE %s OR p.zones_text ILIKE %s OR p.partners_financial ILIKE %s OR p.partners_technical ILIKE %s)"
        )
        params.extend([like, like, like, like, like])

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"""
        SELECT p.*,
               (SELECT COUNT(*) FROM activities a WHERE a.project_id = p.id) AS activities_count,
               (SELECT COUNT(*) FROM project_partners pp WHERE pp.project_id = p.id) AS partners_count,
               (SELECT COUNT(*) FROM project_links pl WHERE pl.project_id = p.id) AS links_count
        FROM projects p
        {where_sql}
        ORDER BY p.year DESC, p.id ASC;
    """
    with db_cursor(dict_cursor=True) as cur:
        cur.execute(sql, params)
        rows = [serialize_row(r) for r in cur.fetchall()]
    return jsonify({"projects": rows})


@app.route("/api/projects/<int:pid>", methods=["GET"])
@login_required
def api_get_project(pid: int):
    with db_cursor(dict_cursor=True) as cur:
        cur.execute("SELECT * FROM projects WHERE id = %s;", (pid,))
        proj = cur.fetchone()
        if not proj:
            return jsonify({"error": "Projet introuvable"}), 404
        cur.execute("SELECT * FROM activities WHERE project_id = %s ORDER BY id ASC;", (pid,))
        acts = [serialize_row(r) for r in cur.fetchall()]
        cur.execute("SELECT * FROM project_partners WHERE project_id = %s ORDER BY partner_type, id ASC;", (pid,))
        parts = [serialize_row(r) for r in cur.fetchall()]
        cur.execute("SELECT * FROM project_links WHERE project_id = %s ORDER BY id ASC;", (pid,))
        links = [serialize_row(r) for r in cur.fetchall()]
    return jsonify({"project": serialize_row(proj), "activities": acts, "partners": parts, "links": links})


@app.route("/api/projects", methods=["POST"])
@roles_required(*EDIT_ROLES)
def api_create_project():
    d = request.get_json(silent=True) or {}
    code = (d.get("code") or "").strip()
    title = (d.get("title") or "").strip()
    year = _to_int(d.get("year"))
    if not code or not title or not year:
        return jsonify({"error": "Les champs code, intitulé et année sont obligatoires"}), 400

    planned = _to_float(d.get("budget_planned_fcfa"))
    disbursed = _to_float(d.get("budget_disbursed_fcfa"))
    exec_rate = _to_float(d.get("execution_rate_pct"))
    if exec_rate is None and planned and planned > 0 and disbursed is not None:
        exec_rate = round((disbursed / planned) * 100, 2)

    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("SELECT id FROM projects WHERE code = %s;", (code,))
        if cur.fetchone():
            return jsonify({"error": f"Un projet avec le code {code} existe déjà"}), 409
        cur.execute(
            """
            INSERT INTO projects (
                code, title, year, phase_or_program, status, start_date, end_date,
                duration_months, region_scope, zones_text, description,
                budget_planned_fcfa, budget_disbursed_fcfa, budget_eur,
                own_contribution_fcfa, execution_rate_pct, budget_note,
                beneficiaries_total, women_pct, youth_pct, mangroves_ha,
                propagules_count, plants_count, improved_stoves_count, eco_bins_count,
                partners_financial, partners_technical, partners_local, source_report
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *;
            """,
            (
                code, title, year, d.get("phase_or_program"), d.get("status") or "En cours",
                d.get("start_date"), d.get("end_date"), _to_float(d.get("duration_months")),
                d.get("region_scope"), d.get("zones_text"), d.get("description"),
                planned, disbursed, _to_float(d.get("budget_eur")),
                _to_float(d.get("own_contribution_fcfa")) or 0, exec_rate, d.get("budget_note"),
                _to_int(d.get("beneficiaries_total")), _to_float(d.get("women_pct")),
                _to_float(d.get("youth_pct")), _to_float(d.get("mangroves_ha")) or 0,
                _to_int(d.get("propagules_count")) or 0, _to_int(d.get("plants_count")) or 0,
                _to_int(d.get("improved_stoves_count")) or 0, _to_int(d.get("eco_bins_count")) or 0,
                d.get("partners_financial"), d.get("partners_technical"), d.get("partners_local"),
                d.get("source_report") or "Saisie plateforme",
            ),
        )
        proj = serialize_row(cur.fetchone())
    sync_zone_activities_pg()
    log_audit("AJOUT", "Projet", proj["id"], f"[{proj['year']}] {proj['code']} — {proj['title']}", f"Zones : {proj.get('zones_text') or '—'}")
    return jsonify({"project": proj}), 201


@app.route("/api/projects/<int:pid>", methods=["PUT"])
@roles_required(*EDIT_ROLES)
def api_update_project(pid: int):
    d = request.get_json(silent=True) or {}
    planned = _to_float(d.get("budget_planned_fcfa"))
    disbursed = _to_float(d.get("budget_disbursed_fcfa"))
    exec_rate = _to_float(d.get("execution_rate_pct"))
    if exec_rate is None and planned and planned > 0 and disbursed is not None:
        exec_rate = round((disbursed / planned) * 100, 2)

    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute(
            """
            UPDATE projects SET
                title = COALESCE(%s, title),
                year = COALESCE(%s, year),
                phase_or_program = %s,
                status = COALESCE(%s, status),
                region_scope = %s,
                zones_text = %s,
                description = %s,
                budget_planned_fcfa = %s,
                budget_disbursed_fcfa = %s,
                budget_eur = %s,
                execution_rate_pct = %s,
                budget_note = %s,
                beneficiaries_total = %s,
                women_pct = %s,
                youth_pct = %s,
                mangroves_ha = COALESCE(%s, mangroves_ha),
                propagules_count = COALESCE(%s, propagules_count),
                plants_count = COALESCE(%s, plants_count),
                improved_stoves_count = COALESCE(%s, improved_stoves_count),
                eco_bins_count = COALESCE(%s, eco_bins_count),
                partners_financial = %s,
                partners_technical = %s,
                partners_local = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
            RETURNING *;
            """,
            (
                d.get("title"), _to_int(d.get("year")), d.get("phase_or_program"), d.get("status"),
                d.get("region_scope"), d.get("zones_text"), d.get("description"),
                planned, disbursed, _to_float(d.get("budget_eur")), exec_rate, d.get("budget_note"),
                _to_int(d.get("beneficiaries_total")), _to_float(d.get("women_pct")), _to_float(d.get("youth_pct")),
                _to_float(d.get("mangroves_ha")), _to_int(d.get("propagules_count")),
                _to_int(d.get("plants_count")), _to_int(d.get("improved_stoves_count")),
                _to_int(d.get("eco_bins_count")), d.get("partners_financial"),
                d.get("partners_technical"), d.get("partners_local"), pid,
            ),
        )
        proj = cur.fetchone()
        if not proj:
            return jsonify({"error": "Projet introuvable"}), 404
    sync_zone_activities_pg()
    p_ser = serialize_row(proj)
    log_audit("MODIFICATION", "Projet", pid, f"[{p_ser['year']}] {p_ser['code']} — {p_ser['title']}", f"Statut : {p_ser.get('status')} | Budget : {p_ser.get('budget_planned_fcfa')}")
    return jsonify({"project": p_ser})


@app.route("/api/projects/<int:pid>", methods=["DELETE"])
@roles_required("admin")
def api_delete_project(pid: int):
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("DELETE FROM projects WHERE id = %s RETURNING id, code, title, year;", (pid,))
        deleted = cur.fetchone()
        if not deleted:
            return jsonify({"error": "Projet introuvable"}), 404
    sync_zone_activities_pg()
    log_audit("SUPPRESSION", "Projet", pid, f"[{deleted['year']}] {deleted['code']} — {deleted['title']}")
    return jsonify({"ok": True})


@app.route("/api/projects/<int:pid>/activities", methods=["POST"])
@roles_required(*EDIT_ROLES)
def api_add_activity(pid: int):
    d = request.get_json(silent=True) or {}
    title = (d.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Le titre de l'activité est requis"}), 400
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute(
            """
            INSERT INTO activities (
                project_id, title, category, activity_date, locality, commune,
                target_value, achieved_value, unit, participants_count,
                women_count, men_count, youth_count, execution_pct, notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *;
            """,
            (
                pid, title, d.get("category") or "Sensibilisation / VADI", d.get("activity_date"),
                d.get("locality"), d.get("commune"), _to_float(d.get("target_value")),
                _to_float(d.get("achieved_value")), d.get("unit"), _to_int(d.get("participants_count")),
                _to_int(d.get("women_count")), _to_int(d.get("men_count")),
                _to_int(d.get("youth_count")), _to_float(d.get("execution_pct")), d.get("notes"),
            ),
        )
        act = serialize_row(cur.fetchone())
    sync_zone_activities_pg()
    log_audit("AJOUT", "Activité", act["id"], act["title"], f"Projet #{pid} | Localité : {act.get('locality') or '—'}")
    return jsonify({"activity": act}), 201


@app.route("/api/activities/<int:aid>", methods=["DELETE"])
@roles_required("admin")
def api_delete_activity(aid: int):
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("DELETE FROM activities WHERE id = %s RETURNING id, title, project_id;", (aid,))
        deleted = cur.fetchone()
        if not deleted:
            return jsonify({"error": "Activité introuvable"}), 404
    sync_zone_activities_pg()
    log_audit("SUPPRESSION", "Activité", aid, deleted["title"], f"Projet #{deleted['project_id']}")
    return jsonify({"ok": True})


@app.route("/api/projects/<int:pid>/partners", methods=["POST"])
@roles_required(*EDIT_ROLES)
def api_add_partner(pid: int):
    d = request.get_json(silent=True) or {}
    name = (d.get("partner_name") or "").strip()
    if not name:
        return jsonify({"error": "Nom du partenaire requis"}), 400
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute(
            """
            INSERT INTO project_partners (project_id, partner_name, partner_type, contribution_fcfa, notes)
            VALUES (%s, %s, %s, %s, %s) RETURNING *;
            """,
            (pid, name, d.get("partner_type") or "Technique", _to_float(d.get("contribution_fcfa")), d.get("notes")),
        )
        part = serialize_row(cur.fetchone())
    log_audit("AJOUT", "Partenaire", part["id"], part["partner_name"], f"Projet #{pid} | Type : {part['partner_type']}")
    return jsonify({"partner": part}), 201


@app.route("/api/partners/<int:part_id>", methods=["DELETE"])
@roles_required("admin")
def api_delete_partner(part_id: int):
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("DELETE FROM project_partners WHERE id = %s RETURNING id, partner_name, project_id;", (part_id,))
        deleted = cur.fetchone()
        if not deleted:
            return jsonify({"error": "Partenaire introuvable"}), 404
    log_audit("SUPPRESSION", "Partenaire", part_id, deleted["partner_name"], f"Projet #{deleted['project_id']}")
    return jsonify({"ok": True})


@app.route("/api/projects/<int:pid>/links", methods=["POST"])
@roles_required(*EDIT_ROLES)
def api_add_project_link(pid: int):
    d = request.get_json(silent=True) or {}
    label = (d.get("activity_label") or "").strip()
    url = (d.get("url") or "").strip()
    platform = (d.get("platform") or "Facebook").strip()
    if not label or not url:
        return jsonify({"error": "Intitulé et URL du lien requis"}), 400
    if not url.startswith(("http://", "https://")):
        return jsonify({"error": "L'URL doit commencer par http:// ou https://"}), 400
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute(
            """
            INSERT INTO project_links (project_id, platform, activity_label, url, notes)
            VALUES (%s, %s, %s, %s, %s) RETURNING *;
            """,
            (pid, platform, label, url, (d.get("notes") or "").strip() or None),
        )
        lnk = serialize_row(cur.fetchone())
    log_audit("AJOUT", "Lien réseau social", lnk["id"], f"{platform} — {label}", url)
    return jsonify({"link": lnk}), 201


@app.route("/api/links/<int:lid>", methods=["DELETE"])
@roles_required("admin")
def api_delete_project_link(lid: int):
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("DELETE FROM project_links WHERE id = %s RETURNING id, platform, activity_label, url;", (lid,))
        deleted = cur.fetchone()
        if not deleted:
            return jsonify({"error": "Lien introuvable"}), 404
    log_audit("SUPPRESSION", "Lien réseau social", lid, f"{deleted['platform']} — {deleted['activity_label']}", deleted["url"])
    return jsonify({"ok": True})


@app.route("/api/partners", methods=["GET"])
@login_required
def api_partners_directory():
    year_param = request.args.get("year", "all")
    year_val = int(year_param) if year_param and year_param.isdigit() else None
    where_clause = "WHERE p.year = %s" if year_val else ""
    params = [year_val] if year_val else []
    with db_cursor(dict_cursor=True) as cur:
        cur.execute(
            f"""
            SELECT pp.partner_name,
                   pp.partner_type,
                   COALESCE(SUM(pp.contribution_fcfa), 0) AS total_contribution_fcfa,
                   COUNT(DISTINCT pp.project_id) AS project_count,
                   STRING_AGG(DISTINCT (p.year::text || ' — ' || p.title), ' | ') AS projects_list
            FROM project_partners pp
            JOIN projects p ON p.id = pp.project_id
            {where_clause}
            GROUP BY pp.partner_name, pp.partner_type
            ORDER BY total_contribution_fcfa DESC, project_count DESC, pp.partner_name ASC;
            """,
            params,
        )
        rows = [serialize_row(r) for r in cur.fetchall()]
    return jsonify({"partners": rows})


# ---------------------------------------------------------------------------
# PostGIS Vector SIG APIs (stored in PostgreSQL database `green`)
# ---------------------------------------------------------------------------

@app.route("/api/sig/summary", methods=["GET"])
@login_required
def api_sig_summary():
    with db_cursor(dict_cursor=True) as cur:
        cur.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM sig_limites_regionales) AS regions_count,
                (SELECT COUNT(*) FROM sig_limites_departementales) AS depts_count,
                (SELECT COUNT(*) FROM sig_routes) AS routes_count,
                (SELECT COUNT(*) FROM sig_zones_intervention_2025) AS zones_2025_count,
                (SELECT COUNT(*) FROM sig_zones_intervention_2026) AS zones_2026_count,
                (SELECT COUNT(*) FROM sig_zone_bouno) AS zone_bouno_count,
                (SELECT ROUND((ST_Area(geom::geography) / 10000.0)::numeric, 2) FROM sig_zone_bouno LIMIT 1) AS bouno_area_ha;
            """
        )
        summary = serialize_row(cur.fetchone())
    return jsonify(summary)


@app.route("/api/sig/heatmap", methods=["GET"])
@login_required
def api_sig_heatmap():
    scope = request.args.get("scope", "all")
    if scope not in ("all", "2025", "2026"):
        scope = "all"
    z25 = _fetch_geojson(
        "SELECT reg, dept, ccrca, nb_projets, nb_activites, ST_AsGeoJSON(geom)::json AS geojson FROM sig_zones_intervention_2025;"
    )["features"]
    z26 = _fetch_geojson(
        "SELECT region, departement, cacrv, localite, nb_projets, nb_activites, ST_AsGeoJSON(geom)::json AS geojson FROM sig_zones_intervention_2026;"
    )["features"]
    with db_cursor(dict_cursor=True) as cur:
        cur.execute("SELECT zones_text, title, description FROM projects;")
        projs = cur.fetchall()
    return jsonify(compute_heatmap_points(z25, z26, projs, scope=scope))


def _fetch_geojson(query: str, params=()):
    with db_cursor(dict_cursor=True) as cur:
        cur.execute(query, params)
        rows = cur.fetchall()
    features = []
    for r in rows:
        geom = r.pop("geojson", None)
        if geom:
            features.append({"type": "Feature", "geometry": geom, "properties": serialize_row(r)})
    return {"type": "FeatureCollection", "features": features}


@app.route("/api/sig/layer/<layer_name>", methods=["GET"])
@login_required
def api_sig_layer(layer_name: str):
    if layer_name == "limites_regionales":
        fc = _fetch_geojson(
            """
            SELECT id, reg, cod_reg, nom_reg, sup_reg,
                   ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.012))::json AS geojson
            FROM sig_limites_regionales;
            """
        )
    elif layer_name == "limites_departementales":
        fc = _fetch_geojson(
            """
            SELECT id, reg, dept, cod_reg, cod_dept, sup_dept,
                   ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.009))::json AS geojson
            FROM sig_limites_departementales;
            """
        )
    elif layer_name == "routes":
        casamance_only = request.args.get("casamance", "1") == "1"
        if casamance_only:
            fc = _fetch_geojson(
                """
                SELECT r.id, r.nom, r.class_dtgc, r.revet, r.importance,
                       ST_AsGeoJSON(ST_SimplifyPreserveTopology(r.geom, 0.0015))::json AS geojson
                FROM sig_routes r
                WHERE EXISTS (
                    SELECT 1 FROM sig_limites_regionales reg
                    WHERE reg.reg IN ('Sédhiou', 'Ziguinchor', 'Kolda')
                      AND ST_Intersects(r.geom, reg.geom)
                );
                """
            )
        else:
            fc = _fetch_geojson(
                """
                SELECT id, nom, class_dtgc, revet, importance,
                       ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.002))::json AS geojson
                FROM sig_routes;
                """
            )
    elif layer_name == "chef_lieux_region":
        fc = _fetch_geojson(
            "SELECT id, reg, cod_reg, ST_AsGeoJSON(geom)::json AS geojson FROM sig_chef_lieux_region;"
        )
    elif layer_name == "zones_2025":
        fc = _fetch_geojson(
            """
            SELECT id, reg, dept, cav, ccrca, cod_reg, cod_dept,
                   nb_projets, nb_activites, annees_intervention, projets_associes, activites_menees,
                   ST_AsGeoJSON(geom)::json AS geojson
            FROM sig_zones_intervention_2025
            ORDER BY id ASC;
            """
        )
    elif layer_name == "zones_2026":
        fc = _fetch_geojson(
            """
            SELECT id, region, departement, cav, cacrv, localite,
                   nb_projets, nb_activites, annees_intervention, projets_associes, activites_menees,
                   ST_AsGeoJSON(geom)::json AS geojson
            FROM sig_zones_intervention_2026
            ORDER BY id ASC;
            """
        )
    elif layer_name == "zone_bouno":
        fc = _fetch_geojson(
            """
            SELECT id, feature_id, surface_ha,
                   ROUND((ST_Area(geom::geography)/10000.0)::numeric, 2) AS area_postgis_ha,
                   ST_AsGeoJSON(geom)::json AS geojson
            FROM sig_zone_bouno;
            """
        )
    else:
        return jsonify({"error": "Couche vectorielle inconnue"}), 404

    return jsonify(fc)


@app.route("/api/sig/zones", methods=["POST"])
@roles_required(*EDIT_ROLES)
def api_add_sig_zone():
    d = request.get_json(silent=True) or {}
    localite = (d.get("localite") or "").strip()
    lat = _to_float(d.get("latitude"))
    lon = _to_float(d.get("longitude"))
    if not localite or lat is None or lon is None:
        return jsonify({"error": "Localité, latitude et longitude sont obligatoires"}), 400
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return jsonify({"error": "Coordonnées géographiques invalides"}), 400

    region = (d.get("region") or "SEDHIOU").strip()
    departement = (d.get("departement") or "SEDHIOU").strip()
    cacrv = (d.get("cacrv") or localite).strip()
    cav = (d.get("cav") or cacrv).strip()
    project_id = _to_int(d.get("project_id"))
    activity_title = (d.get("activity_title") or "").strip()

    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute(
            """
            INSERT INTO sig_zones_intervention_2026 (
                region, departement, cav, cacrv, localite, x_coord, y_coord, geom
            )
            VALUES (
                %s, %s, %s, %s, %s,
                ST_X(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32628)),
                ST_Y(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32628)),
                ST_SetSRID(ST_MakePoint(%s, %s), 4326)
            )
            RETURNING id, region, departement, cav, cacrv, localite,
                      ST_AsGeoJSON(geom)::json AS geojson;
            """,
            (region, departement, cav, cacrv, localite, lon, lat, lon, lat, lon, lat),
        )
        zone = serialize_row(cur.fetchone())

        if project_id and activity_title:
            cur.execute(
                """
                INSERT INTO activities (project_id, title, category, locality, commune)
                VALUES (%s, %s, %s, %s, %s);
                """,
                (project_id, activity_title, d.get("activity_category") or "Reboisement Mangrove", localite, cacrv),
            )

    sync_zone_activities_pg()
    with db_cursor(dict_cursor=True) as cur:
        cur.execute(
            """
            SELECT id, region, departement, cav, cacrv, localite,
                   nb_projets, nb_activites, annees_intervention, projets_associes, activites_menees,
                   ST_AsGeoJSON(geom)::json AS geojson
            FROM sig_zones_intervention_2026 WHERE id = %s;
            """,
            (zone["id"],),
        )
        enriched = serialize_row(cur.fetchone())
    log_audit("AJOUT", "Zone SIG", zone["id"], localite, f"Commune : {cacrv} | Coords : {lat:.4f}, {lon:.4f}" + (f" | Activité : {activity_title}" if activity_title else ""))
    return jsonify({"zone": enriched}), 201


@app.route("/api/sig/zones/<int:zid>", methods=["DELETE"])
@roles_required("admin")
def api_delete_sig_zone(zid: int):
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("DELETE FROM sig_zones_intervention_2026 WHERE id = %s RETURNING id, localite;", (zid,))
        deleted = cur.fetchone()
        if not deleted:
            return jsonify({"error": "Zone introuvable"}), 404
    log_audit("SUPPRESSION", "Zone SIG", zid, deleted["localite"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Exports (Excel / CSV)
# ---------------------------------------------------------------------------

@app.route("/api/export/excel", methods=["GET"])
@login_required
def api_export_excel():
    year = request.args.get("year")
    data = build_excel_workbook(year)
    fname = f"green_sedhiou_suivi_{year or '2022_2026'}.xlsx"
    return Response(
        data,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.route("/api/export/csv", methods=["GET"])
@login_required
def api_export_csv():
    year = request.args.get("year")
    data = build_projects_csv(year)
    fname = f"green_sedhiou_projets_{year or '2022_2026'}.csv"
    return Response(
        data,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---------------------------------------------------------------------------
# User management (Admin only)
# ---------------------------------------------------------------------------

@app.route("/api/users", methods=["GET"])
@roles_required("admin")
def api_list_users():
    with db_cursor(dict_cursor=True) as cur:
        cur.execute("SELECT id, username, full_name, role, organization, is_active, created_at, password_plain FROM users ORDER BY id ASC;")
        rows = [serialize_row(r) for r in cur.fetchall()]
    return jsonify({"users": rows})


@app.route("/api/users", methods=["POST"])
@roles_required("admin")
def api_create_user():
    d = request.get_json(silent=True) or {}
    username = (d.get("username") or "").strip()
    full_name = (d.get("full_name") or "").strip()
    password = d.get("password") or ""
    role = d.get("role") or "resp_programme"
    if not username or not full_name or not password:
        return jsonify({"error": "Identifiant, nom complet et mot de passe requis"}), 400
    if role not in VALID_ROLES:
        return jsonify({"error": "Rôle invalide"}), 400

    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute("SELECT id FROM users WHERE username = %s;", (username,))
        if cur.fetchone():
            return jsonify({"error": "Identifiant déjà utilisé"}), 409
        cur.execute(
            """
            INSERT INTO users (username, full_name, password_hash, password_plain, role, organization)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, username, full_name, role, organization, is_active, created_at, password_plain;
            """,
            (username, full_name, generate_password_hash(password), password, role, (d.get("organization") or "").strip() or "Association Green Sédhiou"),
        )
        u = serialize_row(cur.fetchone())
    log_audit("AJOUT", "Utilisateur", u["id"], f"{u['username']} ({u['role']})", u["full_name"])
    return jsonify({"user": u}), 201


@app.route("/api/users/<int:uid>", methods=["PATCH"])
@roles_required("admin")
def api_toggle_user(uid: int):
    d = request.get_json(silent=True) or {}
    new_role = d.get("role")
    if new_role is not None and new_role not in VALID_ROLES:
        return jsonify({"error": "Rôle invalide"}), 400

    actor = current_user() or {}
    if uid == actor.get("id"):
        if d.get("is_active") is False or (new_role is not None and new_role != "admin"):
            return jsonify({"error": "Impossible de désactiver ou rétrograder votre propre compte administrateur"}), 400

    new_name = d.get("full_name")
    if new_name is not None:
        new_name = new_name.strip()
        if not new_name:
            return jsonify({"error": "Le nom complet ne peut pas être vide"}), 400
    new_org = d.get("organization")
    if new_org is not None:
        new_org = new_org.strip() or "Association Green Sédhiou"

    new_pwd = (d.get("password") or "").strip()
    pwd_hash = generate_password_hash(new_pwd) if new_pwd else None
    pwd_plain = new_pwd if new_pwd else None

    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute(
            """
            UPDATE users SET
                is_active = COALESCE(%s, is_active),
                role = COALESCE(%s, role),
                full_name = COALESCE(%s, full_name),
                organization = COALESCE(%s, organization),
                password_hash = COALESCE(%s, password_hash),
                password_plain = COALESCE(%s, password_plain)
            WHERE id = %s
            RETURNING id, username, full_name, role, organization, is_active, password_plain;
            """,
            (d.get("is_active"), new_role, new_name, new_org, pwd_hash, pwd_plain, uid),
        )
        u = cur.fetchone()
        if not u:
            return jsonify({"error": "Utilisateur introuvable"}), 404
    u_ser = serialize_row(u)
    pwd_note = " | Mot de passe réinitialisé" if pwd_hash else ""
    log_audit(
        "MODIFICATION",
        "Utilisateur",
        uid,
        u_ser["username"],
        f"Rôle : {u_ser['role']} | Actif : {u_ser['is_active']}{pwd_note}",
    )
    return jsonify({"user": u_ser})


@app.route("/api/users/<int:uid>", methods=["DELETE"])
@roles_required("admin")
def api_delete_user(uid: int):
    actor = current_user() or {}
    if uid == actor.get("id"):
        return jsonify({"error": "Impossible de supprimer votre propre compte administrateur"}), 400
    with db_cursor(dict_cursor=True, commit=True) as cur:
        cur.execute(
            "DELETE FROM users WHERE id = %s RETURNING id, username, full_name, role;",
            (uid,),
        )
        deleted = cur.fetchone()
        if not deleted:
            return jsonify({"error": "Utilisateur introuvable"}), 404
    log_audit(
        "SUPPRESSION",
        "Utilisateur",
        uid,
        f"{deleted['username']} ({deleted['role']})",
        deleted.get("full_name"),
    )
    return jsonify({"ok": True})


@app.route("/api/audit-logs", methods=["GET"])
@roles_required("admin")
def api_audit_logs():
    action = (request.args.get("action") or "").strip()
    user_q = (request.args.get("user") or "").strip()
    clauses = []
    params = []
    if action and action != "all":
        clauses.append("action = %s")
        params.append(action)
    if user_q:
        like = f"%{user_q}%"
        clauses.append("(username ILIKE %s OR full_name ILIKE %s OR entity_label ILIKE %s OR details ILIKE %s)")
        params.extend([like, like, like, like])
    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with db_cursor(dict_cursor=True) as cur:
        cur.execute(
            f"""
            SELECT id, username, full_name, user_role, action, entity_type, entity_id, entity_label, details, created_at
            FROM audit_logs
            {where_sql}
            ORDER BY id DESC
            LIMIT 200;
            """,
            params,
        )
        rows = [serialize_row(r) for r in cur.fetchall()]
    return jsonify({"logs": rows})


if __name__ == "__main__":
    init_schema()
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port, debug=True)
