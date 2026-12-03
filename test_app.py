"""
Granthify - Comprehensive Test Suite
Validates authentication, bcrypt hashing, brute-force lockout, RBAC, book circulation,
fine calculation, and SQL injection resilience.
"""

import pytest
from datetime import date, timedelta
from app import create_app, db
from app.models import User, Book, IssueRecord, Fine, ActivityLog, LoginAttempt, Bookmark, Waitlist


@pytest.fixture
def test_app():
    """Create and configure a clean testing app instance."""
    app_instance = create_app('testing')
    with app_instance.app_context():
        db.create_all()
        yield app_instance
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(test_app):
    """Testing client."""
    return test_app.test_client()


@pytest.fixture
def seed_test_users(test_app):
    """Seed test admin and test student accounts."""
    admin = User(
        username='test_admin',
        email='admin@test.com',
        full_name='Test Admin',
        role='admin',
        is_active=True
    )
    admin.set_password('AdminPass123!')

    student = User(
        username='test_student',
        email='student@test.com',
        full_name='Test Student',
        roll_number='23TEST01',
        role='student',
        is_active=True
    )
    student.set_password('StudentPass123!')

    db.session.add(admin)
    db.session.add(student)
    db.session.commit()
    return admin, student


# -------------------------------------------------------------
# 1. Authentication & Bcrypt Hashing Tests
# -------------------------------------------------------------

def test_password_hashing(test_app):
    """Verify that passwords are salted and hashed using bcrypt."""
    user = User(username='crypto_user', email='crypto@test.com', full_name='Crypto User', role='student')
    user.set_password('SecretP@ssword1')

    assert user.password_hash != 'SecretP@ssword1'
    assert user.password_hash.startswith('$2b$')  # Standard bcrypt prefix
    assert user.check_password('SecretP@ssword1') is True
    assert user.check_password('WrongPassword') is False


def test_account_lockout(test_app):
    """Verify that 5 failed attempts trigger an automatic temporary lockout."""
    user = User(username='brute_target', email='target@test.com', full_name='Target User', role='student')
    user.set_password('CorrectPass123!')
    db.session.add(user)
    db.session.commit()

    assert user.is_locked() is False
    assert user.failed_login_attempts == 0

    # Simulate 4 failed attempts
    for _ in range(4):
        user.record_failed_login(max_attempts=5, lockout_minutes=15)
        assert user.is_locked() is False

    # 5th failed attempt should trigger lockout
    user.record_failed_login(max_attempts=5, lockout_minutes=15)
    assert user.failed_login_attempts == 5
    assert user.is_locked() is True

    # Successful login or admin action resets lockout
    user.reset_failed_logins()
    assert user.failed_login_attempts == 0
    assert user.is_locked() is False


# -------------------------------------------------------------
# 2. Role-Based Access Control (RBAC) Tests
# -------------------------------------------------------------

def test_unauthenticated_access_blocked(client):
    """Unauthenticated users must not access protected admin or student routes."""
    res_admin = client.get('/admin/dashboard', follow_redirects=False)
    assert res_admin.status_code == 302  # Redirects to login

    res_student = client.get('/student/dashboard', follow_redirects=False)
    assert res_student.status_code == 302


def test_student_cannot_access_admin_portal(client, seed_test_users):
    """Students attempting to access /admin routes must receive 403 Forbidden."""
    # Log in as student
    client.post('/auth/login', data={'username': 'test_student', 'password': 'StudentPass123!'})

    # Attempt admin dashboard access
    res = client.get('/admin/dashboard')
    assert res.status_code == 403

    # Attempt book deletion
    res_delete = client.post('/admin/books/delete/1')
    assert res_delete.status_code == 403


def test_admin_cannot_access_student_portal(client, seed_test_users):
    """Administrators attempting student-specific actions receive 403 Forbidden."""
    client.post('/auth/login', data={'username': 'test_admin', 'password': 'AdminPass123!'})

    res = client.get('/student/dashboard')
    assert res.status_code == 403


def test_admin_can_access_admin_dashboard(client, seed_test_users):
    """Admin credentials allow authorized access to /admin/dashboard."""
    client.post('/auth/login', data={'username': 'test_admin', 'password': 'AdminPass123!'})
    res = client.get('/admin/dashboard')
    assert res.status_code == 200
    assert b'System Usage' in res.data


# -------------------------------------------------------------
# 3. Book Inventory & Circulation Workflow Tests
# -------------------------------------------------------------

