import os
from werkzeug.security import check_password_hash, generate_password_hash
import config  # noqa: F401 - loads local .env if present
from db import db_cursor, init_schema


def get_users_seed():
    seed = []
    admin_pwd = (os.environ.get("ADMIN_INITIAL_PASSWORD") or "").strip()
    if admin_pwd:
        seed.append(("admin", "Administrateur Green Sédhiou", admin_pwd, "admin", "Association Green Sédhiou"))
    part_pwd = (os.environ.get("PARTENAIRE_INITIAL_PASSWORD") or "").strip()
    if part_pwd:
        seed.append(("partenaire", "Partenaire Green Sédhiou", part_pwd, "partenaire", "Partenaire Technique & Financier"))
    return seed

ANNUAL_SUMMARIES = [
    (
        2022,
        "RAPPORT ANNUEL 2022 — Phase II Sédhiou Ville Verte Horizon 2030",
        "7 communes (mangrove) + Sédhiou",
        1215,
        None,
        None,
        None,
        None,
        5.00,
        36000,
        "13+ partenaires",
        "1 200 volontaires caravane mangrove (cible tableau : 1 000) + 15 formés QGIS. Budget non mentionné dans le rapport 2022.",
    ),
    (
        2023,
        "RAPPORT ANNUEL 2023 — Phase III Sédhiou Ville Verte Horizon 2030",
        "5 communes (mangrove) + Île du Diable",
        554,
        74.60,
        86.00,
        None,
        None,
        24.15,
        120600,
        "13+ partenaires",
        "504 participants à la caravane mangrove (74,6 % femmes, 86 % jeunes) + 50 jeunes diplômés Green Academy. Budget non mentionné.",
    ),
    (
        2024,
        "RAPPORT ANNUEL 2024 — Rapport Final d'Activités",
        "11 collectivités / zones prioritaires",
        2416,
        None,
        None,
        7297500.00,
        None,
        28.00,
        69500,
        "8+ partenaires",
        "7 247 500 FCFA décaissés sur 7 297 500 FCFA (99,31 %). Texte p.3 mentionne 65 000 propagules / 13 ha + 4 500 Avicennia / 1 ha ; tableau p.5 indique 14 ha + 14 ha.",
    ),
    (
        2025,
        "RAPPORT ANNUEL 2025 — Bilan 2024/2025 (5 projets)",
        "22 communes dans 5 régions",
        20750,
        70.00,
        80.00,
        40621954.74,
        61927.00,
        None,
        None,
        "20 partenaires & 15 OSC",
        "Bénéficiaires consolidés à l'échelle annuelle (20 750 directs, >70 % femmes, >80 % jeunes) sans ventilation par fiche projet.",
    ),
    (
        2026,
        "Rapport d'Activité à Mi-Parcours 2026 + Rapports dédiés",
        "16 localités dans 6 collectivités + Kolda, Ziguinchor, Dakar",
        8136,
        52.00,
        60.00,
        38067634.00,
        58034.00,
        40.70,
        407000,
        "17 OCB + partenaires PTF/État",
        "Rapport à mi-parcours 2026 : 38 067 634 FCFA (58 034 €) au tableau de bord ; somme des budgets de projets ~42,58 M à 46,13 M FCFA selon sections.",
    ),
]

