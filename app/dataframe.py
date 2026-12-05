"""
Monthly Budget and Savings Advisor - Tabular DataFrame Engine
Pure-Python DataFrame implementation supporting filtering, grouping, aggregation,
sorting, and CSV export without heavy binary dependencies.
"""

import csv
import io


def csv_safe(value):
    """Prevent spreadsheet formula injection (CWE-1236) on exported CSV cells."""
    if value is None:
        return ''
    text = str(value)
    if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + text
    return text


class FinanceDataFrame:
    """
    Lightweight OOP DataFrame for tabular personal finance analysis.
    Stores records as a list of dictionaries and exposes pandas-inspired operations.
    """

    def __init__(self, records=None, columns=None):
        self._records = [dict(r) for r in (records or [])]
        if columns is not None:
            self._columns = list(columns)
        elif self._records:
            seen = []
            for row in self._records:
                for key in row.keys():
                    if key not in seen:
                        seen.append(key)
            self._columns = seen
        else:
            self._columns = []

    @property
    def columns(self):
        """Return list of column names."""
        return list(self._columns)

    @property
    def shape(self):
        """Return immutable (rows, columns) tuple."""
        return (len(self._records), len(self._columns))

    def is_empty(self):
        """Return True when the DataFrame contains no rows."""
        return len(self._records) == 0

    def head(self, n=5):
        """Return a new DataFrame with the first n rows."""
        return FinanceDataFrame(self._records[:max(0, int(n))], columns=self._columns)

    def filter(self, predicate):
        """Filter rows using a callable predicate(row) -> bool."""
        matched = [dict(row) for row in self._records if predicate(row)]
        return FinanceDataFrame(matched, columns=self._columns)

    def where(self, **criteria):
        """Filter rows matching exact key=value pairs."""
        def _matches(row):
            for key, expected in criteria.items():
                if row.get(key) != expected:
                    return False
            return True
        return self.filter(_matches)

    def sum(self, column):
        """Sum numeric values in a column with exception-safe parsing."""
        total = 0.0
        for row in self._records:
            val = row.get(column, 0)
            try:
                total += float(val)
            except (TypeError, ValueError):
                continue
        return round(total, 2)

    def groupby_sum(self, group_col, value_col):
        """Group rows by group_col and return dictionary of {group: sum(value_col)}."""
        grouped = {}
        for row in self._records:
            key = row.get(group_col, 'Uncategorized')
            try:
                amt = float(row.get(value_col, 0))
            except (TypeError, ValueError):
                amt = 0.0
            grouped[key] = round(grouped.get(key, 0.0) + amt, 2)
        return grouped

    def sort_values(self, by, ascending=True):
        """Return a new DataFrame sorted by the specified column."""
        def _sort_key(row):
            val = row.get(by)
            if val is None:
                return ''
            return val

        try:
            sorted_rows = sorted(self._records, key=_sort_key, reverse=not ascending)
        except TypeError:
            sorted_rows = sorted(self._records, key=lambda r: str(r.get(by, '')), reverse=not ascending)
        return FinanceDataFrame(sorted_rows, columns=self._columns)

    def to_records(self):
        """Return a shallow-copied list of row dictionaries."""
        return [dict(r) for r in self._records]

    def to_csv(self):
        """Serialize DataFrame rows into a formula-safe CSV string."""
        output = io.StringIO()
        writer = csv.writer(output)
        if self._columns:
            writer.writerow(self._columns)
            for row in self._records:
                writer.writerow([csv_safe(row.get(col, '')) for col in self._columns])
        return output.getvalue()

    def __len__(self):
        return len(self._records)

    def __repr__(self):
        rows, cols = self.shape
        return f"<FinanceDataFrame rows={rows} cols={cols}>"
