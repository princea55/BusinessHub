(() => {
  const DEFAULT_CENTER = [39.8283, -98.5795];
  const DEFAULT_ZOOM = 4;
  const FOCUS_ZOOM = 12;
  const SEARCH_DEBOUNCE_MS = 300;
  const SVG_NS = "http://www.w3.org/2000/svg";

  function isReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    );
  }

  function createSvgElement(pathD, className, viewBox = "0 0 20 20") {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", viewBox);
    svg.setAttribute("fill", "currentColor");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", className);
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("fill-rule", "evenodd");
    path.setAttribute("clip-rule", "evenodd");
    path.setAttribute("d", pathD);
    svg.appendChild(path);
    return svg;
  }

  function getTypeIconPath(locationType) {
    if (locationType === "office") {
      return "M4 16.5v-13h-.25a.75.75 0 0 1 0-1.5h12.5a.75.75 0 0 1 0 1.5H16v13h.25a.75.75 0 0 1 0 1.5h-3.5a.75.75 0 0 1-.75-.75v-2.25a1 1 0 0 0-1-1h-2a1 1 0 0 0-1 1v2.25a.75.75 0 0 1-.75.75h-3.5a.75.75 0 0 1 0-1.5H4Z";
    }
    return "m9.69 18.933.003.001C9.89 19.02 10 19 10 19s.11.02.308-.066l.002-.001.006-.003.018-.008a5.741 5.741 0 0 0 .281-.14c.186-.096.446-.24.757-.433.62-.384 1.445-.966 2.274-1.765C15.302 14.988 17 12.493 17 9A7 7 0 1 0 3 9c0 3.492 1.698 5.988 3.355 7.584a13.731 13.731 0 0 0 2.273 1.765 11.842 11.842 0 0 0 .976.544l.062.029.018.008.006.003ZM10 11.25a2.25 2.25 0 1 0 0-4.5 2.25 2.25 0 0 0 0 4.5Z";
  }

  function getStatusMeta(status) {
    if (status === "active") {
      return {
        label: "Active",
        classes: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
        path: "M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16Zm3.857-9.809a.75.75 0 0 0-1.214-.882l-3.483 4.79-1.88-1.88a.75.75 0 1 0-1.06 1.061l2.5 2.5a.75.75 0 0 0 1.137-.089l4-5.5Z",
      };
    }
    return {
      label: "Inactive",
      classes: "bg-slate-100 text-slate-700 ring-slate-500/20",
      path: "M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16ZM6.75 9.25a.75.75 0 0 0 0 1.5h6.5a.75.75 0 0 0 0-1.5h-6.5Z",
    };
  }

  function buildTypeBadge(location) {
    const isOffice = location.location_type === "office";
    const span = document.createElement("span");
    span.className = isOffice
      ? "inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-800 ring-1 ring-inset ring-indigo-600/20"
      : "inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800 ring-1 ring-inset ring-emerald-600/20";
    span.appendChild(createSvgElement(getTypeIconPath(location.location_type), "h-3.5 w-3.5"));
    const label = document.createElement("span");
    label.textContent = location.location_type_display;
    span.appendChild(label);
    return span;
  }

  function buildStatusBadge(status) {
    const meta = getStatusMeta(status);
    const span = document.createElement("span");
    span.className = `inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${meta.classes}`;
    span.appendChild(createSvgElement(meta.path, "h-3.5 w-3.5"));
    const label = document.createElement("span");
    label.textContent = meta.label;
    span.appendChild(label);
    return span;
  }

  function createMarkerIcon(location) {
    const isOffice = location.location_type === "office";
    const isInactive = location.status !== "active";

    const wrapper = document.createElement("div");
    wrapper.style.width = "32px";
    wrapper.style.height = "32px";
    wrapper.style.display = "flex";
    wrapper.style.alignItems = "center";
    wrapper.style.justifyContent = "center";
    wrapper.style.borderRadius = isOffice ? "8px" : "9999px";
    wrapper.style.boxShadow = "0 2px 6px rgba(15, 23, 42, 0.28)";
    if (isInactive) {
      wrapper.style.backgroundColor = "#f1f5f9";
      wrapper.style.color = "#475569";
      wrapper.style.border = "2px dashed #64748b";
    } else if (isOffice) {
      wrapper.style.backgroundColor = "#4f46e5";
      wrapper.style.color = "#ffffff";
      wrapper.style.border = "2px solid #ffffff";
    } else {
      wrapper.style.backgroundColor = "#059669";
      wrapper.style.color = "#ffffff";
      wrapper.style.border = "2px solid #ffffff";
    }
    wrapper.appendChild(createSvgElement(getTypeIconPath(location.location_type), "h-4 w-4"));

    return window.L.divIcon({
      html: wrapper.outerHTML,
      className: "businesshub-map-marker",
      iconSize: [32, 32],
      iconAnchor: [16, 16],
      popupAnchor: [0, -16],
    });
  }

  function createPopupNode(location, onSelect) {
    const container = document.createElement("div");
    container.className = "min-w-[210px] space-y-1.5 text-sm text-slate-800";

    const title = document.createElement("p");
    title.className = "font-semibold text-slate-900";
    title.textContent = location.name;
    container.appendChild(title);

    const meta = document.createElement("p");
    meta.className = "text-xs text-slate-600";
    meta.textContent = `${location.location_type_display} · ${location.status_display}`;
    container.appendChild(meta);

    const area = document.createElement("p");
    area.className = "text-xs text-slate-700";
    area.textContent = location.address_display || location.area_summary;
    container.appendChild(area);

    const actions = document.createElement("div");
    actions.className = "pt-1";
    const inspectBtn = document.createElement("button");
    inspectBtn.type = "button";
    inspectBtn.className =
      "rounded bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700";
    inspectBtn.textContent = "Inspect details";
    inspectBtn.addEventListener("click", () => {
      onSelect(location.id, { pan: false, focusPanel: true });
    });
    actions.appendChild(inspectBtn);
    container.appendChild(actions);

    return container;
  }

  function addDetailRow(dl, label, value, mono = false) {
    const wrap = document.createElement("div");
    const dt = document.createElement("dt");
    dt.className = "text-xs font-medium text-slate-500";
    dt.textContent = label;
    const dd = document.createElement("dd");
    dd.className = mono ? "mt-0.5 font-mono text-xs text-slate-700" : "mt-0.5 text-slate-900";
    dd.textContent = value;
    wrap.appendChild(dt);
    wrap.appendChild(dd);
    dl.appendChild(wrap);
    return wrap;
  }

  function renderDetailPanel(container, location) {
    if (!container) {
      return;
    }
    container.textContent = "";

    const aside = document.createElement("aside");
    aside.setAttribute("data-location-detail-panel", "");
    aside.setAttribute("data-selected-location-id", location ? String(location.id) : "");
    aside.setAttribute("aria-labelledby", "location-detail-heading");
    aside.setAttribute("aria-live", "polite");
    aside.className = "rounded-xl border border-slate-200 bg-white p-5 shadow-sm";

    const header = document.createElement("div");
    header.className = "flex items-start justify-between gap-3 border-b border-slate-100 pb-4";
    const titleWrap = document.createElement("div");
    const kicker = document.createElement("p");
    kicker.className = "text-xs font-semibold uppercase tracking-wide text-slate-500";
    kicker.textContent = "Location Details";
    const heading = document.createElement("h2");
    heading.id = "location-detail-heading";
    heading.className = "mt-1 text-lg font-semibold text-slate-900";
    heading.textContent = location ? location.name : "No Location Selected";
    titleWrap.appendChild(kicker);
    titleWrap.appendChild(heading);

    if (location) {
      const codeP = document.createElement("p");
      codeP.className = "mt-0.5 text-xs font-medium text-slate-500";
      codeP.textContent = `Code: ${location.code}`;
      titleWrap.appendChild(codeP);
    }
    header.appendChild(titleWrap);
    if (location) {
      header.appendChild(buildStatusBadge(location.status));
    }
    aside.appendChild(header);

    if (!location) {
      const emptyNote = document.createElement("p");
      emptyNote.className = "mt-4 text-sm text-slate-600";
      emptyNote.textContent =
        "Select any map marker or choose a row in the accessible locations table below to inspect coordinates and area details.";
      aside.appendChild(emptyNote);
      container.appendChild(aside);
      return;
    }

    const body = document.createElement("div");
    body.className = "mt-4 space-y-4 text-sm";

    const badges = document.createElement("div");
    badges.className = "flex flex-wrap items-center gap-2";
    badges.appendChild(buildTypeBadge(location));
    body.appendChild(badges);

    const dl = document.createElement("dl");
    dl.className = "space-y-3 border-t border-slate-100 pt-3";
    const isOffice = location.location_type === "office";
    const addrWrap = addDetailRow(
      dl,
      isOffice ? "Office Address" : "Service Area (Anonymized)",
      location.address_display || location.area_summary,
    );
    if (!isOffice) {
      const privacyDd = document.createElement("dd");
      privacyDd.className = "mt-1 text-xs text-slate-500";
      privacyDd.textContent = "Private member street addresses are omitted for privacy.";
      addrWrap.appendChild(privacyDd);
    }
    addDetailRow(
      dl,
      "Coordinates",
      `${location.latitude.toFixed(6)}, ${location.longitude.toFixed(6)}`,
      true,
    );
    if (isOffice && location.operating_hours) {
      addDetailRow(dl, "Operating Hours", location.operating_hours);
    }
    if (isOffice && location.contact_phone) {
      addDetailRow(dl, "Phone", location.contact_phone);
    }
    if (isOffice && location.contact_email) {
      addDetailRow(dl, "Email", location.contact_email);
    }
    if (location.notes) {
      addDetailRow(dl, "Notes", location.notes);
    }
    body.appendChild(dl);

    const footer = document.createElement("div");
    footer.className = "flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4";
    const focusBtn = document.createElement("button");
    focusBtn.type = "button";
    focusBtn.setAttribute("data-focus-selected-marker", "");
    focusBtn.setAttribute("data-location-id", String(location.id));
    focusBtn.className =
      "inline-flex items-center justify-center rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-600 focus:ring-offset-2";
    focusBtn.textContent = "Focus on map";

    const detailLink = document.createElement("a");
    detailLink.href = location.detail_url;
    detailLink.className =
      "inline-flex items-center justify-center rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-600 focus:ring-offset-2";
    detailLink.textContent = "Open detail view";

    footer.appendChild(focusBtn);
    footer.appendChild(detailLink);
    body.appendChild(footer);
    aside.appendChild(body);
    container.appendChild(aside);
  }

  function renderResultsTable(container, payload, selectedId) {
    if (!container) {
      return;
    }
    container.textContent = "";

    const wrapper = document.createElement("div");
    wrapper.className = "space-y-4";

    const headerRow = document.createElement("div");
    headerRow.className = "flex flex-wrap items-center justify-between gap-2";

    const announcement = document.createElement("p");
    announcement.setAttribute("data-locations-announcement", "");
    announcement.setAttribute("role", "status");
    announcement.setAttribute("aria-live", "polite");
    announcement.className = "text-sm text-slate-600";
    const plural = payload.count === 1 ? "" : "s";
    announcement.textContent = `Showing ${payload.displayed_count} of ${payload.count} location${plural}.`;
    headerRow.appendChild(announcement);

    if (payload.truncated) {
      const truncNote = document.createElement("p");
      truncNote.className = "text-xs font-medium text-amber-800";
      truncNote.textContent = `Displaying the first ${payload.displayed_count} matching locations. Refine filters to narrow results.`;
      headerRow.appendChild(truncNote);
    }
    wrapper.appendChild(headerRow);

    if (!payload.locations || payload.locations.length === 0) {
      const emptyBox = document.createElement("div");
      emptyBox.className =
        "rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center";
      const emptyTitle = document.createElement("h3");
      emptyTitle.className = "text-sm font-semibold text-slate-900";
      emptyTitle.textContent = "No locations found";
      const emptyDesc = document.createElement("p");
      emptyDesc.className = "mt-1 text-sm text-slate-500";
      emptyDesc.textContent =
        "No office or member service locations match the current search and filters.";
      emptyBox.appendChild(emptyTitle);
      emptyBox.appendChild(emptyDesc);
      wrapper.appendChild(emptyBox);
      container.appendChild(wrapper);
      return;
    }

    const scrollBox = document.createElement("div");
    scrollBox.className = "overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm";
    const table = document.createElement("table");
    table.className = "min-w-full divide-y divide-slate-200 text-left text-sm";

    const caption = document.createElement("caption");
    caption.className = "sr-only";
    caption.textContent = "BusinessHub office locations and anonymized member service areas";
    table.appendChild(caption);

    const thead = document.createElement("thead");
    thead.className = "bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-600";
    const headRow = document.createElement("tr");
    ["Location", "Type", "Status", "Area / Address", "Coordinates", "Actions"].forEach(
      (label, index) => {
        const th = document.createElement("th");
        th.scope = "col";
        th.className = index === 5 ? "px-4 py-3 text-right" : "px-4 py-3";
        th.textContent = label;
        headRow.appendChild(th);
      },
    );
    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    tbody.className = "divide-y divide-slate-100 bg-white text-slate-800";

    payload.locations.forEach((loc) => {
      const isSelected = loc.id === selectedId;
      const tr = document.createElement("tr");
      tr.setAttribute("data-location-row", String(loc.id));
      tr.className = isSelected ? "bg-indigo-50/60" : "hover:bg-slate-50";

      const nameTh = document.createElement("th");
      nameTh.scope = "row";
      nameTh.className = "px-4 py-3 font-medium text-slate-900";
      const nameDiv = document.createElement("div");
      nameDiv.textContent = loc.name;
      const codeDiv = document.createElement("div");
      codeDiv.className = "text-xs font-normal text-slate-500";
      codeDiv.textContent = loc.code;
      nameTh.appendChild(nameDiv);
      nameTh.appendChild(codeDiv);
      tr.appendChild(nameTh);

      const typeTd = document.createElement("td");
      typeTd.className = "px-4 py-3";
      typeTd.appendChild(buildTypeBadge(loc));
      tr.appendChild(typeTd);

      const statusTd = document.createElement("td");
      statusTd.className = "px-4 py-3";
      statusTd.appendChild(buildStatusBadge(loc.status));
      tr.appendChild(statusTd);

      const areaTd = document.createElement("td");
      areaTd.className = "px-4 py-3 text-slate-700";
      areaTd.textContent = loc.address_display || loc.area_summary;
      tr.appendChild(areaTd);

      const coordTd = document.createElement("td");
      coordTd.className = "px-4 py-3 font-mono text-xs text-slate-600";
      coordTd.textContent = `${loc.latitude.toFixed(6)}, ${loc.longitude.toFixed(6)}`;
      tr.appendChild(coordTd);

      const actionTd = document.createElement("td");
      actionTd.className = "px-4 py-3 text-right";
      const actionWrap = document.createElement("div");
      actionWrap.className = "inline-flex items-center gap-2";

      const selectBtn = document.createElement("button");
      selectBtn.type = "button";
      selectBtn.setAttribute("data-select-location", String(loc.id));
      selectBtn.setAttribute("aria-pressed", isSelected ? "true" : "false");
      selectBtn.className =
        "rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-600";
      selectBtn.textContent = "Select on map";

      const detailLink = document.createElement("a");
      detailLink.href = loc.detail_url;
      detailLink.className =
        "rounded-md px-2 py-1 text-xs font-medium text-indigo-600 hover:text-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-600";
      detailLink.textContent = "Details";

      actionWrap.appendChild(selectBtn);
      actionWrap.appendChild(detailLink);
      actionTd.appendChild(actionWrap);
      tr.appendChild(actionTd);
      tbody.appendChild(tr);
    });

    table.appendChild(tbody);
    scrollBox.appendChild(table);
    wrapper.appendChild(scrollBox);
    container.appendChild(wrapper);
  }

  function initLocationsMap() {
    const mapEl = document.getElementById("locations-map");
    const filterForm = document.getElementById("locations-filter-form");
    if (!mapEl || !filterForm) {
      return;
    }

    const loadingEl = document.querySelector("[data-map-loading]");
    const emptyEl = document.querySelector("[data-map-empty]");
    const errorEl = document.querySelector("[data-map-error]");
    const tileWarningEl = document.querySelector("[data-map-tile-warning]");
    const detailContainer = document.getElementById("location-detail-panel-container");
    const resultsContainer = document.getElementById("locations-results");
    const resetViewBtn = document.querySelector("[data-map-reset]");
    const clearFiltersLink = filterForm.querySelector("[data-filter-reset]");

    if (typeof window.L === "undefined") {
      if (errorEl) errorEl.classList.remove("hidden");
      return;
    }

    const map = window.L.map(mapEl, {
      center: DEFAULT_CENTER,
      zoom: DEFAULT_ZOOM,
      scrollWheelZoom: false,
    });

    const tileLayer = window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
      referrerPolicy: "strict-origin-when-cross-origin",
    });

    let tileErrorShown = false;
    tileLayer.on("tileerror", () => {
      if (!tileErrorShown && tileWarningEl) {
        tileErrorShown = true;
        tileWarningEl.classList.remove("hidden");
      }
    });
    tileLayer.addTo(map);

    const markerLayer = window.L.layerGroup().addTo(map);
    const markerIndex = new Map();
    let currentLocations = [];
    let selectedId = Number(mapEl.dataset.selectedId) || null;
    let activeController = null;
    let debounceTimer = null;

    function updateRowSelectionUI() {
      document.querySelectorAll("[data-location-row]").forEach((row) => {
        const rowId = Number(row.getAttribute("data-location-row"));
        const active = rowId === selectedId;
        row.classList.toggle("bg-indigo-50/60", active);
        row.classList.toggle("hover:bg-slate-50", !active);
        const btn = row.querySelector("[data-select-location]");
        if (btn) {
          btn.setAttribute("aria-pressed", active ? "true" : "false");
        }
      });
    }

    function fitMapToMarkers() {
      const markers = Array.from(markerIndex.values());
      if (markers.length === 0) {
        map.setView(DEFAULT_CENTER, DEFAULT_ZOOM, { animate: false });
        return;
      }
      if (markers.length === 1) {
        map.setView(markers[0].getLatLng(), FOCUS_ZOOM, { animate: !isReducedMotion() });
        return;
      }
      const bounds = window.L.featureGroup(markers).getBounds();
      map.fitBounds(bounds.pad(0.18), { animate: !isReducedMotion(), maxZoom: 13 });
    }

    function focusMarker(locationId) {
      const marker = markerIndex.get(locationId);
      if (!marker) {
        return;
      }
      map.setView(marker.getLatLng(), Math.max(map.getZoom(), FOCUS_ZOOM), {
        animate: !isReducedMotion(),
      });
      marker.openPopup();
    }

    function selectLocation(locationId, options = {}) {
      const match = currentLocations.find((item) => item.id === locationId) || null;
      selectedId = match ? match.id : null;
      renderDetailPanel(detailContainer, match);
      updateRowSelectionUI();
      if (options.pan && match) {
        focusMarker(match.id);
      }
      if (options.focusPanel && detailContainer) {
        const heading = detailContainer.querySelector("#location-detail-heading");
        if (heading) {
          heading.setAttribute("tabindex", "-1");
          heading.focus();
        }
      }
    }

    function updateSummaryCounts(counts) {
      if (!counts) return;
      const totalEl = document.querySelector("[data-count-total]");
      const officeEl = document.querySelector("[data-count-office]");
      const memberEl = document.querySelector("[data-count-member]");
      if (totalEl) totalEl.textContent = String(counts.total ?? 0);
      if (officeEl) officeEl.textContent = String(counts.office ?? 0);
      if (memberEl) memberEl.textContent = String(counts.member_location ?? 0);
    }

    function syncBrowserQuery(params) {
      const url = new URL(window.location.href);
      ["q", "type", "status"].forEach((key) => {
        const val = params.get(key);
        if (val) {
          url.searchParams.set(key, val);
        } else {
          url.searchParams.delete(key);
        }
      });
      window.history.replaceState({}, "", url.toString());
    }

    async function loadLocations() {
      const markersBaseUrl = mapEl.dataset.markersUrl || filterForm.dataset.markersUrl;
      if (!markersBaseUrl) {
        return;
      }

      if (activeController) {
        activeController.abort();
      }
      activeController = new AbortController();

      const formData = new FormData(filterForm);
      const params = new URLSearchParams();
      ["q", "type", "status"].forEach((key) => {
        const raw = String(formData.get(key) || "").trim();
        if (raw) {
          params.set(key, raw);
        }
      });
      syncBrowserQuery(params);

      if (loadingEl) loadingEl.classList.remove("hidden");
      if (errorEl) errorEl.classList.add("hidden");

      try {
        const queryString = params.toString();
        const requestUrl = queryString ? `${markersBaseUrl}?${queryString}` : markersBaseUrl;
        const response = await fetch(requestUrl, {
          headers: { Accept: "application/json" },
          credentials: "same-origin",
          signal: activeController.signal,
        });
        const contentType = response.headers.get("content-type") || "";
        if (!response.ok || !contentType.includes("application/json")) {
          throw new Error(`Unexpected marker response (${response.status})`);
        }

        const payload = await response.json();
        currentLocations = payload.locations || [];
        markerLayer.clearLayers();
        markerIndex.clear();

        currentLocations.forEach((loc) => {
          const marker = window.L.marker([loc.latitude, loc.longitude], {
            icon: createMarkerIcon(loc),
            title: `${loc.name} (${loc.location_type_display})`,
            alt: `${loc.name} (${loc.location_type_display})`,
          });
          marker.bindPopup(createPopupNode(loc, selectLocation));
          marker.on("click", () => selectLocation(loc.id, { pan: false }));
          marker.addTo(markerLayer);
          markerIndex.set(loc.id, marker);
        });

        if (emptyEl) {
          emptyEl.classList.toggle("hidden", currentLocations.length > 0);
        }
        updateSummaryCounts(payload.counts);

        const stillExists = currentLocations.some((item) => item.id === selectedId);
        if (!stillExists) {
          selectedId = currentLocations.length > 0 ? currentLocations[0].id : null;
        }

        renderResultsTable(resultsContainer, payload, selectedId);
        selectLocation(selectedId, { pan: false });
        fitMapToMarkers();
      } catch (error) {
        if (error && error.name === "AbortError") {
          return;
        }
        if (errorEl) errorEl.classList.remove("hidden");
      } finally {
        if (loadingEl) loadingEl.classList.add("hidden");
      }
    }

    const searchInput = document.getElementById("locations-search");
    const typeSelect = document.getElementById("locations-filter-type");
    const statusSelect = document.getElementById("locations-filter-status");

    if (searchInput) {
      searchInput.addEventListener("input", () => {
        window.clearTimeout(debounceTimer);
        debounceTimer = window.setTimeout(loadLocations, SEARCH_DEBOUNCE_MS);
      });
    }
    if (typeSelect) {
      typeSelect.addEventListener("change", loadLocations);
    }
    if (statusSelect) {
      statusSelect.addEventListener("change", loadLocations);
    }

    filterForm.addEventListener("submit", (event) => {
      event.preventDefault();
      window.clearTimeout(debounceTimer);
      loadLocations();
    });

    if (clearFiltersLink) {
      clearFiltersLink.addEventListener("click", (event) => {
        event.preventDefault();
        filterForm.reset();
        if (searchInput) searchInput.value = "";
        if (typeSelect) typeSelect.value = "";
        if (statusSelect) statusSelect.value = "";
        loadLocations();
      });
    }

    if (resetViewBtn) {
      resetViewBtn.addEventListener("click", fitMapToMarkers);
    }

    if (resultsContainer) {
      resultsContainer.addEventListener("click", (event) => {
        const button = event.target.closest("[data-select-location]");
        if (!button) return;
        const id = Number(button.getAttribute("data-select-location"));
        if (id) {
          selectLocation(id, { pan: true });
        }
      });
    }

    if (detailContainer) {
      detailContainer.addEventListener("click", (event) => {
        const button = event.target.closest("[data-focus-selected-marker]");
        if (!button) return;
        const id = Number(button.getAttribute("data-location-id"));
        if (id) {
          focusMarker(id);
        }
      });
    }

    loadLocations();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initLocationsMap);
  } else {
    initLocationsMap();
  }
})();