PROJECTS_SEED = [
    {
        "code": "SVV2030_PH2",
        "title": "Sédhiou Ville Verte Horizon 2030 — Phase II",
        "year": 2022,
        "phase_or_program": "Programme Sédhiou Ville Verte (Phase II)",
        "status": "Clôturé",
        "start_date": "2022-06-05",
        "end_date": "2022-12-31",
        "duration_months": 7,
        "region_scope": "Région de Sédhiou",
        "zones_text": "Goudomp, Djibanar, Simbadi Balante, Mangacounda, Karantaba, Diendé, Sédhiou (7 communes réalisées sur 10 prévues)",
        "description": "Restauration de la mangrove le long du fleuve Casamance, journées de reboisement urbain à Sédhiou, formation QGIS et leadership humanitaire.",
        "budget_planned_fcfa": None,
        "budget_disbursed_fcfa": None,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 70.0,
        "budget_note": "Budget non chiffré dans le rapport annuel 2022.",
        "beneficiaries_total": 1215,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 5.0,
        "propagules_count": 36000,
        "plants_count": 500,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "JVE Sénégal, HECM Dakar",
        "partners_technical": "Croix-Rouge Goudomp, Service des Eaux et Forêts, ACRA, DECLIC, ADDJI",
        "partners_local": "Collectivités territoriales (7 communes), ASC, Groupements de femmes, CCJ Sédhiou, Sédhiou Média Groupe",
        "source_report": "RAPPORT ANNUEL 2022.pdf",
        "activities": [
            ("Caravane de restauration de la mangrove Phase II", "Reboisement Mangrove", "25 août – 25 sept. 2022", "7 communes (Sédhiou à Goudomp)", "Multi-communes", 10, 7, "communes / 5 ha", 1200, None, None, None, 70.0, "36 000 propagules plantées sur 5 ha ; cible tableau 1 000 volontaires / 1 200 mobilisés p.6"),
            ("10 journées de reboisement terrestre à Sédhiou", "Reboisement Terrestre", "05 juin – 30 sept. 2022", "Lycée Ibou Diallo, Grande Mosquée, artères", "Sédhiou", 500, 500, "plants", None, None, None, None, 100.0, "100 % réalisé"),
            ("Formation initiation cartographie numérique (QGIS)", "Formation / Plaidoyer", "13–14 août 2022", "Sédhiou", "Sédhiou", 15, 15, "participants", 15, None, None, None, 100.0, "15 jeunes et femmes formés"),
            ("Formation leadership humanitaire (ADDJI)", "Formation / Plaidoyer", "27 août 2022", "Djibanar", "Djibanar", None, None, "session", None, None, None, None, 100.0, "Renforcement organisationnel des membres d'ADDJI"),
        ],
        "partners": [
            ("JVE Sénégal", "Financier", None, "Appui technique et financier"),
            ("HECM Dakar (Mamady Kouyaté)", "Financier", None, "Partenaire financier"),
            ("Croix-Rouge de Goudomp", "Technique", None, "Partenaire local d'exécution"),
            ("Service des Eaux et Forêts", "Institutionnel", None, "Appui technique forestier"),
            ("ONG ACRA & DECLIC", "Technique", None, "Appui associatif"),
            ("ADDJI / CCJ / ASC / SMG", "OCB / Local", None, "Mobilisation communautaire et couverture média"),
        ],
    },
    {
        "code": "SVV2030_PH3",
        "title": "Sédhiou Ville Verte Horizon 2030 — Phase III",
        "year": 2023,
        "phase_or_program": "Programme Sédhiou Ville Verte (Phase III)",
        "status": "Clôturé",
        "start_date": "2023-08-05",
        "end_date": "2023-12-05",
        "duration_months": 5,
        "region_scope": "Région de Sédhiou",
        "zones_text": "Goudomp (0,15 ha), Simbadi Balante (12 ha), Djibanar (4 ha), Sédhiou (4,5 ha + Île du Diable), Marsassoum (3,5 ha)",
        "description": "Caravane mangrove de grande envergure (120 600 propagules), Green Academy Cohorte 1, Week-ends écologiques et recueil CLEE-Climat.",
        "budget_planned_fcfa": None,
        "budget_disbursed_fcfa": None,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "Budget non chiffré dans le rapport annuel 2023.",
        "beneficiaries_total": 554,
        "women_count": 376,
        "men_count": 128,
        "youth_count": 483,
        "women_pct": 74.6,
        "youth_pct": 86.0,
        "mangroves_ha": 24.15,
        "propagules_count": 120600,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "SUCO, Affaires mondiales Canada",
        "partners_technical": "JVE Sénégal, Croix-Rouge, UGB Saint-Louis",
        "partners_local": "ADEDJI, APEDB, CCJ, Conseil Municipal des Enfants, Mairies (5 communes), ASC, GPF",
        "source_report": "RAPPORT ANNUEL 2023.pdf",
        "activities": [
            ("Caravane reboisement mangrove — 5 communes", "Reboisement Mangrove", "23–29 août 2023", "Goudomp, Simbadi Balante, Djibanar, Sédhiou, Marsassoum", "Multi-communes", 24.15, 24.15, "ha (120 600 propagules)", 504, 376, 128, 433, 100.0, "74,6 % femmes, 25,4 % hommes, 86 % jeunes"),
            ("Green Academy — Cohorte 1 (10 modules en ligne)", "Formation / Plaidoyer", "05 sept. – 05 déc. 2023", "En ligne / Sédhiou", "Sédhiou", 30, 50, "jeunes formés", 50, None, None, 50, 166.7, "Remise d'attestations en conseil environnemental"),
            ("Week-ends écologiques (3 éditions) & Île du Diable", "Reboisement Terrestre", "2023", "Écoles locales & Île du Diable", "Sédhiou", 3, 3, "week-ends", None, None, None, None, 100.0, "Reboisement scolaire, agroécologie, excursion pédagogique"),
            ("Collecte physico-chimique & cartographie SIG", "Suivi / SIG", "05–07 août 2023", "Zones mangrove Sédhiou", "Multi-communes", None, None, "campagne", None, None, None, None, 100.0, "Relevés physico-chimiques et cartographie"),
        ],
        "partners": [
            ("SUCO & Affaires mondiales Canada", "Financier", None, "Appui financier"),
            ("JVE Sénégal", "Technique", None, "Partenaire technique et préface CLEE-Climat"),
            ("Croix-Rouge", "Technique", None, "Appui secourisme et terrain"),
            ("Conseil Départemental & 5 Mairies", "Institutionnel", None, "Appui institutionnel local"),
            ("ADEDJI / APEDB / CCJ / ASC / GPF", "OCB / Local", None, "Mobilisation des volontaires"),
        ],
    },
    {
        "code": "FEM_MANG2024",
        "title": "Initiative « Femmes et Mangrove » (Mussolu Nin Mankoo)",
        "year": 2024,
        "phase_or_program": "Appui Ambassade de France",
        "status": "Clôturé",
        "start_date": "2024-01-01",
        "end_date": "2024-12-31",
        "duration_months": 12,
        "region_scope": "Région de Sédhiou",
        "zones_text": "Goudomp, Simbadi Balante, Djibanar, Sandiniéry, Diendé, Djibabouya, Diaroumé, Faoune, Bambali",
        "description": "Autonomisation climatique des femmes et restauration de mangrove : émissions radio, causeries, enquêtes ménages et plantation de Rhizophora et Avicennia.",
        "budget_planned_fcfa": 3733500.0,
        "budget_disbursed_fcfa": 3733500.0,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "Exécution budgétaire à 100 %.",
        "beneficiaries_total": 416,
        "women_count": 416,
        "men_count": 0,
        "youth_count": None,
        "women_pct": 100.0,
        "youth_pct": None,
        "mangroves_ha": 14.0,
        "propagules_count": 20300,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Ambassade de France",
        "partners_technical": "Green Sédhiou",
        "partners_local": "GPF (ex. Djibabouya), OCB locales",
        "source_report": "RAPPORT ANNUEL 2024.pdf",
        "activities": [
            ("Reboisement mangrove (Rhizophora & Avicennia)", "Reboisement Mangrove", "2024", "Zones prioritaires Sédhiou", "Multi-communes", 14.0, 14.0, "ha (20 300 plants)", 416, 416, 0, None, 100.0, "20 000 Rhizophora mangle + 300 Avicennia germinans"),
            ("Enquête ménages, 4 émissions radio, 8 causeries & 4 forums", "Sensibilisation / VADI", "2024", "Zones prioritaires Sédhiou", "Multi-communes", 712, 712, "ménages enquêtés", 416, 416, 0, None, 100.0, "4 mobilisations communautaires"),
        ],
        "partners": [
            ("Ambassade de France", "Financier", 3733500.0, "Financement complet de l'initiative"),
            ("GPF & OCB locales", "OCB / Local", None, "Mobilisation féminine (ex. Djibabouya)"),
        ],
    },
    {
        "code": "CRMG_ACFAO2024",
        "title": "ACFAO — Caravane « Nous et la Mangrove »",
        "year": 2024,
        "phase_or_program": "Action Climatique Féministe en Afrique de l'Ouest",
        "status": "Clôturé",
        "start_date": "2024-01-01",
        "end_date": "2024-12-31",
        "duration_months": 12,
        "region_scope": "Région de Sédhiou (Goudomp & Sédhiou)",
        "zones_text": "Goudomp, Sédhiou, Simbadi Balante, Djibanar, Sandiniéry, Diendé, Djibabouya, Diaroumé, Faoune, Bambali",
        "description": "Plaidoyer climatique féministe, formation de jeunes et caravane de reboisement de mangrove.",
        "budget_planned_fcfa": 3364000.0,
        "budget_disbursed_fcfa": 3364000.0,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "Exécution budgétaire à 100 %.",
        "beneficiaries_total": 1850,
        "women_count": None,
        "men_count": None,
        "youth_count": 50,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 14.0,
        "propagules_count": 49200,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "SUCO, Affaires mondiales Canada",
        "partners_technical": "JVE Sénégal (pilote), Croix-Rouge Sédhiou",
        "partners_local": "APEDB / Goudomp",
        "source_report": "RAPPORT ANNUEL 2024.pdf",
        "activities": [
            ("Caravane reboisement mangrove ACFAO", "Reboisement Mangrove", "2024", "Goudomp & Sédhiou", "Multi-communes", 14.0, 14.0, "ha (49 200 plants)", 1850, None, None, None, 100.0, "45 000 Rhizophora + 4 200 Avicennia"),
            ("Session de plaidoyer & formation de 50 jeunes", "Formation / Plaidoyer", "2024", "Sédhiou & Goudomp", "Multi-communes", 50, 50, "jeunes formés", 50, None, None, 50, 100.0, "Action Climatique Féministe"),
        ],
        "partners": [
            ("SUCO & Affaires mondiales Canada", "Financier", 3364000.0, "Bailleurs du programme ACFAO"),
            ("JVE Sénégal", "Technique", None, "Structure pilote ACFAO"),
            ("APEDB/Goudomp & Croix-Rouge Sédhiou", "OCB / Local", None, "Appui opérationnel"),
        ],
    },
    {
        "code": "JME_BKLG2024",
        "title": "Journée Mondiale de l'Environnement 2024 & Île aux Diables",
        "year": 2024,
        "phase_or_program": "Appui DREEC Sédhiou",
        "status": "Clôturé",
        "start_date": "2024-06-05",
        "end_date": "2024-06-30",
        "duration_months": 1,
        "region_scope": "Bounkiling & Sédhiou",
        "zones_text": "CFPMF Bounkiling, Île aux Diables (Sédhiou), Faoune, Diendé, Sédhiou, Djibanar",
        "description": "Reboisement de 500 plants indigènes et fruitiers dans les écoles et services publics, prestation artistique et excursion écologique.",
        "budget_planned_fcfa": 150000.0,
        "budget_disbursed_fcfa": 150000.0,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "Exécution budgétaire à 100 %.",
        "beneficiaries_total": 150,
        "women_count": None,
        "men_count": None,
        "youth_count": 150,
        "women_pct": None,
        "youth_pct": 100.0,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 500,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "DREEC Sédhiou",
        "partners_technical": "DREEC Sédhiou",
        "partners_local": "Club Changement Climatique du CFPMF Bounkiling",
        "source_report": "RAPPORT ANNUEL 2024.pdf",
        "activities": [
            ("Reboisement de 500 plantes indigènes & fruitiers", "Reboisement Terrestre", "Juin 2024", "Faoune, Diendé, Sédhiou, Djibanar", "Multi-communes", 500, 500, "plants", 150, None, None, 150, 100.0, "Palmiers, citronniers, anacardiers, caïlcédrats, manguiers, papayers"),
        ],
        "partners": [
            ("DREEC Sédhiou", "Institutionnel", 150000.0, "Financement et appui technique"),
            ("Club Climat CFPMF Bounkiling", "OCB / Local", None, "Animation artistique et jeunes"),
        ],
    },
    {
        "code": "SEP_SVV2030",
        "title": "Suivi-Évaluation des plantations — Sédhiou Ville Verte 2030",
        "year": 2024,
        "phase_or_program": "Subvention Mairie de Sédhiou",
        "status": "Planifié",
        "start_date": "2024-01-01",
        "end_date": "2024-12-31",
        "duration_months": 12,
        "region_scope": "Commune de Sédhiou",
        "zones_text": "Commune de Sédhiou",
        "description": "Ligne dédiée au suivi-évaluation des plantations communales dans le cadre de Sédhiou Ville Verte Horizon 2030.",
        "budget_planned_fcfa": 50000.0,
        "budget_disbursed_fcfa": 0.0,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 0.0,
        "budget_note": "50 000 FCFA disponibles / non décaissés à la clôture 2024.",
        "beneficiaries_total": None,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Mairie de Sédhiou",
        "partners_technical": "Green Sédhiou",
        "partners_local": "Mairie de Sédhiou",
        "source_report": "RAPPORT ANNUEL 2024.pdf",
        "activities": [],
        "partners": [
            ("Mairie de Sédhiou", "Institutionnel", 50000.0, "Subvention communale prévue"),
        ],
    },
    {
        "code": "CLIMAT_ELLES_2025",
        "title": "Climat & Elles (Édition 2025)",
        "year": 2025,
        "phase_or_program": "Fonds propres & Leadership Féminin",
        "status": "Clôturé",
        "start_date": "2025-01-01",
        "end_date": "2025-06-30",
        "duration_months": 6,
        "region_scope": "Région de Sédhiou",
        "zones_text": "Communes de Sédhiou et Bambali",
        "description": "Ateliers de formation sur le leadership féminin et les changements climatiques ; campagnes de reboisement et restauration communautaire de la mangrove.",
        "budget_planned_fcfa": 200000.0,
        "budget_disbursed_fcfa": 200000.0,
        "budget_eur": None,
        "own_contribution_fcfa": 200000.0,
        "execution_rate_pct": 100.0,
        "budget_note": "Financement intégral sur fonds propres Green Sédhiou ; bénéficiaires inclus dans le bilan global 2025 (20 750).",
        "beneficiaries_total": None,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Fonds propres Green Sédhiou",
        "partners_technical": "CME Sédhiou",
        "partners_local": "Communes de Sédhiou et Bambali",
        "source_report": "RAPPORT ANNUEL 2025.pdf",
        "activities": [
            ("Ateliers formation leadership féminin & changements climatiques", "Formation / Plaidoyer", "2025", "Sédhiou & Bambali", "Sédhiou / Bambali", None, None, "ateliers", None, None, None, None, 100.0, "Inclus dans bilan consolidé 2025"),
            ("Campagnes de reboisement et restauration communautaire de la mangrove", "Reboisement Mangrove", "2025", "Sédhiou & Bambali (Bouno)", "Sédhiou / Bambali", None, None, "campagnes (volume non chiffré au rapport 2025)", None, None, None, None, 100.0, "RAPPORT ANNUEL 2025.pdf p. 5 & p. 8"),
        ],
        "partners": [
            ("Green Sédhiou (Fonds propres)", "Financier", 200000.0, "Autofinancement"),
            ("CME Sédhiou", "Technique", None, "Appui technique"),
        ],
    },
    {
        "code": "ECO_CUISSON_2025",
        "title": "Eco-Cuisson Féminin",
        "year": 2025,
        "phase_or_program": "Énergie Propre & Mangrove",
        "status": "Clôturé",
        "start_date": "2025-01-01",
        "end_date": "2025-08-31",
        "duration_months": 8,
        "region_scope": "Région de Sédhiou",
        "zones_text": "Marsassoum, Diendé, Djibanar et Goudomp",
        "description": "Enquêtes socio-économiques, cartographie des zones reboisées, restauration mangrove, VADI, forums communautaires et laboratoires d'éco-cuisson.",
        "budget_planned_fcfa": 5118000.0,
        "budget_disbursed_fcfa": 5118000.0,
        "budget_eur": None,
        "own_contribution_fcfa": 248000.0,
        "execution_rate_pct": 100.0,
        "budget_note": "Humanity & Inclusion : 4 870 000 FCFA ; Fonds propres : 248 000 FCFA.",
        "beneficiaries_total": None,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Humanity & Inclusion, Green Sédhiou (fonds propres)",
        "partners_technical": "GPF & Collectivités",
        "partners_local": "Communes de Marsassoum, Diendé, Djibanar, Goudomp",
        "source_report": "RAPPORT ANNUEL 2025.pdf",
        "activities": [
            ("Enquêtes socio-économiques, SIG, VADI & labos éco-cuisson (foyers améliorés)", "Éco-cuisson / Équipements", "2025", "Marsassoum, Diendé, Djibanar, Goudomp", "Multi-communes", None, None, "laboratoires & foyers améliorés (non chiffré)", None, None, None, None, 100.0, "Promotion et diffusion des foyers améliorés (RAPPORT ANNUEL 2025.pdf p. 5 & p. 8)"),
            ("Restauration de la mangrove & cartographie des zones reboisées", "Reboisement Mangrove", "2025", "Marsassoum, Diendé, Djibanar, Goudomp", "Multi-communes", None, None, "campagnes (non chiffré au rapport 2025)", None, None, None, None, 100.0, "RAPPORT ANNUEL 2025.pdf p. 5 & p. 8"),
        ],
        "partners": [
            ("Humanity & Inclusion", "Financier", 4870000.0, "Partenaire financier principal"),
            ("GPF & Collectivités territoriales", "OCB / Local", None, "Appui technique et communautaire"),
        ],
    },
    {
        "code": "COMMUNITY_2025",
        "title": "Community Projet",
        "year": 2025,
        "phase_or_program": "Économie Circulaire & Jeunes Filles",
        "status": "Clôturé",
        "start_date": "2025-01-01",
        "end_date": "2025-03-31",
        "duration_months": 3,
        "region_scope": "Région de Sédhiou",
        "zones_text": "Sansamba, Bona, Bambali et Djiredji",
        "description": "Ateliers pratiques de gestion des déchets (recyclage de pneus usés en bancs écologiques et poubelles), reboisement et sensibilisation des jeunes filles leaders.",
        "budget_planned_fcfa": 6000000.0,
        "budget_disbursed_fcfa": 6000000.0,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "Financement Casades (6 000 000 FCFA).",
        "beneficiaries_total": None,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Casades (et Batonga mentionné au bilan)",
        "partners_technical": "Club des Jeunes Filles Leaders, Collectivités",
        "partners_local": "Communes de Sansamba, Bona, Bambali, Djiredji",
        "source_report": "RAPPORT ANNUEL 2025.pdf",
        "activities": [
            ("Recyclage de pneus usés en bancs écologiques & poubelles de tri", "Éco-cuisson / Équipements", "2025", "Sansamba, Bona, Bambali, Djiredji", "Multi-communes", None, None, "bancs & poubelles (non chiffré)", None, None, None, None, 100.0, "Ateliers pratiques de gestion des déchets (RAPPORT ANNUEL 2025.pdf p. 5 & p. 8)"),
            ("Campagnes de reboisement communautaire (Community Projet)", "Reboisement Terrestre", "2025", "Sansamba, Bona, Bambali, Djiredji", "Multi-communes", None, None, "reboisement (non chiffré)", None, None, None, None, 100.0, "RAPPORT ANNUEL 2025.pdf p. 5"),
        ],
        "partners": [
            ("Casades", "Financier", 6000000.0, "Bailleur du projet"),
            ("Batonga", "Technique", None, "Partenaire cité dans le bilan 2025"),
            ("Club des Jeunes Filles Leaders", "OCB / Local", None, "Sensibilisation et animation"),
        ],
    },
    {
        "code": "SENEYA_OH_2025",
        "title": "Projet SENEYA / One Health (An 1 — 2025)",
        "year": 2025,
        "phase_or_program": "Initiative Une Seule Santé (24 mois)",
        "status": "En cours",
        "start_date": "2025-01-01",
        "end_date": "2026-12-31",
        "duration_months": 24,
        "region_scope": "Région de Sédhiou",
        "zones_text": "Communes de Sédhiou et Djiredji",
        "description": "Visites à domicile (VADI), causeries, émissions radio, restauration de mangrove, laboratoires Santé Unique et valorisation des pratiques sanitaires et environnementales.",
        "budget_planned_fcfa": 13385204.74,
        "budget_disbursed_fcfa": 13385204.74,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "Budget Année 1 financé par Solthis : 13 385 204,74 FCFA.",
        "beneficiaries_total": None,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Solthis",
        "partners_technical": "Collectivités & Groupe Femmes Ressources",
        "partners_local": "Communes de Sédhiou et Djiredji",
        "source_report": "RAPPORT ANNUEL 2025.pdf",
        "activities": [
            ("VADI, causeries, émissions radio & labos Santé Unique", "Sensibilisation / VADI", "2025", "Sédhiou & Djiredji", "Sédhiou / Djiredji", None, None, "VADI & labos", None, None, None, None, 100.0, "Année 1 du programme de 24 mois"),
            ("Restauration de la mangrove & reboisement (SENEYA An 1)", "Reboisement Mangrove", "2025", "Sédhiou & Djiredji", "Sédhiou / Djiredji", None, None, "campagnes (non chiffré)", None, None, None, None, 100.0, "Berge du fleuve Sédhiou & Djiredji (RAPPORT ANNUEL 2025.pdf p. 4-6)"),
        ],
        "partners": [
            ("Solthis", "Financier", 13385204.74, "Financement Année 1"),
            ("Collectivités & Groupe Femmes Ressources", "OCB / Local", None, "Relais communautaires"),
        ],
    },
    {
        "code": "RACINES_RES_2025",
        "title": "Racines & Résilience",
        "year": 2025,
        "phase_or_program": "Plaidoyer Climatique & COP Locale",
        "status": "Clôturé",
        "start_date": "2025-01-01",
        "end_date": "2025-06-30",
        "duration_months": 6,
        "region_scope": "Casamance (Sédhiou, Ziguinchor, Kolda)",
        "zones_text": "Sédhiou, Goudomp, Ziguinchor, Kolda, Îles de Carabane, Kagnobon, Médina Wandifa, Médina Yoro Foulah",
        "description": "Formations en plaidoyer et lobbying climat/genre, camps d'adaptation, COP Locale, Ndadjès écologiques, marches pour le climat et reboisement avec 15 OSC.",
        "budget_planned_fcfa": 15918750.0,
        "budget_disbursed_fcfa": 15918750.0,
        "budget_eur": None,
        "own_contribution_fcfa": 600000.0,
        "execution_rate_pct": 100.0,
        "budget_note": "Ambassade des Pays-Bas : 15 318 750 FCFA ; Fonds propres : 600 000 FCFA.",
        "beneficiaries_total": None,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Ambassade des Pays-Bas, Green Sédhiou (fonds propres)",
        "partners_technical": "JVE Sénégal, CME Sédhiou",
        "partners_local": "15 OSC locales (UES, ADET, GFR, SAF, AJAS, APEB/Goudomp, ADD/Bouno, Agir Environnement, Carrefour Solidarité, A3C-ZIG, SOS Environnement, Vision Citoyenne, GIE Femmes Carabane...)",
        "source_report": "RAPPORT ANNUEL 2025.pdf",
        "activities": [
            ("Organisation COP Locale, camps d'adaptation & Ndadjès écologiques", "Formation / Plaidoyer", "2025", "Casamance", "Multi-régions", 15, 15, "OSC mobilisées", None, None, None, None, 100.0, "Plaidoyer climat/genre et marches pour le climat"),
            ("Marches pour le climat & campagnes de reboisement (Racines & Résilience)", "Reboisement Terrestre", "2025", "Sédhiou, Goudomp, Ziguinchor, Kolda", "Casamance", None, None, "reboisement (non chiffré)", None, None, None, None, 100.0, "RAPPORT ANNUEL 2025.pdf p. 5 & p. 8"),
        ],
        "partners": [
            ("Ambassade des Pays-Bas", "Financier", 15318750.0, "Bailleur principal"),
            ("JVE Sénégal & CME Sédhiou", "Technique", None, "Partenaires techniques"),
            ("15 OSC de Casamance", "OCB / Local", None, "Réseau territorial de mise en œuvre"),
        ],
    },
    {
        "code": "SENEYA_OH_2026",
        "title": "Projet SENEYA — « Une Seule Santé » (Mi-Parcours 2026)",
        "year": 2026,
        "phase_or_program": "One Health / AFD - Sanofi - Solthis",
        "status": "En cours",
        "start_date": "2026-01-01",
        "end_date": "2026-12-31",
        "duration_months": 12,
        "region_scope": "Région de Sédhiou & Dakar (Taskforce)",
        "zones_text": "Sédhiou, Goudomp, Djiredji, Bacoum, Tambana, Manconomba & Dakar (Task Force One Health)",
        "description": "845 VADI hygiène/tri/zoonoses, 10 émissions radio interactives, Journées Internationales, restauration mangrove et déploiement de 736 poubelles & corbeilles (300 mi-parcours + 436 dotation scolaire Déc. 2026 avec l'Amicale CRD).",
        "budget_planned_fcfa": 26192453.0,
        "budget_disbursed_fcfa": 26192453.0,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "Tableau répartition 2026 : 26 192 453 FCFA (62,13 %). Fiche détaillée dans le même document : 29 706 335 FCFA. Bénéficiaires inclus dans le total consolidé 2026 (8 136).",
        "beneficiaries_total": None,
        "women_count": None,
        "men_count": None,
        "youth_count": None,
        "women_pct": None,
        "youth_pct": None,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 150,
        "improved_stoves_count": 0,
        "eco_bins_count": 736,
        "partners_financial": "AFD (Agence Française de Développement), Sanofi",
        "partners_technical": "Solthis, Amicale du CRD de Sédhiou",
        "partners_local": "Collectivités territoriales (Sédhiou, Goudomp, Djiredji), 21 structures scolaires actives (+ CEM Montagne Rouge & CEM 3), OCB locales",
        "source_report": "Rapport Annuel 2026 GREEN SEDHIOU.docx + BL Amicale CRD et GREEN SEDHIOU.pdf (BLG-SENEYA-2026-12)",
        "activities": [
            ("845 Visites à Domicile Intégrées (VADI)", "Sensibilisation / VADI", "2026", "Sédhiou & Djiredji", "Sédhiou / Djiredji", 845, 845, "VADI", None, None, None, None, 100.0, "Hygiène, tri des déchets et prévention des zoonoses"),
            ("10 émissions radio interactives & Task Force Dakar", "Sensibilisation / VADI", "2026", "Sédhiou / Dakar", "Sédhiou / Dakar", 10, 10, "émissions", None, None, None, None, 100.0, "Sensibilisation de masse et plaidoyer national"),
            ("Déploiement de 300 poubelles (240L, 120L, 30L)", "Éco-cuisson / Équipements", "2026", "Stades, marché, écoles, ménages", "Sédhiou / Goudomp", 300, 300, "poubelles", None, None, None, None, 100.0, "20x 240L + 40x 120L + 240x 30L (bilan équipements 2026)"),
            ("Dotation scolaire Déc. 2026 (BLG-SENEYA-2026-12) : 436 poubelles & corbeilles (21 écoles)", "Éco-cuisson / Équipements", "2026-12", "Sédhiou, Goudomp, Djiredji, Bacoum, Tambana, Bougbo, Boudie Samine, Manconomba, Diounkouya, Boussimbalo", "Sédhiou / Goudomp / Djiredji", 436, 436, "poubelles/corbeilles", None, None, None, None, 100.0, "14 poubelles 240L + 37 poubelles 120L + 385 corbeilles 60L — Amicale CRD × Green Sédhiou"),
            ("Dotation scolaire Déc. 2026 : 150 plantes, 150 gabions & 20 bancs écologiques", "Reboisement Terrestre", "2026-12", "Sédhiou, Djiredji, Bacoum, Tambana, Manconomba", "Sédhiou / Djiredji", 150, 150, "plantes (+150 gabions, 20 bancs)", None, None, None, None, 100.0, "756 unités au total sur 21 structures actives (BLG-SENEYA-2026-12)"),
        ],
        "partners": [
            ("AFD & Sanofi", "Financier", 26192453.0, "Bailleurs du programme SENEYA"),
            ("Solthis", "Technique", None, "Appui technique One Health"),
            ("Amicale du CRD de Sédhiou", "Institutionnel", None, "Co-organisation dotation scolaire Déc. 2026 (BLG-SENEYA-2026-12 : 756 unités)"),
        ],
    },
    {
        "code": "RECAP_LLA_2026",
        "title": "RECAP-LLA : Résilience Climatique par l'Agroécologie et l'Énergie Propre",
        "year": 2026,
        "phase_or_program": "Accord N° 9803 — Micro-Grants GA LLA",
        "status": "En cours",
        "start_date": "2026-08-05",
        "end_date": "2026-09-30",
        "duration_months": 2,
        "region_scope": "Région de Sédhiou (Goudomp & Djibanar)",
        "zones_text": "Djibanar, Goudomp (+ démonstrations Marsassoum et Diendé cités au bilan 2026)",
        "description": "Principes LLA, jardin scolaire agroécologique au Lycée de Djibanar, restauration de 8 ha de mangrove (40 000 propagules) et distribution de 100 foyers améliorés.",
        "budget_planned_fcfa": 6005634.0,
        "budget_disbursed_fcfa": 5451416.0,
        "budget_eur": 8500.0,
        "own_contribution_fcfa": 430000.0,
        "execution_rate_pct": 90.0,
        "budget_note": "Subvention brute ENDA/IIED : 5 575 634 FCFA (8 500 €, retenue BRS 5 % = 278 782 FCFA, net 5 296 852 FCFA) + apport propre 430 000 FCFA. 90 % dépensés à mi-parcours (100 % sur modèle financier GA LLA).",
        "beneficiaries_total": 329,
        "women_count": 240,
        "men_count": 89,
        "youth_count": 89,
        "women_pct": 73.0,
        "youth_pct": 27.0,
        "mangroves_ha": 8.0,
        "propagules_count": 40000,
        "plants_count": 0,
        "improved_stoves_count": 100,
        "eco_bins_count": 0,
        "partners_financial": "ENDA Énergie, IIED (Consortium GA LLA), Green Sédhiou (430 000 FCFA)",
        "partners_technical": "ENDA Énergie, IIED",
        "partners_local": "APEB/Goudomp, Quartier Challenge Vert (Djibanar), Lycée de Djibanar, Comités villageois de pêcheurs",
        "source_report": "Rapport d'Activité à Mi-Parcours RECAP-LLA.pdf",
        "activities": [
            ("Atelier présentation 8 principes LLA à Goudomp", "Formation / Plaidoyer", "08 août 2026", "Goudomp", "Goudomp", 30, 30, "participants", 30, 18, 12, 10, 100.0, "18 femmes, 12 hommes, 10 jeunes <25 ans"),
            ("Causeries sensibilisation climat (Goudomp & Djibanar)", "Sensibilisation / VADI", "15 août 2026", "Goudomp & Djibanar", "Goudomp / Djibanar", 60, 60, "participants", 60, 45, 15, 25, 100.0, "45 femmes, 15 hommes, 25 jeunes <25 ans"),
            ("Aménagement jardin scolaire Lycée de Djibanar", "Reboisement Terrestre", "01 oct. 2026", "Lycée de Djibanar", "Djibanar", 45, 45, "élèves & enseignants", 45, None, None, 40, 100.0, "40 élèves + 5 enseignants formés"),
            ("Campagnes reboisement mangrove (Djibanar & Goudomp)", "Reboisement Mangrove", "22 août & 06 sept. 2026", "Djibanar & Goudomp", "Djibanar / Goudomp", 8.0, 8.0, "ha (40 000 propagules)", 124, 84, 40, 65, 100.0, "84 femmes, 40 hommes, 65 jeunes"),
            ("Démonstrations culinaires & remise 100 foyers améliorés", "Éco-cuisson / Équipements", "06 sept. & 01 oct. 2026", "Djibanar & Goudomp", "Djibanar / Goudomp", 100, 100, "foyers distribués", 115, 95, 20, 25, 100.0, "95 femmes, 20 hommes"),
        ],
        "partners": [
            ("ENDA Énergie & IIED (GA LLA)", "Financier", 5575634.0, "Subvention brute Accord N° 9803 (8 500 €)"),
            ("APEB / Goudomp", "OCB / Local", None, "Partenaire local à Goudomp"),
            ("Quartier Challenge Vert & Lycée Djibanar", "OCB / Local", None, "Partenaires locaux à Djibanar"),
        ],
    },
    {
        "code": "DIENDE_MANG_2026",
        "title": "Restauration des Mangroves / Sous-Projet Vert Commune de Diendé",
        "year": 2026,
        "phase_or_program": "Projet P175325 / Crédit N° 70400-SN (PDEC)",
        "status": "En cours",
        "start_date": "2026-08-01",
        "end_date": "2026-09-30",
        "duration_months": 2,
        "region_scope": "Région de Sédhiou — Commune de Diendé",
        "zones_text": "8 villages de Diendé : Bacoum, Kounayan Diola, Kounayan Mancagne, Kounayan Mandingue, Séfa, Diendé, Sitaba, Mandina Findiféto",
        "description": "Géoréférencement SIG (UTM 28N) et reboisement participatif de Rhizophora racemosa par piquetage au cordeau 1m × 1m dans 8 villages riverains.",
        "budget_planned_fcfa": 9600000.0,
        "budget_disbursed_fcfa": 7115000.0,
        "budget_eur": 14635.0,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 74.1,
        "budget_note": "7 115 000 FCFA engagés au 30 sept. 2026 (74,1 %). Rapport Diendé : 16,70 ha / 167 000 propagules (note : bilan consolidé 2026 attribue 40,7 ha / 407 000 propagules).",
        "beneficiaries_total": 1000,
        "women_count": 650,
        "men_count": 350,
        "youth_count": 250,
        "women_pct": 65.0,
        "youth_pct": 25.0,
        "mangroves_ha": 16.7,
        "propagules_count": 167000,
        "plants_count": 0,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "Banque Mondiale, PDEC (Projet de Développement Économique de la Casamance)",
        "partners_technical": "Panafricare, Green Sédhiou",
        "partners_local": "8 OCB des villages de la commune de Diendé",
        "source_report": "Rapport d'Activité - Restauration Mangroves Diendé.docx",
        "activities": [
            ("Cartographie SIG (UTM 28N) & piquetage cordeau 1m×1m", "Suivi / SIG", "08–10 sept. 2026", "8 villages de Diendé", "Diendé", 16.0, 16.7, "ha géoréférencés", None, None, None, None, 104.0, "Objectif 16 ha dépassé (104 %)"),
            ("Reboisement mangrove (100 sacs / 167 000 propagules)", "Reboisement Mangrove", "Sept. 2026 (8 journées)", "Bacoum, Kounayan (3), Séfa, Diendé, Sitaba, Mandina Findiféto", "Diendé", 16.0, 16.7, "ha (167 000 propagules)", 1000, 650, 350, 250, 104.0, "Rhizophora racemosa + remise de 8 kits d'outillage"),
        ],
        "partners": [
            ("Banque Mondiale & PDEC", "Financier", 9600000.0, "Crédit N° 70400-SN / Projet P175325"),
            ("Panafricare", "Technique", None, "Partenaire technique"),
            ("8 OCB villageoises de Diendé", "OCB / Local", None, "Mise en œuvre communautaire"),
        ],
    },
    {
        "code": "CLIMAT_ELLES_2026",
        "title": "Climat & Elles — Leadership Féminin et Climat (2026)",
        "year": 2026,
        "phase_or_program": "Action Jeunes Filles & Vagues de Chaleur",
        "status": "En cours",
        "start_date": "2026-01-01",
        "end_date": "2026-12-31",
        "duration_months": 12,
        "region_scope": "Commune de Sédhiou",
        "zones_text": "CEM Amadou Mapathé Diagne, stades de Sédhiou, Île du Diable, Santassou 1 et Moricounda 1",
        "description": "Formation de 25 jeunes filles leaders (Fresques Climatiques), bancs écologiques recyclés, bornes fontaines & gourdes contre les vagues de chaleur, mangrove à l'Île du Diable.",
        "budget_planned_fcfa": 785000.0,
        "budget_disbursed_fcfa": 785000.0,
        "budget_eur": None,
        "own_contribution_fcfa": 0,
        "execution_rate_pct": 100.0,
        "budget_note": "785 000 FCFA (1,87 %) au tableau récapitulatif 2026 ; 820 000 FCFA sur la fiche détaillée du même document.",
        "beneficiaries_total": 25,
        "women_count": 25,
        "men_count": 0,
        "youth_count": 25,
        "women_pct": 100.0,
        "youth_pct": 100.0,
        "mangroves_ha": 0.0,
        "propagules_count": 0,
        "plants_count": 500,
        "improved_stoves_count": 0,
        "eco_bins_count": 0,
        "partners_financial": "CJS (Consortium Jeunesse Sénégal), DECLIC, YAKAAR JC",
        "partners_technical": "Commune de Sédhiou, Green Sédhiou",
        "partners_local": "CEM Amadou Mapathé Diagne, quartiers Santassou 1 & Moricounda 1",
        "source_report": "Rapport Annuel 2026 GREEN SEDHIOU.docx",
        "activities": [
            ("Formation 25 jeunes filles leaders (Fresques Climatiques)", "Formation / Plaidoyer", "2026", "Commune de Sédhiou", "Sédhiou", 25, 25, "filles leaders", 25, 25, 0, 25, 100.0, "Leadership féminin et changement climatique"),
            ("Bancs écologiques, bornes fontaines & reboisement quartiers", "Reboisement Terrestre", "2026", "CEM A.M. Diagne, stades, Île du Diable, Santassou 1, Moricounda 1", "Sédhiou", 500, 500, "plants/fruitiers", None, None, None, None, 100.0, "Action Vagues de Chaleur & restauration mangrove Île du Diable"),
        ],
        "partners": [
            ("CJS / DECLIC / YAKAAR JC", "Financier", 785000.0, "Partenaires d'appui"),
            ("Commune de Sédhiou", "Institutionnel", None, "Collectivité partenaire"),
        ],
    },
]

