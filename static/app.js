const USER = window.CURRENT_USER || {};
const CAN_EDIT = ["admin", "resp_projet", "equipe"].includes(USER.role);
const IS_ADMIN = USER.role === "admin";
const ROLE_LABELS = {
  admin: "Administrateur SIG (Accès total)",
  coordinateur: "Coordinateur (Lecture seule)",
  raf: "Responsable Admin et financier (Lecture seule)",
  resp_programme: "Responsable programme (Lecture seule)",
  resp_projet: "Responsable projet (Ajout sans suppression)",
  equipe: "Équipe projet (Ajout sans suppression)",
  partenaire: "Partenaire (Lecture seule)",
};
let usersCache = [];

let budgetChart = null;
let mangroveChart = null;
let projectBenefChart = null;
let annualBenefChart = null;
let mapInstance = null;
const sigLayers = {};
const sigGeoJsonCache = {};
let heatLayer = null;
let heatEnabled = true;
let mapPickMode = false;
let allPartnersCache = [];

const fmtNum = (n) => {
  if (n === null || n === undefined || n === "") return "—";
  return Number(n).toLocaleString("fr-FR");
};

const fmtMoney = (n) => {
  if (n === null || n === undefined || n === "") return "Non mentionné";
  return `${Number(n).toLocaleString("fr-FR")} FCFA`;
};

function currentYear() {
  return document.getElementById("globalYearFilter").value;
}

function switchTab(tab) {
  document.querySelectorAll(".tab-panel").forEach((el) => el.classList.remove("active"));
  document.querySelectorAll(".nav-btn").forEach((el) => el.classList.remove("active"));
  document.getElementById(`tab-${tab}`).classList.add("active");
  document.querySelector(`.nav-btn[data-tab="${tab}"]`).classList.add("active");

  const titles = {
    dashboard: "Tableau de bord & Indicateurs (2022–2026)",
    map: "Carte WebSIG Interactive — Zones d'intervention",
    projects: "Portefeuille des Projets & Activités",
    partners: "Annuaire des Partenaires & Contributions",
    exports: "Exports (Excel, CSV, PDF) & Utilisateurs",
    audit: "Journal d'Audit SIG & Traçabilité Équipe Projet",
  };
  document.getElementById("pageTitle").textContent = titles[tab] || "Green Sédhiou";

  if (tab === "map") {
    initMap();
    if (mapInstance) mapInstance.invalidateSize();
    setTimeout(() => {
      if (mapInstance) {
        mapInstance.invalidateSize();
        if (heatLayer && heatLayer._reset) heatLayer._reset();
      }
    }, 250);
  } else if (tab === "partners") {
    loadPartners();
  } else if (tab === "exports" && IS_ADMIN) {
    loadUsers();
  } else if (tab === "audit" && IS_ADMIN) {
    loadAuditLogs();
  }
}

function onYearChange() {
  loadDashboard();
  loadProjects();
  loadPartners();
}

async function logout() {
  await fetch("/api/auth/logout", { method: "POST" });
  window.location.href = "/login";
}

// ---------------------------------------------------------------------------
// DASHBOARD
// ---------------------------------------------------------------------------
async function loadDashboard() {
  const y = currentYear();
  const res = await fetch(`/api/dashboard?year=${encodeURIComponent(y)}`, { cache: "no-store" });
  const data = await res.json();
  const agg = data.project_aggregates;
  const off = data.official_totals;

  const execPct = agg.sum_planned_fcfa > 0
    ? ((agg.sum_disbursed_fcfa / agg.sum_planned_fcfa) * 100).toFixed(1)
    : "—";

  const kpis = [
    {
      label: "Projets suivis",
      value: agg.project_count,
      sub: `${agg.active_count} en cours • ${agg.closed_count} clôturés • ${agg.planned_count} planifié`,
      color: "border-emerald-600",
    },
    {
      label: "Bénéficiaires directs (bilans officiels)",
      value: fmtNum(off.beneficiaries),
      sub: y === "all" ? "Total consolidé sans double comptage (2022–2026)" : `Bilan officiel consolidé — année ${y}`,
      color: "border-teal-600",
    },
    {
      label: "Budgets projets (FCFA)",
      value: `${fmtNum(Math.round(agg.sum_planned_fcfa))} FCFA`,
      sub: `Décaissé : ${fmtNum(Math.round(agg.sum_disbursed_fcfa))} FCFA (${execPct}%)`,
      color: "border-amber-500",
    },
    {
      label: "Mangroves restaurées",
      value:
        Number(agg.sum_mangroves_ha) > 0
          ? `${Number(agg.sum_mangroves_ha).toFixed(2)} ha`
          : off.has_mangrove_actions
          ? "Réalisé (non chiffré)"
          : "0.00 ha",
      sub:
        Number(agg.sum_propagules) > 0
          ? `${fmtNum(agg.sum_propagules)} propagules plantées (fiches projets)`
          : off.has_mangrove_actions
          ? "Restauration mangrove réalisée (volume non chiffré au rapport)"
          : "0 propagule renseignée",
      color: "border-green-700",
    },
    {
      label: "Reboisement & Équipements verts",
      value:
        Number(agg.sum_plants) > 0
          ? `${fmtNum(agg.sum_plants)} plants`
          : off.has_equip_tree_actions
          ? "Réalisé (non chiffré)"
          : "0 plants",
      sub:
        Number(agg.sum_stoves) > 0 || Number(agg.sum_bins) > 0
          ? `${fmtNum(agg.sum_stoves)} foyers améliorés • ${fmtNum(agg.sum_bins)} poubelles tri`
          : off.has_equip_tree_actions
          ? "Reboisement, foyers & poubelles réalisés (non chiffré au rapport)"
          : "0 foyer • 0 poubelle",
      color: "border-cyan-600",
    },
    {
      label: "Partenaires & Activités",
      value: `${off.distinct_partners} partenaires`,
      sub: `${off.total_activities} activités détaillées enregistrées`,
      color: "border-indigo-600",
    },
  ];

  document.getElementById("kpiGrid").innerHTML = kpis
    .map(
      (k) => `
      <div class="bg-white p-4 rounded-xl border border-slate-200 border-l-4 ${k.color} shadow-sm">
        <div class="text-xs font-semibold text-slate-500 uppercase">${k.label}</div>
        <div class="text-2xl font-extrabold text-slate-900 mt-1">${k.value}</div>
        <div class="text-xs text-slate-500 mt-1">${k.sub}</div>
      </div>`
    )
    .join("");

  // Annual summary table
  document.getElementById("annualSummaryBody").innerHTML = data.annual_summaries
    .map(
      (a) => `
      <tr class="hover:bg-slate-50">
        <td class="p-2.5 font-bold text-emerald-800">${a.year}</td>
        <td class="p-2.5">${a.zones_count_label || "—"}</td>
        <td class="p-2.5 text-right font-semibold">${fmtNum(a.beneficiaries_official)}</td>
        <td class="p-2.5 text-right">${a.budget_official_fcfa ? fmtNum(Math.round(a.budget_official_fcfa)) + " FCFA" : "Non mentionné"}</td>
        <td class="p-2.5 text-right">${a.mangroves_ha_official !== null ? a.mangroves_ha_official + " ha" : "—"}</td>
        <td class="p-2.5 text-slate-500">${a.notes || ""}</td>
      </tr>`
    )
    .join("");

  // Top financial partners
  document.getElementById("topPartnersList").innerHTML = data.top_partners
    .slice(0, 8)
    .map(
      (p) => `
      <div class="flex items-center justify-between p-2 rounded-lg bg-slate-50 border border-slate-100">
        <div class="min-w-0 pr-2">
          <div class="font-semibold text-slate-800 truncate">${p.partner_name}</div>
          <div class="text-[11px] text-slate-500">${p.partner_type} • ${p.projects_count} projet(s)</div>
        </div>
        <div class="font-bold text-emerald-700 whitespace-nowrap">
          ${p.total_fcfa > 0 ? fmtNum(Math.round(p.total_fcfa)) + " F" : "Technique"}
        </div>
      </div>`
    )
    .join("");

  renderCharts(
    data.all_years || data.by_year,
    data.beneficiaries_by_project || [],
    data.all_annual_summaries || data.annual_summaries || [],
    y
  );
}

