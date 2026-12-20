import csv
import io
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from db import db_cursor


def build_projects_csv(year_filter=None) -> bytes:
    with db_cursor(dict_cursor=True) as cur:
        sql = """
            SELECT code, title, year, phase_or_program, status, region_scope, zones_text,
                   budget_planned_fcfa, budget_disbursed_fcfa, budget_eur, execution_rate_pct,
                   beneficiaries_total, mangroves_ha, propagules_count, plants_count,
                   improved_stoves_count, eco_bins_count, partners_financial, partners_technical,
                   partners_local, source_report
            FROM projects
        """
        params = []
        if year_filter and str(year_filter).isdigit():
            sql += " WHERE year = %s"
            params.append(int(year_filter))
        sql += " ORDER BY year DESC, id ASC;"
        cur.execute(sql, params)
        rows = cur.fetchall()

    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()), delimiter=";")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return ("\ufeff" + output.getvalue()).encode("utf-8")


def build_excel_workbook(year_filter=None) -> bytes:
    wb = Workbook()
    header_fill = PatternFill(start_color="14532D", end_color="14532D", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def write_sheet(ws, title, headers, rows):
        ws.title = title
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for r in rows:
            ws.append(list(r))
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=12)
            ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 14), 45)

    with db_cursor(dict_cursor=False) as cur:
        # Sheet 1: Bilans annuels
        cur.execute(
            """
            SELECT year, report_title, zones_count_label, beneficiaries_official,
                   women_pct, youth_pct, budget_official_fcfa, budget_official_eur,
                   mangroves_ha_official, propagules_official, partners_count_label, notes
            FROM annual_summaries ORDER BY year ASC;
            """
        )
        annual_rows = cur.fetchall()

        # Sheet 2: Projets
        proj_sql = """
            SELECT code, title, year, phase_or_program, status, region_scope, zones_text,
                   budget_planned_fcfa, budget_disbursed_fcfa, budget_eur, execution_rate_pct,
                   beneficiaries_total, mangroves_ha, propagules_count, plants_count,
                   improved_stoves_count, eco_bins_count, partners_financial, partners_technical,
                   partners_local, source_report
            FROM projects
        """
        params = []
        if year_filter and str(year_filter).isdigit():
            proj_sql += " WHERE year = %s"
            params.append(int(year_filter))
        proj_sql += " ORDER BY year DESC, id ASC;"
        cur.execute(proj_sql, params)
        proj_rows = cur.fetchall()

        # Sheet 3: Activités
        cur.execute(
            """
            SELECT p.code, p.year, p.title, a.title, a.category, a.activity_date,
                   a.locality, a.commune, a.target_value, a.achieved_value, a.unit,
                   a.participants_count, a.execution_pct, a.notes
            FROM activities a
            JOIN projects p ON p.id = a.project_id
            ORDER BY p.year DESC, a.id ASC;
            """
        )
        act_rows = cur.fetchall()

        # Sheet 4: Partenaires
        cur.execute(
            """
            SELECT p.code, p.year, p.title, pp.partner_name, pp.partner_type,
                   pp.contribution_fcfa, pp.notes
            FROM project_partners pp
            JOIN projects p ON p.id = pp.project_id
            ORDER BY p.year DESC, pp.partner_name ASC;
            """
        )
        part_rows = cur.fetchall()

    ws1 = wb.active
    write_sheet(
        ws1,
        "Bilans Annuels",
        [
            "Année", "Rapport Source", "Zones couvertes", "Bénéficiaires officiels",
            "% Femmes", "% Jeunes", "Budget (FCFA)", "Budget (€)",
            "Mangroves (ha)", "Propagules", "Partenaires", "Notes"
        ],
        annual_rows,
    )

    ws2 = wb.create_sheet()
    write_sheet(
        ws2,
        "Projets",
        [
            "Code", "Intitulé", "Année", "Programme", "Statut", "Région", "Zones d'intervention",
            "Budget prévu (FCFA)", "Budget décaissé (FCFA)", "Budget (€)", "% Exécution",
            "Bénéficiaires", "Mangroves (ha)", "Propagules", "Plants terrestres",
            "Foyers améliorés", "Poubelles éco", "Partenaires financiers",
            "Partenaires techniques", "Partenaires locaux / OCB", "Rapport source"
        ],
        proj_rows,
    )

    ws3 = wb.create_sheet()
    write_sheet(
        ws3,
        "Activités",
        [
            "Code Projet", "Année", "Projet", "Activité", "Catégorie", "Période",
            "Localité", "Commune", "Cible", "Réalisé", "Unité",
            "Participants", "% Exécution", "Notes"
        ],
        act_rows,
    )

    ws4 = wb.create_sheet()
    write_sheet(
        ws4,
        "Partenaires",
        ["Code Projet", "Année", "Projet", "Partenaire", "Type", "Contribution (FCFA)", "Notes"],
        part_rows,
    )

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()
