// 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
/* Live Transaction Estimator & Stock Price Prefill */
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        const symbolSelect = document.getElementById("txSymbol");
        const typeSelect = document.getElementById("txType");
        const qtyInput = document.getElementById("txQuantity");
        const priceInput = document.getElementById("txPrice");
        const feesInput = document.getElementById("txFees");
        const grossEl = document.getElementById("previewGross");
        const netEl = document.getElementById("previewNet");
        const netLabelEl = document.getElementById("previewNetLabel");
        const demoHintEl = document.getElementById("demoPriceHint");
        const fillBtn = document.getElementById("useDemoPriceBtn");

        if (!symbolSelect || !qtyInput || !priceInput) return;

        function getSelectedPrice() {
            const opt = symbolSelect.options[symbolSelect.selectedIndex];
            return opt && opt.dataset.price ? Number(opt.dataset.price) : null;
        }

        function updatePreview() {
            const qty = Math.max(0, Number(qtyInput.value || 0));
            const price = Math.max(0, Number(priceInput.value || 0));
            const fees = Math.max(0, Number(feesInput ? feesInput.value : 0));
            const txType = typeSelect ? typeSelect.value : "BUY";
            const gross = qty * price;
            const net = txType === "SELL" ? Math.max(0, gross - fees) : gross + fees;

            if (grossEl) grossEl.textContent = window.AppUtils.formatCurrency(gross);
            if (netEl) netEl.textContent = window.AppUtils.formatCurrency(net);
            if (netLabelEl) {
                netLabelEl.textContent = txType === "SELL" ? "Net Proceeds" : "Total Cost (incl. fees)";
            }

            const demoPrice = getSelectedPrice();
            if (demoHintEl) {
                demoHintEl.textContent = demoPrice
                    ? `Current demo price: ${window.AppUtils.formatCurrency(demoPrice)} (Demo Data)`
                    : "Select a stock to view its current demo price.";
            }
        }

        let lastAutoPrice = "";

        symbolSelect.addEventListener("change", function () {
            const demoPrice = getSelectedPrice();
            if (demoPrice && (!priceInput.value || priceInput.value === lastAutoPrice)) {
                lastAutoPrice = demoPrice.toFixed(2);
                priceInput.value = lastAutoPrice;
            }
            updatePreview();
        });

        if (fillBtn) {
            fillBtn.addEventListener("click", function () {
                const demoPrice = getSelectedPrice();
                if (demoPrice) {
                    lastAutoPrice = demoPrice.toFixed(2);
                    priceInput.value = lastAutoPrice;
                    updatePreview();
                }
            });
        }

        [typeSelect, qtyInput, priceInput, feesInput].forEach(function (el) {
            if (el) el.addEventListener("input", updatePreview);
            if (el) el.addEventListener("change", updatePreview);
        });

        updatePreview();
    });
})();
