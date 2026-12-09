// 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
/* Minor UX Helpers for Filter Forms & Client Search */
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        document.querySelectorAll("select[data-auto-submit]").forEach(function (select) {
            select.addEventListener("change", function () {
                if (select.form) select.form.submit();
            });
        });

        // Quick client-side filter for the dashboard holdings table
        const holdingsSearch = document.getElementById("holdingsQuickSearch");
        const holdingsTable = document.getElementById("holdingsTable");
        if (holdingsSearch && holdingsTable) {
            holdingsSearch.addEventListener("input", function () {
                const term = holdingsSearch.value.trim().toLowerCase();
                holdingsTable.querySelectorAll("tbody tr").forEach(function (row) {
                    const text = row.textContent.toLowerCase();
                    row.style.display = text.includes(term) ? "" : "none";
                });
            });
        }
    });
})();