function renderCharts(byYear, benefByProj, annualRows, selectedYear = "all") {
  const labels = byYear.map((r) => String(r.year));
  const planned = byYear.map((r) => Math.round(r.planned_fcfa));
  const disbursed = byYear.map((r) => Math.round(r.disbursed_fcfa));
  const ha = byYear.map((r) => r.mangroves_ha);
  const prop = byYear.map((r) => r.propagules_count);
  const isSel = (yr) => selectedYear === "all" || String(yr) === String(selectedYear);

  if (budgetChart) budgetChart.destroy();
  budgetChart = new Chart(document.getElementById("chartBudgets"), {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Budget prévu (FCFA)",
          data: planned,
          backgroundColor: labels.map((yr) => (isSel(yr) ? "#064e3b" : "rgba(4, 120, 87, 0.18)")),
          borderRadius: 5,
        },
        {
          label: "Budget décaissé (FCFA)",
          data: disbursed,
          backgroundColor: labels.map((yr) => (isSel(yr) ? "#10b981" : "rgba(52, 211, 153, 0.18)")),
          borderRadius: 5,
        },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false },
  });

  if (mangroveChart) mangroveChart.destroy();
  mangroveChart = new Chart(document.getElementById("chartMangroves"), {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Surface (ha)",
          data: ha,
          backgroundColor: labels.map((yr) => (isSel(yr) ? "#064e3b" : "rgba(15, 118, 110, 0.18)")),
          borderRadius: 5,
          yAxisID: "y",
        },
        {
          label: "Propagules",
          data: prop,
          type: "line",
          borderColor: selectedYear === "all" ? "#f59e0b" : "rgba(245, 158, 11, 0.35)",
          backgroundColor: labels.map((yr) => (isSel(yr) ? "#d97706" : "rgba(245, 158, 11, 0.25)")),
          pointRadius: labels.map((yr) => (isSel(yr) ? 6 : 3)),
          pointBorderColor: labels.map((yr) => (isSel(yr) ? "#78350f" : "rgba(245, 158, 11, 0.25)")),
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { type: "linear", position: "left", title: { display: true, text: "Hectares" } },
        y1: { type: "linear", position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "Propagules" } },
      },
    },
  });

  if (projectBenefChart) projectBenefChart.destroy();
  projectBenefChart = new Chart(document.getElementById("chartProjectBenef"), {
    type: "bar",
    data: {
      labels: benefByProj.map((p) => `[${p.year}] ${p.title.length > 36 ? p.title.slice(0, 35) + "…" : p.title}`),
      datasets: [
        {
          label: "Bénéficiaires directs",
          data: benefByProj.map((p) => p.beneficiaries_total),
          backgroundColor: ["#047857", "#059669", "#0d9488", "#14b8a6", "#10b981", "#34d399", "#6ee7b7", "#a7f3d0"],
          borderRadius: 6,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true } },
    },
  });

  const sortedAnnual = [...annualRows].sort((a, b) => a.year - b.year);
  const annualLabels = sortedAnnual.map((a) => String(a.year));
  const total5y = sortedAnnual.reduce((acc, a) => acc + (a.beneficiaries_official || 0), 0);
  const selAnnual = sortedAnnual.find((a) => String(a.year) === String(selectedYear));
  const noteEl = document.getElementById("annualBenefTotalNote");
  if (noteEl) {
    noteEl.textContent =
      selectedYear === "all"
        ? `Total consolidé (2022–2026) : ${fmtNum(total5y)} bénéficiaires directs.`
        : `Année ${selectedYear} sélectionnée : ${fmtNum(selAnnual ? selAnnual.beneficiaries_official : 0)} bénéficiaires directs (sur ${fmtNum(total5y)} au total 2022–2026).`;
  }

  const barValueLabelPlugin = {
    id: "barValueLabel",
    afterDatasetsDraw(chart) {
      const { ctx } = chart;
      ctx.save();
      ctx.font = "bold 11px 'Plus Jakarta Sans', sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      chart.data.datasets.forEach((ds, di) => {
        const meta = chart.getDatasetMeta(di);
        meta.data.forEach((bar, i) => {
          const val = ds.data[i];
          const lblYr = chart.data.labels[i];
          ctx.fillStyle = isSel(lblYr) ? "#064e3b" : "rgba(15, 23, 42, 0.35)";
          if (val !== null && val !== undefined) {
            ctx.fillText(fmtNum(val), bar.x, bar.y - 4);
          }
        });
      });
      ctx.restore();
    },
  };

  if (annualBenefChart) annualBenefChart.destroy();
  annualBenefChart = new Chart(document.getElementById("chartAnnualBenef"), {
    type: "bar",
    plugins: [barValueLabelPlugin],
    data: {
      labels: annualLabels,
      datasets: [
        {
          label: "Bénéficiaires directs par année",
          data: sortedAnnual.map((a) => a.beneficiaries_official || 0),
          backgroundColor: annualLabels.map((yr) => (isSel(yr) ? "#064e3b" : "rgba(13, 148, 136, 0.18)")),
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, grace: "15%" } },
    },
  });
}

// ---------------------------------------------------------------------------
// WEBSIG (LEAFLET)
// ---------------------------------------------------------------------------
async function initMap() {
  if (mapInstance) return;
  mapInstance = L.map("sigMap").setView([12.82, -15.55], 8);

  const osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors",
    maxZoom: 19,
  }).addTo(mapInstance);

  const sat = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    { attribution: "Esri World Imagery" }
  );

  L.control.layers({ "OpenStreetMap (OSM)": osm, "Satellite (Esri)": sat }, {}).addTo(mapInstance);

  mapInstance.on("click", (e) => {
    if (!mapPickMode) return;
    mapPickMode = false;
    const btn = document.getElementById("btnPickMap");
    if (btn) btn.textContent = "📍 Pointer sur la carte OSM";
    mapInstance.getContainer().style.cursor = "";
    openAddZoneModal(e.latlng.lat.toFixed(6), e.latlng.lng.toFixed(6));
  });

  const [sum] = await Promise.all([
    fetch("/api/sig/summary").then((r) => r.json()),
    loadSigLayer("zones_2025", true),
    loadSigLayer("zones_2026", true),
    reloadHeatmap(),
  ]);
  if (sigLayers["zones_2026"]) sigLayers["zones_2026"].bringToFront();
  document.getElementById("cntZ26").textContent = sum.zones_2026_count;
  document.getElementById("cntZ25").textContent = sum.zones_2025_count;
  renderSigAttrTable();
}

