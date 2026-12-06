"""
Monthly Budget and Savings Advisor - Routes Blueprint
Provides Default Landing Page, Authentication (Login, Sign Up, Demo, Logout),
Security Center, Sample Data Guide, Dashboard, Income/Expense Tracking,
Categories, Monthly Budget, Reports, CSV Exports, and Command Search API.
"""

import os
from datetime import date, datetime, timezone
from functools import wraps
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    Response,
    current_app,
    jsonify,
    session,
    g,
)
from app.advisor import SavingsAdvisor
from app.cloud_sync import push_telemetry_to_admin, vercel_blob_put_encrypted, verify_sync_secret_header
from app.dataframe import FinanceDataFrame
from app.models import PROJECT_TEAM, sanitize_text

finance_bp = Blueprint('finance', __name__)


def _trigger_admin_sync(logged_out_usernames=None):
    """Push sanitized logged-in user telemetry to the separate Admin App / Blob if configured."""
    admin_url = current_app.config.get('ADMIN_SYNC_URL', '')
    secret = current_app.config.get('SYNC_SHARED_SECRET', '')
    blob_token = current_app.config.get('BLOB_READ_WRITE_TOKEN', '')
    if not secret or (not admin_url and not blob_token):
        return
    try:
        payload = current_app.finance_store.build_logged_in_users_telemetry(SavingsAdvisor)
        if logged_out_usernames:
            payload['logged_out_usernames'] = list(logged_out_usernames)
        if blob_token:
            vercel_blob_put_encrypted(blob_token, secret, 'budgetadvisor/telemetry_', payload)
        if admin_url:
            use_async = not bool(os.getenv('VERCEL'))
            push_telemetry_to_admin(admin_url, secret, payload, async_mode=use_async)
    except Exception:
        pass


def _track_user_activity(action, detail=''):
    """Record user activity for personal accounts and trigger admin sync."""
    if session.get('auth_mode') == 'user' and session.get('user_id'):
        try:
            current_app.finance_store.record_user_activity(session['user_id'], action, detail)
            g.sync_accounts = True
            _trigger_admin_sync(logged_out_usernames=[user.username])
        except Exception:
            pass


def _client_ip():
    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        return forwarded.split(',')[0].strip()[:45]
    return (request.remote_addr or '127.0.0.1')[:45]


def _is_authenticated():
    if not (session.get('auth_mode') in ('user', 'demo') and bool(session.get('workspace_id'))):
        return False
    exp_str = session.get('session_expires_at')
    if exp_str:
        try:
            exp = datetime.fromisoformat(exp_str)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= exp:
                session.clear()
                return False
        except ValueError:
            pass
    return True


