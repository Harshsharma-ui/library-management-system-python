/**
 * Granthify - Client Application Controller
 * Manages 3-mode theming (Light Ivory/Yellow/Green, Dark Black-Gray/White, Dark Black-White/Green),
 * Book Preview & Sample Reader modal, Command Palette (Ctrl+K), and live filtering.
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Theme Initialization & Switchers
    function getSavedDarkVariant() {
        try {
            const v = localStorage.getItem('granthify_dark_variant');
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
            localStorage.setItem('granthify_theme', chosen);
            if (chosen !== 'light') {
                localStorage.setItem('granthify_dark_variant', chosen);
            }
        } catch (e) {}

        // Update 1-click toggle icon
        const toggleIcon = document.getElementById('themeToggleIcon');
        const toggleLabel = document.getElementById('themeToggleLabel');
        if (toggleIcon) {
            toggleIcon.className = chosen === 'light' ? 'bi bi-moon-stars' : 'bi bi-sun';
        }
        if (toggleLabel) {
            toggleLabel.textContent = chosen === 'light' ? 'Dark' : 'Light';
        }

        // Mark active theme option in dropdown
        document.querySelectorAll('[data-set-theme]').forEach(function (el) {
            el.classList.toggle('active', el.getAttribute('data-set-theme') === chosen);
        });
    }

    (function initTheme() {
        let initial = 'dark-mono';
        try {
            initial = localStorage.getItem('granthify_theme') || 'dark-mono';
        } catch (e) {}
        applyTheme(initial);
    })();

    const themeToggleBtn = document.getElementById('themeToggleBtn');
    if (themeToggleBtn) {
        themeToggleBtn.addEventListener('click', function () {
            const current = document.documentElement.getAttribute('data-theme') || 'dark-mono';
            if (current === 'light') {
                applyTheme(getSavedDarkVariant());
            } else {
                applyTheme('light');
            }
        });
    }

    document.querySelectorAll('[data-set-theme]').forEach(function (el) {
        el.addEventListener('click', function (e) {
            e.preventDefault();
            applyTheme(this.getAttribute('data-set-theme'));
        });
    });

    // 2. Auto-dismiss flash alerts
    document.querySelectorAll('.alert-dismissible').forEach(function (alertEl) {
        setTimeout(function () {
            try {
                const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
                if (bsAlert) bsAlert.close();
            } catch (e) {}
        }, 5500);
    });

    // 3. Client-side instant table filtering
    const liveTableSearch = document.getElementById('liveTableSearch');
    if (liveTableSearch) {
        liveTableSearch.addEventListener('input', function () {
            const q = this.value.toLowerCase().trim();
            document.querySelectorAll('#filterableTable tbody tr').forEach(function (row) {
                row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
            });
        });
    }

    // 4. Password visibility toggle
    document.querySelectorAll('.toggle-password-btn').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const targetId = this.getAttribute('data-target');
            const input = document.getElementById(targetId);
            if (!input) return;
            const isPwd = input.type === 'password';
            input.type = isPwd ? 'text' : 'password';
            this.innerHTML = isPwd ? '<i class="bi bi-eye-slash"></i>' : '<i class="bi bi-eye"></i>';
        });
    });

    // 5. Sidebar "Find" quick navigation filter
    document.querySelectorAll('.v-sidebar-find-input').forEach(function (inputEl) {
        inputEl.addEventListener('input', function () {
            const q = this.value.toLowerCase().trim();
            const navContainer = this.closest('.v-sidebar, .offcanvas-body');
            if (!navContainer) return;
            navContainer.querySelectorAll('.v-nav-link').forEach(function (link) {
                const label = link.textContent.toLowerCase();
                link.style.display = label.includes(q) ? 'flex' : 'none';
            });
        });
    });

    // 6. Overview List / Grid View Toggle & Discipline Chips Filter
    const listWrap = document.getElementById('overviewBookList');
    const gridWrap = document.getElementById('overviewBookGrid');
    const btnList = document.getElementById('viewToggleList');
    const btnGrid = document.getElementById('viewToggleGrid');

    function setOverviewMode(mode) {
        if (!listWrap || !gridWrap) return;
        if (mode === 'grid') {
            listWrap.classList.add('d-none');
            gridWrap.classList.remove('d-none');
            if (btnGrid) btnGrid.classList.add('active');
            if (btnList) btnList.classList.remove('active');
        } else {
            gridWrap.classList.add('d-none');
            listWrap.classList.remove('d-none');
            if (btnList) btnList.classList.add('active');
            if (btnGrid) btnGrid.classList.remove('active');
        }
        try { localStorage.setItem('granthify_view_mode', mode); } catch (e) {}
    }

    if (btnList && btnGrid && listWrap && gridWrap) {
        let savedMode = 'list';
        try { savedMode = localStorage.getItem('granthify_view_mode') || 'list'; } catch (e) {}
        setOverviewMode(savedMode);
        btnList.addEventListener('click', () => setOverviewMode('list'));
        btnGrid.addEventListener('click', () => setOverviewMode('grid'));
    }

    const overviewSearch = document.getElementById('overviewLiveSearch');
    const overviewCategory = document.getElementById('overviewCategorySelect');
    let activeChipCategory = '';

    function filterOverviewBooks() {
        const q = overviewSearch ? overviewSearch.value.toLowerCase().trim() : '';
        const selectCat = overviewCategory ? overviewCategory.value.toLowerCase().trim() : '';
        const cat = activeChipCategory || selectCat;
        let visibleCount = 0;

        document.querySelectorAll('.v-book-item').forEach(function (item) {
            const text = (item.getAttribute('data-search') || item.textContent).toLowerCase();
            const itemCat = (item.getAttribute('data-category') || '').toLowerCase();
            const matchQ = !q || text.includes(q);
            const matchCat = !cat || itemCat === cat;
            if (matchQ && matchCat) {
                item.style.display = '';
                visibleCount++;
            } else {
                item.style.display = 'none';
            }
        });

        const emptyNotice = document.getElementById('overviewEmptyNotice');
        if (emptyNotice) {
            emptyNotice.classList.toggle('d-none', visibleCount > 0);
        }
    }

    if (overviewSearch) overviewSearch.addEventListener('input', filterOverviewBooks);
    if (overviewCategory) {
        overviewCategory.addEventListener('change', function () {
            activeChipCategory = '';
            document.querySelectorAll('.g-chip').forEach(c => c.classList.toggle('active', c.getAttribute('data-cat') === ''));
            filterOverviewBooks();
        });
    }

    document.querySelectorAll('.g-chip').forEach(function (chip) {
        chip.addEventListener('click', function () {
            document.querySelectorAll('.g-chip').forEach(c => c.classList.remove('active'));
            this.classList.add('active');
            activeChipCategory = (this.getAttribute('data-cat') || '').toLowerCase();
            if (overviewCategory) overviewCategory.value = this.getAttribute('data-cat') || '';
            filterOverviewBooks();
        });
    });

    // 7. Global Keyboard Shortcuts & Command Palette (Ctrl+K / Cmd+K)
    const cmdModalEl = document.getElementById('commandPaletteModal');
    const cmdInput = document.getElementById('cmdPaletteInput');
    let cmdModalInstance = null;
    if (cmdModalEl && typeof bootstrap !== 'undefined') {
        cmdModalInstance = new bootstrap.Modal(cmdModalEl);
        cmdModalEl.addEventListener('shown.bs.modal', function () {
            if (cmdInput) {
                cmdInput.focus();
                cmdInput.select();
                runCommandSearch(cmdInput.value);
            }
        });
    }

    document.querySelectorAll('[data-open-cmd]').forEach(function (trigger) {
        trigger.addEventListener('click', function () {
            if (cmdModalInstance) cmdModalInstance.show();
        });
    });

    document.addEventListener('keydown', function (e) {
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : '';
        const isTyping = tag === 'input' || tag === 'textarea' || tag === 'select' || (e.target && e.target.isContentEditable);

        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
            e.preventDefault();
            if (cmdModalInstance) cmdModalInstance.show();
            return;
        }

        if (!isTyping && e.key === '/') {
            const target = document.getElementById('overviewLiveSearch') || document.getElementById('liveTableSearch');
            if (target) {
                e.preventDefault();
                target.focus();
            } else if (cmdModalInstance) {
                e.preventDefault();
                cmdModalInstance.show();
            }
        }

        if (!isTyping && e.key.toLowerCase() === 'f') {
            const sidebarFind = document.querySelector('.v-sidebar .v-sidebar-find-input');
            if (sidebarFind && window.innerWidth >= 992) {
                e.preventDefault();
                sidebarFind.focus();
            }
        }
    });

    const cmdResults = document.getElementById('cmdBookResults');
    let searchTimer = null;

    function runCommandSearch(query) {
        if (!cmdResults) return;
        fetch('/api/search?q=' + encodeURIComponent(query || ''))
            .then(r => r.json())
            .then(data => {
                if (!data.books || data.books.length === 0) {
                    cmdResults.innerHTML = '<div class="text-center py-3 text-muted small">No books matching "' + escapeHtml(query) + '"</div>';
                    return;
                }
                cmdResults.innerHTML = data.books.map(function (b) {
                    const availBadge = b.available > 0
                        ? '<span class="badge badge-in-stock">' + b.available + ' avail</span>'
                        : '<span class="badge badge-out-stock">Out</span>';
                    return (
                        '<div class="v-cmd-item cmd-book-row" data-book-id="' + b.id + '">' +
                            '<div class="d-flex align-items-center gap-2 text-truncate me-2">' +
                                '<i class="bi bi-book text-muted"></i>' +
                                '<div class="text-truncate">' +
                                    '<div class="fw-medium small text-white text-truncate">' + escapeHtml(b.title) + '</div>' +
                                    '<div class="text-muted" style="font-size:0.72rem;">' + escapeHtml(b.author) + ' &bull; ' + escapeHtml(b.isbn) + '</div>' +
                                '</div>' +
                            '</div>' +
                            '<div class="d-flex align-items-center gap-2 flex-shrink-0">' +
                                availBadge +
                                '<span class="v-kbd">Read</span>' +
                            '</div>' +
                        '</div>'
                    );
                }).join('');

                cmdResults.querySelectorAll('.cmd-book-row').forEach(function (row) {
                    row.addEventListener('click', function () {
                        const bid = this.getAttribute('data-book-id');
                        if (cmdModalInstance) cmdModalInstance.hide();
                        openBookPreviewById(bid, 'overview');
                    });
                });
            })
            .catch(() => {
                cmdResults.innerHTML = '<div class="text-center py-2 text-muted small">Quick catalog search unavailable.</div>';
            });
    }

    if (cmdInput) {
        cmdInput.addEventListener('input', function () {
            clearTimeout(searchTimer);
            const val = this.value;
            searchTimer = setTimeout(() => runCommandSearch(val), 180);
        });
    }

    // 8. Book Preview & Sample Reader Modal Triggers
    document.querySelectorAll('.js-inspect-book').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            e.preventDefault();
            const bookId = this.getAttribute('data-book-id');
            const initialTab = this.getAttribute('data-initial-tab') || 'overview';
            if (bookId) {
                openBookPreviewById(bookId, initialTab);
            }
        });
    });

    // 9. Student Digital Library Pass QR Generation
    const passQrContainer = document.getElementById('libraryPassQr');
    if (passQrContainer) {
        const seedStr = passQrContainer.getAttribute('data-qr-seed') || 'GRANTHIFY-STUDENT';
        passQrContainer.innerHTML = generateDeterministicQrSvg(seedStr, 108);
    }

    // 10. Password Strength Live Analyzer
    document.querySelectorAll('[data-pwd-strength]').forEach(function (input) {
        const meterId = input.getAttribute('data-pwd-strength');
        const meterEl = document.getElementById(meterId);
        if (!meterEl) return;
        input.addEventListener('input', function () {
            updatePasswordStrengthMeter(this.value, meterEl);
        });
    });
});

let readerPages = [];
let readerPageIndex = 0;

/**
 * Fetch and display Book Details, Table of Contents (Index), and Multi-Page Chapter 1 Sample
 */