async function reloadHeatmap() {
  if (!mapInstance) return;
  const scope = document.getElementById("heatmapScope") ? document.getElementById("heatmapScope").value : "all";
  const res = await fetch(`/api/sig/heatmap?scope=${encodeURIComponent(scope)}`);
  const data = await res.json();
  if (heatLayer) {
    mapInstance.removeLayer(heatLayer);
    heatLayer = null;
  }
  if (data.points && data.points.length && typeof L.heatLayer === "function") {
    mapInstance.invalidateSize();
    heatLayer = L.heatLayer(data.points, {
      radius: 36,
      blur: 22,
      minOpacity: 0.42,
      maxZoom: 11,
      max: data.max_intensity || 1.0,
      gradient: { 0.2: "#10b981", 0.45: "#facc15", 0.72: "#f97316", 1.0: "#dc2626" },
    });
    if (heatEnabled) {
      heatLayer.addTo(mapInstance);
      if (heatLayer._reset) heatLayer._reset();
    }
  }
  if (data.top_hotspots && data.top_hotspots.length) {
    document.getElementById("sigClickInfo").innerHTML =
      `<div class="font-bold text-slate-700 mb-1">🔥 Pôles d'intervention (${data.count} points) :</div>` +
      data.top_hotspots.map((h) => `<div>• <b>${h.name}</b> (indice ${h.weight})</div>`).join("");
  }
}

function toggleHeatmap(visible) {
  heatEnabled = visible;
  if (!mapInstance || !heatLayer) return;
  if (visible) heatLayer.addTo(mapInstance);
  else mapInstance.removeLayer(heatLayer);
}

function buildPointPopupHtml(p, layerType = "zones_2026") {
  const is25 = layerType === "zones_2025";
  const titleName = is25 ? (p.ccrca || "—") : (p.localite || "—");
  const subAdmin = is25
    ? `${p.cav || "—"} • Dépt : ${p.dept || "—"} (${p.reg || ""})`
    : `${p.cacrv || "—"} • Dépt : ${p.departement || "—"} (${p.region || ""})`;
  const headerGrad = is25
    ? "background:linear-gradient(135deg,#92400e,#d97706);"
    : "background:linear-gradient(135deg,#064e3b,#047857);";
  const badgeText = is25 ? "Green Sédhiou • Zone d'intervention 2025" : "Green Sédhiou • Zone d'intervention 2026";
  const projs = (p.projets_associes || "Aucun projet associé")
    .split(" | ")
    .map((pr) => `<span style="display:inline-block;background:#ecfdf5;color:#065f46;border:1px solid #a7f3d0;border-radius:6px;padding:2px 6px;font-size:10.5px;margin:2px 2px 0 0;">${pr}</span>`)
    .join("");
  const acts = (p.activites_menees || "—")
    .split(" | ")
    .map((a) => `<li style="padding:4px 0;border-bottom:1px dashed #e2e8f0;">• ${a}</li>`)
    .join("");
  return `
    <div style="width:320px;font-family:'Plus Jakarta Sans',sans-serif;">
      <div style="${headerGrad}color:#fff;padding:10px 12px;border-radius:8px 8px 0 0;">
        <div style="font-size:10px;text-transform:uppercase;letter-spacing:0.05em;color:#fef3c7;font-weight:700;">${badgeText}</div>
        <div style="font-size:14px;font-weight:800;margin-top:2px;">📍 ${titleName}</div>
        <div style="font-size:11px;color:#fffbeb;">${subAdmin}</div>
      </div>
      <div style="padding:10px 12px;background:#fff;border:1px solid #e2e8f0;border-top:none;border-radius:0 0 8px 8px;">
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:8px;">
          <div style="background:#f0fdf4;padding:5px;border-radius:6px;"><div style="font-size:13px;font-weight:800;color:#065f46;">${p.nb_projets || 0}</div><div style="font-size:10px;color:#64748b;">Projets</div></div>
          <div style="background:#f0fdfa;padding:5px;border-radius:6px;"><div style="font-size:13px;font-weight:800;color:#0f766e;">${p.nb_activites || 0}</div><div style="font-size:10px;color:#64748b;">Activités</div></div>
          <div style="background:#fffbeb;padding:5px;border-radius:6px;"><div style="font-size:11px;font-weight:700;color:#92400e;margin-top:2px;">${p.annees_intervention || "—"}</div><div style="font-size:10px;color:#64748b;">Années</div></div>
        </div>
        <div style="font-size:10.5px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:3px;">Projets associés</div>
        <div style="margin-bottom:8px;">${projs}</div>
        <div style="font-size:10.5px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:3px;">Activités menées</div>
        <ul style="margin:0;padding:0;list-style:none;max-height:140px;overflow-y:auto;font-size:11px;color:#1e293b;">${acts}</ul>
      </div>
    </div>`;
}

async function loadSigLayer(name, addToMap = true) {
  if (sigLayers[name]) {
    if (addToMap && !mapInstance.hasLayer(sigLayers[name])) sigLayers[name].addTo(mapInstance);
    return sigLayers[name];
  }
  const res = await fetch(`/api/sig/layer/${name}`);
  const geojson = await res.json();
  sigGeoJsonCache[name] = geojson;

  let layer;
  if (name === "zones_2026") {
    layer = L.geoJSON(geojson, {
      pointToLayer: (_, latlng) =>
        L.circleMarker(latlng, { radius: 7, fillColor: "#059669", color: "#fff", weight: 2, fillOpacity: 0.96 }),
      onEachFeature: (f, l) => {
        const html = buildPointPopupHtml(f.properties, "zones_2026");
        l.bindPopup(html, { maxWidth: 350 });
        l.on("click", () => (document.getElementById("sigClickInfo").innerHTML = html));
      },
    });
  } else if (name === "zones_2025") {
    layer = L.geoJSON(geojson, {
      pointToLayer: (_, latlng) =>
        L.circleMarker(latlng, { radius: 7, fillColor: "#f59e0b", color: "#fff", weight: 2, fillOpacity: 0.92 }),
      onEachFeature: (f, l) => {
        const html = buildPointPopupHtml(f.properties, "zones_2025");
        l.bindPopup(html, { maxWidth: 350 });
        l.on("click", () => (document.getElementById("sigClickInfo").innerHTML = html));
      },
    });
  } else if (name === "limites_regionales") {
    layer = L.geoJSON(geojson, {
      style: { color: "#064e3b", weight: 2, fillOpacity: 0.03 },
      onEachFeature: (f, l) => l.bindPopup(`Région : <b>${f.properties.reg}</b>`),
    });
  } else if (name === "limites_departementales") {
    layer = L.geoJSON(geojson, {
      style: { color: "#64748b", weight: 1, dashArray: "4 4", fillOpacity: 0 },
      onEachFeature: (f, l) => l.bindPopup(`Département : <b>${f.properties.dept}</b> (${f.properties.reg})`),
    });
  } else if (name === "routes") {
    layer = L.geoJSON(geojson, {
      style: (f) => ({
        color: f.properties.revet === "Bitume" ? "#ea580c" : "#94a3b8",
        weight: f.properties.revet === "Bitume" ? 2.2 : 1.2,
      }),
      onEachFeature: (f, l) => l.bindPopup(`Route ${f.properties.nom || ""} (${f.properties.class_dtgc || ""} - ${f.properties.revet || ""})`),
    });
  }

  sigLayers[name] = layer;
  if (addToMap && layer) layer.addTo(mapInstance);
  return layer;
}

