// 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
/* Chart.js Visualizations (local pinned vendor build, zero inline scripts) */
(function () {
    "use strict";

    const PALETTE = [
        "#6366f1", "#22d3ee", "#10b981", "#f59e0b", "#ec4899",
        "#8b5cf6", "#38bdf8", "#14b8a6", "#f97316", "#a855f7",
        "#3b82f6", "#84cc16",
    ];

    function setChartDefaults() {
        if (typeof window.Chart === "undefined") return;
        Chart.defaults.color = "#94a3b8";
        Chart.defaults.font.family = '"Segoe UI", system-ui, sans-serif';
        Chart.defaults.borderColor = "rgba(148, 163, 184, 0.1)";
    }

    function showEl(el, show) {
        if (!el) return;
        el.classList.toggle("hidden", !show);
    }

    /* ---------------- Dashboard Portfolio Performance Chart ---------------- */
    function initPerformanceChart() {
        const canvas = document.getElementById("portfolioPerfChart");
        if (!canvas || typeof window.Chart === "undefined") return;

        const emptyEl = document.getElementById("perfEmptyState");
        const errorEl = document.getElementById("perfErrorState");
        const skeletonEl = document.getElementById("perfSkeleton");
        const rangeButtons = document.querySelectorAll("[data-perf-range]");
        const apiUrl = canvas.dataset.apiUrl || "/api/portfolio/performance";
        let chartInstance = null;

        async function loadRange(rangeKey) {
            showEl(errorEl, false);
            showEl(skeletonEl, true);
            try {
                const res = await fetch(`${apiUrl}?range=${encodeURIComponent(rangeKey)}`, {
                    headers: { Accept: "application/json" },
                });
                if (!res.ok) throw new Error("Failed to load performance series.");
                const data = await res.json();

                if (!data.has_data || !data.labels.length) {
                    if (chartInstance) {
                        chartInstance.destroy();
                        chartInstance = null;
                    }
                    showEl(canvas, false);
                    showEl(emptyEl, true);
                    return;
                }

                showEl(emptyEl, false);
                showEl(canvas, true);

                const ctx = canvas.getContext("2d");
                const gradient = ctx.createLinearGradient(0, 0, 0, 280);
                gradient.addColorStop(0, "rgba(99, 102, 241, 0.34)");
                gradient.addColorStop(1, "rgba(99, 102, 241, 0.01)");

                const labels = data.labels.map(window.AppUtils.formatDateLabel);
                const datasets = [
                    {
                        label: "Portfolio Value (Demo)",
                        data: data.portfolio_values,
                        borderColor: "#6366f1",
                        backgroundColor: gradient,
                        borderWidth: 2.4,
                        fill: true,
                        tension: 0.25,
                        pointRadius: data.labels.length > 45 ? 0 : 3,
                        pointHoverRadius: 5,
                    },
                    {
                        label: "Cost Basis",
                        data: data.cost_basis,
                        borderColor: "#22d3ee",
                        borderDash: [5, 4],
                        borderWidth: 1.8,
                        fill: false,
                        tension: 0.15,
                        pointRadius: 0,
                        pointHoverRadius: 4,
                    },
                ];

                if (chartInstance) {
                    chartInstance.data.labels = labels;
                    chartInstance.data.datasets = datasets;
                    chartInstance.update();
                } else {
                    chartInstance = new Chart(ctx, {
                        type: "line",
                        data: { labels, datasets },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            interaction: { mode: "index", intersect: false },
                            plugins: {
                                legend: {
                                    display: true,
                                    position: "top",
                                    align: "end",
                                    labels: { boxWidth: 12, usePointStyle: true },
                                },
                                tooltip: {
                                    backgroundColor: "#0f172a",
                                    borderColor: "rgba(148,163,184,0.25)",
                                    borderWidth: 1,
                                    padding: 12,
                                    callbacks: {
                                        label(context) {
                                            return ` ${context.dataset.label}: ${window.AppUtils.formatCurrency(context.parsed.y)}`;
                                        },
                                    },
                                },
                            },
                            scales: {
                                x: {
                                    grid: { display: false },
                                    ticks: { maxTicksLimit: 8 },
                                },
                                y: {
                                    ticks: {
                                        callback(value) {
                                            return window.AppUtils.formatCurrency(value);
                                        },
                                    },
                                },
                            },
                        },
                    });
                }
            } catch (_err) {
                showEl(canvas, false);
                showEl(emptyEl, false);
                showEl(errorEl, true);
            } finally {
                showEl(skeletonEl, false);
            }
        }

        rangeButtons.forEach(function (btn) {
            btn.addEventListener("click", function () {
                rangeButtons.forEach(function (b) { b.classList.remove("active"); });
                btn.classList.add("active");
                loadRange(btn.dataset.perfRange);
            });
        });

        loadRange("6M");

        return {
            updateLatest(currentValue, costBasis, labelText) {
                if (!chartInstance) return;
                const dsVal = chartInstance.data.datasets[0].data;
                const dsCost = chartInstance.data.datasets[1].data;
                if (!dsVal.length) return;
                dsVal[dsVal.length - 1] = Number(currentValue || 0);
                dsCost[dsCost.length - 1] = Number(costBasis || 0);
                if (labelText && chartInstance.data.labels.length) {
                    chartInstance.data.labels[chartInstance.data.labels.length - 1] = labelText;
                }
                chartInstance.update("active");
            },
        };
    }

    /* ---------------- Dashboard Allocation Donut ---------------- */
    function initAllocationChart() {
        const canvas = document.getElementById("allocationChart");
        const dataEl = document.getElementById("allocationData");
        const legendEl = document.getElementById("allocationLegend");
        const emptyEl = document.getElementById("allocEmptyState");
        const toggleButtons = document.querySelectorAll("[data-alloc-mode]");
        if (!canvas || !dataEl || typeof window.Chart === "undefined") return;

        let payload = { by_stock: [], by_sector: [] };
        try {
            payload = JSON.parse(dataEl.textContent || "{}");
        } catch (_err) {
            payload = { by_stock: [], by_sector: [] };
        }

        let chartInstance = null;

        function render(mode) {
            const rows = mode === "sector" ? (payload.by_sector || []) : (payload.by_stock || []);
            if (!rows.length) {
                if (chartInstance) {
                    chartInstance.destroy();
                    chartInstance = null;
                }
                showEl(canvas, false);
                showEl(emptyEl, true);
                if (legendEl) legendEl.innerHTML = "";
                return;
            }

            showEl(emptyEl, false);
            showEl(canvas, true);

            const labels = rows.map(function (r) { return r.label; });
            const values = rows.map(function (r) { return r.value; });
            const colors = rows.map(function (_, i) { return PALETTE[i % PALETTE.length]; });

            if (chartInstance) {
                chartInstance.data.labels = labels;
                chartInstance.data.datasets[0].data = values;
                chartInstance.data.datasets[0].backgroundColor = colors;
                chartInstance.update();
            } else {
                chartInstance = new Chart(canvas.getContext("2d"), {
                    type: "doughnut",
                    data: {
                        labels,
                        datasets: [{
                            data: values,
                            backgroundColor: colors,
                            borderColor: "#0e1526",
                            borderWidth: 2,
                            hoverOffset: 6,
                        }],
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        cutout: "66%",
                        plugins: {
                            legend: { display: false },
                            tooltip: {
                                backgroundColor: "#0f172a",
                                borderColor: "rgba(148,163,184,0.25)",
                                borderWidth: 1,
                                callbacks: {
                                    label(context) {
                                        const row = rows[context.dataIndex];
                                        return ` ${row.label}: ${window.AppUtils.formatCurrency(row.value)} (${row.pct.toFixed(1)}%)`;
                                    },
                                },
                            },
                        },
                    },
                });
            }

            if (legendEl) {
                legendEl.textContent = "";
                rows.forEach(function (row, idx) {
                    const div = document.createElement("div");
                    div.className = "alloc-legend-row";

                    const left = document.createElement("span");
                    left.className = "alloc-label";
                    const dot = document.createElement("span");
                    dot.className = "alloc-dot";
                    dot.style.backgroundColor = colors[idx];
                    const lbl = document.createElement("span");
                    lbl.textContent = row.label;
                    left.appendChild(dot);
                    left.appendChild(lbl);

                    const right = document.createElement("span");
                    right.className = "num font-semibold";
                    right.textContent = `${row.pct.toFixed(1)}%`;

                    div.appendChild(left);
                    div.appendChild(right);
                    legendEl.appendChild(div);
                });
            }
        }

        let currentMode = "stock";

        toggleButtons.forEach(function (btn) {
            btn.addEventListener("click", function () {
                toggleButtons.forEach(function (b) { b.classList.remove("active"); });
                btn.classList.add("active");
                currentMode = btn.dataset.allocMode;
                render(currentMode);
            });
        });

        render("stock");

        return {
            updateData(byStock, bySector) {
                payload = { by_stock: byStock || [], by_sector: bySector || [] };
                render(currentMode);
            },
        };
    }

    /* ---------------- Stock Detail Historical Price Chart ---------------- */
    function initStockHistoryChart() {
        const canvas = document.getElementById("stockHistoryChart");
        if (!canvas || typeof window.Chart === "undefined") return;

        const apiUrl = canvas.dataset.apiUrl;
        const changeBadge = document.getElementById("periodChangeBadge");
        const errorEl = document.getElementById("stockChartError");
        const buttons = document.querySelectorAll("[data-stock-range]");
        let chartInstance = null;

        async function loadRange(rangeKey) {
            showEl(errorEl, false);
            try {
                const res = await fetch(`${apiUrl}?range=${encodeURIComponent(rangeKey)}`, {
                    headers: { Accept: "application/json" },
                });
                if (!res.ok) throw new Error("Unable to fetch history.");
                const data = await res.json();
                if (!data.has_data) return;

                const isPositive = Number(data.period_change_pct) >= 0;
                const strokeColor = isPositive ? "#10b981" : "#f43f5e";
                const ctx = canvas.getContext("2d");
                const gradient = ctx.createLinearGradient(0, 0, 0, 300);
                gradient.addColorStop(0, isPositive ? "rgba(16, 185, 129, 0.30)" : "rgba(244, 63, 94, 0.28)");
                gradient.addColorStop(1, "rgba(16, 185, 129, 0.0)");

                if (changeBadge) {
                    const sign = isPositive ? "+" : "";
                    changeBadge.textContent = `${rangeKey}: ${sign}${Number(data.period_change_pct).toFixed(2)}%`;
                    changeBadge.className = `badge ${isPositive ? "badge-gain" : "badge-loss"}`;
                }

                const labels = data.labels.map(window.AppUtils.formatDateLabel);
                if (chartInstance) {
                    chartInstance.data.labels = labels;
                    chartInstance.data.datasets[0].data = data.prices;
                    chartInstance.data.datasets[0].borderColor = strokeColor;
                    chartInstance.data.datasets[0].backgroundColor = gradient;
                    chartInstance.update();
                } else {
                    chartInstance = new Chart(ctx, {
                        type: "line",
                        data: {
                            labels,
                            datasets: [{
                                label: `${data.symbol} Close (Demo)`,
                                data: data.prices,
                                borderColor: strokeColor,
                                backgroundColor: gradient,
                                borderWidth: 2.3,
                                fill: true,
                                tension: 0.2,
                                pointRadius: data.labels.length > 40 ? 0 : 3,
                                pointHoverRadius: 5,
                            }],
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            interaction: { mode: "index", intersect: false },
                            plugins: {
                                legend: { display: false },
                                tooltip: {
                                    backgroundColor: "#0f172a",
                                    borderColor: "rgba(148,163,184,0.25)",
                                    borderWidth: 1,
                                    callbacks: {
                                        label(context) {
                                            return ` Demo Close: ${window.AppUtils.formatCurrency(context.parsed.y)}`;
                                        },
                                    },
                                },
                            },
                            scales: {
                                x: { grid: { display: false }, ticks: { maxTicksLimit: 9 } },
                                y: {
                                    ticks: {
                                        callback(val) {
                                            return window.AppUtils.formatCurrency(val);
                                        },
                                    },
                                },
                            },
                        },
                    });
                }
            } catch (_err) {
                showEl(errorEl, true);
            }
        }

        buttons.forEach(function (btn) {
            btn.addEventListener("click", function () {
                buttons.forEach(function (b) { b.classList.remove("active"); });
                btn.classList.add("active");
                loadRange(btn.dataset.stockRange);
            });
        });

        loadRange("6M");
    }

    /* ---------------- Dashboard Investment vs Current Value Bar Chart ---------------- */
    function initComparisonChart() {
        const canvas = document.getElementById("investedVsValueChart");
        const dataEl = document.getElementById("comparisonData");
        const emptyEl = document.getElementById("comparisonEmptyState");
        if (!canvas || !dataEl || typeof window.Chart === "undefined") return;

        let rows = [];
        try {
            rows = JSON.parse(dataEl.textContent || "[]");
        } catch (_err) {
            rows = [];
        }

        if (!rows.length) {
            showEl(canvas, false);
            showEl(emptyEl, true);
            return;
        }
        showEl(emptyEl, false);
        showEl(canvas, true);

        const chartInstance = new Chart(canvas.getContext("2d"), {
            type: "bar",
            data: {
                labels: rows.map(function (r) { return r.label; }),
                datasets: [
                    {
                        label: "Invested",
                        data: rows.map(function (r) { return r.invested; }),
                        backgroundColor: "rgba(99, 102, 241, 0.72)",
                        borderRadius: 6,
                        maxBarThickness: 28,
                    },
                    {
                        label: "Current Value (Demo)",
                        data: rows.map(function (r) { return r.current_value; }),
                        backgroundColor: "rgba(34, 211, 238, 0.82)",
                        borderRadius: 6,
                        maxBarThickness: 28,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: "index", intersect: false },
                plugins: {
                    legend: {
                        display: true,
                        position: "top",
                        align: "end",
                        labels: { boxWidth: 11, usePointStyle: true },
                    },
                    tooltip: {
                        backgroundColor: "#0f172a",
                        borderColor: "rgba(148,163,184,0.25)",
                        borderWidth: 1,
                        callbacks: {
                            label(context) {
                                return ` ${context.dataset.label}: ${window.AppUtils.formatCurrency(context.parsed.y)}`;
                            },
                        },
                    },
                },
                scales: {
                    x: { grid: { display: false } },
                    y: {
                        ticks: {
                            callback(val) {
                                return window.AppUtils.formatCurrency(val);
                            },
                        },
                    },
                },
            },
        });

        return {
            updateData(nextRows) {
                if (!nextRows || !nextRows.length) return;
                chartInstance.data.labels = nextRows.map(function (r) { return r.label; });
                chartInstance.data.datasets[0].data = nextRows.map(function (r) { return r.invested; });
                chartInstance.data.datasets[1].data = nextRows.map(function (r) { return r.current_value; });
                chartInstance.update("active");
            },
        };
    }

    window.PortfolioCharts = {
        perf: null,
        alloc: null,
        comp: null,
        updatePerformanceLatest(currentValue, costBasis, labelText) {
            if (this.perf) this.perf.updateLatest(currentValue, costBasis, labelText);
        },
        updateAllocation(byStock, bySector) {
            if (this.alloc) this.alloc.updateData(byStock, bySector);
        },
        updateComparison(rows) {
            if (this.comp) this.comp.updateData(rows);
        },
    };

    document.addEventListener("DOMContentLoaded", function () {
        setChartDefaults();
        window.PortfolioCharts.perf = initPerformanceChart() || null;
        window.PortfolioCharts.alloc = initAllocationChart() || null;
        window.PortfolioCharts.comp = initComparisonChart() || null;
        initStockHistoryChart();
    });
})();