def login_required(view_func):
    """Protect personal workspace routes from unauthenticated direct access."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not _is_authenticated():
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Authentication required'}), 401
            flash('Please sign in, create an account, or launch the Sample Demo to continue.', 'info')
            next_url = request.full_path.rstrip('?')
            return redirect(url_for('finance.login', next=next_url))
        return view_func(*args, **kwargs)
    return wrapped


def _get_engine():
    """Return active scoped (WorkspaceStore, SavingsAdvisor) pair."""
    root_store = current_app.finance_store
    ws_id = session.get('workspace_id') or 'default'
    ws_store = root_store.for_workspace(ws_id)
    return ws_store, SavingsAdvisor(ws_store)


# --- Public Landing, Auth & Security Routes ---

@finance_bp.route('/')
def home():
    """Default landing page for visitors; redirects authenticated users to Dashboard."""
    if _is_authenticated():
        return redirect(url_for('finance.dashboard'))
    telemetry = current_app.finance_store.get_security_telemetry()
    return render_template('landing.html', telemetry=telemetry)


@finance_bp.route('/sample-data')
def sample_data_guide():
    """Beginner-friendly walkthrough & structured Sample Data preview page."""
    root_store = current_app.finance_store
    sample_payload = root_store.get_sample_preview()
    sample_txs = sample_payload.get('transactions', [])
    sample_budgets = sample_payload.get('budgets', {})

    # Show latest month sample summary cleanly
    dec_income = sum(t['amount'] for t in sample_txs if t.get('tx_type') == 'income' and str(t.get('date', '')).startswith('2026-12'))
    dec_expense = sum(t['amount'] for t in sample_txs if t.get('tx_type') == 'expense' and str(t.get('date', '')).startswith('2026-12'))
    dec_cap = sample_budgets.get('2026-12', {}).get('overall_limit', 0)

    return render_template(
        'sample_data.html',
        sample_transactions=list(reversed(sample_txs))[:14],
        total_sample_count=len(sample_txs),
        dec_income=dec_income,
        dec_expense=dec_expense,
        dec_cap=dec_cap,
    )


@finance_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Individual user login with salted hash verification, Stay Logged In, and brute-force lockout."""
    if session.get('auth_mode') == 'user' and session.get('workspace_id') and _is_authenticated():
        return redirect(url_for('finance.dashboard'))

    if request.method == 'POST':
        identifier = sanitize_text(request.form.get('username', ''), 120)
        password = request.form.get('password', '')
        stay_logged_in = bool(request.form.get('stay_logged_in') or request.form.get('remember_me'))
        ip = _client_ip()

        root_store = current_app.finance_store
        max_attempts = current_app.config.get('MAX_LOGIN_ATTEMPTS', 5)
        lockout_minutes = current_app.config.get('LOCKOUT_DURATION_MINUTES', 15)
        short_hours = current_app.config.get('SHORT_SESSION_HOURS', 4)

        user = root_store.get_user(identifier)
        if not identifier or not password:
            flash('Please enter both your username/email and password.', 'danger')
            return render_template('login.html', identifier=identifier)

        if user:
            if user.is_locked():
                mins = user.remaining_lockout_minutes()
                root_store.record_auth_event(
                    'LOGIN_BLOCKED_LOCKOUT',
                    user.username,
                    f'Account locked for {mins} more minute(s).',
                    ip=ip,
                    login_success=False,
                )
                g.sync_accounts = True
                flash(
                    f'Too many failed attempts. Your account is temporarily locked for {mins} minute(s).',
                    'danger',
                )
                return render_template('login.html', identifier=identifier)

            if user.check_password(password):
                user.reset_failed_logins()
                user.mark_logged_in(stay_logged_in=stay_logged_in, short_hours=short_hours)
                root_store.update_user_account(
                    user,
                    event_action='LOGIN_SUCCESS',
                    details='Signed in (Stay logged in: 30d).' if stay_logged_in else 'Signed in successfully.',
                    ip=ip,
                    login_success=True,
                )
                session.clear()
                session.permanent = stay_logged_in
                session['auth_mode'] = 'user'
                session['user_id'] = user.username
                session['user_name'] = user.full_name
                session['workspace_id'] = f'user:{user.username}'
                session['stay_logged_in'] = stay_logged_in
                session['session_expires_at'] = user.session_expires_at
                g.sync_accounts = True
                g.sync_workspace = True
                _trigger_admin_sync()

                msg = f'Welcome back, {user.full_name}!'
                if stay_logged_in:
                    msg += ' Stay logged in is active for 30 days.'
                flash(msg, 'success')
                next_page = request.args.get('next', '').strip()
                if next_page.startswith('/') and not next_page.startswith('//'):
                    return redirect(next_page)
                return redirect(url_for('finance.dashboard'))

            user.record_failed_login(max_attempts=max_attempts, lockout_minutes=lockout_minutes)
            if user.is_locked():
                root_store.update_user_account(
                    user,
                    event_action='ACCOUNT_LOCKED',
                    details=f'Locked after {max_attempts} failed attempts.',
                    ip=ip,
                    login_success=False,
                )
                flash(
                    f'Account locked for {lockout_minutes} minutes after {max_attempts} failed attempts.',
                    'danger',
                )
            else:
                remaining = max(0, max_attempts - user.failed_attempts)
                root_store.update_user_account(
                    user,
                    event_action='LOGIN_FAILED',
                    details=f'Invalid password ({remaining} attempt(s) left).',
                    ip=ip,
                    login_success=False,
                )
                flash(f'Incorrect password. {remaining} attempt(s) remaining before temporary lockout.', 'danger')
            g.sync_accounts = True
            return render_template('login.html', identifier=identifier)

        root_store.record_auth_event(
            'LOGIN_UNKNOWN_USER',
            identifier or 'Unknown',
            'Login attempted for unrecognized username/email.',
            ip=ip,
            login_success=False,
        )
        flash('Invalid username/email or password.', 'danger')
        return render_template('login.html', identifier=identifier)

    return render_template('login.html', identifier='')


