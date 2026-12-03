"""
Granthify - Student Blueprint
Student portal: personal dashboard, catalog search & filtering, book requests,
loan renewals, bookmarks, waitlist queue, borrowing history, and fine status.
"""

from datetime import date, timedelta
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from sqlalchemy import func
from app import db
from app.models import Book, IssueRecord, Fine, Bookmark, Waitlist
from app.forms import BookSearchForm
from app.decorators import student_required
from app.utils import log_activity, sync_overdue_fines

student_bp = Blueprint('student', __name__)


@student_bp.before_request
@login_required
@student_required
def enforce_student_security():
    """Verify that current user is an authenticated active student."""
    pass


@student_bp.route('/dashboard')
def dashboard():
    """Student dashboard overview with active loans, alerts, bookmarks, and due date trackers."""
    sync_overdue_fines()

    today = date.today()

    active_loans = IssueRecord.query.filter_by(
        user_id=current_user.id,
        status='issued'
    ).order_by(IssueRecord.due_date.asc()).all()

    pending_requests = IssueRecord.query.filter_by(
        user_id=current_user.id,
        status='pending'
    ).order_by(IssueRecord.created_at.desc()).all()

    unpaid_fines_total = db.session.query(
        func.coalesce(func.sum(Fine.amount), 0.0)
    ).filter_by(user_id=current_user.id, status='unpaid').scalar()

    due_soon_count = sum(1 for loan in active_loans if loan.due_date and 0 <= (loan.due_date - today).days <= 3)
    overdue_count = sum(1 for loan in active_loans if loan.is_overdue)

    bookmarks_count = Bookmark.query.filter_by(user_id=current_user.id).count()
    waitlist_count = Waitlist.query.filter_by(user_id=current_user.id).count()
    history_count = IssueRecord.query.filter(
        IssueRecord.user_id == current_user.id,
        IssueRecord.status == 'returned'
    ).count()

    recent_books = Book.query.order_by(Book.id.desc()).limit(6).all()
    bookmarked_ids = {b.book_id for b in Bookmark.query.filter_by(user_id=current_user.id).all()}

    return render_template(
        'student/dashboard.html',
        active_loans=active_loans,
        pending_requests=pending_requests,
        unpaid_fines_total=round(unpaid_fines_total, 2),
        due_soon_count=due_soon_count,
        overdue_count=overdue_count,
        bookmarks_count=bookmarks_count,
        waitlist_count=waitlist_count,
        history_count=history_count,
        recent_books=recent_books,
        bookmarked_ids=bookmarked_ids,
        today=today
    )


@student_bp.route('/catalog')
def catalog():
    """Browse library catalog with category filters and title/author/ISBN search."""
    form = BookSearchForm(request.args)
    query = Book.query

    keyword = request.args.get('keyword', '').strip()
    category = request.args.get('category', '').strip()
    availability = request.args.get('availability', '').strip()

    if keyword:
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

    active_book_ids = {
        r.book_id for r in IssueRecord.query.filter(
            IssueRecord.user_id == current_user.id,
            IssueRecord.status.in_(['pending', 'issued'])
        ).all()
    }
    bookmarked_ids = {
        b.book_id for b in Bookmark.query.filter_by(user_id=current_user.id).all()
    }
    waitlisted_ids = {
        w.book_id for w in Waitlist.query.filter_by(user_id=current_user.id).all()
    }

    return render_template(
        'student/catalog.html',
        books=books,
        form=form,
        active_book_ids=active_book_ids,
        bookmarked_ids=bookmarked_ids,
        waitlisted_ids=waitlisted_ids,
        is_public=False
    )