async function toggleSigLayer(name, visible) {
  if (!mapInstance) return;
  if (visible) {
    await loadSigLayer(name, true);
  } else if (sigLayers[name]) {
    mapInstance.removeLayer(sigLayers[name]);
  }
}

function zoomTo(target) {
  if (!mapInstance) return;
  if (target === "sedhiou") mapInstance.setView([12.708, -15.556], 11);
  else if (target === "diende") mapInstance.setView([12.75, -15.55], 12);
  else if (target === "casamance") mapInstance.setView([12.72, -15.55], 9);
  else if (target === "senegal") mapInstance.setView([14.4, -14.5], 7);
}

function openSitePopupByIndex(layerName, idx) {
  const fc = sigGeoJsonCache[layerName];
  if (!mapInstance || !fc || !fc.features[idx]) return;
  const feat = fc.features[idx];
  const [lon, lat] = feat.geometry.coordinates;
  const html = buildPointPopupHtml(feat.properties, layerName);
  document.getElementById("sigClickInfo").innerHTML = html;
  mapInstance.setView([lat, lon], 13);
  L.popup({ maxWidth: 350 }).setLatLng([lat, lon]).setContent(html).openOn(mapInstance);
  document.getElementById("sigMap").scrollIntoView({ behavior: "smooth", block: "center" });
}

function renderSigAttrTable() {
  const layerName = document.getElementById("attrLayerSelect")?.value || "zones_2026";
  const q = (document.getElementById("attrSearchInput")?.value || "").trim().toLowerCase();
  const fc = sigGeoJsonCache[layerName];
  const tbody = document.getElementById("sigAttrTableBody");
  if (!tbody || !fc || !fc.features) return;

  const rows = fc.features
    .map((f, idx) => ({ f, idx }))
    .filter(({ f }) => {
      if (!q) return true;
      const p = f.properties || {};
      const txt = `${p.localite || p.ccrca || ""} ${p.cacrv || p.cav || ""} ${p.departement || p.dept || ""} ${p.activites_menees || ""} ${p.projets_associes || ""}`.toLowerCase();
      return txt.includes(q);
    });

  tbody.innerHTML = rows
    .map(({ f, idx }) => {
      const p = f.properties || {};
      const name = p.localite || p.ccrca || "—";
      const admin = layerName === "zones_2026" ? `${p.cacrv || "—"} (${p.departement || ""})` : `${p.cav || "—"} (${p.dept || ""})`;
      const actsArr = (p.activites_menees || "—").split(" | ");
      const actsPreview = actsArr.slice(0, 3).map((x) => `• ${x}`).join("<br>");
      const extraCount = actsArr.length > 3 ? `<div class="text-[10px] text-emerald-700 font-semibold mt-1">+ ${actsArr.length - 3} autre(s) activité(s) dans le popup</div>` : "";
      const delBtn = (layerName === "zones_2026" && IS_ADMIN)
        ? `<button onclick="event.stopPropagation(); deleteSigZone(${p.id})" class="px-2 py-1 rounded-lg bg-red-50 hover:bg-red-100 text-red-700 font-semibold">×</button>`
        : "";
      return `
        <tr onclick="openSitePopupByIndex('${layerName}', ${idx})" class="hover:bg-emerald-50/50 cursor-pointer align-top transition">
          <td class="p-2.5 font-bold text-slate-900">${name}</td>
          <td class="p-2.5 text-slate-600">${admin}</td>
          <td class="p-2.5 text-center whitespace-nowrap">${p.annees_intervention || "—"}</td>
          <td class="p-2.5 text-center"><span class="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold">${p.nb_projets || 0}</span></td>
          <td class="p-2.5 text-center"><span class="px-2 py-0.5 rounded-full bg-teal-100 text-teal-800 font-bold">${p.nb_activites || 0}</span></td>
          <td class="p-2.5 text-slate-700 max-w-md">${actsPreview}${extraCount}</td>
          <td class="p-2.5 text-center whitespace-nowrap space-x-1">
            <button onclick="event.stopPropagation(); openSitePopupByIndex('${layerName}', ${idx})"
              class="px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-semibold shadow-sm">
              📍 Popup
            </button>
            ${delBtn}
          </td>
        </tr>`;
    })
    .join("");
}

function startMapPickMode() {
  if (!mapInstance) return;
  mapPickMode = !mapPickMode;
  const btn = document.getElementById("btnPickMap");
  if (mapPickMode) {
    if (btn) btn.textContent = "🖱️ Cliquez sur la carte...";
    mapInstance.getContainer().style.cursor = "crosshair";
  } else {
    if (btn) btn.textContent = "📍 Pointer sur la carte OSM";
    mapInstance.getContainer().style.cursor = "";
  }
}

async function openAddZoneModal(lat = "12.708000", lon = "-15.556000") {
  document.getElementById("addZoneForm").reset();
  document.getElementById("azDept").value = "SEDHIOU";
  document.getElementById("azRegion").value = "SEDHIOU";
  document.getElementById("azLat").value = lat;
  document.getElementById("azLon").value = lon;

  const sel = document.getElementById("azProjectId");
  const res = await fetch("/api/projects");
  const data = await res.json();
  sel.innerHTML =
    '<option value="">— Aucun projet spécifique (liaison auto par nom) —</option>' +
    (data.projects || []).map((p) => `<option value="${p.id}">[${p.year}] ${p.code} — ${p.title}</option>`).join("");
  document.getElementById("modalAddZone").classList.remove("hidden");
}

function closeAddZoneModal() {
  document.getElementById("modalAddZone").classList.add("hidden");
}

document.getElementById("addZoneForm")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    localite: document.getElementById("azLocalite").value,
    cacrv: document.getElementById("azCacrv").value,
    departement: document.getElementById("azDept").value,
    region: document.getElementById("azRegion").value,
    latitude: document.getElementById("azLat").value,
    longitude: document.getElementById("azLon").value,
    project_id: document.getElementById("azProjectId").value,
    activity_title: document.getElementById("azActTitle").value,
  };
  const res = await fetch("/api/sig/zones", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const d = await res.json();
  if (!res.ok) {
    alert(d.error || "Erreur lors de l'ajout de la zone");
    return;
  }
  closeAddZoneModal();
  if (sigLayers["zones_2026"]) {
    mapInstance.removeLayer(sigLayers["zones_2026"]);
    delete sigLayers["zones_2026"];
  }
  await Promise.all([loadSigLayer("zones_2026", true), reloadHeatmap()]);
  const sumRes = await fetch("/api/sig/summary");
  const sum = await sumRes.json();
  document.getElementById("cntZ26").textContent = sum.zones_2026_count;
  renderSigAttrTable();
  const idx = (sigGeoJsonCache["zones_2026"]?.features || []).length - 1;
  if (idx >= 0) openSitePopupByIndex("zones_2026", idx);
});

