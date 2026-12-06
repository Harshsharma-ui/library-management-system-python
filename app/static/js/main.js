/**
 * Monthly Budget and Savings Advisor - Frontend Controller
 * Handles 3-theme switching, password strength & visibility, live budget helpers,
 * live table filtering, Command Palette (Ctrl+K), and Chart.js visualizations.
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Theme Switcher (Light Off-White/Yellow/Green, Dark Black-Gray/White, Dark Black-White/Green)
    function getSavedDarkVariant() {
        try {
            const v = localStorage.getItem('budget_dark_variant');
            return (v === 'dark-emerald' || v === 'dark-mono') ? v : 'dark-mono';
        } catch (e) {
            return 'dark-mono';
        }
    }

    function applyTheme(theme) {
        const valid = ['light', 'dark-mono', 'dark-emerald'];
        const chosen = valid.includes(theme) ? theme : 'dark-mono';
        const html = document.documentElement;
        html.setAttribute('data-theme', chosen);
        html.setAttribute('data-bs-theme', chosen === 'light' ? 'light' : 'dark');

        try {
            localStorage.setItem('budget_theme', chosen);
            if (chosen !== 'light') localStorage.setItem('budget_dark_variant', chosen);
        } catch (e) {}

        const toggleIcon = document.getElementById('themeToggleIcon');
        const toggleLabel = document.getElementById('themeToggleLabel');
        if (toggleIcon) toggleIcon.className = chosen === 'light' ? 'bi bi-moon-stars' : 'bi bi-sun';
        if (toggleLabel) toggleLabel.textContent = chosen === 'light' ? 'Dark' : 'Light';

        document.querySelectorAll('[data-set-theme]').forEach(function (el) {
            el.classList.toggle('active', el.getAttribute('data-set-theme') === chosen);
        });
    }

    (function initTheme() {
        let initial = 'dark-mono';
        try { initial = localStorage.getItem('budget_theme') || 'dark-mono'; } catch (e) {}
        applyTheme(initial);
    })();

    const themeToggleBtn = document.getElementById('themeToggleBtn');
    if (themeToggleBtn) {
        themeToggleBtn.addEventListener('click', function () {
            const cur = document.documentElement.getAttribute('data-theme') || 'dark-mono';
            applyTheme(cur === 'light' ? getSavedDarkVariant() : 'light');
        });
    }

    document.querySelectorAll('[data-set-theme]').forEach(function (el) {
        el.addEventListener('click', function (e) {
            e.preventDefault();
            applyTheme(this.getAttribute('data-set-theme'));
        });
    });

    // 2. Password Visibility Toggles & Live Password Strength Meter
    document.querySelectorAll('.toggle-password-btn').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const targetId = this.getAttribute('data-target');
            const input = document.getElementById(targetId);
            if (!input) return;
            const icon = this.querySelector('i');
            if (input.type === 'password') {
                input.type = 'text';
                if (icon) icon.className = 'bi bi-eye-slash';
            } else {
                input.type = 'password';
                if (icon) icon.className = 'bi bi-eye';
            }
        });
    });

    document.querySelectorAll('[data-pwd-strength]').forEach(function (pwdInput) {
        const meterId = pwdInput.getAttribute('data-pwd-strength');
        const meterEl = document.getElementById(meterId);
        if (!meterEl) return;
        const bar = meterEl.querySelector('.v-progress-bar');
        const label = meterEl.querySelector('[data-strength-label]');

        pwdInput.addEventListener('input', function () {
            const val = this.value || '';
            let score = 0;
            if (val.length >= 8) score += 25;
            if (/[A-Z]/.test(val)) score += 25;
            if (/[a-z]/.test(val)) score += 25;
            if (/[0-9]/.test(val)) score += 25;

            if (bar) {
                bar.style.width = score + '%';
                if (score < 50) bar.style.background = 'var(--v-red)';
                else if (score < 100) bar.style.background = 'var(--v-amber)';
                else bar.style.background = 'var(--v-green)';
            }
            if (label) {
                if (!val) label.textContent = 'Min 8 chars, upper, lower & digit';
                else if (score < 50) label.textContent = 'Weak (needs upper, lower & digit)';
                else if (score < 100) label.textContent = 'Almost there...';
                else label.textContent = 'Strong password';
            }
        });
    });

    // 3. Auto-dismiss flash alerts
    document.querySelectorAll('.alert-dismissible').forEach(function (alertEl) {
        setTimeout(function () {
            try {
                const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
                if (bsAlert) bsAlert.close();
            } catch (e) {}
        }, 6500);
    });

    // 4. Instant Table Filter
    const liveSearch = document.getElementById('liveTableSearch');
    if (liveSearch) {
        liveSearch.addEventListener('input', function () {
            const q = this.value.toLowerCase().trim();
            document.querySelectorAll('#filterableTable tbody tr').forEach(function (row) {
                row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
            });
        });
    }

    // 5. Sidebar "Find" Filter
    document.querySelectorAll('.v-sidebar-find-input').forEach(function (inputEl) {
        inputEl.addEventListener('input', function () {
            const q = this.value.toLowerCase().trim();
            const container = this.closest('.v-sidebar, .offcanvas-body');
            if (!container) return;
            container.querySelectorAll('.v-nav-link').forEach(function (link) {
                link.style.display = link.textContent.toLowerCase().includes(q) ? 'flex' : 'none';
            });
        });
    });

    // 6. Live Budget Preview Helpers (on Set Monthly Budget page)
    const overallInput = document.getElementById('overall_limit');
    const liveBudgetBox = document.getElementById('liveBudgetSummary');
    if (overallInput && liveBudgetBox) {
        const spent = parseFloat(liveBudgetBox.getAttribute('data-spent') || '0') || 0;
        const remainingEl = document.getElementById('liveBudgetRemaining');
        const progressEl = document.getElementById('liveBudgetBar');

        function updateBudgetPreview() {
            const cap = parseFloat(overallInput.value || '0') || 0;
            const rem = cap - spent;
            if (remainingEl) {
                if (cap <= 0) {
                    remainingEl.textContent = 'Enter a cap above';
                    remainingEl.className = 'v-mono text-muted';
                } else if (rem >= 0) {
                    remainingEl.textContent = '₹' + rem.toLocaleString('en-IN', { maximumFractionDigits: 0 }) + ' left';
                    remainingEl.className = 'v-mono text-success';
                } else {
                    remainingEl.textContent = '₹' + Math.abs(rem).toLocaleString('en-IN', { maximumFractionDigits: 0 }) + ' over';
                    remainingEl.className = 'v-mono text-danger';
                }
            }
            if (progressEl) {
                const pct = cap > 0 ? Math.min(100, (spent / cap) * 100) : 0;
                progressEl.style.width = pct.toFixed(1) + '%';
                if (cap > 0 && spent > cap) progressEl.style.background = 'var(--v-red)';
                else if (cap > 0 && pct >= 75) progressEl.style.background = 'var(--v-amber)';
                else progressEl.style.background = 'var(--v-green)';
            }
        }
        overallInput.addEventListener('input', updateBudgetPreview);
    }

    const fillSuggestedBtn = document.getElementById('fillSuggestedCapsBtn');
    if (fillSuggestedBtn) {
        fillSuggestedBtn.addEventListener('click', function () {
            let total = 0;
            document.querySelectorAll('[data-suggested-cap]').forEach(function (inp) {
                const sug = parseFloat(inp.getAttribute('data-suggested-cap') || '0') || 0;
                inp.value = sug;
                total += sug;
            });
            if (overallInput && total > 0 && !overallInput.value) {
                overallInput.value = total;
                overallInput.dispatchEvent(new Event('input'));
            }
        });
    }

    const sumToOverallBtn = document.getElementById('matchOverallToCatsBtn');
    if (sumToOverallBtn && overallInput) {
        sumToOverallBtn.addEventListener('click', function () {
            let total = 0;
            document.querySelectorAll('.js-cat-cap-input').forEach(function (inp) {
                total += parseFloat(inp.value || '0') || 0;
            });
            if (total > 0) {
                overallInput.value = Math.round(total);
                overallInput.dispatchEvent(new Event('input'));
            }
        });
    }

    // 7. Command Palette (Ctrl+K / Cmd+K)
    const cmdModalEl = document.getElementById('commandPaletteModal');
    const cmdInput = document.getElementById('cmdPaletteInput');
    let cmdModal = null;
    if (cmdModalEl && typeof bootstrap !== 'undefined') {
        cmdModal = new bootstrap.Modal(cmdModalEl);
        cmdModalEl.addEventListener('shown.bs.modal', function () {
            if (cmdInput) {
                cmdInput.focus();
                runCmdSearch(cmdInput.value);
            }
        });
    }

    document.querySelectorAll('[data-open-cmd]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            if (cmdModal) cmdModal.show();
        });
    });

    document.addEventListener('keydown', function (e) {
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : '';
        const typing = tag === 'input' || tag === 'textarea' || tag === 'select';
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
            e.preventDefault();
            if (cmdModal) cmdModal.show();
        } else if (!typing && e.key.toLowerCase() === 'f') {
            const sf = document.querySelector('.v-sidebar .v-sidebar-find-input');
            if (sf && window.innerWidth >= 992) {
                e.preventDefault();
                sf.focus();
            }
        }
    });

    const cmdResults = document.getElementById('cmdTxResults');
    let timer = null;

    function runCmdSearch(q) {
        if (!cmdResults) return;
        const isAuth = document.body.getAttribute('data-authenticated') === '1';
        if (!isAuth) {
            cmdResults.innerHTML = '<div class="text-center py-2 text-muted small">Sign in or open Sample Demo to search entries.</div>';
            return;
        }
        fetch('/api/search?q=' + encodeURIComponent(q || ''))
            .then(r => {
                if (!r.ok) return { transactions: [] };
                return r.json();
            })
            .then(data => {
                if (!data.transactions || data.transactions.length === 0) {
                    cmdResults.innerHTML = '<div class="text-center py-2 text-muted small">No matching entries.</div>';
                    return;
                }
                cmdResults.innerHTML = data.transactions.map(function (tx) {
                    const sign = tx.tx_type === 'income' ? '+' : '-';
                    const cls = tx.tx_type === 'income' ? 'text-success' : 'text-danger';
                    const dest = tx.tx_type === 'income' ? '/income' : '/expense';
                    return (
                        '<a href="' + dest + '?month=' + encodeURIComponent(tx.month) + '" class="v-cmd-item">' +
                            '<div class="text-truncate me-2">' +
                                '<div class="fw-medium small text-white text-truncate">' + escapeHtml(tx.title) + '</div>' +
                                '<div class="text-muted" style="font-size:0.72rem;">' + escapeHtml(tx.category) + ' &bull; ' + escapeHtml(tx.date) + '</div>' +
                            '</div>' +
                            '<span class="v-mono small fw-semibold ' + cls + '">' + sign + '₹' + Number(tx.amount).toLocaleString('en-IN') + '</span>' +
                        '</a>'
                    );
                }).join('');
            })
            .catch(() => {});
    }

    if (cmdInput) {
        cmdInput.addEventListener('input', function () {
            clearTimeout(timer);
            const val = this.value;
            timer = setTimeout(() => runCmdSearch(val), 180);
        });
    }

    // 8. Initialize Charts if present on page
    renderFinanceCharts();

    // 9. AI Spending Advisor Interactive Q&A
    const aiForm = document.getElementById('aiAskForm');
    const aiInput = document.getElementById('aiQuestionInput');
    const aiAnswerText = document.getElementById('aiAnswerText');
    if (aiForm && aiInput && aiAnswerText) {
        function askAiAdvisor(question) {
            const q = String(question || '').trim();
            if (!q) return;
            aiAnswerText.textContent = 'Analyzing your budget...';
            fetch(aiForm.getAttribute('data-endpoint'), {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': aiForm.getAttribute('data-csrf') || ''
                },
                body: JSON.stringify({
                    question: q,
                    month: aiForm.getAttribute('data-month') || ''
                })
            })
                .then(r => r.json())
                .then(data => {
                    aiAnswerText.textContent = data.answer || 'Unable to generate guidance right now.';
                })
                .catch(() => {
                    aiAnswerText.textContent = 'Could not reach AI Advisor right now. Please try again.';
                });
        }

        aiForm.addEventListener('submit', function (e) {
            e.preventDefault();
            askAiAdvisor(aiInput.value);
        });

        document.querySelectorAll('.js-ai-quick-prompt').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const q = this.getAttribute('data-question') || '';
                aiInput.value = q;
                askAiAdvisor(q);
            });
        });
    }

    // 10. App Rating Pill Highlight
    document.querySelectorAll('.js-rating-pill input[type="radio"]').forEach(function (radio) {
        radio.addEventListener('change', function () {
            document.querySelectorAll('.js-rating-pill').forEach(function (pill) {
                pill.classList.remove('border-success', 'text-success');
            });
            if (this.checked) {
                const parent = this.closest('.js-rating-pill');
                if (parent) parent.classList.add('border-success', 'text-success');
            }
        });
    });
});

function renderFinanceCharts() {
    if (typeof Chart === 'undefined') return;

    const catCanvas = document.getElementById('categorySpendChart');
    if (catCanvas) {
        try {
            const labels = JSON.parse(catCanvas.getAttribute('data-labels') || '[]');
            const spent = JSON.parse(catCanvas.getAttribute('data-spent') || '[]');
            const budgets = JSON.parse(catCanvas.getAttribute('data-budgets') || '[]');
            const hasValues = spent.some(v => v > 0) || budgets.some(v => v > 0);
            if (labels.length > 0 && hasValues) {
                new Chart(catCanvas, {
                    type: 'bar',
                    data: {
                        labels: labels,
                        datasets: [
                            {
                                label: 'Actual Spend (₹)',
                                data: spent,
                                backgroundColor: 'rgba(34, 197, 94, 0.78)',
                                borderColor: '#22c55e',
                                borderWidth: 1,
                                borderRadius: 4
                            },
                            {
                                label: 'Monthly Budget (₹)',
                                data: budgets,
                                backgroundColor: 'rgba(234, 179, 8, 0.35)',
                                borderColor: '#eab308',
                                borderWidth: 1,
                                borderRadius: 4
                            }
                        ]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { labels: { color: '#9ca3af', font: { size: 11 } } } },
                        scales: {
                            x: { ticks: { color: '#9ca3af', font: { size: 10 } }, grid: { color: 'rgba(128,128,128,0.12)' } },
                            y: { ticks: { color: '#9ca3af', font: { size: 10 } }, grid: { color: 'rgba(128,128,128,0.12)' } }
                        }
                    }
                });
            }
        } catch (e) {}
    }

    const monthlyCanvas = document.getElementById('monthlyComparisonChart');
    if (monthlyCanvas) {
        try {
            const months = JSON.parse(monthlyCanvas.getAttribute('data-months') || '[]');
            const income = JSON.parse(monthlyCanvas.getAttribute('data-income') || '[]');
            const expense = JSON.parse(monthlyCanvas.getAttribute('data-expense') || '[]');
            const savings = JSON.parse(monthlyCanvas.getAttribute('data-savings') || '[]');
            if (months.length > 0) {
                new Chart(monthlyCanvas, {
                    type: 'bar',
                    data: {
                        labels: months,
                        datasets: [
                            { label: 'Income (₹)', data: income, backgroundColor: 'rgba(34, 197, 94, 0.8)', borderRadius: 4 },
                            { label: 'Expenses (₹)', data: expense, backgroundColor: 'rgba(239, 68, 68, 0.72)', borderRadius: 4 },
                            { label: 'Net Savings (₹)', data: savings, backgroundColor: 'rgba(234, 179, 8, 0.8)', borderRadius: 4 }
                        ]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { labels: { color: '#9ca3af', font: { size: 11 } } } },
                        scales: {
                            x: { ticks: { color: '#9ca3af', font: { size: 11 } }, grid: { color: 'rgba(128,128,128,0.12)' } },
                            y: { ticks: { color: '#9ca3af', font: { size: 11 } }, grid: { color: 'rgba(128,128,128,0.12)' } }
                        }
                    }
                });
            }
        } catch (e) {}
    }
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}
