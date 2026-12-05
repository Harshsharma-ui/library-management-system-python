"""
Monthly Budget and Savings Advisor - OOP Domain Models
Demonstrates OOP inheritance, immutable tuples, dictionaries, and input validation.
"""

from datetime import datetime, timedelta, timezone
import re
from werkzeug.security import generate_password_hash, check_password_hash

# Immutable tuple of default categories: (name, tx_type, default_limit, icon_class)
DEFAULT_CATEGORIES = (
    ('Salary & Stipend', 'income', 0.0, 'bi-cash-stack'),
    ('Freelance & Projects', 'income', 0.0, 'bi-laptop'),
    ('Scholarship & Allowance', 'income', 0.0, 'bi-award'),
    ('Other Income', 'income', 0.0, 'bi-plus-circle'),
    ('Housing & Rent', 'expense', 12000.0, 'bi-house-door'),
    ('Food & Dining', 'expense', 6500.0, 'bi-cup-hot'),
    ('Transport & Fuel', 'expense', 3000.0, 'bi-bus-front'),
    ('Utilities & Internet', 'expense', 2500.0, 'bi-lightning-charge'),
    ('Education & Books', 'expense', 3500.0, 'bi-book'),
    ('Entertainment & Subscriptions', 'expense', 2000.0, 'bi-film'),
    ('Healthcare & Fitness', 'expense', 2000.0, 'bi-heart-pulse'),
    ('Shopping & Essentials', 'expense', 3000.0, 'bi-bag'),
)

# Group 3 project metadata
PROJECT_TEAM = (
    {'enrollment': '0827CY251076', 'name': 'Vanshika Patidar', 'role': 'Budget Engine & Categories'},
    {'enrollment': 'Lateral', 'name': 'Harsh Sharma', 'role': 'Full-Stack Architecture & UI'},
    {'enrollment': '0827CY251068', 'name': 'Shubham Kaushal', 'role': 'Analytics & Reports'},
    {'enrollment': '0827CY251074', 'name': 'Suyash Rathore', 'role': 'File I/O & Testing'},
)


def sanitize_text(text, max_len=240):
    """Strip unsafe HTML/script tags and trim whitespace for XSS defense."""
    cleaned = re.sub(r'<[^>]*?>', '', str(text or '')).strip()
    return cleaned[:max_len]


def validate_username(username):
    """Validate username format (3-30 alphanumeric, underscore, dot, hyphen)."""
    clean = str(username or '').strip().lower()
    if not re.fullmatch(r'[a-z0-9_.-]{3,30}', clean):
        raise ValueError('Username must be 3–30 characters using letters, numbers, "_", ".", or "-".')
    return clean


def validate_email(email):
    """Validate basic email address structure."""
    clean = str(email or '').strip().lower()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', clean) or len(clean) > 120:
        raise ValueError('Please enter a valid email address.')
    return clean


def validate_password_strength(password):
    """Enforce password complexity: 8+ chars, uppercase, lowercase, and digit."""
    pwd = str(password or '')
    if len(pwd) < 8:
        raise ValueError('Password must be at least 8 characters long.')
    if not any(c.isupper() for c in pwd):
        raise ValueError('Password must include at least 1 uppercase letter.')
    if not any(c.islower() for c in pwd):
        raise ValueError('Password must include at least 1 lowercase letter.')
    if not any(c.isdigit() for c in pwd):
        raise ValueError('Password must include at least 1 numeric digit.')
    return pwd