function openBookPreviewById(bookId, initialTab) {
    const modalEl = document.getElementById('bookInspectModal');
    if (!modalEl || typeof bootstrap === 'undefined') return;

    fetch('/api/book/' + encodeURIComponent(bookId) + '/preview')
        .then(r => r.json())
        .then(book => {
            if (book.error) return;
            document.getElementById('inspectTitle').textContent = book.title;
            document.getElementById('inspectAuthor').textContent = 'By ' + book.author;
            document.getElementById('inspectCategory').textContent = book.category;
            document.getElementById('inspectIsbn').textContent = book.isbn;
            document.getElementById('inspectShelf').textContent = book.shelf || 'General';
            document.getElementById('inspectDesc').textContent = book.description || 'No synopsis available.';
            document.getElementById('inspectStockText').textContent = book.available + ' of ' + book.total + ' copies available';

            const pct = book.total > 0 ? Math.round((book.available / book.total) * 100) : 0;
            const bar = document.getElementById('inspectStockBar');
            bar.style.width = pct + '%';
            bar.style.backgroundColor = book.available > 0 ? 'var(--v-green)' : 'var(--v-red)';

            // Populate Table of Contents (Index)
            const tocEl = document.getElementById('inspectTocText');
            if (tocEl) {
                tocEl.textContent = book.toc || 'Index not provided.';
            }

            // Populate Chapter 1 Sample Pages
            readerPages = (book.excerpt || 'Sample excerpt unavailable.').split('---PAGE---').map(p => p.trim()).filter(Boolean);
            if (readerPages.length === 0) readerPages = ['No sample pages available.'];
            readerPageIndex = 0;
            renderReaderPage();

            // External Free Source Preview Links
            const openLibLink = document.getElementById('openLibPreviewLink');
            const gBooksLink = document.getElementById('googleBooksPreviewLink');
            if (openLibLink) openLibLink.href = book.openlibrary_url;
            if (gBooksLink) gBooksLink.href = book.google_books_url;

            // Citation Copy Buttons
            const ieeeBtn = document.getElementById('copyIeeeBtn');
            const apaBtn = document.getElementById('copyApaBtn');
            const ieeeCitation = `${book.author}, "${book.title}," ISBN: ${book.isbn}.`;
            const apaCitation = `${book.author}. ${book.title}. (ISBN ${book.isbn}).`;

            if (ieeeBtn) ieeeBtn.onclick = () => copyTextWithFeedback(ieeeCitation, ieeeBtn, 'Copy IEEE');
            if (apaBtn) apaBtn.onclick = () => copyTextWithFeedback(apaCitation, apaBtn, 'Copy APA');

            // Select initial tab
            const tabTarget = initialTab === 'sample' ? '#tabReaderSample' : (initialTab === 'toc' ? '#tabReaderToc' : '#tabReaderOverview');
            const tabBtn = document.querySelector(`[data-bs-target="${tabTarget}"]`);
            if (tabBtn) bootstrap.Tab.getOrCreateInstance(tabBtn).show();

            bootstrap.Modal.getOrCreateInstance(modalEl).show();
        })
        .catch(() => {});
}

