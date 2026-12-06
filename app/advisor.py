"""
Monthly Budget and Savings Advisor - Analytics & Recommendation Engine
Uses FinanceDataFrame, conditional statements, dictionaries, lists, tuples, and
exception-safe numeric calculations to compute insights, budget alerts, and savings advice.
"""

import calendar
from datetime import date
import json
import re
import urllib.error
import urllib.request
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

    ESSENTIAL_KEYWORDS = (
        'housing', 'rent', 'food', 'dining', 'transport', 'fuel',
        'utilities', 'internet', 'education', 'books', 'healthcare', 'fitness', 'grocer', 'medical',
    )

    @classmethod
    def _is_essential_category(cls, category_name):
        lower = str(category_name or '').lower()
        return any(k in lower for k in cls.ESSENTIAL_KEYWORDS)

    @staticmethod
    def _month_days_info(month_key):
        try:
            year, month = [int(p) for p in str(month_key).split('-')[:2]]
            days_in_month = calendar.monthrange(year, month)[1]
        except (ValueError, IndexError):
            today = date.today()
            days_in_month = calendar.monthrange(today.year, today.month)[1]
            year, month = today.year, today.month

        today = date.today()
        if today.year == year and today.month == month:
            remaining_days = max(1, days_in_month - today.day + 1)
            elapsed_days = max(1, today.day)
        else:
            remaining_days = days_in_month
            elapsed_days = days_in_month
        return days_in_month, remaining_days, elapsed_days

    def build_ai_spending_plan(self, month_key):
        """
        AI Expense Advisor engine: detects users struggling with expenses and computes
        concrete monthly, weekly, daily, and per-category spending limits ("how much to spend").
        """
        summary = self.build_month_summary(month_key)
        breakdown = self.build_category_breakdown(month_key)
        expense_cats = self.store.get_categories('expense')
        days_in_month, remaining_days, elapsed_days = self._month_days_info(month_key)

        income = float(summary['total_income'] or 0.0)
        expenses = float(summary['total_expenses'] or 0.0)
        rate = float(summary['savings_rate'] or 0.0)
        exceeded_cats = [r for r in breakdown if r['status'] == 'exceeded']

        # Fallback income baseline from historical months if current month has no income yet
        estimated_income = income
        used_historical_income = False
        if estimated_income <= 0:
            comp_rows = self.build_monthly_comparison().to_records()
            hist_incomes = [float(r['income']) for r in comp_rows if float(r.get('income', 0)) > 0]
            if hist_incomes:
                estimated_income = round(sum(hist_incomes) / len(hist_incomes), 2)
                used_historical_income = True

        # Determine expense-control health score & struggle indicator
        if income <= 0 and expenses <= 0:
            health_status = 'no_data'
            health_label = 'Waiting for Data'
            health_score = 0
            struggling = False
            headline = 'Log your monthly income and first few expenses so the AI Advisor can calculate exact spending caps for you.'
        elif income <= 0 and expenses > 0:
            health_status = 'needs_attention'
            health_label = 'Income Missing — Uncapped Spend'
            health_score = 38
            struggling = True
            headline = (
                f"You have spent ₹{expenses:,.0f} without logging income this month. "
                + (
                    f"Based on your past average income (₹{estimated_income:,.0f}), keep total spending under ₹{estimated_income * 0.80:,.0f}."
                    if estimated_income > 0
                    else 'Add your monthly income so AI can lock in your safe daily & category spend caps.'
                )
            )
        else:
            score = 82
            if expenses > income:
                score -= 48
            elif rate < 10:
                score -= 32
            elif rate < 15:
                score -= 20
            elif rate < 20:
                score -= 8
            else:
                score += min(18, int((rate - 20) * 0.8))

            if summary['budget_configured']:
                if summary['budget_used_pct'] >= 100:
                    score -= 18
                elif summary['budget_used_pct'] >= 85:
                    score -= 8
            score -= min(18, len(exceeded_cats) * 6)
            health_score = max(5, min(100, int(score)))

            if expenses > income or health_score < 45:
                health_status = 'critical'
                health_label = 'Overspending Alert — Expense Control Needed'
                struggling = True
                headline = (
                    f"You are spending beyond safe limits (₹{expenses:,.0f} spent vs ₹{income:,.0f} income). "
                    f"Your AI safe monthly spending limit is ₹{income * 0.80:,.0f} so you keep at least ₹{income * 0.20:,.0f} saved."
                )
            elif health_score < 70 or len(exceeded_cats) >= 1 or rate < 15:
                health_status = 'needs_attention'
                health_label = 'Needs Expense Control'
                struggling = True
                headline = (
                    f"Expenses are eating into your savings ({rate}% saved). "
                    f"Cap total spending at ₹{income * 0.80:,.0f} this month and follow the daily allowance below."
                )
            elif rate < 20:
                health_status = 'balanced'
                health_label = 'Moderate Control — Optimize Wants'
                struggling = False
                headline = (
                    f"You are managing expenses fairly well ({rate}% saved). "
                    f"Trimming ₹{max(0.0, income * 0.20 - summary['savings']):,.0f} puts you at the 20% savings benchmark."
                )
            else:
                health_status = 'disciplined'
                health_label = 'Healthy Expense Control'
                struggling = False
                headline = (
                    f"Strong money control! You are saving {rate}% of your income and staying inside a sustainable monthly spend range."
                )

        # Concrete "How much you should spend" numbers (50% Needs / 30% Wants / 20% Savings)
        base_income = estimated_income
        if base_income > 0:
            recommended_monthly_spend = round(base_income * 0.80, 2)
            target_savings = round(base_income * 0.20, 2)
            essential_pool = round(base_income * 0.50, 2)
            lifestyle_pool = round(base_income * 0.30, 2)
        else:
            # If zero income exists anywhere, estimate safe baseline from default category limits or current spend
            default_sum = sum(float(c.get('default_limit', 0.0)) for c in expense_cats)
            recommended_monthly_spend = round(default_sum, 2) if default_sum > 0 else 0.0
            target_savings = round(recommended_monthly_spend * 0.25, 2)
            essential_pool = round(recommended_monthly_spend * 0.625, 2)
            lifestyle_pool = round(recommended_monthly_spend * 0.375, 2)

        remaining_safe_spend = round(max(0.0, recommended_monthly_spend - expenses), 2)
        overspent_vs_ai = round(max(0.0, expenses - recommended_monthly_spend), 2) if recommended_monthly_spend > 0 else 0.0
        ideal_daily_spend = round(recommended_monthly_spend / days_in_month, 2) if recommended_monthly_spend > 0 else 0.0
        recommended_daily_spend = round(remaining_safe_spend / remaining_days, 2) if remaining_days > 0 else 0.0
        recommended_weekly_spend = round(min(remaining_safe_spend, recommended_daily_spend * 7), 2)
        current_daily_burn = round(expenses / elapsed_days, 2) if elapsed_days > 0 else 0.0

        # Allocate per-category AI recommended limits
        cat_defaults = {c['name']: float(c.get('default_limit', 0.0)) for c in expense_cats}
        essential_rows = [r for r in breakdown if self._is_essential_category(r['category'])]
        lifestyle_rows = [r for r in breakdown if not self._is_essential_category(r['category'])]

        def _allocate_pool(rows_subset, pool_amount):
            if not rows_subset or pool_amount <= 0:
                return {}
            weights = {}
            for r in rows_subset:
                w = cat_defaults.get(r['category'], 0.0)
                if w <= 0:
                    w = max(500.0, float(r['spent']))
                weights[r['category']] = w
            total_w = sum(weights.values()) or 1.0
            allocated = {}
            for r in rows_subset:
                raw_cap = pool_amount * (weights[r['category']] / total_w)
                allocated[r['category']] = round(raw_cap / 50.0) * 50.0 if raw_cap >= 100 else round(raw_cap, 2)
            return allocated

        ai_cat_caps = {}
        ai_cat_caps.update(_allocate_pool(essential_rows, essential_pool))
        ai_cat_caps.update(_allocate_pool(lifestyle_rows, lifestyle_pool))

        category_guidance = []
        action_steps = []
        for r in breakdown:
            name = r['category']
            spent = float(r['spent'])
            ai_cap = float(ai_cat_caps.get(name, 0.0))
            diff = round(ai_cap - spent, 2)
            is_essential = self._is_essential_category(name)
            if ai_cap > 0 and spent > ai_cap:
                cat_status = 'cut_needed'
                advice = f"Over AI target by ₹{spent - ai_cap:,.0f} — pause spending here."
            elif ai_cap > 0 and spent >= ai_cap * 0.80:
                cat_status = 'watch'
                advice = f"₹{max(0.0, diff):,.0f} safe headroom remaining."
            else:
                cat_status = 'ok'
                advice = f"Can spend up to ₹{max(0.0, diff):,.0f} more this month."

            category_guidance.append({
                'category': name,
                'icon': r['icon'],
                'bucket': 'Essential (50%)' if is_essential else 'Lifestyle (30%)',
                'spent': spent,
                'current_budget': r['budget'],
                'ai_recommended_cap': ai_cap,
                'remaining_to_ai_cap': diff,
                'cat_status': cat_status,
                'advice': advice,
            })

        # Build prioritized plain-English action steps
        if struggling and base_income > 0:
            if overspent_vs_ai > 0:
                action_steps.append(
                    f"Stop non-essential spending for the rest of {month_key}: you have exceeded your AI safe limit by ₹{overspent_vs_ai:,.0f}."
                )
            else:
                action_steps.append(
                    f"Stick strictly to ₹{recommended_daily_spend:,.0f}/day (₹{recommended_weekly_spend:,.0f}/week) for the remaining {remaining_days} day(s) of {month_key}."
                )
            cut_cats = [c for c in category_guidance if c['cat_status'] == 'cut_needed']
            if cut_cats:
                top_cut = max(cut_cats, key=lambda x: x['spent'] - x['ai_recommended_cap'])
                over_by = top_cut['spent'] - top_cut['ai_recommended_cap']
                action_steps.append(
                    f"Cut '{top_cut['category']}' next month by ₹{over_by:,.0f} (cap it at ₹{top_cut['ai_recommended_cap']:,.0f})."
                )
            if not summary['budget_configured']:
                action_steps.append(
                    f"Click 'Apply AI Spending Limits' to set your monthly budget cap to ₹{recommended_monthly_spend:,.0f}."
                )
        elif base_income > 0:
            action_steps.append(
                f"Keep your daily discretionary spend within ₹{recommended_daily_spend:,.0f}/day to protect your ₹{target_savings:,.0f} savings goal."
            )
            if current_daily_burn > ideal_daily_spend and ideal_daily_spend > 0:
                action_steps.append(
                    f"Your current pace is ₹{current_daily_burn:,.0f}/day vs an ideal pace of ₹{ideal_daily_spend:,.0f}/day — slow down slightly on lifestyle purchases."
                )
        else:
            action_steps.append('Record your monthly income first so the AI Advisor can build a custom 50/30/20 spending plan.')

        return {
            'month': month_key,
            'health_status': health_status,
            'health_label': health_label,
            'health_score': health_score,
            'struggling_with_expenses': struggling,
            'headline': headline,
            'used_historical_income': used_historical_income,
            'baseline_income': base_income,
            'recommended_monthly_spend': recommended_monthly_spend,
            'target_savings': target_savings,
            'essential_pool': essential_pool,
            'lifestyle_pool': lifestyle_pool,
            'remaining_safe_spend': remaining_safe_spend,
            'overspent_vs_ai': overspent_vs_ai,
            'ideal_daily_spend': ideal_daily_spend,
            'recommended_daily_spend': recommended_daily_spend,
            'recommended_weekly_spend': recommended_weekly_spend,
            'current_daily_burn': current_daily_burn,
            'remaining_days': remaining_days,
            'days_in_month': days_in_month,
            'category_guidance': category_guidance,
            'ai_category_caps': ai_cat_caps,
            'action_steps': action_steps,
        }

    def answer_advisor_question(self, month_key, question, gemini_api_key=''):
        """Answer a user's spending question using live budget metrics (with optional Gemini enrichment)."""
        clean_q = str(question or '').strip()
        if not clean_q:
            return {
                'answer': 'Ask me anything like "Can I spend ₹1,500 on food today?" or "How much should I spend per day?"',
                'verdict': 'info',
            }

        plan = self.build_ai_spending_plan(month_key)
        summary = self.build_month_summary(month_key)

        # Deterministic affordability & financial Q&A
        amount_match = re.search(r'(?:₹|rs\.?|inr)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)', clean_q, flags=re.IGNORECASE)
        asked_amount = None
        if amount_match:
            try:
                asked_amount = float(amount_match.group(1).replace(',', ''))
            except ValueError:
                asked_amount = None

        matched_cat = None
        q_lower = clean_q.lower()
        for row in plan['category_guidance']:
            cat_words = [w for w in re.split(r'[\s&/]+', row['category'].lower()) if len(w) > 2]
            if any(w in q_lower for w in cat_words):
                matched_cat = row
                break

        if asked_amount is not None and any(k in q_lower for k in ('can i', 'afford', 'spend', 'buy', 'worth', 'okay', 'ok')):
            if plan['baseline_income'] <= 0 and plan['recommended_monthly_spend'] <= 0:
                deterministic = (
                    f"Before spending ₹{asked_amount:,.0f}, please add your monthly income so I can verify "
                    f"whether it fits inside your 80% safe spending cap."
                )
                verdict = 'warning'
            elif asked_amount > plan['remaining_safe_spend']:
                over = asked_amount - plan['remaining_safe_spend']
                deterministic = (
                    f"Not recommended right now. Spending ₹{asked_amount:,.0f} exceeds your remaining safe monthly "
                    f"allowance (₹{plan['remaining_safe_spend']:,.0f}) by ₹{over:,.0f} and would cut into your 20% savings target. "
                    f"Try keeping today's spend near ₹{plan['recommended_daily_spend']:,.0f}."
                )
                verdict = 'danger'
            elif matched_cat and matched_cat['ai_recommended_cap'] > 0 and asked_amount > max(0.0, matched_cat['remaining_to_ai_cap']):
                deterministic = (
                    f"Caution on '{matched_cat['category']}': you have ₹{max(0.0, matched_cat['remaining_to_ai_cap']):,.0f} left "
                    f"in its AI monthly cap (₹{matched_cat['ai_recommended_cap']:,.0f}), even though your overall safe spend has "
                    f"₹{plan['remaining_safe_spend']:,.0f} left. Consider splitting or delaying part of ₹{asked_amount:,.0f}."
                )
                verdict = 'warning'
            else:
                after_left = plan['remaining_safe_spend'] - asked_amount
                new_daily = round(after_left / max(1, plan['remaining_days']), 2)
                deterministic = (
                    f"Yes, ₹{asked_amount:,.0f} fits safely! You will still have ₹{after_left:,.0f} left in your "
                    f"safe monthly allowance (₹{new_daily:,.0f}/day for the remaining {plan['remaining_days']} days) while keeping ₹{plan['target_savings']:,.0f} saved."
                )
                verdict = 'success'
        elif any(k in q_lower for k in ('daily', 'per day', 'today', 'weekly', 'how much')):
            deterministic = (
                f"For {month_key}, you should keep total monthly spending under ₹{plan['recommended_monthly_spend']:,.0f} "
                f"(saving ₹{plan['target_savings']:,.0f}). With ₹{summary['total_expenses']:,.0f} spent so far, "
                f"your safe daily limit is ₹{plan['recommended_daily_spend']:,.0f}/day (₹{plan['recommended_weekly_spend']:,.0f}/week)."
            )
            verdict = 'warning' if plan['struggling_with_expenses'] else 'success'
        elif any(k in q_lower for k in ('cut', 'reduce', 'save', 'overspend', 'struggl', 'where')):
            cut_cats = [c for c in plan['category_guidance'] if c['cat_status'] == 'cut_needed']
            if cut_cats:
                top_list = '; '.join(
                    f"{c['category']} (cut ₹{c['spent'] - c['ai_recommended_cap']:,.0f})"
                    for c in cut_cats[:3]
                )
                deterministic = (
                    f"Your biggest savings opportunity is trimming overspent categories: {top_list}. "
                    f"Doing this brings you back inside your ₹{plan['recommended_monthly_spend']:,.0f} safe monthly spend."
                )
                verdict = 'warning'
            else:
                deterministic = (
                    f"You have no overspent AI categories right now. Maintain ₹{plan['recommended_daily_spend']:,.0f}/day "
                    f"and sweep at least ₹{plan['target_savings']:,.0f} into savings."
                )
                verdict = 'success'
        else:
            deterministic = (
                f"{plan['headline']} Daily safe spend: ₹{plan['recommended_daily_spend']:,.0f}/day. "
                + (' ' + plan['action_steps'][0] if plan['action_steps'] else '')
            )
            verdict = 'warning' if plan['struggling_with_expenses'] else 'info'

        # Optional Gemini API enrichment when configured
        if gemini_api_key:
            try:
                prompt = (
                    f"You are a concise personal budget coach (INR ₹). User month {month_key}: "
                    f"income ₹{summary['total_income']:,.0f}, spent ₹{summary['total_expenses']:,.0f}, "
                    f"recommended monthly cap ₹{plan['recommended_monthly_spend']:,.0f}, "
                    f"remaining safe daily spend ₹{plan['recommended_daily_spend']:,.0f}. "
                    f"Question: {clean_q}. Reply in 2-3 clear sentences with concrete ₹ amounts."
                )
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_api_key}"
                req_body = json.dumps({'contents': [{'parts': [{'text': prompt}]}]}).encode('utf-8')
                req = urllib.request.Request(url, data=req_body, headers={'Content-Type': 'application/json'}, method='POST')
                with urllib.request.urlopen(req, timeout=4.0) as resp:
                    payload = json.loads(resp.read().decode('utf-8'))
                    text = payload['candidates'][0]['content']['parts'][0]['text'].strip()
                    if text:
                        return {'answer': text[:650], 'verdict': verdict}
            except (urllib.error.URLError, KeyError, IndexError, ValueError, OSError):
                pass

        return {'answer': deterministic, 'verdict': verdict}