def test_book_issue_and_return_lifecycle(client, seed_test_users):
    """Test full cycle: add book -> student requests -> admin approves -> return book."""
    admin, student = seed_test_users

    # Admin adds book
    book = Book(
        title='Network Security Basics',
        author='Alice Smith',
        isbn='978-0111222333',
        category='Cyber Security',
        total_copies=2,
        available_copies=2
    )
    db.session.add(book)
    db.session.commit()

    assert book.available_copies == 2

    # Student logs in and requests book
    client.post('/auth/login', data={'username': 'test_student', 'password': 'StudentPass123!'})
    req_res = client.post(f'/student/request-book/{book.id}', follow_redirects=True)
    assert req_res.status_code == 200

    issue_rec = IssueRecord.query.filter_by(user_id=student.id, book_id=book.id).first()
    assert issue_rec is not None
    assert issue_rec.status == 'pending'

    # Admin logs in and approves request
    client.get('/auth/logout')
    client.post('/auth/login', data={'username': 'test_admin', 'password': 'AdminPass123!'})
    approve_res = client.post(f'/admin/issue/{issue_rec.id}/approve', follow_redirects=True)
    assert approve_res.status_code == 200

    db.session.refresh(book)
    db.session.refresh(issue_rec)
    assert issue_rec.status == 'issued'
    assert book.available_copies == 1  # Available copies decremented

    # Admin processes return
    return_res = client.post(f'/admin/issue/{issue_rec.id}/return', follow_redirects=True)
    assert return_res.status_code == 200

    db.session.refresh(book)
    db.session.refresh(issue_rec)
    assert issue_rec.status == 'returned'
    assert book.available_copies == 2  # Restored to 2 copies


# -------------------------------------------------------------
# 4. Overdue Fine Calculation Test
# -------------------------------------------------------------

def test_overdue_fine_calculation(test_app, seed_test_users):
    """Verify accurate fine calculation when a book is returned past its due date."""
    admin, student = seed_test_users

    book = Book(
        title='Malware Analysis',
        author='Bob Jones',
        isbn='978-9998887776',
        category='Cyber Security',
        total_copies=1,
        available_copies=0
    )
    db.session.add(book)
    db.session.commit()

    # Loan issued 20 days ago, due 6 days ago (14 days borrow period)
    issue_date = date.today() - timedelta(days=20)
    due_date = date.today() - timedelta(days=6)

    loan = IssueRecord(
        user_id=student.id,
        book_id=book.id,
        issue_date=issue_date,
        due_date=due_date,
        status='issued'
    )
    db.session.add(loan)
    db.session.commit()

    assert loan.is_overdue is True
    assert loan.overdue_days == 6
    assert loan.calculate_potential_fine(rate_per_day=5.0) == 30.0


# -------------------------------------------------------------
# 5. SQL Injection Immunity Test
# -------------------------------------------------------------

def test_sql_injection_resilience(client, seed_test_users):
    """Verify that common SQL injection payloads in search are safely escaped by ORM."""
    payloads = [
        "' OR '1'='1",
        "'; DROP TABLE books; --",
        "admin'--",
        "' UNION SELECT id, username, password_hash, 1, 1, 1, 1, 1, 1, 1, 1 FROM users--"
    ]

    for payload in payloads:
        res = client.get(f'/catalog?keyword={payload}')
        assert res.status_code == 200
        # Database tables must remain intact
        assert Book.query.count() >= 0
        assert User.query.count() == 2


# -------------------------------------------------------------
# 6. Vercel Serverless Routing & Path Fixer Verification
# -------------------------------------------------------------

def test_vercel_routing_and_subpages(test_app):
    """Verify that VercelPathFixer accurately maps rewrite query parameters to subroutes."""
    from io import BytesIO
    from api.index import VercelPathFixer

    handler = VercelPathFixer(test_app.wsgi_app)

    def invoke(query_string):
        status_box = []
        def start_response(status, headers):
            status_box.append(status)
        env = {
            'REQUEST_METHOD': 'GET',
            'SCRIPT_NAME': '',
            'PATH_INFO': '/api/index',
            'QUERY_STRING': query_string,
            'SERVER_NAME': 'test.vercel.app',
            'SERVER_PORT': '443',
            'HTTP_HOST': 'test.vercel.app',
            'HTTP_X_FORWARDED_PROTO': 'https',
            'wsgi.version': (1, 0),
            'wsgi.url_scheme': 'https',
            'wsgi.input': BytesIO(b''),
            'wsgi.errors': BytesIO(),
            'wsgi.multithread': False,
            'wsgi.multiprocess': False,
            'wsgi.run_once': False
        }
        body = b''.join(handler(env, start_response)).decode('utf-8')
        return status_box[0], body

    # 1. Root route
    status, body = invoke('__vercel_path=')
    assert status == '200 OK'
    assert 'Granthify' in body

    # 2. Login route (must NOT return home or 404)
    status, body = invoke('__vercel_path=auth/login')
    assert status == '200 OK'
    assert 'Sign In' in body

    # 3. Register route (must NOT return home or 404)
    status, body = invoke('__vercel_path=auth/register')
    assert status == '200 OK'
    assert 'Student Registration' in body

    # 4. Catalog route
    status, body = invoke('__vercel_path=catalog')
    assert status == '200 OK'
    assert 'Book Catalog' in body