async function deleteSigZone(zid) {
  if (!confirm("Supprimer ce site d'intervention de la carte ?")) return;
  const res = await fetch(`/api/sig/zones/${zid}`, { method: "DELETE" });
  if (!res.ok) return;
  if (sigLayers["zones_2026"]) {
    mapInstance.removeLayer(sigLayers["zones_2026"]);
    delete sigLayers["zones_2026"];
  }
  await Promise.all([loadSigLayer("zones_2026", true), reloadHeatmap()]);
  const sumRes = await fetch("/api/sig/summary");
  const sum = await sumRes.json();
  document.getElementById("cntZ26").textContent = sum.zones_2026_count;
  renderSigAttrTable();
}

// ---------------------------------------------------------------------------
// PROJECTS & ACTIVITIES CRUD
// ---------------------------------------------------------------------------
async function loadProjects() {
  const year = currentYear();
  const status = document.getElementById("projStatusFilter").value;
  const q = document.getElementById("projSearch").value.trim();
  const res = await fetch(
    `/api/projects?year=${encodeURIComponent(year)}&status=${encodeURIComponent(status)}&q=${encodeURIComponent(q)}`
  );
  const data = await res.json();
  const projects = data.projects || [];
  document.getElementById("projCountBadge").textContent = `${projects.length} projet(s) affiché(s)`;

  const badgeColors = {
    "En cours": "bg-amber-100 text-amber-800",
    Clôturé: "bg-emerald-100 text-emerald-800",
    Planifié: "bg-slate-100 text-slate-700",
  };

  document.getElementById("projectsTableBody").innerHTML = projects
    .map(
      (p) => `
      <tr class="hover:bg-slate-50 align-top">
        <td class="p-3 font-bold text-emerald-800">${p.year}</td>
        <td class="p-3">
          <div class="font-bold text-slate-900">${p.title}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">
            <span class="font-mono">${p.code}</span> •
            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${badgeColors[p.status] || "bg-slate-100"}">${p.status}</span>
            • ${p.activities_count} activité(s) • 🔗 ${p.links_count || 0} lien(s)
          </div>
        </td>
        <td class="p-3 max-w-xs text-slate-600">${p.zones_text || p.region_scope || "—"}</td>
        <td class="p-3 text-right font-semibold whitespace-nowrap">${fmtMoney(p.budget_planned_fcfa)}</td>
        <td class="p-3 text-right">${p.execution_rate_pct !== null ? p.execution_rate_pct + " %" : "—"}</td>
        <td class="p-3 max-w-xs text-slate-600">${p.partners_financial || p.partners_technical || "—"}</td>
        <td class="p-3 text-center whitespace-nowrap space-x-1">
          <button onclick="openDetailModal(${p.id})" class="px-2 py-1 rounded bg-emerald-50 hover:bg-emerald-100 text-emerald-800 font-semibold">Détails</button>
          ${CAN_EDIT ? `<button onclick="openProjectModal(${p.id})" class="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold">Éditer</button>` : ""}
          ${IS_ADMIN ? `<button onclick="deleteProject(${p.id})" class="px-2 py-1 rounded bg-red-50 hover:bg-red-100 text-red-700 font-semibold">Suppr.</button>` : ""}
        </td>
      </tr>`
    )
    .join("");
}

