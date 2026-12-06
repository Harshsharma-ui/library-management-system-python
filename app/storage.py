"""
Monthly Budget and Savings Advisor - File I/O Storage Engine
Handles persistent JSON File I/O, per-user workspace isolation, user account security,
sample dataset loading, and exception-safe CRUD operations.
"""

from datetime import datetime, timezone
import json
import os
from app.cloud_sync import (
    upstash_get_json,
    upstash_set_json,
    vercel_blob_get_latest_encrypted,
    vercel_blob_put_encrypted,
)
from app.dataframe import FinanceDataFrame
from app.models import (
    DEFAULT_CATEGORIES,
    IncomeRecord,
    ExpenseRecord,
    Category,
    UserAccount,
    parse_positive_amount,
    sanitize_text,
)


class WorkspaceStore:
    """Scoped storage view for a single user's or demo session's finance workspace."""

    def __init__(self, root_store, workspace_id):
        self.root_store = root_store
        self.workspace_id = workspace_id

    def load_data(self):
        return self.root_store.get_workspace_data(self.workspace_id)

    def save_data(self, ws_data):
        self.root_store.save_workspace_data(self.workspace_id, ws_data)

    def reset_to_sample_data(self):
        payload = self.root_store._load_sample_payload()
        payload['is_sample'] = True
        self.save_data(payload)
        return payload

    def clear_workspace(self):
        payload = self.root_store._empty_workspace_payload()
        self.save_data(payload)
        return payload

    def is_sample_mode(self):
        return bool(self.load_data().get('is_sample', False))

    def get_transactions_df(self):
        """Load workspace transactions into a FinanceDataFrame with month column."""
        data = self.load_data()
        rows = []
        for tx in data.get('transactions', []):
            row = dict(tx)
            row['month'] = str(row.get('date', ''))[:7]
            rows.append(row)
        cols = ['id', 'tx_type', 'title', 'amount', 'category', 'date', 'month', 'payment_mode', 'notes']
        return FinanceDataFrame(rows, columns=cols)

    def add_transaction(self, tx_type, title, amount, category, date_str, payment_mode='Cash', notes=''):
        """Validate via OOP Transaction classes and persist to JSON file."""
        data = self.load_data()
        existing_ids = [int(t.get('id', 0)) for t in data['transactions']]
        next_id = (max(existing_ids) + 1) if existing_ids else 1

        if tx_type == 'income':
            record = IncomeRecord(next_id, title, amount, category, date_str, payment_mode, notes)
        else:
            record = ExpenseRecord(next_id, title, amount, category, date_str, payment_mode, notes)

        data['transactions'].append(record.to_dict())
        self.save_data(data)
        return record

    def delete_transaction(self, tx_id):
        """Delete a transaction by ID; returns True if deleted."""
        data = self.load_data()
        original_len = len(data['transactions'])
        data['transactions'] = [t for t in data['transactions'] if int(t.get('id', -1)) != int(tx_id)]
        if len(data['transactions']) < original_len:
            self.save_data(data)
            return True
        return False

    def get_categories(self, cat_type=None):
        """Return list of category dictionaries, optionally filtered by 'income' or 'expense'."""
        data = self.load_data()
        cats = data.get('categories', [])
        if cat_type in ('income', 'expense'):
            return [c for c in cats if c.get('type') == cat_type]
        return list(cats)

    def add_category(self, name, cat_type, default_limit=0.0, icon='bi-tag'):
        """Create and persist a new category if name doesn't already exist."""
        cat_obj = Category(name, cat_type, default_limit, icon)
        data = self.load_data()
        for existing in data['categories']:
            if existing['name'].lower() == cat_obj.name.lower() and existing['type'] == cat_obj.type:
                raise ValueError(f"Category '{cat_obj.name}' already exists for {cat_obj.type}.")

        data['categories'].append(cat_obj.to_dict())
        self.save_data(data)
        return cat_obj

    def update_category_limit(self, name, default_limit):
        """Update the default monthly budget limit for an expense category."""
        data = self.load_data()
        try:
            clean_limit = max(0.0, round(float(default_limit), 2))
        except (TypeError, ValueError) as exc:
            raise ValueError('Budget limit must be a valid number.') from exc

        updated = False
        for c in data['categories']:
            if c['name'] == name and c['type'] == 'expense':
                c['default_limit'] = clean_limit
                updated = True
                break
        if not updated:
            raise ValueError('Expense category not found.')
        self.save_data(data)

    def delete_category(self, name, cat_type):
        """Delete a category only if no transactions currently reference it."""
        data = self.load_data()
        in_use = any(
            t.get('category') == name and t.get('tx_type') == cat_type
            for t in data['transactions']
        )
        if in_use:
            raise ValueError(f"Cannot delete '{name}' while transactions exist under this category.")

        before = len(data['categories'])
        data['categories'] = [
            c for c in data['categories']
            if not (c.get('name') == name and c.get('type') == cat_type)
        ]
        if len(data['categories']) == before:
            raise ValueError('Category not found.')
        self.save_data(data)

    def get_month_budget(self, month_key):
        """Return overall and per-category budget caps for YYYY-MM."""
        data = self.load_data()
        expense_cats = [c for c in data['categories'] if c.get('type') == 'expense']
        zero_cats_map = {c['name']: 0.0 for c in expense_cats}
        suggested_cats_map = {c['name']: float(c.get('default_limit', 0.0)) for c in expense_cats}

        month_entry = data.get('budgets', {}).get(month_key)
        if not month_entry:
            return {
                'overall_limit': 0.0,
                'categories': zero_cats_map,
                'suggested_categories': suggested_cats_map,
                'is_configured': False,
            }

        merged_cats = dict(zero_cats_map)
        for k, v in month_entry.get('categories', {}).items():
            merged_cats[k] = float(v)
        return {
            'overall_limit': float(month_entry.get('overall_limit', 0.0)),
            'categories': merged_cats,
            'suggested_categories': suggested_cats_map,
            'is_configured': True,
        }

    def set_month_budget(self, month_key, overall_limit, category_limits):
        """Save monthly overall and per-category budget thresholds."""
        data = self.load_data()
        clean_overall = parse_positive_amount(overall_limit)
        clean_cats = {}
        for cat_name, raw_lim in category_limits.items():
            try:
                val = round(float(raw_lim), 2)
                clean_cats[cat_name] = max(0.0, val)
            except (TypeError, ValueError):
                clean_cats[cat_name] = 0.0

        data.setdefault('budgets', {})[month_key] = {
            'overall_limit': clean_overall,
            'categories': clean_cats,
        }
        self.save_data(data)