@student_bp.route('/request-book/<int:book_id>', methods=['POST'])
def request_book(book_id):
    """Submit a borrowing request for a book in catalog."""
    book = db.session.get(Book, book_id)
    if not book:
        flash('Requested book does not exist.', 'danger')
        return redirect(url_for('student.catalog'))

    if book.available_copies <= 0:
        flash(f'Sorry, all copies of "{book.title}" are currently issued. You can join the waitlist instead.', 'warning')
        return redirect(url_for('student.catalog'))

    existing_record = IssueRecord.query.filter(
        IssueRecord.user_id == current_user.id,
        IssueRecord.book_id == book.id,
        IssueRecord.status.in_(['pending', 'issued'])
    ).first()

    if existing_record:
        if existing_record.status == 'pending':
            flash(f'You already have a pending request for "{book.title}".', 'info')
        else:
            flash(f'You currently have a copy of "{book.title}" issued.', 'info')
        return redirect(url_for('student.catalog'))

    max_borrow = current_app.config.get('MAX_BORROW_LIMIT', 3)
    active_loans_count = IssueRecord.query.filter_by(user_id=current_user.id, status='issued').count()
    pending_count = IssueRecord.query.filter_by(user_id=current_user.id, status='pending').count()

    if (active_loans_count + pending_count) >= max_borrow:
        flash(
            f'You have reached the maximum allowed limit of {max_borrow} active books / requests.',
            'warning'
        )
        return redirect(url_for('student.catalog'))

    unpaid_fines = db.session.query(
        func.coalesce(func.sum(Fine.amount), 0.0)
    ).filter_by(user_id=current_user.id, status='unpaid').scalar()

    if unpaid_fines > 100.0:
        flash(
            f'You have outstanding unpaid fines of ₹{round(unpaid_fines, 2)}. '
            f'Please clear pending fines at the library counter before borrowing new books.',
            'danger'
        )
        return redirect(url_for('student.my_fines'))

    new_request = IssueRecord(
        user_id=current_user.id,
        book_id=book.id,
        status='pending'
    )
    db.session.add(new_request)
    db.session.commit()

    log_activity(
        action='BOOK_REQUESTED',
        details=f"Student requested book '{book.title}' (ISBN: {book.isbn})."
    )
    flash(f'Request submitted for "{book.title}". The librarian will review and approve your request.', 'success')
    return redirect(url_for('student.my_books'))


@student_bp.route('/cancel-request/<int:record_id>', methods=['POST'])
def cancel_request(record_id):
    """Cancel a student's own pending book request before approval."""
    record = db.session.get(IssueRecord, record_id)
    if not record or record.user_id != current_user.id or record.status != 'pending':
        flash('Pending request not found or already processed.', 'danger')
        return redirect(url_for('student.my_books'))

    title = record.book.title
    db.session.delete(record)
    db.session.commit()

    log_activity(
        action='REQUEST_CANCELLED',
        details=f"Student cancelled pending request #{record_id} for '{title}'."
    )
    flash(f'Cancelled request for "{title}".', 'info')
    return redirect(url_for('student.my_books'))


@student_bp.route('/renew/<int:record_id>', methods=['POST'])
def renew_loan(record_id):
    """Self-service 7-day loan renewal (max 1 renewal per loan, non-overdue only)."""
    record = db.session.get(IssueRecord, record_id)
    if not record or record.user_id != current_user.id or record.status != 'issued':
        flash('Active loan record not found.', 'danger')
        return redirect(url_for('student.my_books'))

    if record.is_overdue:
        flash('Overdue loans cannot be renewed online. Please return the book to the desk.', 'danger')
        return redirect(url_for('student.my_books'))

    if record.renewed_count >= 1:
        flash('This loan has already reached the maximum renewal limit (1 extension).', 'warning')
        return redirect(url_for('student.my_books'))

    record.due_date = record.due_date + timedelta(days=7)
    record.renewed_count += 1
    db.session.commit()

    log_activity(
        action='LOAN_RENEWED',
        details=f"Student renewed '{record.book.title}' by 7 days. New due date: {record.due_date}."
    )
    flash(f'Loan extended by 7 days! New due date for "{record.book.title}": {record.due_date.strftime("%d %b %Y")}.', 'success')
    return redirect(url_for('student.my_books'))


