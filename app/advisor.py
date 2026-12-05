"""
Monthly Budget and Savings Advisor - Analytics & Recommendation Engine
Uses FinanceDataFrame, conditional statements, dictionaries, lists, tuples, and
exception-safe numeric calculations to compute insights, budget alerts, and savings advice.
"""

from datetime import date
from app.dataframe import FinanceDataFrame


class SavingsAdvisor:
    """Computes monthly budgets, category breakdowns, warnings, and savings tips."""

    def __init__(self, store):
        self.store = store

    def get_available_months(self):
        """Return sorted list of YYYY-MM strings present in transactions or budgets."""
        data = self.store.load_data()
        months = set(data.get('budgets', {}).keys())
        for tx in data.get('transactions', []):
            d = str(tx.get('date', ''))
            if len(d) >= 7:
                months.add(d[:7])
        if not months:
            months.add(date.today().strftime('%Y-%m'))
        return sorted(months)

    def get_active_month(self, requested_month=None):
        """Resolve requested month or fall back to latest recorded month."""
        months = self.get_available_months()
        if requested_month and len(requested_month) == 7:
            return requested_month
        return months[-1]

    def build_month_summary(self, month_key):
        """Compute total income, expenses, balance, savings rate, and budget status."""
        df = self.store.get_transactions_df()
        month_df = df.where(month=month_key)

        income_df = month_df.where(tx_type='income')
        expense_df = month_df.where(tx_type='expense')

        total_income = income_df.sum('amount')
        total_expenses = expense_df.sum('amount')
        balance = round(total_income - total_expenses, 2)
        savings = max(0.0, balance)

        try:
            savings_rate = round((balance / total_income) * 100, 1) if total_income > 0 else 0.0
        except ZeroDivisionError:
            savings_rate = 0.0

        budget = self.store.get_month_budget(month_key)
        overall_limit = budget['overall_limit']
        budget_configured = budget.get('is_configured', overall_limit > 0)

        try:
            budget_used_pct = round((total_expenses / overall_limit) * 100, 1) if overall_limit > 0 else 0.0
        except ZeroDivisionError:
            budget_used_pct = 0.0

        if not budget_configured or overall_limit <= 0:
            budget_status = 'unset'
        elif budget_used_pct >= 100:
            budget_status = 'exceeded'
        elif budget_used_pct >= 75:
            budget_status = 'warning'
        else:
            budget_status = 'healthy'

        return {
            'month': month_key,
            'total_income': total_income,
            'total_expenses': total_expenses,
            'balance': balance,
            'savings': savings,
            'savings_rate': savings_rate,
            'overall_limit': overall_limit,
            'budget_configured': budget_configured,
            'budget_remaining': round(overall_limit - total_expenses, 2) if budget_configured else 0.0,
            'budget_used_pct': budget_used_pct,
            'budget_status': budget_status,
            'income_count': len(income_df),
            'expense_count': len(expense_df),
        }

    def build_category_breakdown(self, month_key):
        """Return list of category spending vs. budget dictionaries for a month."""
        df = self.store.get_transactions_df()
        month_expenses = df.where(month=month_key, tx_type='expense')
        spent_by_cat = month_expenses.groupby_sum('category', 'amount')

        expense_categories = self.store.get_categories('expense')
        budget = self.store.get_month_budget(month_key)
        budget_cats = budget['categories']

        all_cat_names = [c['name'] for c in expense_categories]
        for spent_cat in spent_by_cat:
            if spent_cat not in all_cat_names:
                all_cat_names.append(spent_cat)

        icon_map = {c['name']: c.get('icon', 'bi-tag') for c in expense_categories}
        breakdown = []

        for name in all_cat_names:
            spent = round(spent_by_cat.get(name, 0.0), 2)
            limit = round(float(budget_cats.get(name, 0.0)), 2)
            remaining = round(limit - spent, 2)

            if limit > 0:
                pct = round((spent / limit) * 100, 1)
            elif spent > 0:
                pct = 100.0
            else:
                pct = 0.0

            if limit > 0 and spent > limit:
                status = 'exceeded'
            elif limit > 0 and pct >= 75:
                status = 'warning'
            else:
                status = 'healthy'

            breakdown.append({
                'category': name,
                'icon': icon_map.get(name, 'bi-tag'),
                'spent': spent,
                'budget': limit,
                'remaining': remaining,
                'pct': pct,
                'bar_pct': min(100.0, pct),
                'status': status,
            })

        breakdown.sort(key=lambda item: item['spent'], reverse=True)
        return breakdown

    def generate_budget_warnings(self, month_key):
        """Generate structured alert warnings for over-budget and near-limit categories."""
        summary = self.build_month_summary(month_key)
        breakdown = self.build_category_breakdown(month_key)
        warnings = []

        if not summary.get('budget_configured'):
            if summary['total_expenses'] > 0:
                warnings.append({
                    'level': 'info',
                    'title': 'Monthly Budget Limit Not Set',
                    'message': 'You have logged expenses, but no monthly spending limit yet. Open Set Monthly Budget to define your target cap.'
                })
        elif summary['budget_used_pct'] >= 100:
            over = round(summary['total_expenses'] - summary['overall_limit'], 2)
            warnings.append({
                'level': 'danger',
                'title': 'Monthly Budget Exceeded',
                'message': f"Total spending (₹{summary['total_expenses']:,.0f}) exceeded your monthly cap (₹{summary['overall_limit']:,.0f}) by ₹{over:,.0f}."
            })
        elif summary['budget_used_pct'] >= 75:
            warnings.append({
                'level': 'warning',
                'title': 'Approaching Monthly Budget Limit',
                'message': f"You have used {summary['budget_used_pct']}% of your ₹{summary['overall_limit']:,.0f} monthly budget."
            })

        for row in breakdown:
            if row['status'] == 'exceeded':
                over_amt = round(row['spent'] - row['budget'], 2)
                warnings.append({
                    'level': 'danger',
                    'title': f"{row['category']} Over Budget",
                    'message': f"Spent ₹{row['spent']:,.0f} against a ₹{row['budget']:,.0f} cap (+₹{over_amt:,.0f} over)."
                })
            elif row['status'] == 'warning':
                warnings.append({
                    'level': 'warning',
                    'title': f"{row['category']} Near Limit ({row['pct']}%)",
                    'message': f"Only ₹{row['remaining']:,.0f} remaining from ₹{row['budget']:,.0f} budget."
                })

        return warnings

    def generate_savings_advice(self, month_key):
        """Provide personalized financial recommendations based on spending & savings ratios."""
        summary = self.build_month_summary(month_key)
        breakdown = self.build_category_breakdown(month_key)
        advice_list = []

        income = summary['total_income']
        expenses = summary['total_expenses']
        rate = summary['savings_rate']

        # 1. Savings rate evaluation (50/30/20 benchmark: aim for >= 20% savings)
        if income <= 0 and expenses <= 0:
            advice_list.append({
                'tag': 'Getting Started',
                'tone': 'info',
                'text': 'Your tracker is empty and ready for your own numbers! Add your income first, set a monthly spending cap, or explore Sample Data from the left menu.'
            })
        elif income <= 0:
            advice_list.append({
                'tag': 'Income Tracking',
                'tone': 'warning',
                'text': 'No income logged for this month yet. Add your stipend, salary, or allowance to calculate your savings rate.'
            })
        elif rate >= 25:
            advice_list.append({
                'tag': 'Strong Saver',
                'tone': 'success',
                'text': f"Great discipline! You are saving {rate}% of income (₹{summary['savings']:,.0f}), beating the 20% benchmark."
            })
        elif rate >= 10:
            target_20 = round(income * 0.20, 2)
            gap = round(max(0.0, target_20 - summary['savings']), 2)
            advice_list.append({
                'tag': '20% Goal Nudge',
                'tone': 'warning',
                'text': f"Your savings rate is {rate}%. Trimming ₹{gap:,.0f} in discretionary expenses brings you to a healthy 20% savings target."
            })
        else:
            advice_list.append({
                'tag': 'Low Savings Alert',
                'tone': 'danger',
                'text': f"Savings rate is currently {rate}% (expenses are ₹{expenses:,.0f} vs ₹{income:,.0f} income). Pause non-essential purchases this week."
            })

        # 2. Highest expense category insight
        if breakdown and breakdown[0]['spent'] > 0 and expenses > 0:
            top = breakdown[0]
            share = round((top['spent'] / expenses) * 100, 1)
            advice_list.append({
                'tag': 'Top Spend Driver',
                'tone': 'info',
                'text': f"'{top['category']}' accounts for {share}% (₹{top['spent']:,.0f}) of this month's spending."
            })

        # 3. Over-budget category cutback tip
        over_cats = [c for c in breakdown if c['status'] == 'exceeded']
        if over_cats:
            names = ', '.join(c['category'] for c in over_cats[:2])
            advice_list.append({
                'tag': 'Cap Recovery',
                'tone': 'danger',
                'text': f"Focus cutbacks on {names} first so next month returns cleanly under your planned budget caps."
            })

        return advice_list

    def build_monthly_comparison(self):
        """Return DataFrame-backed month-by-month Income, Expense, and Savings rows."""
        df = self.store.get_transactions_df()
        months = self.get_available_months()
        rows = []

        for m in months:
            m_df = df.where(month=m)
            inc = m_df.where(tx_type='income').sum('amount')
            exp = m_df.where(tx_type='expense').sum('amount')
            net = round(inc - exp, 2)
            rate = round((net / inc) * 100, 1) if inc > 0 else 0.0
            budget = self.store.get_month_budget(m)
            rows.append({
                'month': m,
                'income': inc,
                'expense': exp,
                'savings': net,
                'savings_rate': rate,
                'budget_limit': budget['overall_limit'],
            })

        return FinanceDataFrame(
            rows,
            columns=['month', 'income', 'expense', 'savings', 'savings_rate', 'budget_limit']
        )
