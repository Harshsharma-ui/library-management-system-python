/**
 * Granthify - Vercel-Inspired Client Controller
 * Handles Command Palette (Ctrl+K), live filtering, list/grid views,
 * deterministic SVG QR generation, 1-click citations, and security tools.
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Auto-dismiss flash alerts after 5.5 seconds
    document.querySelectorAll('.alert-dismissible').forEach(function (alertEl) {
        setTimeout(function () {
            try {
                const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
                if (bsAlert) bsAlert.close();
            } catch (e) {}
        }, 5500);
    });

    // 2. Client-side instant table filtering
    const liveTableSearch = document.getElementById('liveTableSearch');
    if (liveTableSearch) {
        liveTableSearch.addEventListener('input', function () {
            const q = this.value.toLowerCase().trim();
            document.querySelectorAll('#filterableTable tbody tr').forEach(function (row) {
                row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
            });
        });
    }

    // 3. Password visibility toggle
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

    // 4. Sidebar "Find" quick navigation filter (Desktop + Mobile)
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

    // 5. Overview List / Grid View Toggle & Live Catalog Filter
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
        try {
            localStorage.setItem('granthify_view_mode', mode);
        } catch (e) {}
    }

    if (btnList && btnGrid && listWrap && gridWrap) {
        const savedMode = (function () {
            try { return localStorage.getItem('granthify_view_mode') || 'list'; } catch (e) { return 'list'; }
        })();
        setOverviewMode(savedMode);
        btnList.addEventListener('click', () => setOverviewMode('list'));
        btnGrid.addEventListener('click', () => setOverviewMode('grid'));
    }

    const overviewSearch = document.getElementById('overviewLiveSearch');
    const overviewCategory = document.getElementById('overviewCategorySelect');
    function filterOverviewBooks() {
        const q = overviewSearch ? overviewSearch.value.toLowerCase().trim() : '';
        const cat = overviewCategory ? overviewCategory.value.toLowerCase().trim() : '';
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
    if (overviewCategory) overviewCategory.addEventListener('change', filterOverviewBooks);

    // 6. Global Keyboard Shortcuts (Ctrl+K / Cmd+K for Command Palette, / for Search, F for Sidebar Find)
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
        const isTyping = tag === 'input' || tag === 'textarea' || tag === 'select' || e.target.isContentEditable;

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

    // Command Palette Live API Book Search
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
                        '<div class="v-cmd-item cmd-book-row" data-book=\'' + escapeAttr(JSON.stringify(b)) + '\'>' +
                            '<div class="d-flex align-items-center gap-2 text-truncate me-2">' +
                                '<i class="bi bi-book text-muted"></i>' +
                                '<div class="text-truncate">' +
                                    '<div class="fw-medium small text-white text-truncate">' + escapeHtml(b.title) + '</div>' +
                                    '<div class="text-muted" style="font-size:0.72rem;">' + escapeHtml(b.author) + ' &bull; ' + escapeHtml(b.isbn) + '</div>' +
                                '</div>' +
                            '</div>' +
                            '<div class="d-flex align-items-center gap-2 flex-shrink-0">' +
                                availBadge +
                                '<span class="v-kbd">Inspect</span>' +
                            '</div>' +
                        '</div>'
                    );
                }).join('');

                cmdResults.querySelectorAll('.cmd-book-row').forEach(function (row) {
                    row.addEventListener('click', function () {
                        const bookData = JSON.parse(this.getAttribute('data-book'));
                        if (cmdModalInstance) cmdModalInstance.hide();
                        openBookInspectModal(bookData);
                    });
                });
            })
            .catch(() => {
                cmdResults.innerHTML = '<div class="text-center py-2 text-muted small">Quick catalog search unavailable offline.</div>';
            });
    }

    if (cmdInput) {
        cmdInput.addEventListener('input', function () {
            clearTimeout(searchTimer);
            const val = this.value;
            searchTimer = setTimeout(() => runCommandSearch(val), 180);
        });
    }

    // 7. Book Quick-Inspect Modal Triggers
    document.querySelectorAll('.js-inspect-book').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            e.preventDefault();
            const bookData = {
                title: this.getAttribute('data-title') || '',
                author: this.getAttribute('data-author') || '',
                isbn: this.getAttribute('data-isbn') || '',
                category: this.getAttribute('data-category') || '',
                shelf: this.getAttribute('data-shelf') || 'General',
                available: parseInt(this.getAttribute('data-available') || '0', 10),
                total: parseInt(this.getAttribute('data-total') || '1', 10),
                description: this.getAttribute('data-description') || ''
            };
            openBookInspectModal(bookData);
        });
    });

    // 8. Digital Library Pass QR Generation (if modal exists)
    const passQrContainer = document.getElementById('libraryPassQr');
    if (passQrContainer) {
        const seedStr = passQrContainer.getAttribute('data-qr-seed') || 'GRANTHIFY-STUDENT';
        passQrContainer.innerHTML = generateDeterministicQrSvg(seedStr, 96);
    }

    // 9. Password Strength Live Analyzer (Registration / Change Password / Security page)
    document.querySelectorAll('[data-pwd-strength]').forEach(function (input) {
        const meterId = input.getAttribute('data-pwd-strength');
        const meterEl = document.getElementById(meterId);
        if (!meterEl) return;
        input.addEventListener('input', function () {
            updatePasswordStrengthMeter(this.value, meterEl);
        });
    });
});

/**
 * Open Book Inspect Modal with Shelf Locator, SVG QR Code, and 1-Click Citations
 */