@finance_bp.route('/signup', methods=['GET', 'POST'])
@finance_bp.route('/register', methods=['GET', 'POST'])
def signup():
    """New individual registration starting with a clean, empty personal budget workspace."""
    if session.get('auth_mode') == 'user' and session.get('workspace_id') and _is_authenticated():
        return redirect(url_for('finance.dashboard'))

    form_data = {}
    if request.method == 'POST':
        full_name = request.form.get('full_name', '')
        username = request.form.get('username', '')
        email = request.form.get('email', '')
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        stay_logged_in = bool(request.form.get('stay_logged_in'))
        form_data = {'full_name': full_name, 'username': username, 'email': email}

        if password != confirm_password:
            flash('Passwords do not match. Please type the same password twice.', 'danger')
            return render_template('signup.html', form_data=form_data)

        try:
            root_store = current_app.finance_store
            user = root_store.register_user(
                username=username,
                full_name=full_name,
                email=email,
                password=password,
                ip=_client_ip(),
            )
            short_hours = current_app.config.get('SHORT_SESSION_HOURS', 4)
            user.mark_logged_in(stay_logged_in=stay_logged_in, short_hours=short_hours)
            root_store.update_user_account(user)

            session.clear()
            session.permanent = stay_logged_in
            session['auth_mode'] = 'user'
            session['user_id'] = user.username
            session['user_name'] = user.full_name
            session['workspace_id'] = f'user:{user.username}'
            session['stay_logged_in'] = stay_logged_in
            session['session_expires_at'] = user.session_expires_at
            g.sync_accounts = True
            g.sync_workspace = True
            _trigger_admin_sync()

            flash(
                f'Account created for {user.full_name}! Your personal budget starts clean — add your income or load Sample Data anytime.',
                'success',
            )
            return redirect(url_for('finance.dashboard'))
        except ValueError as err:
            flash(str(err), 'danger')

    return render_template('signup.html', form_data=form_data)


@finance_bp.route('/demo-login', methods=['POST'])
def demo_login():
    """Launch an isolated Sample Data Demo session to explore how the tracker works."""
    root_store = current_app.finance_store
    root_store.ensure_demo_workspace('demo')
    root_store.record_auth_event(
        'DEMO_LAUNCHED',
        'Sample Demo',
        'Started interactive sample data tour.',
        ip=_client_ip(),
    )
    session.clear()
    session.permanent = True
    session['auth_mode'] = 'demo'
    session['user_id'] = 'demo'
    session['user_name'] = 'Sample Demo'
    session['workspace_id'] = 'demo'
    g.sync_workspace = True

    flash('Sample Data Demo active! Feel free to explore charts, add entries, or adjust budgets.', 'info')
    return redirect(url_for('finance.dashboard'))