function renderReaderPage() {
    const contentEl = document.getElementById('readerPageContent');
    const indicatorEl = document.getElementById('readerPageIndicator');
    const prevBtn = document.getElementById('readerPrevPage');
    const nextBtn = document.getElementById('readerNextPage');
    if (!contentEl) return;

    contentEl.textContent = readerPages[readerPageIndex] || '';
    if (indicatorEl) indicatorEl.textContent = `Page ${readerPageIndex + 1} of ${readerPages.length}`;
    if (prevBtn) prevBtn.disabled = readerPageIndex <= 0;
    if (nextBtn) nextBtn.disabled = readerPageIndex >= readerPages.length - 1;
}

document.addEventListener('click', function (e) {
    if (e.target && e.target.closest('#readerPrevPage')) {
        if (readerPageIndex > 0) {
            readerPageIndex--;
            renderReaderPage();
        }
    } else if (e.target && e.target.closest('#readerNextPage')) {
        if (readerPageIndex < readerPages.length - 1) {
            readerPageIndex++;
            renderReaderPage();
        }
    }
});

function copyTextWithFeedback(text, btn, defaultLabel) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => {
            btn.innerHTML = '<i class="bi bi-check2 me-1"></i>Copied!';
            setTimeout(() => { btn.innerHTML = '<i class="bi bi-clipboard me-1"></i>' + defaultLabel; }, 1600);
        });
    }
}

