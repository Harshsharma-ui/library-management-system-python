"""
Monthly Budget and Savings Advisor - Automated Test Suite
Validates FinanceDataFrame, OOP models, UserAccount security, File I/O storage,
cookie state sync, SavingsAdvisor logic, Flask routes, CSV exports, and Vercel WSGI routing.
"""

import os
import pytest
from app import create_app
from app.dataframe import FinanceDataFrame
from app.models import IncomeRecord, ExpenseRecord, Category, UserAccount, PROJECT_TEAM


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated test client backed by a temporary JSON data file."""
    test_data_file = tmp_path / 'test_finance.json'
    monkeypatch.setenv('DATA_FILE_PATH', str(test_data_file))
    from config import TestingConfig
    TestingConfig.DATA_FILE_PATH = str(test_data_file)
    TestingConfig.USE_COOKIE_SYNC = False

    app = create_app('testing')
    with app.test_client() as c:
        yield c


def _signup_and_login(client, username='rohan_v', email='rohan@example.com', password='Password123'):
    return client.post('/signup', data={
        'full_name': 'Rohan Verma',
        'username': username,
        'email': email,
        'password': password,
        'confirm_password': password,
    }, follow_redirects=True)


def test_dataframe_operations_and_csv_safety():
    """Verify FinanceDataFrame filtering, groupby_sum, sorting, shape tuple, and CSV formula protection."""
    rows = [
        {'id': 1, 'category': 'Food', 'amount': 500.0},
        {'id': 2, 'category': 'Food', 'amount': 300.0},
        {'id': 3, 'category': 'Rent', 'amount': '=CMD()'},
    ]
    df = FinanceDataFrame(rows, columns=['id', 'category', 'amount'])
    assert df.shape == (3, 3)

    food_df = df.where(category='Food')
    assert len(food_df) == 2
    assert food_df.sum('amount') == 800.0

    grouped = df.groupby_sum('category', 'amount')
    assert grouped['Food'] == 800.0

    csv_text = df.to_csv()
    assert "'=CMD()" in csv_text


def test_oop_models_validation_and_team_roles():
    """Verify OOP inheritance, UserAccount hashing, exception handling, and Group 3 team roles."""
    team_map = {m['name']: m['role'] for m in PROJECT_TEAM}
    assert team_map['Vanshika Patidar'] == 'Budget Engine & Categories'
    assert team_map['Shubham Kaushal'] == 'Analytics & Reports'

    inc = IncomeRecord(1, 'Stipend', 25000, 'Salary & Stipend', '2026-12-01')
    assert inc.tx_type == 'income'
    assert inc.month_key == '2026-12'

    exp = ExpenseRecord(2, 'Books', 1200, 'Education & Books', '2026-12-03')
    assert exp.tx_type == 'expense'
    assert exp.to_tuple()[0] == 2

    with pytest.raises(ValueError):
        ExpenseRecord(3, 'Invalid', -50, 'Food & Dining', '2026-12-01')

    with pytest.raises(ValueError):
        ExpenseRecord(4, 'Bad Date', 100, 'Food & Dining', '03-12-2026')

    with pytest.raises(ValueError):
        Category('', 'expense', 1000)

    user = UserAccount('alex_k', 'Alex Kumar', 'alex@example.com')
    user.set_password('SecurePass9')
    assert user.check_password('SecurePass9')
    assert not user.check_password('WrongPass9')


def test_public_landing_auth_protection_and_security_center(client):
    """Verify public pages render, unauthenticated users are redirected from /dashboard, and lockout works."""
    for path in ['/', '/sample-data', '/login', '/signup', '/security', '/about']:
        res = client.get(path)
        assert res.status_code == 200, f'Failed GET {path}'

    # Direct dashboard access without login redirects to /login
    dash = client.get('/dashboard', follow_redirects=False)
    assert dash.status_code == 302
    assert '/login' in dash.headers['Location']

    # Sign up starts with a completely clean empty workspace (NOT 45,500 sample income)
    reg = _signup_and_login(client)
    assert reg.status_code == 200
    assert b'Fresh Workspace' in reg.data
    assert b'45,500' not in reg.data

    # Log out and verify brute-force lockout after 5 failed attempts
    client.post('/logout', follow_redirects=True)
    for _ in range(5):
        res_fail = client.post('/login', data={'username': 'rohan_v', 'password': 'WrongPassword1'}, follow_redirects=True)
    assert b'locked' in res_fail.data.lower()


def test_sample_demo_and_clear_workspace(client):
    """Verify Sample Demo launches isolated sample data and Clear Workspace resets cleanly."""
    res_demo = client.post('/demo-login', follow_redirects=True)
    assert res_demo.status_code == 200
    assert b'Sample Budget Dashboard' in res_demo.data
    assert b'45,500' in res_demo.data

    res_clear = client.post('/clear-workspace', follow_redirects=True)
    assert res_clear.status_code == 200
    assert b'Fresh Workspace' in res_clear.data


def test_exact_budget_update_and_dashboard_sync(client):
    """Verify exact values like 80000 and 85000 save cleanly and update Dashboard immediately."""
    _signup_and_login(client, username='budget_user', email='budget@example.com')

    # Add income and expense first
    client.post('/income', data={
        'title': 'Monthly Salary',
        'amount': '80000',
        'category': 'Salary & Stipend',
        'date': '2026-12-01',
    }, follow_redirects=True)

    client.post('/expense', data={
        'title': 'Apartment Rent',
        'amount': '20000',
        'category': 'Housing & Rent',
        'date': '2026-12-02',
    }, follow_redirects=True)

    # Set monthly budget to exact 85000 (not 85001)
    res_budget = client.post('/budget', data={
        'month': '2026-12',
        'overall_limit': '85000',
        'cat__Housing & Rent': '25000',
    }, follow_redirects=True)
    assert res_budget.status_code == 200
    assert b'Saved monthly budget limit for 2026-12' in res_budget.data
    assert b'value="85000"' in res_budget.data

    # Confirm Dashboard immediately reflects Budget cap 85,000 and 65,000 left
    dash = client.get('/dashboard?month=2026-12')
    assert dash.status_code == 200
    assert b'85,000' in dash.data
    assert b'65,000' in dash.data


def test_serverless_cookie_sync_across_ephemeral_tmp_reset(tmp_path, monkeypatch):
    """Simulate Vercel container hop by deleting JSON file between POST /budget and GET /dashboard."""
    test_data_file = tmp_path / 'vercel_tmp.json'
    monkeypatch.setenv('DATA_FILE_PATH', str(test_data_file))
    from config import TestingConfig
    TestingConfig.DATA_FILE_PATH = str(test_data_file)
    TestingConfig.USE_COOKIE_SYNC = True

    app = create_app('testing')
    with app.test_client() as c:
        _signup_and_login(c, username='cloud_user', email='cloud@example.com')
        c.post('/budget', data={'month': '2026-12', 'overall_limit': '85000'}, follow_redirects=True)

        # Simulate hitting a brand-new cold serverless container with empty /tmp
        if os.path.exists(test_data_file):
            os.remove(test_data_file)

        dash = c.get('/dashboard?month=2026-12')
        assert dash.status_code == 200
        assert b'85,000' in dash.data


def test_all_authenticated_screens_categories_and_csv_exports(client):
    """Verify all authenticated pages, categories CRUD, CSV exports, and Search API work."""
    client.post('/demo-login', follow_redirects=True)

    for path in ['/dashboard', '/income', '/expense', '/categories', '/budget', '/reports', '/about', '/security']:
        res = client.get(path)
        assert res.status_code == 200, f'Failed GET {path}'

    res_add_cat = client.post('/categories', data={
        'action': 'add',
        'name': 'Travel & Trips',
        'type': 'expense',
        'default_limit': '4000',
        'icon': 'bi-airplane',
    }, follow_redirects=True)
    assert res_add_cat.status_code == 200
    assert b'Travel &amp; Trips' in res_add_cat.data

    for csv_url in [
        '/export/transactions.csv',
        '/export/category-summary.csv?month=2026-12',
        '/export/monthly-comparison.csv',
    ]:
        res = client.get(csv_url)
        assert res.status_code == 200
        assert res.mimetype == 'text/csv'

    api_res = client.get('/api/search?q=Stipend')
    assert api_res.status_code == 200
    payload = api_res.get_json()
    assert len(payload['transactions']) >= 1


def test_vercel_wsgi_routing(client):
    """Verify VercelPathFixer routes rewritten paths (?__vercel_path=$1) accurately."""
    from io import BytesIO
    from api.index import VercelPathFixer

    handler = VercelPathFixer(client.application.wsgi_app)

    def invoke(qs):
        status_box = []

        def start_response(status, headers):
            status_box.append(status)

        env = {
            'REQUEST_METHOD': 'GET',
            'SCRIPT_NAME': '',
            'PATH_INFO': '/api/index',
            'QUERY_STRING': qs,
            'SERVER_NAME': 'budget.vercel.app',
            'SERVER_PORT': '443',
            'HTTP_HOST': 'budget.vercel.app',
            'HTTP_X_FORWARDED_PROTO': 'https',
            'wsgi.version': (1, 0),
            'wsgi.url_scheme': 'https',
            'wsgi.input': BytesIO(b''),
            'wsgi.errors': BytesIO(),
            'wsgi.multithread': False,
            'wsgi.multiprocess': False,
            'wsgi.run_once': False,
        }
        body = b''.join(handler(env, start_response)).decode('utf-8')
        return status_box[0], body

    for qs, marker in [
        ('__vercel_path=', 'Know Where Your Money Goes'),
        ('__vercel_path=sample-data', 'Sample Data Preview'),
        ('__vercel_path=login', 'Sign In to Your Budget'),
        ('__vercel_path=signup', 'Create Your Personal Account'),
        ('__vercel_path=security', 'System Security'),
        ('__vercel_path=about', 'Vanshika Patidar'),
    ]:
        status, body = invoke(qs)
        assert status == '200 OK'
        assert marker in body


def test_stay_logged_in_and_session_mode(client):
    """Verify Stay Logged In persists 30-day session vs standard browser session."""
    _signup_and_login(client, username='stay_user', email='stay@example.com')
    client.post('/logout', follow_redirects=True)

    # Login WITH stay_logged_in checked
    res_stay = client.post('/login', data={
        'username': 'stay_user',
        'password': 'Password123',
        'stay_logged_in': '1',
    }, follow_redirects=True)
    assert res_stay.status_code == 200
    assert b'Stay logged in is active for 30 days' in res_stay.data
    with client.session_transaction() as sess:
        assert sess.permanent is True
        assert sess.get('stay_logged_in') is True

    # Logout and login WITHOUT stay_logged_in
    client.post('/logout', follow_redirects=True)
    res_std = client.post('/login', data={
        'username': 'stay_user',
        'password': 'Password123',
    }, follow_redirects=True)
    assert res_std.status_code == 200
    with client.session_transaction() as sess:
        assert sess.permanent is False
        assert sess.get('stay_logged_in') is False


def test_ai_advisor_detects_struggle_recommends_spend_and_applies_budget(client):
    """Verify AI Advisor detects overspending, computes exact spend limits, answers Q&A, and applies caps."""
    _signup_and_login(client, username='ai_user', email='ai@example.com')

    # Add income 50000 and heavy expenses 48000 (96% spent -> struggling with expenses!)
    client.post('/income', data={
        'title': 'Salary',
        'amount': '50000',
        'category': 'Salary & Stipend',
        'date': '2026-12-01',
    }, follow_redirects=True)
    client.post('/expense', data={
        'title': 'Luxury Shopping',
        'amount': '30000',
        'category': 'Shopping & Essentials',
        'date': '2026-12-02',
    }, follow_redirects=True)
    client.post('/expense', data={
        'title': 'Dining Out',
        'amount': '18000',
        'category': 'Food & Dining',
        'date': '2026-12-03',
    }, follow_redirects=True)

    res_ai = client.get('/ai-advisor?month=2026-12')
    assert res_ai.status_code == 200
    # 80% of 50,000 = 40,000 recommended monthly spend, 10,000 target savings
    assert b'40,000' in res_ai.data
    assert b'10,000' in res_ai.data
    assert b'Overspending Alert' in res_ai.data or b'Needs Expense Control' in res_ai.data

    # Interactive Q&A endpoint
    ask_res = client.post('/api/ai-advisor/ask', json={
        'month': '2026-12',
        'question': 'Can I spend 5000 on shopping today?',
    })
    assert ask_res.status_code == 200
    ask_data = ask_res.get_json()
    assert 'not recommended' in ask_data['answer'].lower() or 'exceeds' in ask_data['answer'].lower()

    # Apply AI recommended limits directly to Monthly Budget
    apply_res = client.post('/ai-advisor/apply-budget', data={'month': '2026-12'}, follow_redirects=True)
    assert apply_res.status_code == 200
    assert b'AI Spending Limits applied for 2026-12' in apply_res.data

    budget_res = client.get('/budget?month=2026-12')
    assert b'value="40000"' in budget_res.data


def test_app_rating_and_logged_in_only_telemetry_api(client):
    """Verify internal telemetry API requires secret and returns ONLY currently logged-in users."""
    # Unauthorized without secret
    unauth = client.get('/api/internal/telemetry')
    assert unauth.status_code == 401

    # User 1 signs up, adds data, submits 5-star app rating, and stays logged in
    _signup_and_login(client, username='active_alice', email='alice@example.com')
    client.post('/income', data={
        'title': 'Salary',
        'amount': '60000',
        'category': 'Salary & Stipend',
        'date': '2026-12-01',
    }, follow_redirects=True)
    client.post('/expense', data={
        'title': 'Groceries',
        'amount': '12000',
        'category': 'Food & Dining',
        'date': '2026-12-02',
    }, follow_redirects=True)
    fb_res = client.post('/api/feedback', json={
        'rating': 5,
        'liked_features': ['AI Spending Advisor', 'Savings Reports'],
        'feedback_note': 'Super clean and helpful!',
    })
    assert fb_res.status_code == 200

    # User 2 signs up then logs out -> MUST NOT appear in logged-in telemetry
    with client.application.test_client() as client2:
        _signup_and_login(client2, username='loggedout_bob', email='bob@example.com')
        client2.post('/logout', follow_redirects=True)

    # Demo login -> MUST NOT appear in logged-in personal users telemetry
    with client.application.test_client() as demo_client:
        demo_client.post('/demo-login', follow_redirects=True)

    secret = client.application.config['SYNC_SHARED_SECRET']
    snap_res = client.get('/api/internal/telemetry', headers={'X-Sync-Secret': secret})
    assert snap_res.status_code == 200
    snap = snap_res.get_json()
    assert snap['logged_in_count'] == 1
    usernames = [u['username'] for u in snap['users']]
    assert usernames == ['active_alice']
    alice = snap['users'][0]
    assert alice['app_rating'] == 5
    assert alice['month_savings'] == 48000.0
    assert 'password_hash' not in alice


def test_encrypted_cloud_blob_roundtrip_and_tamper_protection():
    """Verify stdlib authenticated encryption protects telemetry stored in Vercel Blob."""
    from app.cloud_sync import encrypt_json_blob, decrypt_json_blob

    secret = 'bma-sync-9f4c2a7e8d1b5036'
    sample = {'users': [{'username': 'alice', 'month_savings': 12500}]}
    blob = encrypt_json_blob(secret, sample)
    assert b'alice' not in blob
    assert decrypt_json_blob(secret, blob) == sample
    assert decrypt_json_blob('wrong-secret', blob) is None
    assert decrypt_json_blob(secret, blob[:-2] + b'AA') is None