@finance_bp.route('/logout', methods=['POST'])
def logout():
    """Clear current user or demo session safely and mark user signed out."""
    username = session.get('user_id')
    auth_mode = session.get('auth_mode')
    root_store = current_app.finance_store
    if auth_mode == 'user' and username:
        user = root_store.get_user(username)
        if user:
            user.mark_logged_out()
            root_store.update_user_account(
                user,
                event_action='LOGOUT',
                details='Session signed out.',
                ip=_client_ip(),
            )
            g.sync_accounts = True
            _trigger_admin_sync(logged_out_usernames=[user.username])
        else:
            root_store.record_auth_event('LOGOUT', username, 'Session signed out.', ip=_client_ip())
    elif username:
        root_store.record_auth_event(
            'LOGOUT',
            username,
            'Session signed out.',
            ip=_client_ip(),
        )
    session.clear()
    flash('You have been signed out safely.', 'info')
    return redirect(url_for('finance.home'))


@finance_bp.route('/security')
def security_center():
    """System Security Center showcasing password policy, lockout metrics, and defenses."""
    telemetry = current_app.finance_store.get_security_telemetry()
    return render_template('security.html', telemetry=telemetry)


# --- Protected Personal Finance Workspace Routes ---

@finance_bp.route('/dashboard')
@login_required
def dashboard():
    """Main personal finance overview with plain-language KPIs, AI Advisor indicator, charts, warnings, and tips."""
    store, advisor = _get_engine()
    months = advisor.get_available_months()
    active_month = advisor.get_active_month(request.args.get('month'))

    summary = advisor.build_month_summary(active_month)
    category_breakdown = advisor.build_category_breakdown(active_month)
    warnings = advisor.generate_budget_warnings(active_month)
    advice_list = advisor.generate_savings_advice(active_month)
    ai_plan = advisor.build_ai_spending_plan(active_month)
    comparison_df = advisor.build_monthly_comparison()

    tx_df = store.get_transactions_df()
    month_tx = tx_df.where(month=active_month).sort_values('date', ascending=False).head(10).to_records()

    chart_cats = [c for c in category_breakdown if c['spent'] > 0]
    comparison_rows = comparison_df.to_records()
    is_empty_workspace = len(tx_df) == 0 and not summary['budget_configured']

    user_feedback = {'app_rating': 0, 'liked_features': [], 'feedback_note': ''}
    if session.get('auth_mode') == 'user' and session.get('user_id'):
        u = current_app.finance_store.get_user(session['user_id'])
        if u:
            user_feedback = {
                'app_rating': u.app_rating,
                'liked_features': u.liked_features,
                'feedback_note': u.feedback_note,
            }

    return render_template(
        'dashboard.html',
        months=months,
        active_month=active_month,
        summary=summary,
        category_breakdown=category_breakdown,
        chart_cats=chart_cats,
        warnings=warnings,
        advice_list=advice_list,
        ai_plan=ai_plan,
        comparison_rows=comparison_rows,
        recent_transactions=month_tx,
        is_empty_workspace=is_empty_workspace,
        user_feedback=user_feedback,
    )


@finance_bp.route('/ai-advisor')
@login_required
def ai_advisor_page():
    """Dedicated AI Spending Advisor diagnosing expense struggles & showing exact spend limits."""
    store, advisor = _get_engine()
    months = advisor.get_available_months()
    active_month = advisor.get_active_month(request.args.get('month'))

    summary = advisor.build_month_summary(active_month)
    ai_plan = advisor.build_ai_spending_plan(active_month)

    if session.get('auth_mode') == 'user' and session.get('user_id'):
        current_app.finance_store.increment_ai_advisor_uses(
            session['user_id'],
            f'Opened AI Spending Advisor ({active_month})',
        )
        g.sync_accounts = True
        _trigger_admin_sync()

    return render_template(
        'ai_advisor.html',
        months=months,
        active_month=active_month,
        summary=summary,
        ai_plan=ai_plan,
    )


