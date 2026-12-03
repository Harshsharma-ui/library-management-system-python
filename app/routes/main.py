"""
Granthify - Main & Public Routes
Landing overview, public catalog search, live command palette API, and security telemetry.
"""

from flask import Blueprint, render_template, redirect, url_for, request, jsonify
from flask_login import current_user
from sqlalchemy import func
from app import db
from app.models import Book, User, IssueRecord, ActivityLog, LoginAttempt
from app.forms import BookSearchForm

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """Home overview page. Authenticated users are routed to their role workspace."""
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('student.dashboard'))

    # Display public telemetry and catalog repository
    total_titles = Book.query.count()
    total_copies = db.session.query(func.coalesce(func.sum(Book.total_copies), 0)).scalar()
    available_copies = db.session.query(func.coalesce(func.sum(Book.available_copies), 0)).scalar()
    total_students = User.query.filter_by(role='student').count()
    active_loans = IssueRecord.query.filter_by(status='issued').count()
    audit_events = ActivityLog.query.count()

    featured_books = Book.query.order_by(Book.id.desc()).all()

    # Category distribution for telemetry breakdown
    category_rows = db.session.query(
        Book.category, func.count(Book.id)
    ).group_by(Book.category).order_by(func.count(Book.id).desc()).all()

    categories = [r[0] for r in category_rows]
    category_stats = [
        {
            'name': cat,
            'count': count,
            'pct': round((count / total_titles) * 100) if total_titles else 0
        }
        for cat, count in category_rows
    ]

    availability_pct = round((available_copies / total_copies) * 100) if total_copies else 0
    circulation_pct = round((active_loans / total_copies) * 100) if total_copies else 0

    return render_template(
        'index.html',
        total_books=total_titles,
        total_titles=total_titles,
        total_copies=total_copies,
        available_copies=available_copies,
        total_students=total_students,
        active_loans=active_loans,
        audit_events=audit_events,
        availability_pct=availability_pct,
        circulation_pct=circulation_pct,
        category_stats=category_stats,
        categories=categories,
        featured_books=featured_books
    )


@main_bp.route('/catalog')
def public_catalog():
    """Publicly searchable catalog view for unregistered visitors or preview."""
    form = BookSearchForm(request.args)
    query = Book.query

    keyword = request.args.get('keyword', '').strip()
    category = request.args.get('category', '').strip()
    availability = request.args.get('availability', '').strip()

    if keyword:
        # Prevent SQL injection by utilizing SQLAlchemy parameterized LIKE expressions
        search_pattern = f"%{keyword}%"
        query = query.filter(
            (Book.title.ilike(search_pattern)) |
            (Book.author.ilike(search_pattern)) |
            (Book.isbn.ilike(search_pattern))
        )

    if category:
        query = query.filter(Book.category == category)

    if availability == 'available':
        query = query.filter(Book.available_copies > 0)
    elif availability == 'out_of_stock':
        query = query.filter(Book.available_copies <= 0)

    books = query.order_by(Book.title.asc()).all()
    categories = [c[0] for c in form.category.choices if c[0]]

    return render_template(
        'student/catalog.html',
        books=books,
        form=form,
        is_public=not current_user.is_authenticated,
        categories=categories,
        active_book_ids=set(),
        bookmarked_ids=set(),
        waitlisted_ids=set()
    )


@main_bp.route('/security')
def security_center():
    """Observability & Cybersecurity Posture Center showcasing active system defenses."""
    total_logs = ActivityLog.query.count()
    failed_attempts = LoginAttempt.query.filter_by(success=False).count()
    successful_logins = LoginAttempt.query.filter_by(success=True).count()
    locked_accounts = sum(1 for u in User.query.all() if u.is_locked())
    recent_events = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(6).all()

    return render_template(
        'security.html',
        total_logs=total_logs,
        failed_attempts=failed_attempts,
        successful_logins=successful_logins,
        locked_accounts=locked_accounts,
        recent_events=recent_events
    )


@main_bp.route('/api/search')
def api_search():
    """Lightweight JSON search endpoint for the Command Palette (Ctrl+K / Cmd+K)."""
    q = request.args.get('q', '').strip()
    query = Book.query
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            (Book.title.ilike(pattern)) |
            (Book.author.ilike(pattern)) |
            (Book.isbn.ilike(pattern)) |
            (Book.category.ilike(pattern))
        )

    books = query.order_by(Book.available_copies.desc(), Book.title.asc()).limit(8).all()
    results = [
        {
            'id': b.id,
            'title': b.title,
            'author': b.author,
            'isbn': b.isbn,
            'category': b.category,
            'shelf': b.shelf_location,
            'available': b.available_copies,
            'total': b.total_copies,
            'description': b.description or '',
            'toc': b.table_of_contents or '',
            'excerpt': b.sample_excerpt or ''
        }
        for b in books
    ]
    return jsonify({'books': results})


@main_bp.route('/api/book/<int:book_id>/preview')
def api_book_preview(book_id):
    """Return full book metadata, Table of Contents (Index), and Chapter 1 sample pages."""
    b = db.session.get(Book, book_id)
    if not b:
        return jsonify({'error': 'Book not found'}), 404

    clean_isbn = b.isbn.replace('-', '').strip()
    toc_text = b.table_of_contents or (
        f"Front Matter & Preface\n"
        f"Chapter 1: Foundations of {b.category}\n"
        f"Chapter 2: Core Principles & Architecture\n"
        f"Chapter 3: Practical Case Studies & Implementation\n"
        f"Appendix & Reference Index"
    )
    excerpt_text = b.sample_excerpt or (
        f"[Page 1 — Title & Overview]\n"
        f"{b.title}\nBy {b.author}\n\n"
        f"{b.description or 'Comprehensive academic volume covering foundational theory and practical exercises.'}\n\n"
        f"---PAGE---\n"
        f"[Page 2 — Chapter 1 Introduction]\n"
        f"This volume introduces the essential principles of {b.category}. Readers begin by examining core terminology, "
        f"real-world motivations, and architectural models before progressing into hands-on examples and exercises.\n\n"
        f"Shelf Reference: {b.shelf_location} • ISBN: {b.isbn}"
    )

    return jsonify({
        'id': b.id,
        'title': b.title,
        'author': b.author,
        'isbn': b.isbn,
        'clean_isbn': clean_isbn,
        'category': b.category,
        'shelf': b.shelf_location,
        'available': b.available_copies,
        'total': b.total_copies,
        'description': b.description or '',
        'toc': toc_text,
        'excerpt': excerpt_text,
        'openlibrary_url': f"https://openlibrary.org/isbn/{clean_isbn}",
        'google_books_url': f"https://books.google.com/books?vid=ISBN{clean_isbn}"
    })