PROJECT_LINKS_SEED = {
    "FEM_MANG2024": [
        ("Facebook", "Identification des sites et Cartographie des surfaces à reboiser", "https://www.facebook.com/share/p/1DNXZaa22D/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("X (Twitter)", "Identification des sites et Cartographie des surfaces à reboiser", "https://twitter.com/green_sedhiou/status/1841030046275768425?s=19", "Rapport Annuel 2024 (p. 9)"),
        ("YouTube", "Identification des sites et Cartographie des surfaces à reboiser (Short)", "https://youtube.com/shorts/JpUCynzInro?si=eCHuLIgQXjkLxtU7", "Rapport Annuel 2024 (p. 9)"),
        ("Facebook", "Campagne digitale — Femmes et Mangrove", "https://www.facebook.com/share/p/19qSJewvpQ/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("YouTube", "Campagne digitale — Vidéo de sensibilisation", "https://youtu.be/QqhIfuXjUdk?si=aHCcuDL2kmbLpe2Y", "Rapport Annuel 2024 (p. 9)"),
        ("Facebook", "Causeries communautaires", "https://www.facebook.com/share/p/15nKGuH1aC/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("X (Twitter)", "Causeries communautaires", "https://twitter.com/green_sedhiou/status/1842868349874643450?s=19", "Rapport Annuel 2024 (p. 9)"),
        ("Facebook", "Émissions radios", "https://www.facebook.com/share/p/1DxWJm3F11/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("X (Twitter)", "Émissions radios", "https://twitter.com/FossarDabo/status/1830607336173650225?s=19", "Rapport Annuel 2024 (p. 9)"),
        ("YouTube", "Émissions radios", "https://youtu.be/T_q3IAwcoto?si=DaYVQjDK6oQVQTF8", "Rapport Annuel 2024 (p. 9)"),
        ("Facebook", "Forums communautaires", "https://www.facebook.com/share/p/18SHiTZ6Lu/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("X (Twitter)", "Forums communautaires", "https://twitter.com/green_sedhiou/status/1845918303488782829?s=19", "Rapport Annuel 2024 (p. 9)"),
        ("Facebook", "Restauration de la mangrove", "https://www.facebook.com/share/p/1BKdYatNcJ/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("X (Twitter)", "Restauration de la mangrove", "https://twitter.com/green_sedhiou/status/1847917784052781115?s=19", "Rapport Annuel 2024 (p. 9)"),
    ],
    "CRMG_ACFAO2024": [
        ("Facebook", "Formations (Plaidoyer, Changement Climatique)", "https://www.facebook.com/share/p/19rwiB2sEU/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("X (Twitter)", "Formations (Plaidoyer, Changement Climatique)", "https://twitter.com/green_sedhiou/status/1834970558951195017?s=19", "Rapport Annuel 2024 (p. 9)"),
    ],
    "JME_BKLG2024": [
        ("Facebook", "Célébration de la Journée Mondiale de l'Environnement (1)", "https://www.facebook.com/share/p/18HfuJa9c8/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
        ("Facebook", "Célébration de la Journée Mondiale de l'Environnement (2)", "https://www.facebook.com/share/p/1JrDo7LL31/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
    ],
    "SEP_SVV2030": [
        ("Facebook", "Suivi-Évaluation des surfaces reboisées", "https://www.facebook.com/share/p/19xvxzTQiS/?mibextid=qi2Omg", "Rapport Annuel 2024 (p. 9)"),
    ],
    "RECAP_LLA_2026": [
        ("Facebook", "Activités terrain RECAP-LLA (Publication 1)", "https://www.facebook.com/share/p/1CNAVVKkcg/", "Rapport Mi-Parcours RECAP-LLA"),
        ("Facebook", "Activités terrain RECAP-LLA (Publication 2)", "https://www.facebook.com/share/p/189rVQA4vF/", "Rapport Mi-Parcours RECAP-LLA"),
        ("Facebook", "Activités terrain RECAP-LLA (Publication 3)", "https://www.facebook.com/share/p/18aRGsYvno/", "Rapport Mi-Parcours RECAP-LLA"),
        ("LinkedIn", "Principes de l'Adaptation Pilotée Localement (GA-LLA)", "https://www.linkedin.com/posts/association-green-sedhiou-%F0%9F%87%B8%F0%9F%87%B3-s%C3%A9n%C3%A9gal-387444162_gaabrlla-gaabrlla-principes-activity-7499425462205739008-Y7G3", "Rapport Mi-Parcours RECAP-LLA"),
        ("LinkedIn", "Quartier Vert Challenge (GA-LLA)", "https://www.linkedin.com/posts/association-green-sedhiou-%F0%9F%87%B8%F0%9F%87%B3-s%C3%A9n%C3%A9gal-387444162_gaabrlla-quartiervertchallenge-activity-7495211529521414144-0m4i", "Rapport Mi-Parcours RECAP-LLA"),
        ("LinkedIn", "Activités Djibanar & Goudomp (GA-LLA)", "https://www.linkedin.com/posts/association-green-sedhiou-%F0%9F%87%B8%F0%9F%87%B3-s%C3%A9n%C3%A9gal-387444162_gaabrlla-djibanar-goudomp-activity-7494638696617496576-e0i4", "Rapport Mi-Parcours RECAP-LLA"),
    ],
}


def seed_all():
    init_schema()
    with db_cursor(dict_cursor=False, commit=True) as cur:
        # 1. Seed Users (from environment / .env, never hardcoded in Git)
        for uname, fname, pwd, role, org in get_users_seed():
            cur.execute("SELECT id, password_hash, password_plain FROM users WHERE username = %s;", (uname,))
            existing_u = cur.fetchone()
            if not existing_u:
                cur.execute(
                    """
                    INSERT INTO users (username, full_name, password_hash, password_plain, role, organization)
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    (uname, fname, generate_password_hash(pwd), pwd, role, org),
                )
            elif existing_u[2] is None and check_password_hash(existing_u[1], pwd):
                cur.execute("UPDATE users SET password_plain = %s WHERE id = %s;", (pwd, existing_u[0]))

        # 2. Seed Annual Summaries
        for row in ANNUAL_SUMMARIES:
            cur.execute(
                """
                INSERT INTO annual_summaries (
                    year, report_title, zones_count_label, beneficiaries_official,
                    women_pct, youth_pct, budget_official_fcfa, budget_official_eur,
                    mangroves_ha_official, propagules_official, partners_count_label, notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (year) DO NOTHING;
                """,
                row,
            )

        # 3. Seed Projects + Activities + Partners
        inserted = 0
        sync_codes = {
            "SENEYA_OH_2026",
            "CLIMAT_ELLES_2025",
            "ECO_CUISSON_2025",
            "COMMUNITY_2025",
            "SENEYA_OH_2025",
            "RACINES_RES_2025",
        }
        for p in PROJECTS_SEED:
            cur.execute("SELECT id FROM projects WHERE code = %s;", (p["code"],))
            existing_proj = cur.fetchone()
            if existing_proj:
                if p["code"] not in sync_codes:
                    continue
                project_id = existing_proj[0]
                cur.execute(
                    """
                    UPDATE projects SET
                        zones_text = %s, description = %s,
                        plants_count = GREATEST(COALESCE(plants_count, 0), %s),
                        eco_bins_count = GREATEST(COALESCE(eco_bins_count, 0), %s),
                        partners_technical = %s, partners_local = %s, source_report = %s
                    WHERE id = %s;
                    """,
                    (
                        p["zones_text"], p["description"], p["plants_count"], p["eco_bins_count"],
                        p["partners_technical"], p["partners_local"], p["source_report"], project_id,
                    ),
                )
                for act in p["activities"]:
                    cur.execute("SELECT id FROM activities WHERE project_id = %s AND title = %s;", (project_id, act[0]))
                    if not cur.fetchone():
                        cur.execute(
                            """
                            INSERT INTO activities (
                                project_id, title, category, activity_date, locality, commune,
                                target_value, achieved_value, unit, participants_count,
                                women_count, men_count, youth_count, execution_pct, notes
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                            """,
                            (project_id, *act),
                        )
                cur.execute(
                    "DELETE FROM activities WHERE project_id = %s AND title IN (%s, %s, %s);",
                    (
                        project_id,
                        "Ateliers leadership féminin & climat + restauration mangrove",
                        "Enquêtes socio-économiques, SIG, VADI & labos éco-cuisson",
                        "Recyclage de pneus usés (bancs écologiques & poubelles)",
                    ),
                )
                for part in p["partners"]:
                    cur.execute("SELECT id FROM project_partners WHERE project_id = %s AND partner_name = %s;", (project_id, part[0]))
                    if not cur.fetchone():
                        cur.execute(
                            """
                            INSERT INTO project_partners (
                                project_id, partner_name, partner_type, contribution_fcfa, notes
                            )
                            VALUES (%s, %s, %s, %s, %s);
                            """,
                            (project_id, *part),
                        )
                continue
            cur.execute(
                """
                INSERT INTO projects (
                    code, title, year, phase_or_program, status, start_date, end_date,
                    duration_months, region_scope, zones_text, description,
                    budget_planned_fcfa, budget_disbursed_fcfa, budget_eur,
                    own_contribution_fcfa, execution_rate_pct, budget_note,
                    beneficiaries_total, women_count, men_count, youth_count,
                    women_pct, youth_pct, mangroves_ha, propagules_count, plants_count,
                    improved_stoves_count, eco_bins_count, partners_financial,
                    partners_technical, partners_local, source_report
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                RETURNING id;
                """,
                (
                    p["code"], p["title"], p["year"], p["phase_or_program"], p["status"],
                    p["start_date"], p["end_date"], p["duration_months"], p["region_scope"],
                    p["zones_text"], p["description"], p["budget_planned_fcfa"],
                    p["budget_disbursed_fcfa"], p["budget_eur"], p["own_contribution_fcfa"],
                    p["execution_rate_pct"], p["budget_note"], p["beneficiaries_total"],
                    p["women_count"], p["men_count"], p["youth_count"], p["women_pct"],
                    p["youth_pct"], p["mangroves_ha"], p["propagules_count"], p["plants_count"],
                    p["improved_stoves_count"], p["eco_bins_count"], p["partners_financial"],
                    p["partners_technical"], p["partners_local"], p["source_report"],
                ),
            )
            project_id = cur.fetchone()[0]
            inserted += 1

            for act in p["activities"]:
                cur.execute(
                    """
                    INSERT INTO activities (
                        project_id, title, category, activity_date, locality, commune,
                        target_value, achieved_value, unit, participants_count,
                        women_count, men_count, youth_count, execution_pct, notes
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (project_id, *act),
                )

            for part in p["partners"]:
                cur.execute(
                    """
                    INSERT INTO project_partners (
                        project_id, partner_name, partner_type, contribution_fcfa, notes
                    )
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (project_id, *part),
                )

        # 4. Seed Social / Activity Links from official reports
        cur.execute("SELECT id, code FROM projects;")
        code_to_id = {r[1]: r[0] for r in cur.fetchall()}
        for code, links in PROJECT_LINKS_SEED.items():
            pid = code_to_id.get(code)
            if not pid:
                continue
            for platform, activity_label, url, notes in links:
                cur.execute(
                    "SELECT id FROM project_links WHERE project_id = %s AND url = %s;",
                    (pid, url),
                )
                if not cur.fetchone():
                    cur.execute(
                        """
                        INSERT INTO project_links (project_id, platform, activity_label, url, notes)
                        VALUES (%s, %s, %s, %s, %s);
                        """,
                        (pid, platform, activity_label, url, notes),
                    )

    print(f"Seed terminé : {inserted} nouveaux projets insérés.")


if __name__ == "__main__":
    seed_all()
