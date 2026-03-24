const injectedStyle = document.createElement("style");
injectedStyle.textContent = `
    @keyframes fadeInRow {
        from { opacity: 0; transform: translateX(-20px); }
        to { opacity: 1; transform: translateX(0); }
    }

    @keyframes slideInLeft {
        from { transform: translateX(-100px); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }

    @keyframes particleFloat {
        0% { transform: scale(1); opacity: 1; }
        100% { transform: translateY(-50px) scale(0); opacity: 0; }
    }

    @keyframes spin {
        to { transform: rotate(360deg); }
    }

    .loading {
        display: inline-block;
        width: 16px;
        height: 16px;
        border: 2px solid rgba(255, 255, 255, 0.3);
        border-radius: 50%;
        border-top-color: #fff;
        animation: spin 1s ease-in-out infinite;
        margin-right: 8px;
    }

    [data-theme="light"] {
        --dark: #f8fafc;
        --darker: #e2e8f0;
        --light: #1e293b;
        --gray: #64748b;
        --glass-bg: rgba(248, 250, 252, 0.8);
        --glass-border: rgba(99, 102, 241, 0.2);
    }

    [data-theme="light"] body {
        background: linear-gradient(135deg, var(--darker) 0%, var(--light) 100%);
    }

    [data-theme="light"] .stat-card,
    [data-theme="light"] .table-container,
    [data-theme="light"] .export-container,
    [data-theme="light"] nav a,
    [data-theme="light"] #search,
    [data-theme="light"] .theme-toggle,
    [data-theme="light"] .recommendation-card,
    [data-theme="light"] .ranking-card,
    [data-theme="light"] .filter-panel,
    [data-theme="light"] .question-form,
    [data-theme="light"] .quick-question-btn,
    [data-theme="light"] .secondary-btn {
        background: var(--glass-bg);
        border-color: var(--glass-border);
    }
`;
document.head.appendChild(injectedStyle);

function parseNumber(value) {
    const parsed = Number.parseFloat(value);
    return Number.isFinite(parsed) ? parsed : null;
}

function updateSearchIndicator(visible, total) {
    let indicator = document.getElementById("search-indicator");

    if (!indicator) {
        indicator = document.createElement("div");
        indicator.id = "search-indicator";
        indicator.style.cssText = `
            position: fixed;
            top: 20px;
            left: 20px;
            background: rgba(99, 102, 241, 0.9);
            color: white;
            padding: 10px 15px;
            border-radius: 20px;
            font-size: 0.9rem;
            backdrop-filter: blur(10px);
            z-index: 1000;
            animation: slideInLeft 0.3s ease;
            box-shadow: 0 5px 15px rgba(99, 102, 241, 0.3);
        `;
        document.body.appendChild(indicator);
    }

    if (visible === total) {
        indicator.style.display = "none";
        return;
    }

    indicator.style.display = "block";
    indicator.textContent = `${visible} of ${total} rows visible`;
}

function updateThemeIcon(icon, theme) {
    if (!icon) {
        return;
    }

    icon.textContent = theme === "light" ? "L" : "D";
}

function createParticle(x, y) {
    const particle = document.createElement("div");
    particle.style.cssText = `
        position: fixed;
        width: 4px;
        height: 4px;
        background: var(--primary);
        border-radius: 50%;
        pointer-events: none;
        z-index: 1000;
        left: ${x}px;
        top: ${y}px;
        animation: particleFloat 1s ease-out forwards;
    `;
    document.body.appendChild(particle);

    window.setTimeout(() => {
        particle.remove();
    }, 1000);
}

function animateStats() {
    document.querySelectorAll(".stat-value").forEach((value) => {
        const rawText = value.textContent.trim();
        if (!/^\d+(\.\d+)?$/.test(rawText)) {
            return;
        }

        const target = parseNumber(rawText);
        if (target === null) {
            return;
        }

        const hasDecimal = rawText.includes(".");
        let current = 0;
        const increment = target / 50;

        const timer = window.setInterval(() => {
            current += increment;
            if (current >= target) {
                current = target;
                window.clearInterval(timer);
            }

            value.textContent = hasDecimal ? current.toFixed(2) : Math.round(current);
        }, 20);
    });
}