@student_bp.route('/bookmark/<int:book_id>', methods=['POST'])
def toggle_bookmark(book_id):
    """Add or remove a book from the student's saved reading list."""
    book = db.session.get(Book, book_id)
    if not book:
        flash('Book not found.', 'danger')
        return redirect(url_for('student.catalog'))

    existing = Bookmark.query.filter_by(user_id=current_user.id, book_id=book.id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        flash(f'Removed "{book.title}" from your saved reading list.', 'info')
    else:
        bm = Bookmark(user_id=current_user.id, book_id=book.id)
        db.session.add(bm)
        db.session.commit()
        flash(f'Saved "{book.title}" to your reading list.', 'success')

    next_url = request.referrer or url_for('student.catalog')
    return redirect(next_url)


@student_bp.route('/bookmarks')
def bookmarks():
    """Display student's saved reading list / bookmarked volumes."""
    saved_items = Bookmark.query.filter_by(user_id=current_user.id).order_by(Bookmark.created_at.desc()).all()
    waitlist_items = Waitlist.query.filter_by(user_id=current_user.id).order_by(Waitlist.created_at.desc()).all()

    active_book_ids = {
        r.book_id for r in IssueRecord.query.filter(
            IssueRecord.user_id == current_user.id,
            IssueRecord.status.in_(['pending', 'issued'])
        ).all()
    }

    return render_template(
        'student/bookmarks.html',
        saved_items=saved_items,
        waitlist_items=waitlist_items,
        active_book_ids=active_book_ids
    )


@student_bp.route('/waitlist/<int:book_id>', methods=['POST'])
def toggle_waitlist(book_id):
    """Join or leave waitlist queue for an out-of-stock book."""
    book = db.session.get(Book, book_id)
    if not book:
        flash('Book not found.', 'danger')
        return redirect(url_for('student.catalog'))

    existing = Waitlist.query.filter_by(user_id=current_user.id, book_id=book.id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        flash(f'Removed from waitlist for "{book.title}".', 'info')
    else:
        wl = Waitlist(user_id=current_user.id, book_id=book.id, status='waiting')
        db.session.add(wl)
        db.session.commit()
        log_activity(
            action='WAITLIST_JOINED',
            details=f"Student joined waitlist queue for '{book.title}'."
        )
        flash(f'Added to waitlist for "{book.title}". You will be prioritized when a copy is returned.', 'success')

    next_url = request.referrer or url_for('student.catalog')
    return redirect(next_url)


@student_bp.route('/my-books')
def my_books():
    """Display student's active issued books and pending book requests."""
    sync_overdue_fines()

    active_loans = IssueRecord.query.filter_by(
        user_id=current_user.id,
        status='issued'
    ).order_by(IssueRecord.due_date.asc()).all()

    pending_requests = IssueRecord.query.filter_by(
        user_id=current_user.id,
        status='pending'
    ).order_by(IssueRecord.created_at.desc()).all()

    return render_template(
        'student/my_books.html',
        active_loans=active_loans,
        pending_requests=pending_requests,
        today=date.today()
    )


@student_bp.route('/history')
def history():
    """Display past borrowing history (returned books and rejected requests)."""
    past_records = IssueRecord.query.filter(
        IssueRecord.user_id == current_user.id,
        IssueRecord.status.in_(['returned', 'rejected'])
    ).order_by(IssueRecord.id.desc()).all()

    return render_template('student/history.html', past_records=past_records)


@student_bp.route('/fines')
def my_fines():
    """Display student's fine breakdown, overdue penalties, and payment status."""
    sync_overdue_fines()

    fine_records = Fine.query.filter_by(user_id=current_user.id).order_by(Fine.created_at.desc()).all()

    total_unpaid = sum(f.amount for f in fine_records if f.status == 'unpaid')
    total_paid = sum(f.amount for f in fine_records if f.status == 'paid')

    return render_template(
        'student/my_fines.html',
        fine_records=fine_records,
        total_unpaid=round(total_unpaid, 2),
        total_paid=round(total_paid, 2)
    )