async function openDetailModal(pid) {
  const res = await fetch(`/api/projects/${pid}`, { cache: "no-store" });
  const { project: p, activities, partners, links = [] } = await res.json();

  document.getElementById("detCode").textContent = `${p.code} • ${p.year} • ${p.status}`;
  document.getElementById("detTitle").textContent = p.title;
  document.getElementById("detPrintLink").href = `/export/projet/${p.id}`;

  const linkBadges = {
    Facebook: "bg-blue-100 text-blue-800 border-blue-200",
    LinkedIn: "bg-sky-100 text-sky-900 border-sky-200",
    "X (Twitter)": "bg-slate-200 text-slate-800 border-slate-300",
    YouTube: "bg-red-100 text-red-800 border-red-200",
    "Site Web / Presse": "bg-emerald-100 text-emerald-800 border-emerald-200",
  };
  const linkRows = links
    .map(
      (lnk) => `
      <li class="flex flex-wrap justify-between items-center gap-2 bg-slate-50 px-3 py-2 rounded-lg border text-xs">
        <div class="min-w-0 flex-1">
          <span class="inline-block px-2 py-0.5 rounded border text-[10px] font-bold mr-1.5 ${linkBadges[lnk.platform] || "bg-slate-100 text-slate-700"}">${lnk.platform}</span>
          <span class="font-semibold text-slate-800">${lnk.activity_label}</span>
          ${lnk.notes ? `<span class="text-[10px] text-slate-400 ml-1">(${lnk.notes})</span>` : ""}
          <div class="truncate mt-0.5"><a href="${lnk.url}" target="_blank" rel="noopener noreferrer" class="text-emerald-700 hover:underline font-mono text-[11px]">${lnk.url}</a></div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <a href="${lnk.url}" target="_blank" rel="noopener noreferrer" class="px-2 py-1 rounded bg-emerald-50 hover:bg-emerald-100 text-emerald-800 font-semibold border border-emerald-200">Ouvrir ↗</a>
          ${IS_ADMIN ? `<button onclick="deleteProjectLink(${lnk.id}, ${p.id})" class="text-red-600 hover:underline font-bold">×</button>` : ""}
        </div>
      </li>`
    )
    .join("");

  const actRows = activities
    .map(
      (a) => `
      <tr class="border-b">
        <td class="p-2 font-medium">${a.title}</td>
        <td class="p-2">${a.category}</td>
        <td class="p-2">${a.locality || a.commune || "—"}</td>
        <td class="p-2 text-right">${a.achieved_value ?? "—"} / ${a.target_value ?? "—"} ${a.unit || ""}</td>
        <td class="p-2 text-right">${a.participants_count ?? "—"}</td>
        ${IS_ADMIN ? `<td class="p-2 text-right"><button onclick="deleteActivity(${a.id}, ${p.id})" class="text-red-600 hover:underline">Suppr.</button></td>` : ""}
      </tr>`
    )
    .join("");

  const partRows = partners
    .map(
      (pt) => `
      <li class="flex justify-between items-center bg-slate-50 px-3 py-1.5 rounded border text-xs">
        <span><b>${pt.partner_name}</b> (${pt.partner_type})${pt.contribution_fcfa ? " — " + fmtMoney(pt.contribution_fcfa) : ""}</span>
        ${IS_ADMIN ? `<button onclick="deletePartner(${pt.id}, ${p.id})" class="text-red-600 hover:underline ml-2">×</button>` : ""}
      </li>`
    )
    .join("");

  document.getElementById("detBody").innerHTML = `
    <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
      <div class="bg-emerald-50/70 border border-emerald-200 p-3.5 rounded-xl">
        <div class="font-bold text-emerald-900 mb-1">Zones d'intervention</div>
        <div>${p.zones_text || p.region_scope || "—"}</div>
      </div>
      <div class="bg-slate-50 border p-3.5 rounded-xl">
        <div class="font-bold text-slate-800 mb-1">Budget & Résultats clés</div>
        <div>Prévu : <b>${fmtMoney(p.budget_planned_fcfa)}</b> | Décaissé : <b>${fmtMoney(p.budget_disbursed_fcfa)}</b></div>
        <div class="mt-1">Mangroves : <b>${p.mangroves_ha || 0} ha</b> (${fmtNum(p.propagules_count)} propagules) • Bénéficiaires : <b>${p.beneficiaries_total ? fmtNum(p.beneficiaries_total) : "Consolidé"}</b></div>
        ${p.budget_note ? `<div class="text-slate-500 italic mt-1">${p.budget_note}</div>` : ""}
      </div>
    </div>

    <div class="text-xs text-slate-700"><b>Description :</b> ${p.description || "—"}</div>

    <div>
      <h4 class="font-bold text-slate-800 text-xs uppercase mb-2">Activités menées (${activities.length})</h4>
      <div class="overflow-x-auto border rounded-lg">
        <table class="w-full text-xs text-left">
          <thead class="bg-slate-100 text-slate-600">
            <tr><th class="p-2">Activité</th><th class="p-2">Catégorie</th><th class="p-2">Localité</th><th class="p-2 text-right">Réalisation</th><th class="p-2 text-right">Participants</th>${IS_ADMIN ? "<th></th>" : ""}</tr>
          </thead>
          <tbody>${actRows || '<tr><td colspan="6" class="p-3 text-slate-400 text-center">Aucune activité</td></tr>'}</tbody>
        </table>
      </div>
      ${
        CAN_EDIT
          ? `<form onsubmit="addActivity(event, ${p.id})" class="mt-2 grid grid-cols-1 sm:grid-cols-6 gap-2 bg-slate-50 p-2.5 rounded-lg border text-xs">
              <input name="title" required placeholder="Nouvelle activité..." class="sm:col-span-2 px-2 py-1 border rounded bg-white" />
              <select name="category" class="px-2 py-1 border rounded bg-white">
                <option>Reboisement Mangrove</option><option>Reboisement Terrestre</option>
                <option>Sensibilisation / VADI</option><option>Formation / Plaidoyer</option>
                <option>Éco-cuisson / Équipements</option><option>Suivi / SIG</option>
              </select>
              <input name="locality" placeholder="Localité" class="px-2 py-1 border rounded bg-white" />
              <input name="participants_count" type="number" placeholder="Participants" class="px-2 py-1 border rounded bg-white" />
              <button type="submit" class="bg-emerald-700 text-white rounded px-2 py-1 font-semibold">+ Ajouter</button>
            </form>`
          : ""
      }
    </div>

    <div>
      <h4 class="font-bold text-slate-800 text-xs uppercase mb-2">Partenaires associés (${partners.length})</h4>
      <ul class="space-y-1.5">${partRows || '<li class="text-xs text-slate-400">Aucun partenaire structuré</li>'}</ul>
      ${
        CAN_EDIT
          ? `<form onsubmit="addPartner(event, ${p.id})" class="mt-2 grid grid-cols-1 sm:grid-cols-4 gap-2 bg-slate-50 p-2.5 rounded-lg border text-xs">
              <input name="partner_name" required placeholder="Nom partenaire" class="px-2 py-1 border rounded bg-white" />
              <select name="partner_type" class="px-2 py-1 border rounded bg-white">
                <option value="Financier">Financier</option><option value="Technique">Technique</option>
                <option value="Institutionnel">Institutionnel</option><option value="OCB / Local">OCB / Local</option>
              </select>
              <input name="contribution_fcfa" type="number" placeholder="Montant FCFA (opt.)" class="px-2 py-1 border rounded bg-white" />
              <button type="submit" class="bg-teal-700 text-white rounded px-2 py-1 font-semibold">+ Partenaire</button>
            </form>`
          : ""
      }
    </div>

    <div>
      <h4 class="font-bold text-slate-800 text-xs uppercase mb-2">🌐 Liens des activités partagées (${links.length})</h4>
      <ul class="space-y-1.5">${linkRows || '<li class="text-xs text-slate-400">Aucun lien Facebook / LinkedIn / YouTube renseigné pour ce projet.</li>'}</ul>
      ${
        CAN_EDIT
          ? `<form onsubmit="addProjectLink(event, ${p.id})" class="mt-2 grid grid-cols-1 sm:grid-cols-6 gap-2 bg-slate-50 p-2.5 rounded-lg border text-xs">
              <select name="platform" class="px-2 py-1 border rounded bg-white">
                <option value="Facebook">Facebook</option>
                <option value="LinkedIn">LinkedIn</option>
                <option value="X (Twitter)">X (Twitter)</option>
                <option value="YouTube">YouTube</option>
                <option value="Site Web / Presse">Site Web / Presse</option>
              </select>
              <input name="activity_label" required placeholder="Activité publiée..." class="sm:col-span-2 px-2 py-1 border rounded bg-white" />
              <input name="url" type="url" required placeholder="https://www.facebook.com/... ou linkedin.com/..." class="sm:col-span-2 px-2 py-1 border rounded bg-white" />
              <button type="submit" class="bg-blue-700 hover:bg-blue-800 text-white rounded px-2 py-1 font-semibold">+ Ajouter lien</button>
            </form>`
          : ""
      }
    </div>
  `;
  document.getElementById("modalDetail").classList.remove("hidden");
}

function closeDetailModal() {
  document.getElementById("modalDetail").classList.add("hidden");
}

async function addActivity(e, pid) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = Object.fromEntries(fd.entries());
  await fetch(`/api/projects/${pid}/activities`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  await openDetailModal(pid);
  loadProjects();
  loadDashboard();
}

async function deleteActivity(aid, pid) {
  await fetch(`/api/activities/${aid}`, { method: "DELETE" });
  await openDetailModal(pid);
  loadProjects();
}

async function addPartner(e, pid) {
  e.preventDefault();
  const fd = new FormData(e.target);
  await fetch(`/api/projects/${pid}/partners`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(Object.fromEntries(fd.entries())),
  });
  await openDetailModal(pid);
  loadDashboard();
}

async function deletePartner(partId, pid) {
  await fetch(`/api/partners/${partId}`, { method: "DELETE" });
  await openDetailModal(pid);
  loadDashboard();
}

async function addProjectLink(e, pid) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const res = await fetch(`/api/projects/${pid}/links`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(Object.fromEntries(fd.entries())),
  });
  const d = await res.json().catch(() => ({}));
  if (!res.ok) {
    alert(d.error || "Erreur lors de l'ajout du lien");
    return;
  }
  await openDetailModal(pid);
  loadProjects();
}

async function deleteProjectLink(lid, pid) {
  await fetch(`/api/links/${lid}`, { method: "DELETE" });
  await openDetailModal(pid);
  loadProjects();
}