# -------------------------------------------------------------
# 7. Enhanced Features: Search API, Security Center, Renewals,
#    Bookmarks, Waitlist, Demo Sandbox & CSV Exports
# -------------------------------------------------------------

def test_security_center_and_api_search(client, seed_test_users):
    """Verify Security Center route and JSON Command Palette search API."""
    book = Book(
        title='Zero Trust Networks',
        author='Evan Gilman',
        isbn='978-1491962190',
        category='Cyber Security',
        total_copies=2,
        available_copies=2,
        shelf_location='SEC-Z1'
    )
    db.session.add(book)
    db.session.commit()

    sec_res = client.get('/security')
    assert sec_res.status_code == 200
    assert b'10-Layer Application Defense Matrix' in sec_res.data

    api_res = client.get('/api/search?q=Zero')
    assert api_res.status_code == 200
    data = api_res.get_json()
    assert len(data['books']) == 1
    assert data['books'][0]['title'] == 'Zero Trust Networks'


def test_student_bookmarks_waitlist_and_renewal(client, seed_test_users):
    """Verify bookmarks, out-of-stock waitlist, request cancel, and +7 day renewal."""
    admin, student = seed_test_users

    b_avail = Book(
        title='Clean Architecture',
        author='Robert C. Martin',
        isbn='978-0134494166',
        category='Software Engineering',
        total_copies=2,
        available_copies=2
    )
    b_out = Book(
        title='Out Of Stock Book',
        author='Author X',
        isbn='978-0000000001',
        category='General',
        total_copies=1,
        available_copies=0
    )
    db.session.add_all([b_avail, b_out])
    db.session.commit()

    client.post('/auth/login', data={'username': 'test_student', 'password': 'StudentPass123!'}, follow_redirects=True)

    # Bookmark toggle
    bm_res = client.post(f'/student/bookmark/{b_avail.id}', follow_redirects=True)
    assert bm_res.status_code == 200
    assert Bookmark.query.filter_by(user_id=student.id, book_id=b_avail.id).count() == 1

    # Waitlist join on out-of-stock book
    wl_res = client.post(f'/student/waitlist/{b_out.id}', follow_redirects=True)
    assert wl_res.status_code == 200
    assert Waitlist.query.filter_by(user_id=student.id, book_id=b_out.id).count() == 1

    # Request and cancel
    client.post(f'/student/request-book/{b_avail.id}', follow_redirects=True)
    req = IssueRecord.query.filter_by(user_id=student.id, book_id=b_avail.id, status='pending').first()
    assert req is not None
    client.post(f'/student/cancel-request/{req.id}', follow_redirects=True)
    assert db.session.get(IssueRecord, req.id) is None

    # Active loan renewal (+7 days, max 1)
    original_due = date.today() + timedelta(days=5)
    active_loan = IssueRecord(
        user_id=student.id,
        book_id=b_avail.id,
        issue_date=date.today() - timedelta(days=9),
        due_date=original_due,
        status='issued'
    )
    db.session.add(active_loan)
    db.session.commit()

    renew_res = client.post(f'/student/renew/{active_loan.id}', follow_redirects=True)
    assert renew_res.status_code == 200
    db.session.refresh(active_loan)
    assert active_loan.due_date == original_due + timedelta(days=7)
    assert active_loan.renewed_count == 1

    # Second renewal blocked
    client.post(f'/student/renew/{active_loan.id}', follow_redirects=True)
    db.session.refresh(active_loan)
    assert active_loan.renewed_count == 1


def test_admin_csv_exports(client, seed_test_users):
    """Verify CSV exports work for Admin and neutralize formula injection."""
    b_danger = Book(
        title='=CMD() Evil Title',
        author='Tester',
        isbn='978-1111111111',
        category='General',
        total_copies=1,
        available_copies=1
    )
    db.session.add(b_danger)
    db.session.commit()

    client.post('/auth/login', data={'username': 'test_admin', 'password': 'AdminPass123!'}, follow_redirects=True)
    res_books = client.get('/admin/export/books')
    assert res_books.status_code == 200
    assert res_books.mimetype == 'text/csv'
    assert b"'=CMD() Evil Title" in res_books.data

    res_logs = client.get('/admin/export/logs')
    assert res_logs.status_code == 200
    res_fines = client.get('/admin/export/fines')
    assert res_fines.status_code == 200
    res_fines_page = client.get('/admin/fines')
    assert res_fines_page.status_code == 200