function openBookInspectModal(book) {
    const modalEl = document.getElementById('bookInspectModal');
    if (!modalEl || typeof bootstrap === 'undefined') return;

    document.getElementById('inspectTitle').textContent = book.title;
    document.getElementById('inspectAuthor').textContent = 'By ' + book.author;
    document.getElementById('inspectCategory').textContent = book.category;
    document.getElementById('inspectIsbn').textContent = book.isbn;
    document.getElementById('inspectShelf').textContent = book.shelf || 'General';
    document.getElementById('inspectDesc').textContent = book.description || 'No synopsis available for this volume.';
    document.getElementById('inspectStockText').textContent = book.available + ' of ' + book.total + ' copies available';

    const pct = book.total > 0 ? Math.round((book.available / book.total) * 100) : 0;
    const bar = document.getElementById('inspectStockBar');
    bar.style.width = pct + '%';
    bar.style.backgroundColor = book.available > 0 ? '#10b981' : '#ef4444';

    const qrBox = document.getElementById('inspectQrBox');
    if (qrBox) {
        qrBox.innerHTML = generateDeterministicQrSvg(book.isbn + '|' + book.shelf, 78);
    }

    const ieeeBtn = document.getElementById('copyIeeeBtn');
    const apaBtn = document.getElementById('copyApaBtn');
    const ieeeCitation = `${book.author}, "${book.title}," ISBN: ${book.isbn}.`;
    const apaCitation = `${book.author}. ${book.title}. (ISBN ${book.isbn}).`;

    if (ieeeBtn) {
        ieeeBtn.onclick = () => copyTextWithFeedback(ieeeCitation, ieeeBtn, 'Copy IEEE');
    }
    if (apaBtn) {
        apaBtn.onclick = () => copyTextWithFeedback(apaCitation, apaBtn, 'Copy APA');
    }

    bootstrap.Modal.getOrCreateInstance(modalEl).show();
}

function copyTextWithFeedback(text, btn, defaultLabel) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => {
            btn.innerHTML = '<i class="bi bi-check2 me-1"></i>Copied!';
            setTimeout(() => { btn.innerHTML = '<i class="bi bi-clipboard me-1"></i>' + defaultLabel; }, 1600);
        });
    }
}

/**
 * Generates a crisp deterministic SVG matrix QR-like badge from a seed string.
 */
function generateDeterministicQrSvg(seed, size) {
    let hash = 2166136261;
    for (let i = 0; i < seed.length; i++) {
        hash ^= seed.charCodeAt(i);
        hash = Math.imul(hash, 16777619);
    }
    const grid = 11;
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
                rects += `<rect x="${(c * cell).toFixed(1)}" y="${(r * cell).toFixed(1)}" width="${cell.toFixed(1)}" height="${cell.toFixed(1)}" fill="#ededed"/>`;
            }
        }
    }
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" xmlns="http://www.w3.org/2000/svg" style="background:#0a0a0a;border-radius:4px;padding:3px;">${rects}</svg>`;
}

function updatePasswordStrengthMeter(pwd, el) {
    let score = 0;
    if (pwd.length >= 8) score++;
    if (/[A-Z]/.test(pwd)) score++;
    if (/[a-z]/.test(pwd)) score++;
    if (/\d/.test(pwd)) score++;
    if (/[^A-Za-z0-9]/.test(pwd)) score++;

    const labels = ['Too Weak', 'Weak', 'Fair', 'Policy Met', 'Strong', 'Hardened'];
    const colors = ['#ef4444', '#ef4444', '#f59e0b', '#3b82f6', '#10b981', '#10b981'];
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

function escapeAttr(str) {
    return String(str).replace(/'/g, '&#39;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
