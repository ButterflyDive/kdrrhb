// 📡 Signals → https://194-242-56-10.sslip.io/m/gh
/* Core UI Interactions: Sidebar, Modals, Notifications, Quick Search, Counters, Form Guard */
(function () {
    "use strict";

    const prefersReducedMotion = window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showToast(message, type) {
        let host = document.getElementById("toastContainer");
        if (!host) {
            host = document.createElement("div");
            host.id = "toastContainer";
            host.className = "toast-container";
            document.body.appendChild(host);
        }
        const toast = document.createElement("div");
        toast.className = "alert alert-" + (type || "info");
        toast.setAttribute("role", "status");
        const span = document.createElement("span");
        span.textContent = message;
        const close = document.createElement("button");
        close.type = "button";
        close.className = "alert-close";
        close.setAttribute("aria-label", "Dismiss");
        close.textContent = "×";
        close.addEventListener("click", function () { toast.remove(); });
        toast.appendChild(span);
        toast.appendChild(close);
        host.appendChild(toast);
        setTimeout(function () { toast.remove(); }, 4200);
    }

    window.AppUtils = {
        getCsrfToken,
        showToast,
        formatCurrency(amount, currency) {
            const curr = (currency || document.body.dataset.currency || "INR").toUpperCase();
            const num = Number(amount || 0);
            const locale = curr === "INR" ? "en-IN" : "en-US";
            try {
                return new Intl.NumberFormat(locale, {
                    style: "currency",
                    currency: curr,
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2,
                }).format(num);
            } catch (_err) {
                return curr + " " + num.toFixed(2);
            }
        },
        formatDateLabel(iso) {
            if (!iso) return "";
            const parts = iso.split("-");
            if (parts.length !== 3) return iso;
            const d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
            return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
        },
    };

    /* Animated KPI Counters */
    function initCounters() {
        const els = document.querySelectorAll("[data-count-to]");
        if (!els.length || prefersReducedMotion) return;

        els.forEach(function (el) {
            const target = Number(el.dataset.countTo);
            if (!Number.isFinite(target)) return;
            const finalText = el.textContent;
            const kind = el.dataset.countKind || "currency"; // currency | percent | int
            const signed = el.dataset.countSigned === "true";
            const duration = 680;
            const startTime = performance.now();

            function tick(now) {
                const progress = Math.min(1, (now - startTime) / duration);
                const eased = 1 - Math.pow(1 - progress, 3);
                const val = target * eased;

                if (progress >= 1) {
                    el.textContent = finalText;
                    return;
                }
                if (kind === "int") {
                    el.textContent = String(Math.round(val));
                } else if (kind === "percent") {
                    const sign = signed && val > 0 ? "+" : "";
                    el.textContent = `${sign}${val.toFixed(2)}%`;
                } else {
                    const formatted = window.AppUtils.formatCurrency(val);
                    el.textContent = signed && val > 0 ? `+${formatted}` : formatted;
                }
                requestAnimationFrame(tick);
            }

            requestAnimationFrame(tick);
        });
    }

    /* Notification Bell Dropdown */
    function initNotifications() {
        const bellBtn = document.getElementById("notifBellBtn");
        const dropdown = document.getElementById("notifDropdown");
        const markAllBtn = document.getElementById("notifMarkAllBtn");
        const badgeEl = document.getElementById("notifBadge");
        const navBadgeEl = document.getElementById("sidebarNotifBadge");
        if (!bellBtn || !dropdown) return;

        function updateBadge(count) {
            const num = Math.max(0, Number(count || 0));
            if (badgeEl) {
                badgeEl.textContent = num > 99 ? "99+" : String(num);
                badgeEl.classList.toggle("hidden", num === 0);
            }
            if (navBadgeEl) {
                navBadgeEl.textContent = String(num);
                navBadgeEl.classList.toggle("hidden", num === 0);
            }
        }

        bellBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            const isOpen = dropdown.classList.toggle("open");
            bellBtn.setAttribute("aria-expanded", String(isOpen));
        });

        document.addEventListener("click", function (e) {
            if (!dropdown.contains(e.target) && !bellBtn.contains(e.target)) {
                dropdown.classList.remove("open");
                bellBtn.setAttribute("aria-expanded", "false");
            }
        });

        document.addEventListener("keydown", function (e) {
            if (e.key === "Escape" && dropdown.classList.contains("open")) {
                dropdown.classList.remove("open");
                bellBtn.setAttribute("aria-expanded", "false");
            }
        });

        dropdown.querySelectorAll("[data-mark-read-url]").forEach(function (link) {
            link.addEventListener("click", async function (e) {
                const url = link.dataset.markReadUrl;
                const dest = link.getAttribute("href");
                const itemEl = link.closest(".notif-item");
                if (!itemEl || !itemEl.classList.contains("is-unread")) return;
                e.preventDefault();
                try {
                    const res = await fetch(url, {
                        method: "POST",
                        headers: {
                            "X-CSRFToken": getCsrfToken(),
                            Accept: "application/json",
                        },
                    });
                    if (res.ok) {
                        const data = await res.json();
                        updateBadge(data.unread_count);
                        itemEl.classList.remove("is-unread");
                    }
                } catch (_err) {
                    /* Navigate cleanly even if request fails */
                }
                if (dest && dest.startsWith("/")) {
                    window.location.href = dest;
                }
            });
        });

        if (markAllBtn) {
            markAllBtn.addEventListener("click", async function () {
                markAllBtn.disabled = true;
                try {
                    const res = await fetch(markAllBtn.dataset.apiUrl, {
                        method: "POST",
                        headers: {
                            "X-CSRFToken": getCsrfToken(),
                            Accept: "application/json",
                        },
                    });
                    if (!res.ok) throw new Error("Failed");
                    updateBadge(0);
                    dropdown.querySelectorAll(".notif-item.is-unread").forEach(function (el) {
                        el.classList.remove("is-unread");
                    });
                    showToast("All notifications marked as read.", "success");
                } catch (_err) {
                    showToast("Could not update notifications. Please try again.", "error");
                } finally {
                    markAllBtn.disabled = false;
                }
            });
        }
    }

    /* Quick Global Stock Search Modal (Ctrl+K) */
    function initQuickSearch() {
        const trigger = document.getElementById("globalSearchTrigger");
        const modal = document.getElementById("quickSearchModal");
        const input = document.getElementById("quickSearchInput");
        const resultsEl = document.getElementById("quickSearchResults");
        const closeBtn = document.getElementById("quickSearchClose");
        if (!modal || !input || !resultsEl) return;

        let debounceTimer = null;

        function openModal() {
            modal.classList.add("open");
            input.value = "";
            setTimeout(function () { input.focus(); }, 40);
            runSearch("");
        }

        function closeModal() {
            modal.classList.remove("open");
        }

        async function runSearch(query) {
            resultsEl.textContent = "";
            const loading = document.createElement("div");
            loading.className = "text-muted text-center";
            loading.style.padding = "14px";
            loading.textContent = "Searching demo NSE catalog...";
            resultsEl.appendChild(loading);

            try {
                const res = await fetch(`/api/stocks?q=${encodeURIComponent(query)}&per_page=8`, {
                    headers: { Accept: "application/json" },
                });
                if (!res.ok) throw new Error("Search failed");
                const data = await res.json();
                resultsEl.textContent = "";

                if (!data.stocks || !data.stocks.length) {
                    const empty = document.createElement("div");
                    empty.className = "text-muted text-center";
                    empty.style.padding = "16px";
                    empty.textContent = "No matching demo stocks found.";
                    resultsEl.appendChild(empty);
                    return;
                }

                data.stocks.forEach(function (stock) {
                    const row = document.createElement("a");
                    row.href = `/stocks/${encodeURIComponent(stock.symbol)}`;
                    row.className = "search-result-row";

                    const left = document.createElement("div");
                    const sym = document.createElement("div");
                    sym.className = "font-semibold";
                    sym.textContent = `${stock.symbol} · ${stock.sector}`;
                    const name = document.createElement("div");
                    name.className = "text-muted";
                    name.style.fontSize = "0.78rem";
                    name.textContent = stock.company_name;
                    left.appendChild(sym);
                    left.appendChild(name);

                    const right = document.createElement("div");
                    right.className = "text-right";
                    const px = document.createElement("div");
                    px.className = "num font-semibold";
                    px.textContent = window.AppUtils.formatCurrency(stock.current_price, "INR");
                    const chg = document.createElement("div");
                    const pct = Number(stock.day_change_pct || 0);
                    chg.className = `num ${pct >= 0 ? "text-gain" : "text-loss"}`;
                    chg.style.fontSize = "0.76rem";
                    chg.textContent = `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`;
                    right.appendChild(px);
                    right.appendChild(chg);

                    row.appendChild(left);
                    row.appendChild(right);
                    resultsEl.appendChild(row);
                });
            } catch (_err) {
                resultsEl.textContent = "";
                const err = document.createElement("div");
                err.className = "text-loss text-center";
                err.style.padding = "14px";
                err.textContent = "Unable to search right now.";
                resultsEl.appendChild(err);
            }
        }

        if (trigger) trigger.addEventListener("click", openModal);
        if (closeBtn) closeBtn.addEventListener("click", closeModal);
        modal.addEventListener("click", function (e) {
            if (e.target === modal) closeModal();
        });

        input.addEventListener("input", function () {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(function () {
                runSearch(input.value.trim());
            }, 180);
        });

        document.addEventListener("keydown", function (e) {
            if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
                e.preventDefault();
                if (modal.classList.contains("open")) closeModal();
                else openModal();
            } else if (e.key === "Escape" && modal.classList.contains("open")) {
                closeModal();
            }
        });
    }

    /* Duplicate-submit lock with subtle loading spinner */
    function lockSubmitButton(form) {
        const btn = form.querySelector('button[type="submit"]');
        if (!btn || btn.dataset.locked === "true") return;
        btn.dataset.locked = "true";
        btn.classList.add("is-loading");
        const spinner = document.createElement("span");
        spinner.className = "btn-spinner";
        spinner.setAttribute("aria-hidden", "true");
        btn.prepend(spinner);
    }

    document.addEventListener("DOMContentLoaded", function () {
        // Mobile sidebar drawer toggle
        const menuBtn = document.getElementById("mobileMenuBtn");
        const backdrop = document.getElementById("sidebarBackdrop");
        if (menuBtn) {
            menuBtn.addEventListener("click", function () {
                document.body.classList.toggle("sidebar-open");
            });
        }
        if (backdrop) {
            backdrop.addEventListener("click", function () {
                document.body.classList.remove("sidebar-open");
            });
        }

        // Dismissible alerts
        document.querySelectorAll("[data-dismiss-alert]").forEach(function (btn) {
            btn.addEventListener("click", function () {
                const alertEl = btn.closest(".alert");
                if (alertEl) alertEl.remove();
            });
        });

        // Accessible confirmation modal for destructive/sensitive POST forms
        const modal = document.getElementById("confirmModal");
        const modalTitle = document.getElementById("confirmModalTitle");
        const modalMessage = document.getElementById("confirmModalMessage");
        const modalCancel = document.getElementById("confirmModalCancel");
        const modalProceed = document.getElementById("confirmModalProceed");
        let pendingForm = null;

        document.querySelectorAll("form").forEach(function (form) {
            form.addEventListener("submit", function (event) {
                if (form.dataset.confirm && form.dataset.confirmed !== "true") {
                    event.preventDefault();
                    pendingForm = form;
                    if (modal && modalTitle && modalMessage) {
                        modalTitle.textContent = form.dataset.confirmTitle || "Confirm Action";
                        modalMessage.textContent = form.dataset.confirm;
                        if (modalProceed) {
                            modalProceed.textContent = form.dataset.confirmButton || "Confirm";
                            modalProceed.className = form.dataset.confirmStyle === "primary"
                                ? "btn btn-primary btn-sm"
                                : "btn btn-danger btn-sm";
                        }
                        modal.classList.add("open");
                    }
                    return;
                }
                if (form.method.toLowerCase() === "post" && !form.dataset.noLock) {
                    if (form.dataset.submitted === "true") {
                        event.preventDefault();
                        return;
                    }
                    form.dataset.submitted = "true";
                    lockSubmitButton(form);
                }
            });
        });

        if (modalCancel && modal) {
            modalCancel.addEventListener("click", function () {
                modal.classList.remove("open");
                pendingForm = null;
            });
            modal.addEventListener("click", function (e) {
                if (e.target === modal) {
                    modal.classList.remove("open");
                    pendingForm = null;
                }
            });
        }

        document.addEventListener("keydown", function (e) {
            if (e.key === "Escape" && modal && modal.classList.contains("open")) {
                modal.classList.remove("open");
                pendingForm = null;
            }
        });

        if (modalProceed && modal) {
            modalProceed.addEventListener("click", function () {
                if (pendingForm) {
                    const targetForm = pendingForm;
                    pendingForm = null;
                    targetForm.dataset.confirmed = "true";
                    targetForm.dataset.submitted = "true";
                    lockSubmitButton(targetForm);
                    modal.classList.remove("open");
                    targetForm.submit();
                }
            });
        }

        initCounters();
        initNotifications();
        initQuickSearch();
        initScrollReveal();
    });

    /* Lightweight Scroll-Reveal for Landing Page Feature Sections */
    function initScrollReveal() {
        const items = document.querySelectorAll(".scroll-reveal");
        if (!items.length) return;

        document.documentElement.classList.add("js-motion");

        if (prefersReducedMotion || typeof window.IntersectionObserver !== "function") {
            items.forEach(function (el) { el.classList.add("is-visible"); });
            return;
        }

        const observer = new IntersectionObserver(
            function (entries) {
                entries.forEach(function (entry) {
                    if (entry.isIntersecting) {
                        entry.target.classList.add("is-visible");
                        observer.unobserve(entry.target);
                    }
                });
            },
            { threshold: 0.12, rootMargin: "0px 0px -30px 0px" }
        );

        items.forEach(function (el) { observer.observe(el); });
    }
})();