def test_demo_login_workflow(client, test_app):
    """Verify student demo login works while admin demo login is disabled."""
    res_student = client.post('/auth/demo-login/student', follow_redirects=True)
    assert res_student.status_code == 200
    assert b'Account Usage' in res_student.data

    client.get('/auth/logout', follow_redirects=True)

    # Admin demo must be disabled and must not authenticate
    res_admin = client.post('/auth/demo-login/admin', follow_redirects=True)
    assert res_admin.status_code == 200
    assert b'Demo access is available exclusively for the Student portal' in res_admin.data
    assert client.get('/admin/dashboard').status_code == 302


def test_registration_without_roll_number_requires_phone(client, test_app):
    """Verify student registration does not require roll number, requires phone, and assigns member_code."""
    # Missing phone should fail validation and stay on register page
    res_missing_phone = client.post('/auth/register', data={
        'username': 'no_phone_user',
        'full_name': 'No Phone',
        'email': 'nophone@example.edu',
        'phone': '',
        'password': 'ValidPass123!',
        'confirm_password': 'ValidPass123!'
    })
    assert res_missing_phone.status_code == 200
    assert User.query.filter_by(username='no_phone_user').first() is None

    # Valid registration with phone and no roll number should succeed
    res_ok = client.post('/auth/register', data={
        'username': 'jordan_lee',
        'full_name': 'Jordan Lee',
        'email': 'jordan@example.edu',
        'phone': '+1 5550192834',
        'password': 'ValidPass123!',
        'confirm_password': 'ValidPass123!'
    }, follow_redirects=True)
    assert res_ok.status_code == 200
    user = User.query.filter_by(username='jordan_lee').first()
    assert user is not None
    assert user.roll_number is None
    assert user.phone == '+1 5550192834'
    assert user.member_code.startswith('MEM-')


def test_book_preview_api_with_toc_and_excerpt(client, test_app):
    """Verify book preview JSON API returns Table of Contents, Chapter 1 sample, and Open Library URL."""
    book = Book(
        title='Computer Networking: A Top-Down Approach (8th Edition)',
        author='James F. Kurose, Keith W. Ross',
        isbn='978-0136681557',
        category='Networking',
        total_copies=5,
        available_copies=5,
        shelf_location='NET-R1-S1',
        table_of_contents='Chapter 1: Computer Networks and the Internet',
        sample_excerpt='Page 1 Intro\n---PAGE---\nPage 2 Core'
    )
    db.session.add(book)
    db.session.commit()

    res = client.get(f'/api/book/{book.id}/preview')
    assert res.status_code == 200
    payload = res.get_json()
    assert 'Chapter 1: Computer Networks and the Internet' in payload['toc']
    assert '---PAGE---' in payload['excerpt']
    assert payload['openlibrary_url'].endswith('9780136681557')


def test_admin_profile_and_multi_admin_creation(client, seed_test_users):
    """Verify admin can update their own profile, provision new admin accounts, and enforce RBAC."""
    admin, student = seed_test_users

    # Student must be blocked (403)
    client.post('/auth/login', data={'username': 'test_student', 'password': 'StudentPass123!'})
    assert client.get('/admin/profile').status_code == 403
    assert client.get('/admin/admins').status_code == 403
    client.get('/auth/logout')

    # Admin logs in
    client.post('/auth/login', data={'username': 'test_admin', 'password': 'AdminPass123!'})

    # Update own profile
    prof_res = client.post('/admin/profile', data={
        'full_name': 'Chief Librarian',
        'email': 'chief@test.com',
        'phone': '+1 5550101010'
    }, follow_redirects=True)
    assert prof_res.status_code == 200
    db.session.refresh(admin)
    assert admin.full_name == 'Chief Librarian'
    assert admin.email == 'chief@test.com'

    # Create a second administrator account
    create_res = client.post('/admin/admins', data={
        'username': 'cs_librarian',
        'full_name': 'CS Department Librarian',
        'email': 'cs_lib@test.com',
        'phone': '+1 5550202020',
        'password': 'DeptAdminPass123!',
        'confirm_password': 'DeptAdminPass123!'
    }, follow_redirects=True)
    assert create_res.status_code == 200
    new_admin = User.query.filter_by(username='cs_librarian').first()
    assert new_admin is not None
    assert new_admin.role == 'admin'
    assert new_admin.is_active is True

    # Self-deactivation guard
    self_toggle = client.post(f'/admin/admins/{admin.id}/toggle-status', follow_redirects=True)
    assert self_toggle.status_code == 200
    db.session.refresh(admin)
    assert admin.is_active is True

    # New admin can log in and access admin dashboard
    client.get('/auth/logout')
    login_new = client.post('/auth/login', data={'username': 'cs_librarian', 'password': 'DeptAdminPass123!'}, follow_redirects=True)
    assert login_new.status_code == 200
    assert b'System Usage' in login_new.data