/**
 * Generates deterministic SVG QR code for the Student Desk Membership Pass.
 */
function generateDeterministicQrSvg(seed, size) {
    let hash = 2166136261;
    for (let i = 0; i < seed.length; i++) {
        hash ^= seed.charCodeAt(i);
        hash = Math.imul(hash, 16777619);
    }
    const grid = 13;
    const cell = size / grid;
    let rects = '';
    for (let r = 0; r < grid; r++) {
        for (let c = 0; c < grid; c++) {
            const isFinder = (r < 3 && c < 3) || (r < 3 && c >= grid - 3) || (r >= grid - 3 && c < 3);
            let filled = false;
            if (isFinder) {
                const lr = r >= grid - 3 ? r - (grid - 3) : r;
                const lc = c >= grid - 3 ? c - (grid - 3) : c;
                filled = !(lr === 1 && lc === 1);
            } else {
                const bit = ((hash >>> ((r * grid + c) % 24)) ^ (r * 7 + c * 13)) & 1;
                filled = bit === 1;
            }
            if (filled) {
                rects += `<rect x="${(c * cell).toFixed(1)}" y="${(r * cell).toFixed(1)}" width="${cell.toFixed(1)}" height="${cell.toFixed(1)}" fill="#111827"/>`;
            }
        }
    }
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" xmlns="http://www.w3.org/2000/svg" style="background:#ffffff;border-radius:6px;padding:4px;">${rects}</svg>`;
}

function updatePasswordStrengthMeter(pwd, el) {
    let score = 0;
    if (pwd.length >= 8) score++;
    if (/[A-Z]/.test(pwd)) score++;
    if (/[a-z]/.test(pwd)) score++;
    if (/\d/.test(pwd)) score++;
    if (/[^A-Za-z0-9]/.test(pwd)) score++;

    const labels = ['Too Weak', 'Weak', 'Fair', 'Policy Met', 'Strong', 'Hardened'];
    const colors = ['#ef4444', '#ef4444', '#eab308', '#3b82f6', '#22c55e', '#16a34a'];
    const pct = Math.min(100, (score / 5) * 100);
    el.innerHTML =
        '<div class="d-flex justify-content-between align-items-center mb-1" style="font-size:0.72rem;">' +
            '<span class="text-muted">Entropy Check</span>' +
            '<span style="color:' + colors[score] + ';font-weight:600;">' + labels[score] + '</span>' +
        '</div>' +
        '<div class="v-progress"><div class="v-progress-bar" style="width:' + pct + '%;background:' + colors[score] + ';"></div></div>';
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}