@finance_bp.route('/ai-advisor/apply-budget', methods=['POST'])
@login_required
def apply_ai_budget():
    """Apply the AI Advisor's recommended monthly and per-category caps directly."""
    store, advisor = _get_engine()
    active_month = advisor.get_active_month(request.form.get('month'))
    ai_plan = advisor.build_ai_spending_plan(active_month)

    overall = ai_plan['recommended_monthly_spend']
    if overall <= 0:
        flash('Add your monthly income first so the AI Advisor can calculate a safe monthly spending cap.', 'warning')
        return redirect(url_for('finance.ai_advisor_page', month=active_month))

    store.set_month_budget(active_month, overall, ai_plan['ai_category_caps'])
    g.sync_workspace = True
    _track_user_activity('AI_BUDGET_APPLIED', f'Applied AI cap ₹{overall:,.0f} for {active_month}')
    flash(
        f"AI Spending Limits applied for {active_month}! Monthly cap set to ₹{overall:,.0f} (saving ₹{ai_plan['target_savings']:,.0f}).",
        'success',
    )
    return redirect(url_for('finance.ai_advisor_page', month=active_month))


@finance_bp.route('/api/ai-advisor/ask', methods=['POST'])
@login_required
def api_ai_advisor_ask():
    """Interactive AI Spending Advisor Q&A API."""
    _, advisor = _get_engine()
    payload = request.get_json(silent=True) or {}
    month_key = advisor.get_active_month(payload.get('month'))
    question = sanitize_text(payload.get('question', ''), 240)
    gemini_key = current_app.config.get('GEMINI_API_KEY', '')

    result = advisor.answer_advisor_question(month_key, question, gemini_api_key=gemini_key)
    if session.get('auth_mode') == 'user' and session.get('user_id') and question:
        current_app.finance_store.increment_ai_advisor_uses(
            session['user_id'],
            f'Asked AI Advisor: {question[:70]}',
        )
        g.sync_accounts = True
        _trigger_admin_sync()
    return jsonify(result)


@finance_bp.route('/feedback', methods=['POST'])
@login_required
def submit_feedback():
    """Submit user satisfaction rating & feedback on how much they like BudgetAdvisor."""
    if session.get('auth_mode') != 'user' or not session.get('user_id'):
        flash('Create a free personal account to save your rating.', 'info')
        return redirect(url_for('finance.dashboard'))

    rating = request.form.get('rating', 0)
    liked_features = request.form.getlist('liked_features')
    feedback_note = request.form.get('feedback_note', '')
    try:
        current_app.finance_store.set_user_feedback(
            session['user_id'],
            rating=rating,
            liked_features=liked_features,
            feedback_note=feedback_note,
        )
        g.sync_accounts = True
        _trigger_admin_sync()
        flash('Thanks for rating BudgetAdvisor! Your feedback helps improve your advisor.', 'success')
    except ValueError as err:
        flash(str(err), 'danger')
    return redirect(request.referrer or url_for('finance.dashboard'))


@finance_bp.route('/api/feedback', methods=['POST'])
@login_required
def api_submit_feedback():
    """JSON endpoint for saving app liking rating & feedback."""
    if session.get('auth_mode') != 'user' or not session.get('user_id'):
        return jsonify({'error': 'Personal account required'}), 403
    payload = request.get_json(silent=True) or {}
    try:
        user = current_app.finance_store.set_user_feedback(
            session['user_id'],
            rating=payload.get('rating', 0),
            liked_features=payload.get('liked_features', []),
            feedback_note=payload.get('feedback_note', ''),
        )
        g.sync_accounts = True
        _trigger_admin_sync()
        return jsonify({'ok': True, 'app_rating': user.app_rating})
    except ValueError as err:
        return jsonify({'error': str(err)}), 400