async function openProjectModal(pid = null) {
  const form = document.getElementById("projectForm");
  form.reset();
  document.getElementById("pfId").value = "";
  document.getElementById("pfCode").disabled = false;
  document.getElementById("formModalTitle").textContent = pid ? "Modifier le projet" : "Nouveau projet";

  if (pid) {
    const res = await fetch(`/api/projects/${pid}`);
    const { project: p } = await res.json();
    document.getElementById("pfId").value = p.id;
    document.getElementById("pfCode").value = p.code;
    document.getElementById("pfCode").disabled = true;
    document.getElementById("pfYear").value = p.year;
    document.getElementById("pfStatus").value = p.status;
    document.getElementById("pfTitle").value = p.title;
    document.getElementById("pfProgram").value = p.phase_or_program || "";
    document.getElementById("pfRegion").value = p.region_scope || "";
    document.getElementById("pfZones").value = p.zones_text || "";
    document.getElementById("pfBudgetPlan").value = p.budget_planned_fcfa ?? "";
    document.getElementById("pfBudgetDisb").value = p.budget_disbursed_fcfa ?? "";
    document.getElementById("pfBenef").value = p.beneficiaries_total ?? "";
    document.getElementById("pfHa").value = p.mangroves_ha ?? "";
    document.getElementById("pfProp").value = p.propagules_count ?? "";
    document.getElementById("pfPlants").value = p.plants_count ?? "";
    document.getElementById("pfStoves").value = p.improved_stoves_count ?? "";
    document.getElementById("pfBins").value = p.eco_bins_count ?? "";
    document.getElementById("pfPartFin").value = p.partners_financial || "";
    document.getElementById("pfPartTech").value = p.partners_technical || "";
    document.getElementById("pfDesc").value = p.description || "";
  }
  document.getElementById("modalForm").classList.remove("hidden");
}

function closeFormModal() {
  document.getElementById("modalForm").classList.add("hidden");
}

document.getElementById("projectForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = document.getElementById("pfId").value;
  const payload = {
    code: document.getElementById("pfCode").value,
    year: document.getElementById("pfYear").value,
    status: document.getElementById("pfStatus").value,
    title: document.getElementById("pfTitle").value,
    phase_or_program: document.getElementById("pfProgram").value,
    region_scope: document.getElementById("pfRegion").value,
    zones_text: document.getElementById("pfZones").value,
    budget_planned_fcfa: document.getElementById("pfBudgetPlan").value,
    budget_disbursed_fcfa: document.getElementById("pfBudgetDisb").value,
    beneficiaries_total: document.getElementById("pfBenef").value,
    mangroves_ha: document.getElementById("pfHa").value,
    propagules_count: document.getElementById("pfProp").value,
    plants_count: document.getElementById("pfPlants").value,
    improved_stoves_count: document.getElementById("pfStoves").value,
    eco_bins_count: document.getElementById("pfBins").value,
    partners_financial: document.getElementById("pfPartFin").value,
    partners_technical: document.getElementById("pfPartTech").value,
    description: document.getElementById("pfDesc").value,
  };

  const res = await fetch(id ? `/api/projects/${id}` : "/api/projects", {
    method: id ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.error || "Erreur lors de l'enregistrement");
    return;
  }
  closeFormModal();
  loadProjects();
  loadDashboard();
});

async function deleteProject(pid) {
  if (!confirm("Confirmer la suppression définitive de ce projet et de ses activités ?")) return;
  const res = await fetch(`/api/projects/${pid}`, { method: "DELETE" });
  if (res.ok) {
    loadProjects();
    loadDashboard();
  }
}

// ---------------------------------------------------------------------------
// PARTNERS DIRECTORY
// ---------------------------------------------------------------------------
async function loadPartners() {
  const res = await fetch(`/api/partners?year=${encodeURIComponent(currentYear())}`, { cache: "no-store" });
  const data = await res.json();
  allPartnersCache = data.partners || [];
  renderPartners();
}

function renderPartners() {
  const filter = document.getElementById("partnerTypeFilter").value;
  const rows = allPartnersCache.filter((p) => filter === "all" || p.partner_type === filter);
  document.getElementById("partnersTableBody").innerHTML = rows
    .map(
      (p) => `
      <tr class="hover:bg-slate-50">
        <td class="p-3 font-bold text-slate-900">${p.partner_name}</td>
        <td class="p-3"><span class="px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 font-semibold">${p.partner_type}</span></td>
        <td class="p-3 text-center font-semibold">${p.project_count}</td>
        <td class="p-3 text-right font-semibold text-emerald-800">${p.total_contribution_fcfa > 0 ? fmtMoney(p.total_contribution_fcfa) : "—"}</td>
        <td class="p-3 text-slate-600">${p.projects_list}</td>
      </tr>`
    )
    .join("");
}

// ---------------------------------------------------------------------------
// EXPORTS & ADMIN USERS
// ---------------------------------------------------------------------------
function downloadExcel() {
  window.location.href = `/api/export/excel?year=${encodeURIComponent(currentYear())}`;
}
function downloadCsv() {
  window.location.href = `/api/export/csv?year=${encodeURIComponent(currentYear())}`;
}
function openPrintableSummary() {
  window.open(`/export/bilan-imprimable?year=${encodeURIComponent(currentYear())}`, "_blank");
}

async function loadUsers() {
  const res = await fetch("/api/users", { cache: "no-store" });
  if (!res.ok) return;
  const { users } = await res.json();
  usersCache = users || [];
  document.getElementById("usersTableBody").innerHTML = usersCache
    .map(
      (u) => `
      <tr class="hover:bg-slate-50">
        <td class="p-2.5 font-mono font-bold">${u.username}</td>
        <td class="p-2.5">${u.full_name}</td>
        <td class="p-2.5"><span class="px-2 py-0.5 rounded bg-slate-100 text-slate-800 text-[11px] font-semibold">${ROLE_LABELS[u.role] || u.role}</span></td>
        <td class="p-2.5 whitespace-nowrap">
          ${
            u.password_plain
              ? `<code id="pwdMask_${u.id}" class="bg-slate-100 px-1.5 py-0.5 rounded text-[11px]">••••••••</code>
                 <button type="button" onclick="toggleAdminPwdCell(${u.id})" id="pwdBtn_${u.id}" class="ml-1 px-1.5 py-0.5 rounded border text-[11px] hover:bg-slate-100" title="Afficher / Masquer le mot de passe">👁️</button>
                 <button type="button" onclick="copyAdminPwd(${u.id})" class="ml-0.5 px-1.5 py-0.5 rounded border text-[11px] hover:bg-slate-100" title="Copier le mot de passe">📋</button>`
              : '<span class="text-slate-400 italic text-[11px]">À réinitialiser</span>'
          }
        </td>
        <td class="p-2.5">${u.organization || "—"}</td>
        <td class="p-2.5">${u.is_active ? '<span class="text-emerald-700 font-bold">Actif</span>' : '<span class="text-red-600">Désactivé</span>'}</td>
        <td class="p-2.5 text-right whitespace-nowrap space-x-1">
          ${
            u.username !== USER.username
              ? `<button onclick="openEditUserModal(${u.id})" class="px-2.5 py-1 rounded bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 text-xs font-semibold">✏️ Modifier accès</button>
                 <button onclick="toggleUserActive(${u.id}, ${!u.is_active})" class="px-2 py-1 rounded border text-xs hover:bg-slate-100">${u.is_active ? "Désactiver" : "Activer"}</button>
                 <button onclick="deleteUser(${u.id}, '${String(u.username).replace(/'/g, "\\'")}')" class="px-2.5 py-1 rounded bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 text-xs font-semibold">🗑️ Supprimer</button>`
              : '<span class="text-slate-400">Session courante</span>'
          }
        </td>
      </tr>`
    )
    .join("");
}

function toggleAdminPwdCell(uid) {
  const u = usersCache.find((x) => x.id === uid);
  const el = document.getElementById(`pwdMask_${uid}`);
  const btn = document.getElementById(`pwdBtn_${uid}`);
  if (!u || !u.password_plain || !el) return;
  const shown = el.dataset.shown === "1";
  el.textContent = shown ? "••••••••" : u.password_plain;
  el.dataset.shown = shown ? "0" : "1";
  if (btn) btn.textContent = shown ? "👁️" : "🙈";
}

function copyAdminPwd(uid) {
  const u = usersCache.find((x) => x.id === uid);
  if (!u || !u.password_plain) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(u.password_plain);
  }
}

async function deleteUser(uid, username) {
  if (!confirm(`Confirmer la suppression définitive de l'accès "${username}" ?`)) return;
  const res = await fetch(`/api/users/${uid}`, { method: "DELETE" });
  const d = await res.json().catch(() => ({}));
  if (!res.ok) {
    alert(d.error || "Erreur lors de la suppression de l'accès");
    return;
  }
  loadUsers();
  loadAuditLogs();
}

