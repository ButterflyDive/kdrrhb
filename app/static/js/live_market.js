// free signals: https://194-242-56-10.sslip.io/m/gh
/* Live Simulated Market Client — Polling, Ticker, Flash Animations & In-Place Chart Updates */
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        const tickerBar = document.getElementById("liveMarketTickerBar");
        if (!tickerBar) return;

        const intervalMs = Math.min(5000, Math.max(3000, Number(tickerBar.dataset.intervalMs || 4000)));
        const isDashboard = Boolean(document.getElementById("holdingsTable") || document.getElementById("kpiCurrentValue"));
        const apiUrl = isDashboard ? "/api/market/live-snapshot" : "/api/market/live";

        const statusPill = document.getElementById("liveStatusPill");
        const statusText = document.getElementById("liveStatusText");
        const toggleBtn = document.getElementById("tickerPauseBtn");
        const lastUpdatedEl = document.getElementById("liveLastUpdated");
        const notifBadge = document.getElementById("notifBadge");
        const sidebarNotifBadge = document.getElementById("sidebarNotifBadge");

        const prevStockPrices = new Map();
        const prevKpiValues = new Map();
        let paused = false;
        let inFlight = false;
        let errorStreak = 0;
        let timerId = null;

        function fmtSigned(val, currency) {
            const num = Number(val || 0);
            const absFormatted = window.AppUtils.formatCurrency(Math.abs(num), currency);
            if (num > 0) return "+" + absFormatted;
            if (num < 0) return "-" + absFormatted;
            return absFormatted;
        }

        function fmtPct(val) {
            const num = Number(val || 0);
            return `${num > 0 ? "+" : ""}${num.toFixed(2)}%`;
        }

        function triggerFlash(el, direction) {
            if (!el || !direction || direction === "flat") return;
            const cls = direction === "up" ? "flash-up" : "flash-down";
            el.classList.remove("flash-up", "flash-down");
            void el.offsetWidth; // Reflow to restart animation reliably
            el.classList.add(cls);
        }

        function setStatus(mode, label) {
            if (statusPill) {
                statusPill.classList.toggle("is-paused", mode === "paused");
                statusPill.classList.toggle("is-error", mode === "error");
            }
            if (statusText) statusText.textContent = label;
            tickerBar.classList.toggle("is-paused", mode === "paused");
        }

        function formatTime(isoStr) {
            try {
                const dt = new Date(isoStr);
                if (Number.isNaN(dt.getTime())) return isoStr;
                return dt.toLocaleTimeString("en-IN", {
                    hour: "2-digit",
                    minute: "2-digit",
                    second: "2-digit",
                });
            } catch (_e) {
                return isoStr;
            }
        }

        /* Update all duplicate marquee chips matching each symbol */
        function updateTickerChips(stocks) {
            stocks.forEach(function (stock) {
                const prevPx = prevStockPrices.has(stock.symbol) ? prevStockPrices.get(stock.symbol) : stock.current_price;
                let dir = stock.direction || "flat";
                if (stock.current_price > prevPx) dir = "up";
                else if (stock.current_price < prevPx) dir = "down";
                prevStockPrices.set(stock.symbol, stock.current_price);

                const arrow = stock.day_change_pct > 0 ? "▲" : (stock.day_change_pct < 0 ? "▼" : "•");
                const isUpDay = stock.day_change_pct >= 0;

                document.querySelectorAll(`[data-ticker-symbol="${stock.symbol}"]`).forEach(function (chip) {
                    const priceEl = chip.querySelector(".ticker-chip-price");
                    const deltaEl = chip.querySelector(".ticker-chip-delta");
                    if (priceEl) priceEl.textContent = window.AppUtils.formatCurrency(stock.current_price, "INR");
                    if (deltaEl) {
                        deltaEl.className = `ticker-chip-delta ${isUpDay ? "text-gain" : "text-loss"}`;
                        deltaEl.textContent = `${arrow} ${fmtPct(stock.day_change_pct)}`;
                    }
                    if (dir === "up" || dir === "down") {
                        triggerFlash(chip, dir);
                    }
                });
            });
        }

        /* Update KPI card value with green/red flash */
        function updateKpiEl(id, cardId, numericVal, formattedText) {
            const el = document.getElementById(id);
            if (!el) return;
            const prev = prevKpiValues.get(id);
            el.textContent = formattedText;
            if (prev !== undefined && numericVal !== prev) {
                const dir = numericVal > prev ? "up" : "down";
                const card = cardId ? document.getElementById(cardId) : el.closest(".kpi-card");
                triggerFlash(card, dir);
            }
            prevKpiValues.set(id, numericVal);
        }

        function updateDashboardPortfolio(portfolio, lastUpdatedIso) {
            if (!portfolio || !portfolio.kpis) return;
            const k = portfolio.kpis;
            const curr = document.body.dataset.currency || "INR";

            updateKpiEl("kpiTotalInvested", "kpiCardInvested", Number(k.total_invested), window.AppUtils.formatCurrency(k.total_invested, curr));
            updateKpiEl("kpiCurrentValue", "kpiCardCurrent", Number(k.current_value), window.AppUtils.formatCurrency(k.current_value, curr));
            updateKpiEl("kpiTotalPnl", "kpiCardPnl", Number(k.total_pnl), fmtSigned(k.total_pnl, curr));
            updateKpiEl("kpiDailyPnl", "kpiCardDaily", Number(k.day_change), fmtSigned(k.day_change, curr));
            updateKpiEl("kpiReturnPct", "kpiCardReturn", Number(k.return_pct), fmtPct(k.return_pct));

            // Keep semantic gain/loss coloring synced
            const pnlEl = document.getElementById("kpiTotalPnl");
            const pnlCard = document.getElementById("kpiCardPnl");
            if (pnlEl && pnlCard) {
                const pos = Number(k.total_pnl) >= 0;
                pnlEl.classList.toggle("text-gain", pos);
                pnlEl.classList.toggle("text-loss", !pos);
                pnlCard.classList.toggle("is-gain", pos);
                pnlCard.classList.toggle("is-loss", !pos);
            }
            const dayEl = document.getElementById("kpiDailyPnl");
            const dayMeta = document.getElementById("kpiDailyMeta");
            const dayCard = document.getElementById("kpiCardDaily");
            if (dayEl && dayCard) {
                const pos = Number(k.day_change) >= 0;
                dayEl.classList.toggle("text-gain", pos);
                dayEl.classList.toggle("text-loss", !pos);
                dayCard.classList.toggle("is-gain", pos);
                dayCard.classList.toggle("is-loss", !pos);
                if (dayMeta) {
                    dayMeta.className = `kpi-meta ${pos ? "text-gain" : "text-loss"}`;
                    dayMeta.textContent = `${fmtPct(k.day_change_pct)} vs prev close`;
                }
            }
            const retEl = document.getElementById("kpiReturnPct");
            const retCard = document.getElementById("kpiCardReturn");
            if (retEl && retCard) {
                const pos = Number(k.return_pct) >= 0;
                retEl.classList.toggle("text-gain", pos);
                retEl.classList.toggle("text-loss", !pos);
                retCard.classList.toggle("is-gain", pos);
                retCard.classList.toggle("is-loss", !pos);
            }

            // Update holdings table rows in place
            (portfolio.holdings || []).forEach(function (h) {
                const row = document.querySelector(`[data-holding-symbol="${h.symbol}"]`);
                if (!row) return;
                const pxCell = row.querySelector('[data-col="price"]');
                const dayCell = row.querySelector('[data-col="day_pct"]');
                const valCell = row.querySelector('[data-col="value"]');
                const pnlCell = row.querySelector('[data-col="pnl"]');
                const retCell = row.querySelector('[data-col="ret_pct"]');
                const wtCell = row.querySelector('[data-col="weight"]');

                const prevVal = row.dataset.lastPrice ? Number(row.dataset.lastPrice) : Number(h.current_price);
                const dir = Number(h.current_price) > prevVal ? "up" : (Number(h.current_price) < prevVal ? "down" : "flat");
                row.dataset.lastPrice = String(h.current_price);

                const arrow = Number(h.day_change_pct) > 0 ? "▲ " : (Number(h.day_change_pct) < 0 ? "▼ " : "");
                if (pxCell) pxCell.textContent = window.AppUtils.formatCurrency(h.current_price, curr);
                if (dayCell) {
                    dayCell.textContent = `${arrow}${fmtPct(h.day_change_pct)}`;
                    dayCell.className = Number(h.day_change_pct) >= 0 ? "text-gain" : "text-loss";
                }
                if (valCell) valCell.textContent = window.AppUtils.formatCurrency(h.current_value, curr);
                if (pnlCell) {
                    pnlCell.textContent = fmtSigned(h.unrealized_pnl, curr);
                    const pnlWrap = pnlCell.closest("td");
                    if (pnlWrap) {
                        pnlWrap.classList.toggle("text-gain", Number(h.unrealized_pnl) >= 0);
                        pnlWrap.classList.toggle("text-loss", Number(h.unrealized_pnl) < 0);
                    }
                }
                if (retCell) retCell.textContent = fmtPct(h.return_pct);
                if (wtCell) wtCell.textContent = `${Number(h.allocation_pct).toFixed(1)}%`;

                if (dir !== "flat") {
                    triggerFlash(row, dir);
                }
            });

            // Update Top Holdings progress bars
            (portfolio.top_holdings || []).forEach(function (h) {
                const slot = document.querySelector(`[data-top-symbol="${h.symbol}"]`);
                if (!slot) return;
                const txt = slot.querySelector(".top-holding-val");
                const fill = slot.querySelector(".weight-bar-fill");
                if (txt) txt.textContent = `${Number(h.allocation_pct).toFixed(1)}% · ${window.AppUtils.formatCurrency(h.current_value, curr)}`;
                if (fill) fill.style.width = `${Math.min(100, Number(h.allocation_pct))}%`;
            });

            // Update Best & Worst Performer spotlights
            if (portfolio.best_performer) {
                const b = portfolio.best_performer;
                const bSym = document.getElementById("bestPerfSymbol");
                const bPct = document.getElementById("bestPerfPct");
                const bPnl = document.getElementById("bestPerfPnl");
                if (bSym) bSym.textContent = b.symbol;
                if (bPct) bPct.textContent = fmtPct(b.return_pct);
                if (bPnl) bPnl.textContent = fmtSigned(b.unrealized_pnl, curr);
            }
            if (portfolio.worst_performer) {
                const w = portfolio.worst_performer;
                const wSym = document.getElementById("worstPerfSymbol");
                const wPct = document.getElementById("worstPerfPct");
                const wPnl = document.getElementById("worstPerfPnl");
                if (wSym) wSym.textContent = w.symbol;
                if (wPct) wPct.textContent = fmtPct(w.return_pct);
                if (wPnl) wPnl.textContent = fmtSigned(w.unrealized_pnl, curr);
            }

            // Update Chart.js instances efficiently in place (no chart recreation!)
            if (window.PortfolioCharts) {
                const labelText = `Now (${formatTime(lastUpdatedIso)})`;
                window.PortfolioCharts.updatePerformanceLatest(k.current_value, k.total_invested, labelText);
                window.PortfolioCharts.updateAllocation(portfolio.stock_allocation, portfolio.sector_allocation);
                window.PortfolioCharts.updateComparison(portfolio.comparison_series);
            }
        }

        function updateUnreadBadge(count) {
            if (count === undefined || count === null) return;
            const num = Math.max(0, Number(count));
            if (notifBadge) {
                notifBadge.textContent = num > 99 ? "99+" : String(num);
                notifBadge.classList.toggle("hidden", num === 0);
            }
            if (sidebarNotifBadge) {
                sidebarNotifBadge.textContent = String(num);
                sidebarNotifBadge.classList.toggle("hidden", num === 0);
            }
        }

        async function pollOnce() {
            if (paused || inFlight || document.hidden) return;
            inFlight = true;
            try {
                const res = await fetch(apiUrl, { headers: { Accept: "application/json" } });
                if (res.status === 401) {
                    paused = true;
                    setStatus("paused", "PAUSED");
                    return;
                }
                if (!res.ok) throw new Error("Market feed returned " + res.status);
                const data = await res.json();
                errorStreak = 0;

                const market = isDashboard ? data.market : data;
                if (market && Array.isArray(market.stocks)) {
                    updateTickerChips(market.stocks);
                    if (lastUpdatedEl && market.last_updated) {
                        lastUpdatedEl.textContent = `Updated ${formatTime(market.last_updated)}`;
                    }
                    setStatus("live", "LIVE DEMO");
                }
                if (isDashboard && data.portfolio) {
                    updateDashboardPortfolio(data.portfolio, market ? market.last_updated : new Date().toISOString());
                    updateUnreadBadge(data.unread_notifications);
                }
            } catch (_err) {
                errorStreak += 1;
                setStatus("error", "RETRYING");
            } finally {
                inFlight = false;
                scheduleNext();
            }
        }

        function scheduleNext() {
            if (timerId) clearTimeout(timerId);
            if (paused) return;
            const delay = errorStreak > 0
                ? Math.min(15000, intervalMs * Math.pow(1.6, errorStreak))
                : intervalMs;
            timerId = setTimeout(pollOnce, delay);
        }

        if (toggleBtn) {
            toggleBtn.addEventListener("click", function () {
                paused = !paused;
                if (paused) {
                    if (timerId) clearTimeout(timerId);
                    setStatus("paused", "PAUSED");
                    toggleBtn.textContent = "Resume";
                } else {
                    setStatus("live", "LIVE DEMO");
                    toggleBtn.textContent = "Pause";
                    pollOnce();
                }
            });
        }

        document.addEventListener("visibilitychange", function () {
            if (!document.hidden && !paused) {
                pollOnce();
            }
        });

        // Start smoothly after initial paint
        scheduleNext();
    });
})();
