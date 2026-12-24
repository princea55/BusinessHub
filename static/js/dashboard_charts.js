(() => {
  const PALETTE = {
    indigo: { bg: "rgba(79, 70, 229, 0.85)", border: "rgb(67, 56, 202)" },
    emerald: { bg: "rgba(5, 150, 105, 0.85)", border: "rgb(4, 120, 87)" },
    amber: { bg: "rgba(217, 119, 6, 0.85)", border: "rgb(180, 83, 9)" },
    rose: { bg: "rgba(225, 29, 72, 0.85)", border: "rgb(190, 18, 60)" },
    slate: { bg: "rgba(100, 116, 139, 0.78)", border: "rgb(71, 85, 105)" },
  };

  function isReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    );
  }

  function setContainerState(container, state) {
    const loadingEl = container.querySelector("[data-chart-loading]");
    const canvasWrap = container.querySelector("[data-chart-canvas-wrap]");
    const emptyEl = container.querySelector("[data-chart-empty]");
    const errorEl = container.querySelector("[data-chart-error]");

    if (loadingEl) loadingEl.classList.toggle("hidden", state !== "loading");
    if (canvasWrap) canvasWrap.classList.toggle("hidden", state !== "ready");
    if (emptyEl) emptyEl.classList.toggle("hidden", state !== "empty");
    if (errorEl) errorEl.classList.toggle("hidden", state !== "error");
  }

  function buildDatasets(payload) {
    const isLine = payload.chart_type === "line";
    const isDoughnut = payload.chart_type === "doughnut";

    return (payload.datasets || []).map((dataset) => {
      if (isDoughnut) {
        const keys = dataset.color_keys || [];
        return {
          label: dataset.label,
          data: dataset.data || [],
          backgroundColor: keys.map((key) => (PALETTE[key] || PALETTE.slate).bg),
          borderColor: "#ffffff",
          borderWidth: 2,
          hoverOffset: 4,
        };
      }

      const color = PALETTE[dataset.color_key] || PALETTE.indigo;
      if (isLine) {
        return {
          label: dataset.label,
          data: dataset.data || [],
          borderColor: color.border,
          backgroundColor: "rgba(79, 70, 229, 0.12)",
          fill: true,
          tension: 0.25,
          pointRadius: 4,
          pointHoverRadius: 6,
          borderWidth: 2,
        };
      }

      return {
        label: dataset.label,
        data: dataset.data || [],
        backgroundColor: color.bg,
        borderColor: color.border,
        borderWidth: 1,
        borderRadius: 4,
      };
    });
  }

  function buildChartOptions(payload, reducedMotion) {
    const isDoughnut = payload.chart_type === "doughnut";
    const isStacked = Boolean(payload.stacked);

    const options = {
      responsive: true,
      maintainAspectRatio: false,
      animation: reducedMotion ? false : { duration: 350 },
      plugins: {
        legend: {
          position: isDoughnut ? "bottom" : "top",
          labels: {
            color: "#334155",
            boxWidth: 12,
            padding: 16,
            font: { size: 12 },
          },
        },
        tooltip: {
          backgroundColor: "#0f172a",
          titleColor: "#f8fafc",
          bodyColor: "#f8fafc",
          padding: 10,
        },
      },
    };

    if (reducedMotion) {
      options.transitions = { active: { animation: { duration: 0 } } };
    }

    if (!isDoughnut) {
      options.scales = {
        x: {
          stacked: isStacked,
          grid: { display: false },
          ticks: { color: "#475569", font: { size: 12 } },
        },
        y: {
          stacked: isStacked,
          beginAtZero: true,
          grid: { color: "rgba(148, 163, 184, 0.2)" },
          ticks: {
            color: "#475569",
            precision: 0,
            font: { size: 12 },
          },
        },
      };
    }

    return options;
  }

  async function initChartContainer(container) {
    const canvas = container.querySelector("canvas[data-chart-url]");
    if (!canvas) {
      return;
    }

    if (typeof window.Chart === "undefined") {
      setContainerState(container, "error");
      return;
    }

    setContainerState(container, "loading");

    try {
      const response = await fetch(canvas.dataset.chartUrl, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      const contentType = response.headers.get("content-type") || "";
      if (!response.ok || !contentType.includes("application/json")) {
        throw new Error(`Unexpected chart response (${response.status})`);
      }

      const payload = await response.json();
      if (!payload || !payload.has_data) {
        setContainerState(container, "empty");
        return;
      }

      const existing = window.Chart.getChart(canvas);
      if (existing) {
        existing.destroy();
      }

      setContainerState(container, "ready");
      new window.Chart(canvas.getContext("2d"), {
        type: payload.chart_type || "bar",
        data: {
          labels: payload.labels || [],
          datasets: buildDatasets(payload),
        },
        options: buildChartOptions(payload, isReducedMotion()),
      });
    } catch (_error) {
      setContainerState(container, "error");
    }
  }

  function initDashboardCharts() {
    const containers = document.querySelectorAll("[data-dashboard-chart]");
    containers.forEach((container) => {
      initChartContainer(container);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initDashboardCharts);
  } else {
    initDashboardCharts();
  }
})();