@finance_bp.route('/income', methods=['GET', 'POST'])
@login_required
def add_income():
    """Add Income screen and recorded income ledger."""
    store, advisor = _get_engine()

    if request.method == 'POST':
        try:
            record = store.add_transaction(
                tx_type='income',
                title=request.form.get('title', ''),
                amount=request.form.get('amount', ''),
                category=request.form.get('category', 'Other Income'),
                date_str=request.form.get('date', date.today().strftime('%Y-%m-%d')),
                payment_mode=request.form.get('payment_mode', 'Bank Transfer / UPI'),
                notes=request.form.get('notes', ''),
            )
            g.sync_workspace = True
            _track_user_activity('INCOME_ADDED', f"{record.title} (+₹{record.amount:,.0f})")
            flash(f"Recorded income '{record.title}' (₹{record.amount:,.2f}).", 'success')
            return redirect(url_for('finance.add_income', month=record.month_key))
        except ValueError as err:
            flash(str(err), 'danger')

    months = advisor.get_available_months()
    active_month = request.args.get('month', '').strip()
    income_categories = store.get_categories('income')

    tx_df = store.get_transactions_df().where(tx_type='income').sort_values('date', ascending=False)
    if active_month:
        tx_df = tx_df.where(month=active_month)
    income_rows = tx_df.to_records()
    total_shown = tx_df.sum('amount')

    return render_template(
        'income.html',
        categories=income_categories,
        income_rows=income_rows,
        total_shown=total_shown,
        months=months,
        active_month=active_month,
        today_str=date.today().strftime('%Y-%m-%d'),
    )


@finance_bp.route('/expense', methods=['GET', 'POST'])
@login_required
def add_expense():
    """Add Expense screen with budget-impact preview and expense ledger."""
    store, advisor = _get_engine()

    if request.method == 'POST':
        try:
            record = store.add_transaction(
                tx_type='expense',
                title=request.form.get('title', ''),
                amount=request.form.get('amount', ''),
                category=request.form.get('category', 'Shopping & Essentials'),
                date_str=request.form.get('date', date.today().strftime('%Y-%m-%d')),
                payment_mode=request.form.get('payment_mode', 'UPI'),
                notes=request.form.get('notes', ''),
            )
            g.sync_workspace = True
            _track_user_activity('EXPENSE_ADDED', f"{record.title} (-₹{record.amount:,.0f})")
            breakdown = advisor.build_category_breakdown(record.month_key)
            cat_row = next((c for c in breakdown if c['category'] == record.category), None)
            if cat_row and cat_row['status'] == 'exceeded':
                flash(
                    f"Expense saved (₹{record.amount:,.2f}), but '{record.category}' is now over budget "
                    f"(₹{cat_row['spent']:,.0f} / ₹{cat_row['budget']:,.0f})!",
                    'warning',
                )
            else:
                flash(f"Recorded expense '{record.title}' (₹{record.amount:,.2f}).", 'success')
            return redirect(url_for('finance.add_expense', month=record.month_key))
        except ValueError as err:
            flash(str(err), 'danger')

    months = advisor.get_available_months()
    active_month = request.args.get('month', '').strip()
    expense_categories = store.get_categories('expense')

    tx_df = store.get_transactions_df().where(tx_type='expense').sort_values('date', ascending=False)
    if active_month:
        tx_df = tx_df.where(month=active_month)
    expense_rows = tx_df.to_records()
    total_shown = tx_df.sum('amount')

    return render_template(
        'expense.html',
        categories=expense_categories,
        expense_rows=expense_rows,
        total_shown=total_shown,
        months=months,
        active_month=active_month,
        today_str=date.today().strftime('%Y-%m-%d'),
    )


@finance_bp.route('/transaction/delete/<int:tx_id>', methods=['POST'])
@login_required
def delete_transaction(tx_id):
    """Delete an income or expense transaction."""
    store, _ = _get_engine()
    if store.delete_transaction(tx_id):
        g.sync_workspace = True
        flash('Transaction removed successfully.', 'info')
    else:
        flash('Transaction not found.', 'warning')

    next_page = request.form.get('next') or request.referrer or url_for('finance.dashboard')
    if not (next_page.startswith('/') or next_page.startswith(request.host_url)):
        next_page = url_for('finance.dashboard')
    return redirect(next_page)