function applyRowEffects() {
    document.querySelectorAll("table tbody tr").forEach((row) => {
        row.addEventListener("mouseenter", function () {
            this.style.transform = "translateX(5px) scale(1.01)";
            this.style.transition = "all 0.3s ease";
        });

        row.addEventListener("mouseleave", function () {
            this.style.transform = "translateX(0) scale(1)";
        });
    });
}

function setupHomeFilters() {
    const table = document.getElementById("modelTable");
    const searchInput = document.getElementById("search");

    if (!table || !searchInput) {
        return;
    }

    const tbody = table.querySelector("tbody");
    const creatorFilter = document.getElementById("creatorFilter");
    const contextFilter = document.getElementById("contextFilter");
    const minIntelligence = document.getElementById("minIntelligence");
    const maxPrice = document.getElementById("maxPrice");
    const minSpeed = document.getElementById("minSpeed");
    const maxLatency = document.getElementById("maxLatency");
    const resetButton = document.getElementById("resetFilters");

    const rows = () => Array.from(tbody.querySelectorAll("tr"));

    function rowMatchesFilters(row) {
        const query = searchInput.value.trim().toLowerCase();
        const creator = creatorFilter?.value || "";
        const context = contextFilter?.value || "";
        const minIntelligenceValue = parseNumber(minIntelligence?.value);
        const maxPriceValue = parseNumber(maxPrice?.value);
        const minSpeedValue = parseNumber(minSpeed?.value);
        const maxLatencyValue = parseNumber(maxLatency?.value);

        const searchText = (row.dataset.search || row.innerText).toLowerCase();
        if (query && !searchText.includes(query)) {
            return false;
        }

        if (creator && row.dataset.creator !== creator) {
            return false;
        }

        if (context && row.dataset.contextBand !== context) {
            return false;
        }

        const intelligence = parseNumber(row.dataset.intelligence);
        if (minIntelligenceValue !== null && (intelligence === null || intelligence < minIntelligenceValue)) {
            return false;
        }

        const price = parseNumber(row.dataset.price);
        if (maxPriceValue !== null && (price === null || price > maxPriceValue)) {
            return false;
        }

        const speed = parseNumber(row.dataset.speed);
        if (minSpeedValue !== null && (speed === null || speed < minSpeedValue)) {
            return false;
        }

        const latency = parseNumber(row.dataset.latency);
        if (maxLatencyValue !== null && (latency === null || latency > maxLatencyValue)) {
            return false;
        }

        return true;
    }

    function applyFilters() {
        const allRows = rows();
        let visibleCount = 0;

        allRows.forEach((row) => {
            const shouldShow = rowMatchesFilters(row);
            row.hidden = !shouldShow;
            row.style.animation = shouldShow ? "fadeInRow 0.25s ease" : "";
            if (shouldShow) {
                visibleCount += 1;
            }
        });

        updateSearchIndicator(visibleCount, allRows.length);
    }

    [searchInput, creatorFilter, contextFilter, minIntelligence, maxPrice, minSpeed, maxLatency]
        .filter(Boolean)
        .forEach((element) => {
            const eventName = element.tagName === "SELECT" ? "change" : "input";
            element.addEventListener(eventName, applyFilters);
        });

    if (resetButton) {
        resetButton.addEventListener("click", () => {
            searchInput.value = "";
            if (creatorFilter) creatorFilter.value = "";
            if (contextFilter) contextFilter.value = "";
            if (minIntelligence) minIntelligence.value = "";
            if (maxPrice) maxPrice.value = "";
            if (minSpeed) minSpeed.value = "";
            if (maxLatency) maxLatency.value = "";
            applyFilters();
        });
    }

    applyFilters();
}