class FinanceStore:
    """File I/O manager storing user accounts, isolated workspaces, and security audit logs."""

    CLOUD_KEY = 'budgetadvisor:root_v1'
    BLOB_ROOT_PREFIX = 'budgetadvisor/root_'

    def __init__(self, data_file_path, sample_file_path, upstash_url='', upstash_token='', blob_token='', sync_secret=''):
        self.data_file_path = data_file_path
        self.sample_file_path = sample_file_path
        self.upstash_url = (upstash_url or '').strip()
        self.upstash_token = (upstash_token or '').strip()
        self.blob_token = (blob_token or '').strip()
        self.sync_secret = (sync_secret or '').strip()
        self._ensure_initialized()

    def _empty_workspace_payload(self):
        """Construct clean empty workspace using immutable DEFAULT_CATEGORIES tuple."""
        categories = [
            {'name': name, 'type': ctype, 'default_limit': limit, 'icon': icon}
            for name, ctype, limit, icon in DEFAULT_CATEGORIES
        ]
        return {'categories': categories, 'budgets': {}, 'transactions': [], 'is_sample': False}

    def _default_root_payload(self):
        """Initial root JSON store with zero pre-loaded personal transactions."""
        return {
            'users': {},
            'workspaces': {},
            'security_logs': [],
            'login_stats': {'successful_logins': 0, 'failed_attempts': 0},
        }

    def _ensure_initialized(self):
        """Ensure the writable data file exists with clean schema."""
        parent_dir = os.path.dirname(self.data_file_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        if not os.path.exists(self.data_file_path):
            initial = None
            if self.upstash_url and self.upstash_token:
                initial = upstash_get_json(self.upstash_url, self.upstash_token, self.CLOUD_KEY)
            elif self.blob_token and self.sync_secret:
                initial = vercel_blob_get_latest_encrypted(self.blob_token, self.sync_secret, self.BLOB_ROOT_PREFIX)
            self.save_root_data(initial if isinstance(initial, dict) else self._default_root_payload())

    def load_root_data(self):
        """Read root JSON storage from disk (and optional cloud KV / Blob) with per-request cache."""
        try:
            from flask import g, has_request_context
            if has_request_context():
                cached = getattr(g, '_finance_root_cache', None)
                if isinstance(cached, dict) and cached.get('_store_id') == id(self):
                    return cached['data']
        except Exception:
            pass

        data = None
        if self.upstash_url and self.upstash_token:
            cloud_data = upstash_get_json(self.upstash_url, self.upstash_token, self.CLOUD_KEY)
            if isinstance(cloud_data, dict) and 'workspaces' in cloud_data:
                data = cloud_data
        elif self.blob_token and self.sync_secret:
            cloud_data = vercel_blob_get_latest_encrypted(self.blob_token, self.sync_secret, self.BLOB_ROOT_PREFIX)
            if isinstance(cloud_data, dict) and 'workspaces' in cloud_data:
                data = cloud_data

        try:
            if data is None:
                with open(self.data_file_path, 'r', encoding='utf-8') as fp:
                    data = json.load(fp)
            if not isinstance(data, dict):
                raise ValueError('Invalid data schema.')

            # Migrate legacy single-workspace schema gracefully if present
            if 'workspaces' not in data and 'transactions' in data:
                legacy_ws = {
                    'categories': data.get('categories', []),
                    'budgets': data.get('budgets', {}),
                    'transactions': data.get('transactions', []),
                    'is_sample': False,
                }
                data = self._default_root_payload()
                data['workspaces']['default'] = legacy_ws
                self.save_root_data(data)

            data.setdefault('users', {})
            data.setdefault('workspaces', {})
            data.setdefault('security_logs', [])
            data.setdefault('login_stats', {'successful_logins': 0, 'failed_attempts': 0})
            data['login_stats'].setdefault('successful_logins', 0)
            data['login_stats'].setdefault('failed_attempts', 0)
            try:
                from flask import g, has_request_context
                if has_request_context():
                    g._finance_root_cache = {'_store_id': id(self), 'data': data}
            except Exception:
                pass
            return data
        except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
            fallback = self._default_root_payload()
            self.save_root_data(fallback)
            return fallback

    def save_root_data(self, data):
        """Write updated root state cleanly to JSON storage (and optional cloud KV / Blob)."""
        try:
            from flask import g, has_request_context
            if has_request_context():
                g._finance_root_cache = {'_store_id': id(self), 'data': data}
        except Exception:
            pass
        parent_dir = os.path.dirname(self.data_file_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        try:
            with open(self.data_file_path, 'w', encoding='utf-8') as fp:
                json.dump(data, fp, indent=2)
        except OSError as exc:
            raise RuntimeError(f'Unable to write finance store: {exc}') from exc

        if self.upstash_url and self.upstash_token:
            upstash_set_json(self.upstash_url, self.upstash_token, self.CLOUD_KEY, data)
        if self.blob_token and self.sync_secret:
            vercel_blob_put_encrypted(self.blob_token, self.sync_secret, self.BLOB_ROOT_PREFIX, data)

    def _load_sample_payload(self):
        """Load bundled sample dataset via File I/O."""
        try:
            with open(self.sample_file_path, 'r', encoding='utf-8') as fp:
                sample = json.load(fp)
            if isinstance(sample, dict) and 'transactions' in sample:
                sample.setdefault('is_sample', True)
                return sample
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass
        payload = self._empty_workspace_payload()
        payload['is_sample'] = True
        return payload

    def get_sample_preview(self):
        """Return read-only sample dataset for previewing without modifying any user workspace."""
        return self._load_sample_payload()

    def for_workspace(self, workspace_id='default'):
        """Return a WorkspaceStore scoped to the requested workspace_id."""
        return WorkspaceStore(self, workspace_id)

    def get_workspace_data(self, workspace_id):
        """Fetch or initialize a workspace dictionary."""
        root = self.load_root_data()
        ws = root['workspaces'].get(workspace_id)
        if not isinstance(ws, dict):
            ws = self._empty_workspace_payload()
            root['workspaces'][workspace_id] = ws
            self.save_root_data(root)
        ws.setdefault('categories', self._empty_workspace_payload()['categories'])
        ws.setdefault('budgets', {})
        ws.setdefault('transactions', [])
        ws.setdefault('is_sample', False)
        return ws

    def save_workspace_data(self, workspace_id, ws_data):
        """Persist updated workspace data into root JSON storage."""
        root = self.load_root_data()
        root['workspaces'][workspace_id] = ws_data
        self.save_root_data(root)

    def ensure_demo_workspace(self, workspace_id='demo'):
        """Ensure a demo workspace exists and is populated with sample data if not yet created."""
        root = self.load_root_data()
        if workspace_id not in root['workspaces']:
            payload = self._load_sample_payload()
            payload['is_sample'] = True
            root['workspaces'][workspace_id] = payload
            self.save_root_data(root)
        return self.for_workspace(workspace_id)

    # --- User Account & Security Audit Methods ---

    def get_user(self, identifier):
        """Lookup UserAccount by username or email (case-insensitive)."""
        ident = str(identifier or '').strip().lower()
        if not ident:
            return None
        root = self.load_root_data()
        for uname, udata in root.get('users', {}).items():
            if uname.lower() == ident or str(udata.get('email', '')).lower() == ident:
                return UserAccount.from_dict(udata)
        return None

    def register_user(self, username, full_name, email, password, ip='127.0.0.1'):
        """Create a new user account with salted password hash and an empty personal workspace."""
        user = UserAccount(username=username, full_name=full_name, email=email)
        user.set_password(password)

        root = self.load_root_data()
        users = root.setdefault('users', {})
        if user.username in users:
            raise ValueError('That username is already taken. Please choose another.')
        if any(str(u.get('email', '')).lower() == user.email for u in users.values()):
            raise ValueError('An account with that email address already exists.')

        users[user.username] = user.to_dict()
        ws_id = f'user:{user.username}'
        root['workspaces'][ws_id] = self._empty_workspace_payload()
        self._append_security_log(root, 'SIGNUP_SUCCESS', user.username, 'New user account created.', ip)
        self.save_root_data(root)
        return user

    def update_user_account(self, user, event_action=None, details='', ip='127.0.0.1', login_success=None):
        """Persist updated UserAccount fields (e.g. failed_attempts, lockout, password) & optional audit log."""
        root = self.load_root_data()
        root.setdefault('users', {})[user.username] = user.to_dict()
        if login_success is True:
            root['login_stats']['successful_logins'] += 1
        elif login_success is False:
            root['login_stats']['failed_attempts'] += 1
        if event_action:
            self._append_security_log(root, event_action, user.username, details, ip)
        self.save_root_data(root)

    def record_auth_event(self, action, username='Anonymous', details='', ip='127.0.0.1', login_success=None):
        """Record an authentication or security event in the audit log."""
        root = self.load_root_data()
        if login_success is True:
            root['login_stats']['successful_logins'] += 1
        elif login_success is False:
            root['login_stats']['failed_attempts'] += 1
        self._append_security_log(root, action, username, details, ip)
        self.save_root_data(root)

    def _append_security_log(self, root, action, username, details, ip):
        logs = root.setdefault('security_logs', [])
        logs.insert(0, {
            'timestamp': datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC'),
            'action': sanitize_text(action, 50),
            'username': sanitize_text(username or 'System', 40),
            'details': sanitize_text(details, 180),
            'ip': sanitize_text(ip or '127.0.0.1', 45),
        })
        root['security_logs'] = logs[:80]

    def get_security_telemetry(self):
        """Return metrics and recent audit events for Security Center."""
        root = self.load_root_data()
        users = root.get('users', {})
        locked_count = 0
        for udata in users.values():
            try:
                if UserAccount.from_dict(udata).is_locked():
                    locked_count += 1
            except ValueError:
                continue
        stats = root.get('login_stats', {})
        logs = root.get('security_logs', [])
        return {
            'total_users': len(users),
            'total_logs': len(logs),
            'successful_logins': int(stats.get('successful_logins', 0)),
            'failed_attempts': int(stats.get('failed_attempts', 0)),
            'locked_accounts': locked_count,
            'recent_events': logs[:8],
        }

    # --- User Activity, App Liking & Interconnected Admin Telemetry ---

    def record_user_activity(self, username, action, detail=''):
        """Record an activity entry on an individual user's account."""
        if not username or username == 'demo':
            return
        user = self.get_user(username)
        if not user:
            return
        user.record_activity(action, detail)
        self.update_user_account(user)

    def increment_ai_advisor_uses(self, username, detail='Viewed AI Spending Advisor'):
        """Increment AI advisor usage counter and log activity."""
        if not username or username == 'demo':
            return
        user = self.get_user(username)
        if not user:
            return
        user.ai_advisor_uses += 1
        user.record_activity('AI_ADVISOR', detail)
        self.update_user_account(user)

    def set_user_feedback(self, username, rating, liked_features=None, feedback_note=''):
        """Save user's 1-5 star app rating and feedback for Admin visibility."""
        if not username or username == 'demo':
            raise ValueError('Sign in with a personal account to submit feedback.')
        user = self.get_user(username)
        if not user:
            raise ValueError('User account not found.')
        try:
            clean_rating = int(rating)
        except (TypeError, ValueError) as exc:
            raise ValueError('Rating must be between 1 and 5.') from exc
        if clean_rating < 1 or clean_rating > 5:
            raise ValueError('Rating must be between 1 and 5.')

        user.app_rating = clean_rating
        user.liked_features = [sanitize_text(f, 50) for f in (liked_features or []) if str(f).strip()][:8]
        user.feedback_note = sanitize_text(feedback_note, 240)
        user.rated_at = datetime.now(timezone.utc).isoformat()
        user.record_activity('APP_RATING', f'Rated app {clean_rating}/5 stars')
        self.update_user_account(user)
        return user

    def build_logged_in_users_telemetry(self, advisor_cls):
        """Return sanitized telemetry ONLY for currently logged-in registered users."""
        root = self.load_root_data()
        users = root.get('users', {})
        logged_in_users = []

        for uname, udata in users.items():
            try:
                user = UserAccount.from_dict(udata)
            except ValueError:
                continue

            # Strict requirement: ONLY expose currently logged-in users to the Admin App
            if not user.is_session_currently_active():
                continue

            ws_id = f'user:{user.username}'
            ws_store = self.for_workspace(ws_id)
            advisor = advisor_cls(ws_store)
            active_month = advisor.get_active_month()
            summary = advisor.build_month_summary(active_month)
            ai_plan = advisor.build_ai_spending_plan(active_month)

            df = ws_store.get_transactions_df()
            total_income_all = df.where(tx_type='income').sum('amount')
            total_expenses_all = df.where(tx_type='expense').sum('amount')
            total_savings_all = round(max(0.0, total_income_all - total_expenses_all), 2)

            # Liking score blends explicit 1-5 rating with engagement when unrated
            if user.app_rating > 0:
                app_liked_pct = round((user.app_rating / 5.0) * 100, 1)
            else:
                engagement = min(100.0, 40.0 + len(df) * 5.0 + user.ai_advisor_uses * 10.0)
                app_liked_pct = round(engagement, 1) if len(df) > 0 or user.ai_advisor_uses > 0 else 0.0

            logged_in_users.append({
                'username': user.username,
                'full_name': user.full_name,
                'email': user.email,
                'is_logged_in': True,
                'stay_logged_in': user.stay_logged_in,
                'last_login_at': user.last_login_at,
                'last_active_at': user.last_active_at,
                'session_expires_at': user.session_expires_at,
                'login_count': user.login_count,
                'active_month': active_month,
                'month_income': summary['total_income'],
                'month_expenses': summary['total_expenses'],
                'month_savings': summary['savings'],
                'month_balance': summary['balance'],
                'savings_rate': summary['savings_rate'],
                'total_savings_all_time': total_savings_all,
                'budget_limit': summary['overall_limit'],
                'budget_used_pct': summary['budget_used_pct'],
                'budget_status': summary['budget_status'],
                'transaction_count': len(df),
                'ai_health_status': ai_plan['health_status'],
                'ai_health_label': ai_plan['health_label'],
                'ai_recommended_monthly_spend': ai_plan['recommended_monthly_spend'],
                'ai_recommended_daily_spend': ai_plan['recommended_daily_spend'],
                'ai_needs_help': ai_plan['struggling_with_expenses'],
                'ai_advisor_uses': user.ai_advisor_uses,
                'app_rating': user.app_rating,
                'app_liked_pct': app_liked_pct,
                'liked_features': user.liked_features,
                'feedback_note': user.feedback_note,
                'rated_at': user.rated_at,
                'recent_activities': user.recent_activities[:12],
            })

        logged_in_users.sort(key=lambda u: str(u.get('last_active_at') or ''), reverse=True)
        return {
            'source_app': 'monthly-budget-advisor',
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'logged_in_count': len(logged_in_users),
            'users': logged_in_users,
        }

    # --- Cookie State Sync Helpers for Stateless Serverless Environments ---

    def export_users_snapshot(self):
        root = self.load_root_data()
        return root.get('users', {})

    def merge_users_snapshot(self, users_dict):
        if not isinstance(users_dict, dict) or not users_dict:
            return
        root = self.load_root_data()
        existing = root.setdefault('users', {})
        changed = False
        for uname, udata in users_dict.items():
            if isinstance(udata, dict) and existing.get(uname) != udata:
                existing[uname] = udata
                changed = True
        if changed:
            self.save_root_data(root)

    def export_workspace_snapshot(self, workspace_id):
        return self.get_workspace_data(workspace_id)

    def import_workspace_snapshot(self, workspace_id, ws_data):
        if not isinstance(ws_data, dict):
            return
        ws_data.setdefault('categories', self._empty_workspace_payload()['categories'])
        ws_data.setdefault('budgets', {})
        ws_data.setdefault('transactions', [])
        ws_data.setdefault('is_sample', False)
        self.save_workspace_data(workspace_id, ws_data)

    # --- Default-workspace convenience delegates ---

    def get_transactions_df(self):
        return self.for_workspace('default').get_transactions_df()

    def add_transaction(self, tx_type, title, amount, category, date_str, payment_mode='Cash', notes=''):
        return self.for_workspace('default').add_transaction(tx_type, title, amount, category, date_str, payment_mode, notes)

    def delete_transaction(self, tx_id):
        return self.for_workspace('default').delete_transaction(tx_id)

    def get_categories(self, cat_type=None):
        return self.for_workspace('default').get_categories(cat_type)

    def add_category(self, name, cat_type, default_limit=0.0, icon='bi-tag'):
        return self.for_workspace('default').add_category(name, cat_type, default_limit, icon)

    def update_category_limit(self, name, default_limit):
        return self.for_workspace('default').update_category_limit(name, default_limit)

    def delete_category(self, name, cat_type):
        return self.for_workspace('default').delete_category(name, cat_type)

    def get_month_budget(self, month_key):
        return self.for_workspace('default').get_month_budget(month_key)

    def set_month_budget(self, month_key, overall_limit, category_limits):
        return self.for_workspace('default').set_month_budget(month_key, overall_limit, category_limits)

    def reset_to_sample_data(self):
        return self.for_workspace('default').reset_to_sample_data()