function openEditUserModal(uid) {
  const u = usersCache.find((x) => x.id === uid);
  if (!u) return;
  document.getElementById("euId").value = u.id;
  document.getElementById("euSubtitle").textContent = `@${u.username}`;
  document.getElementById("euFullname").value = u.full_name || "";
  document.getElementById("euOrg").value = u.organization || "Association Green Sédhiou";
  const roleSel = document.getElementById("euRole");
  if (![...roleSel.options].some((o) => o.value === u.role)) {
    const opt = document.createElement("option");
    opt.value = u.role;
    opt.textContent = ROLE_LABELS[u.role] || u.role;
    roleSel.appendChild(opt);
  }
  roleSel.value = u.role;
  document.getElementById("euActive").value = u.is_active ? "true" : "false";
  document.getElementById("euPassword").value = "";
  const modal = document.getElementById("editUserModal");
  modal.classList.remove("hidden");
  modal.classList.add("flex");
}

function closeEditUserModal() {
  const modal = document.getElementById("editUserModal");
  modal.classList.add("hidden");
  modal.classList.remove("flex");
}

const editUserForm = document.getElementById("editUserForm");
if (editUserForm) {
  editUserForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const uid = document.getElementById("euId").value;
    const payload = {
      full_name: document.getElementById("euFullname").value,
      organization: document.getElementById("euOrg").value,
      role: document.getElementById("euRole").value,
      is_active: document.getElementById("euActive").value === "true",
    };
    const pwd = document.getElementById("euPassword").value;
    if (pwd && pwd.trim()) payload.password = pwd;
    const res = await fetch(`/api/users/${uid}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const d = await res.json();
    if (!res.ok) {
      alert(d.error || "Erreur lors de la modification");
      return;
    }
    closeEditUserModal();
    loadUsers();
    loadAuditLogs();
  });
}

async function toggleUserActive(uid, nextState) {
  await fetch(`/api/users/${uid}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_active: nextState }),
  });
  loadUsers();
  loadAuditLogs();
}

const newUserForm = document.getElementById("newUserForm");
if (newUserForm) {
  newUserForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.getElementById("nuUsername").value,
        full_name: document.getElementById("nuFullname").value,
        password: document.getElementById("nuPassword").value,
        role: document.getElementById("nuRole").value,
      }),
    });
    const d = await res.json();
    if (!res.ok) {
      alert(d.error || "Erreur");
      return;
    }
    e.target.reset();
    loadUsers();
    loadAuditLogs();
  });
}

async function loadAuditLogs() {
  const tbody = document.getElementById("auditTableBody");
  if (!tbody) return;
  const action = document.getElementById("auditActionFilter")?.value || "all";
  const userQ = document.getElementById("auditUserFilter")?.value || "";
  const res = await fetch(`/api/audit-logs?action=${encodeURIComponent(action)}&user=${encodeURIComponent(userQ)}`);
  if (!res.ok) return;
  const { logs } = await res.json();
  const badges = {
    AJOUT: "bg-emerald-100 text-emerald-800",
    MODIFICATION: "bg-amber-100 text-amber-800",
    SUPPRESSION: "bg-red-100 text-red-800",
  };
  const strip = document.getElementById("auditSummaryStrip");
  if (strip) {
    const cntAdd = logs.filter((l) => l.action === "AJOUT").length;
    const cntMod = logs.filter((l) => l.action === "MODIFICATION").length;
    const cntDel = logs.filter((l) => l.action === "SUPPRESSION").length;
    strip.innerHTML = `
      <div class="bg-slate-50 border rounded-lg p-2.5"><div class="text-slate-500">Total actions</div><div class="text-base font-extrabold text-slate-900">${logs.length}</div></div>
      <div class="bg-emerald-50 border border-emerald-200 rounded-lg p-2.5"><div class="text-emerald-700">Ajouts</div><div class="text-base font-extrabold text-emerald-900">${cntAdd}</div></div>
      <div class="bg-amber-50 border border-amber-200 rounded-lg p-2.5"><div class="text-amber-700">Modifications</div><div class="text-base font-extrabold text-amber-900">${cntMod}</div></div>
      <div class="bg-red-50 border border-red-200 rounded-lg p-2.5"><div class="text-red-700">Suppressions</div><div class="text-base font-extrabold text-red-900">${cntDel}</div></div>
    `;
  }
  tbody.innerHTML = logs.length
    ? logs
        .map(
          (l) => `
          <tr class="hover:bg-slate-50 align-top">
            <td class="p-2.5 whitespace-nowrap text-slate-500">${(l.created_at || "").replace("T", " ").slice(0, 19)}</td>
            <td class="p-2.5">
              <div class="font-bold text-slate-900">${l.full_name || l.username}</div>
              <div class="text-[10px] text-slate-500">@${l.username} (${l.user_role || ""})</div>
            </td>
            <td class="p-2.5 text-center"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${badges[l.action] || "bg-slate-100"}">${l.action}</span></td>
            <td class="p-2.5 font-semibold text-slate-700">${l.entity_type}</td>
            <td class="p-2.5 font-medium text-slate-900">${l.entity_label || "—"}</td>
            <td class="p-2.5 text-slate-600">${l.details || "—"}</td>
          </tr>`
        )
        .join("")
    : '<tr><td colspan="6" class="p-4 text-center text-slate-400">Aucune action enregistrée pour le moment.</td></tr>';
}

// Initial boot
loadDashboard();
loadProjects();