def parse_positive_amount(raw_value):
    """Validate and convert user input into a positive float amount."""
    try:
        amount = round(float(raw_value), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError('Amount must be a valid numeric value.') from exc

    if amount <= 0:
        raise ValueError('Amount must be greater than zero.')
    if amount > 100_000_000:
        raise ValueError('Amount exceeds maximum allowed limit.')
    return amount


def validate_iso_date(date_str):
    """Validate YYYY-MM-DD formatted dates with exception handling."""
    try:
        parsed = datetime.strptime(str(date_str).strip(), '%Y-%m-%d')
        return parsed.strftime('%Y-%m-%d')
    except (ValueError, TypeError) as exc:
        raise ValueError('Date must follow YYYY-MM-DD format.') from exc


class Transaction:
    """Base OOP model representing a personal income or expense entry."""

    def __init__(self, tx_id, tx_type, title, amount, category, date_str, payment_mode='Cash', notes=''):
        if tx_type not in ('income', 'expense'):
            raise ValueError("Transaction type must be 'income' or 'expense'.")
        clean_title = str(title or '').strip()
        if not clean_title:
            raise ValueError('Title / description cannot be empty.')

        self.id = int(tx_id)
        self.tx_type = tx_type
        self.title = clean_title[:120]
        self.amount = parse_positive_amount(amount)
        self.category = str(category or 'Uncategorized').strip()[:80]
        self.date = validate_iso_date(date_str)
        self.payment_mode = str(payment_mode or 'Cash').strip()[:40]
        self.notes = str(notes or '').strip()[:240]

    @property
    def month_key(self):
        """Return YYYY-MM month slice for monthly grouping."""
        return self.date[:7]

    def to_dict(self):
        """Serialize object into a JSON-compatible dictionary."""
        return {
            'id': self.id,
            'tx_type': self.tx_type,
            'title': self.title,
            'amount': self.amount,
            'category': self.category,
            'date': self.date,
            'payment_mode': self.payment_mode,
            'notes': self.notes,
        }

    def to_tuple(self):
        """Return immutable tuple representation."""
        return (self.id, self.tx_type, self.title, self.amount, self.category, self.date)


class IncomeRecord(Transaction):
    """Specialized Transaction subclass representing money earned."""

    def __init__(self, tx_id, title, amount, category, date_str, payment_mode='Direct Credit (Sample)', notes=''):
        super().__init__(tx_id, 'income', title, amount, category, date_str, payment_mode, notes)


class ExpenseRecord(Transaction):
    """Specialized Transaction subclass representing money spent."""

    def __init__(self, tx_id, title, amount, category, date_str, payment_mode='UPI (Sample)', notes=''):
        super().__init__(tx_id, 'expense', title, amount, category, date_str, payment_mode, notes)


class Category:
    """OOP model representing an income or expense category."""

    def __init__(self, name, cat_type, default_limit=0.0, icon='bi-tag'):
        clean_name = str(name or '').strip()
        if not clean_name:
            raise ValueError('Category name cannot be empty.')
        if cat_type not in ('income', 'expense'):
            raise ValueError("Category type must be 'income' or 'expense'.")

        try:
            limit_val = max(0.0, round(float(default_limit or 0.0), 2))
        except (TypeError, ValueError) as exc:
            raise ValueError('Default budget limit must be a non-negative number.') from exc

        self.name = sanitize_text(clean_name, 80)
        self.type = cat_type
        self.default_limit = limit_val
        self.icon = str(icon or 'bi-tag').strip()[:50]

    def to_dict(self):
        return {
            'name': self.name,
            'type': self.type,
            'default_limit': self.default_limit,
            'icon': self.icon,
        }


class UserAccount:
    """OOP model representing an individual BudgetAdvisor user with salted password hashing & lockout."""

    def __init__(
        self,
        username,
        full_name,
        email,
        password_hash='',
        created_at=None,
        failed_attempts=0,
        locked_until=None,
    ):
        self.username = validate_username(username)
        clean_full = sanitize_text(full_name, 100)
        if not clean_full:
            raise ValueError('Full name cannot be empty.')
        self.full_name = clean_full
        self.email = validate_email(email)
        self.password_hash = password_hash
        self.created_at = created_at or datetime.now(timezone.utc).isoformat()
        self.failed_attempts = int(failed_attempts or 0)
        self.locked_until = locked_until

    def set_password(self, raw_password):
        """Validate strength and store salted password hash."""
        validate_password_strength(raw_password)
        self.password_hash = generate_password_hash(raw_password, method='pbkdf2:sha256:600000')

    def check_password(self, raw_password):
        """Verify candidate password against stored hash."""
        if not self.password_hash or not raw_password:
            return False
        return check_password_hash(self.password_hash, raw_password)

    def is_locked(self):
        """Return True if account is currently in brute-force lockout window."""
        if not self.locked_until:
            return False
        try:
            lock_dt = datetime.fromisoformat(self.locked_until)
            if lock_dt.tzinfo is None:
                lock_dt = lock_dt.replace(tzinfo=timezone.utc)
            return datetime.now(timezone.utc) < lock_dt
        except ValueError:
            return False

    def remaining_lockout_minutes(self):
        """Return whole minutes remaining on active lockout."""
        if not self.is_locked():
            return 0
        lock_dt = datetime.fromisoformat(self.locked_until)
        if lock_dt.tzinfo is None:
            lock_dt = lock_dt.replace(tzinfo=timezone.utc)
        secs = (lock_dt - datetime.now(timezone.utc)).total_seconds()
        return max(1, int(secs // 60) + 1)

    def record_failed_login(self, max_attempts=5, lockout_minutes=15):
        """Increment failed login counter and enforce temporary lockout if threshold reached."""
        self.failed_attempts += 1
        if self.failed_attempts >= max_attempts:
            self.locked_until = (datetime.now(timezone.utc) + timedelta(minutes=lockout_minutes)).isoformat()

    def reset_failed_logins(self):
        """Clear lockout counters after successful authentication."""
        self.failed_attempts = 0
        self.locked_until = None

    def to_dict(self):
        return {
            'username': self.username,
            'full_name': self.full_name,
            'email': self.email,
            'password_hash': self.password_hash,
            'created_at': self.created_at,
            'failed_attempts': self.failed_attempts,
            'locked_until': self.locked_until,
        }

    @classmethod
    def from_dict(cls, payload):
        return cls(
            username=payload.get('username', ''),
            full_name=payload.get('full_name', ''),
            email=payload.get('email', ''),
            password_hash=payload.get('password_hash', ''),
            created_at=payload.get('created_at'),
            failed_attempts=payload.get('failed_attempts', 0),
            locked_until=payload.get('locked_until'),
        )
