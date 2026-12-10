/**
 * SmartStudyAI — Sidebar Toggle, Mobile Drawer, Copy Share Links & Drag-Drop UI
 */
(function () {
    const STORAGE_KEY = "smartstudy-sidebar-collapsed";

    function initSidebar() {
        const sidebar = document.getElementById("app-sidebar");
        const collapseBtn = document.getElementById("sidebar-collapse-btn");
        const mobileBtn = document.getElementById("mobile-menu-btn");
        const backdrop = document.getElementById("sidebar-backdrop");
        if (!sidebar) return;

        try {
            if (localStorage.getItem(STORAGE_KEY) === "1" && window.innerWidth > 860) {
                sidebar.classList.add("is-collapsed");
                document.body.classList.add("sidebar-collapsed");
            }
        } catch (_) {}

        if (collapseBtn) {
            collapseBtn.addEventListener("click", function () {
                const collapsed = sidebar.classList.toggle("is-collapsed");
                document.body.classList.toggle("sidebar-collapsed", collapsed);
                try {
                    localStorage.setItem(STORAGE_KEY, collapsed ? "1" : "0");
                } catch (_) {}
            });
        }

        function closeMobile() {
            sidebar.classList.remove("is-mobile-open");
            if (backdrop) backdrop.classList.remove("is-open");
        }

        if (mobileBtn) {
            mobileBtn.addEventListener("click", function () {
                const open = sidebar.classList.toggle("is-mobile-open");
                if (backdrop) backdrop.classList.toggle("is-open", open);
            });
        }

        if (backdrop) {
            backdrop.addEventListener("click", closeMobile);
        }
    }

    function initCopyButtons() {
        document.querySelectorAll("[data-copy-text]").forEach(function (btn) {
            btn.addEventListener("click", function () {
                const text = btn.getAttribute("data-copy-text");
                if (!text) return;
                const orig = btn.innerHTML;
                const done = function () {
                    btn.textContent = "Copied!";
                    setTimeout(function () {
                        btn.innerHTML = orig;
                    }, 1800);
                };
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(text).then(done).catch(done);
                } else {
                    const ta = document.createElement("textarea");
                    ta.value = text;
                    document.body.appendChild(ta);
                    ta.select();
                    try { document.execCommand("copy"); } catch (_) {}
                    document.body.removeChild(ta);
                    done();
                }
            });
        });
    }

    function initDropzones() {
        document.querySelectorAll(".dropzone").forEach(function (zone) {
            const input = zone.querySelector('input[type="file"]');
            const labelEl = zone.querySelector("[data-drop-label]");
            if (!input) return;

            ["dragenter", "dragover"].forEach(function (evt) {
                zone.addEventListener(evt, function (e) {
                    e.preventDefault();
                    zone.classList.add("is-dragover");
                });
            });

            ["dragleave", "drop"].forEach(function (evt) {
                zone.addEventListener(evt, function (e) {
                    e.preventDefault();
                    zone.classList.remove("is-dragover");
                });
            });

            zone.addEventListener("drop", function (e) {
                if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
                    input.files = e.dataTransfer.files;
                    if (labelEl) {
                        labelEl.textContent = e.dataTransfer.files[0].name;
                    }
                }
            });

            input.addEventListener("change", function () {
                if (input.files && input.files.length && labelEl) {
                    labelEl.textContent = input.files[0].name;
                }
            });
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        initSidebar();
        initCopyButtons();
        initDropzones();
    });
})();