@finance_bp.route('/categories', methods=['GET', 'POST'])
@login_required
def manage_categories():
    """Manage Income & Expense categories and default monthly limits."""
    store, advisor = _get_engine()

    if request.method == 'POST':
        action = request.form.get('action', 'add')
        try:
            if action == 'add':
                name = request.form.get('name', '')
                cat_type = request.form.get('type', 'expense')
                limit = request.form.get('default_limit', 0)
                icon = request.form.get('icon', 'bi-tag')
                store.add_category(name, cat_type, limit, icon)
                flash(f"Added new {cat_type} category '{name}'.", 'success')
            elif action == 'update_limit':
                name = request.form.get('name', '')
                limit = request.form.get('default_limit', 0)
                store.update_category_limit(name, limit)
                flash(f"Updated default budget cap for '{name}'.", 'success')
            elif action == 'delete':
                name = request.form.get('name', '')
                cat_type = request.form.get('type', 'expense')
                store.delete_category(name, cat_type)
                flash(f"Deleted category '{name}'.", 'info')
            g.sync_workspace = True
        except ValueError as err:
            flash(str(err), 'danger')
        return redirect(url_for('finance.manage_categories'))

    active_month = advisor.get_active_month(request.args.get('month'))
    df = store.get_transactions_df()
    month_spent = df.where(month=active_month, tx_type='expense').groupby_sum('category', 'amount')
    month_earned = df.where(month=active_month, tx_type='income').groupby_sum('category', 'amount')

    expense_cats = store.get_categories('expense')
    income_cats = store.get_categories('income')

    return render_template(
        'categories.html',
        expense_cats=expense_cats,
        income_cats=income_cats,
        month_spent=month_spent,
        month_earned=month_earned,
        active_month=active_month,
    )


@finance_bp.route('/budget', methods=['GET', 'POST'])
@login_required
def monthly_budget():
    """Set overall monthly budget and per-category monthly limits."""
    store, advisor = _get_engine()
    months = advisor.get_available_months()
    selected_month = request.values.get('month', '').strip() or months[-1]
    if selected_month not in months:
        months.append(selected_month)
        months.sort()

    expense_cats = store.get_categories('expense')

    if request.method == 'POST':
        try:
            overall_limit = request.form.get('overall_limit', 0)
            cat_limits = {}
            for c in expense_cats:
                field_key = f"cat__{c['name']}"
                cat_limits[c['name']] = request.form.get(field_key, 0)
            store.set_month_budget(selected_month, overall_limit, cat_limits)
            g.sync_workspace = True
            _track_user_activity('BUDGET_SAVED', f"Set {selected_month} cap ₹{float(overall_limit or 0):,.0f}")
            flash(f"Saved monthly budget limit for {selected_month}.", 'success')
            return redirect(url_for('finance.monthly_budget', month=selected_month))
        except ValueError as err:
            flash(str(err), 'danger')

    budget_cfg = store.get_month_budget(selected_month)
    summary = advisor.build_month_summary(selected_month)
    breakdown = advisor.build_category_breakdown(selected_month)
    warnings = advisor.generate_budget_warnings(selected_month)

    return render_template(
        'budget.html',
        months=months,
        selected_month=selected_month,
        budget_cfg=budget_cfg,
        summary=summary,
        breakdown=breakdown,
        warnings=warnings,
    )


@finance_bp.route('/reports')
@login_required
def reports():
    """Comprehensive Reports view with DataFrame comparisons, charts, and CSV exports."""
    store, advisor = _get_engine()
    months = advisor.get_available_months()
    active_month = advisor.get_active_month(request.args.get('month'))

    summary = advisor.build_month_summary(active_month)
    category_breakdown = advisor.build_category_breakdown(active_month)
    warnings = advisor.generate_budget_warnings(active_month)
    advice_list = advisor.generate_savings_advice(active_month)
    comparison_df = advisor.build_monthly_comparison()

    return render_template(
        'reports.html',
        months=months,
        active_month=active_month,
        summary=summary,
        category_breakdown=category_breakdown,
        warnings=warnings,
        advice_list=advice_list,
        comparison_rows=comparison_df.to_records(),
    )