function setupSortableTables() {
    document.querySelectorAll('table[data-sortable="true"]').forEach((table) => {
        const tbody = table.querySelector("tbody");
        if (!tbody) {
            return;
        }

        table.querySelectorAll(".sort-btn").forEach((button) => {
            button.addEventListener("click", () => {
                const sortKey = button.dataset.sortKey;
                const sortType = button.dataset.sortType || "text";
                const defaultOrder = button.dataset.defaultOrder || "asc";
                const nextOrder = button.dataset.order
                    ? (button.dataset.order === "asc" ? "desc" : "asc")
                    : defaultOrder;

                const rows = Array.from(tbody.querySelectorAll("tr"));

                rows.sort((leftRow, rightRow) => {
                    const leftValue = leftRow.dataset[sortKey] ?? "";
                    const rightValue = rightRow.dataset[sortKey] ?? "";

                    if (sortType === "number") {
                        const leftNumber = parseNumber(leftValue);
                        const rightNumber = parseNumber(rightValue);

                        if (leftNumber === null && rightNumber === null) {
                            return 0;
                        }
                        if (leftNumber === null) {
                            return 1;
                        }
                        if (rightNumber === null) {
                            return -1;
                        }

                        return nextOrder === "asc"
                            ? leftNumber - rightNumber
                            : rightNumber - leftNumber;
                    }

                    const comparison = String(leftValue).localeCompare(String(rightValue), undefined, {
                        sensitivity: "base",
                        numeric: true,
                    });
                    return nextOrder === "asc" ? comparison : -comparison;
                });

                rows.forEach((row) => tbody.appendChild(row));

                table.querySelectorAll(".sort-btn").forEach((otherButton) => {
                    if (otherButton !== button) {
                        delete otherButton.dataset.order;
                    }
                });

                button.dataset.order = nextOrder;
            });
        });
    });
}

function setupQuickQuestions() {
    const form = document.querySelector(".question-form");
    const questionInput = document.getElementById("question");
    if (!form || !questionInput) {
        return;
    }

    document.querySelectorAll(".quick-question-btn").forEach((button) => {
        button.addEventListener("click", () => {
            questionInput.value = button.dataset.question || "";
            if (typeof form.requestSubmit === "function") {
                form.requestSubmit();
            } else {
                form.submit();
            }
        });
    });
}

document.addEventListener("DOMContentLoaded", () => {
    const themeToggle = document.getElementById("themeToggle");
    if (themeToggle) {
        const body = document.body;
        const icon = themeToggle.querySelector("i");
        const currentTheme = localStorage.getItem("theme") || "dark";

        body.setAttribute("data-theme", currentTheme);
        updateThemeIcon(icon, currentTheme);

        themeToggle.addEventListener("click", () => {
            const theme = body.getAttribute("data-theme");
            const newTheme = theme === "dark" ? "light" : "dark";

            body.setAttribute("data-theme", newTheme);
            localStorage.setItem("theme", newTheme);
            updateThemeIcon(icon, newTheme);
        });
    }

    document.querySelectorAll("form").forEach((form) => {
        form.addEventListener("submit", () => {
            const button = form.querySelector('button[type="submit"]');
            if (button) {
                button.innerHTML = '<span class="loading"></span>Processing...';
                button.disabled = true;
            }
        });
    });

    document.querySelectorAll("nav a").forEach((anchor) => {
        anchor.addEventListener("click", function (event) {
            const href = this.getAttribute("href");
            if (!href || href.startsWith("#")) {
                return;
            }

            event.preventDefault();
            window.location.href = href;
        });
    });

    const tooltips = [
        "Total number of AI models loaded from your CSV.",
        "Number of distinct creators represented in the file.",
        "Average intelligence index across all models.",
        "Highest-intelligence model in the dataset.",
    ];

    document.querySelectorAll(".stat-card").forEach((card, index) => {
        card.classList.add("tooltip");
        const tooltip = document.createElement("span");
        tooltip.className = "tooltiptext";
        tooltip.textContent = tooltips[index] || "";
        card.appendChild(tooltip);

        card.addEventListener("mouseenter", (event) => {
            for (let particleIndex = 0; particleIndex < 4; particleIndex += 1) {
                createParticle(event.clientX, event.clientY);
            }
        });
    });

    window.setTimeout(animateStats, 600);
    applyRowEffects();
    setupHomeFilters();
    setupSortableTables();
    setupQuickQuestions();
});