@finance_bp.route('/export/transactions.csv')
@login_required
def export_transactions_csv():
    """Export all workspace transactions via FinanceDataFrame.to_csv()."""
    store, _ = _get_engine()
    df = store.get_transactions_df().sort_values('date', ascending=False)
    return Response(
        df.to_csv(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=budget_advisor_transactions.csv'},
    )


@finance_bp.route('/export/category-summary.csv')
@login_required
def export_category_csv():
    """Export category-wise spending vs. budget CSV for the selected month."""
    _, advisor = _get_engine()
    active_month = advisor.get_active_month(request.args.get('month'))
    rows = advisor.build_category_breakdown(active_month)
    df = FinanceDataFrame(
        rows,
        columns=['category', 'spent', 'budget', 'remaining', 'pct', 'status'],
    )
    return Response(
        df.to_csv(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename=category_summary_{active_month}.csv'},
    )


@finance_bp.route('/export/monthly-comparison.csv')
@login_required
def export_monthly_csv():
    """Export month-over-month Income, Expense, and Savings CSV."""
    _, advisor = _get_engine()
    df = advisor.build_monthly_comparison()
    return Response(
        df.to_csv(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=monthly_comparison.csv'},
    )


@finance_bp.route('/reset-sample', methods=['POST'])
@login_required
def reset_sample():
    """Load bundled multi-month sample dataset into current workspace."""
    store, _ = _get_engine()
    store.reset_to_sample_data()
    g.sync_workspace = True
    _track_user_activity('SAMPLE_LOADED', 'Loaded multi-month sample data')
    flash('Sample multi-month personal finance dataset loaded into your current view.', 'info')
    return redirect(url_for('finance.dashboard'))


@finance_bp.route('/clear-workspace', methods=['POST'])
@login_required
def clear_workspace():
    """Clear current workspace back to a clean empty state (₹0)."""
    store, _ = _get_engine()
    store.clear_workspace()
    g.sync_workspace = True
    _track_user_activity('WORKSPACE_CLEARED', 'Reset workspace to empty state')
    flash('Workspace cleared! You now have a clean slate to enter your own numbers.', 'success')
    return redirect(url_for('finance.dashboard'))


@finance_bp.route('/about')
def about():
    """Group 3 team credits, Python OOP/DataFrame concepts, and privacy commitment."""
    if _is_authenticated():
        store, _ = _get_engine()
        df = store.get_transactions_df()
    else:
        df = FinanceDataFrame([], columns=['id', 'tx_type', 'title', 'amount', 'category', 'date', 'month', 'payment_mode', 'notes'])
    return render_template(
        'about.html',
        team=PROJECT_TEAM,
        df_shape=df.shape,
        df_columns=df.columns,
    )


@finance_bp.route('/api/search')
@login_required
def api_search():
    """Quick search API for Command Palette across recorded transactions."""
    store, _ = _get_engine()
    q = request.args.get('q', '').strip().lower()
    df = store.get_transactions_df().sort_values('date', ascending=False)
    if q:
        df = df.filter(
            lambda r: q in str(r.get('title', '')).lower()
            or q in str(r.get('category', '')).lower()
            or q in str(r.get('date', '')).lower()
        )
    return jsonify({'transactions': df.head(8).to_records()})


@finance_bp.route('/api/internal/telemetry')
def api_internal_telemetry():
    """
    Secret-authenticated endpoint consumed ONLY by the separate Monthly Advisor Admin App.
    Exposes sanitized metrics exclusively for currently logged-in registered users.
    """
    provided = request.headers.get('X-Sync-Secret', '')
    if not provided:
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            provided = auth_header[7:].strip()

    expected = current_app.config.get('SYNC_SHARED_SECRET', '')
    if not verify_sync_secret_header(expected, provided):
        return jsonify({'error': 'Unauthorized sync request'}), 401

    snapshot = current_app.finance_store.build_logged_in_users_telemetry(SavingsAdvisor)
    return jsonify(snapshot)
