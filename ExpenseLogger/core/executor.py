
import calendar
import pandas as pd
from datetime import datetime


class Executor:

    def execute(self, intent, entities, start_date, end_date):
        df = self.df.copy()

        df["_cat_lower"] = df["category"].str.lower().str.strip()
        df["_merchant_lower"] = df["merchant"].str.lower().str.strip()

        # Date filtering
        if start_date and end_date:
            df = df[
                (df["date"] >= pd.to_datetime(start_date))
                & (df["date"] <= pd.to_datetime(end_date))
            ]
        elif start_date:
            df = df[df["date"] >= pd.to_datetime(start_date)]

        # Apply merchant and category filters independently.
        df = self._apply_entity_filters(df, entities)

        # Minimum amount filter
        if entities.get("amount") is not None:
            df = df[df["amount"] >= entities["amount"]]

        if intent == "total_spend":
            return int(df["amount"].sum())

        if intent == "list_transactions":
            return df[
                ["date", "amount", "category", "merchant", "description"]
            ].to_dict(orient="records")

        if intent == "top_category":
            return self._top_category(df)

        if intent == "compare_periods":
            return self._compare_periods(
                start_date, end_date, entities
            )

        if intent == "average_spend":
            return (
                round(float(df["amount"].mean()), 2)
                if not df.empty
                else 0.0
            )

        raise ValueError(f"Unknown intent: {intent}")

    def _apply_entity_filters(self, df, entities):
        """Apply merchant and category filters together."""

        if entities.get("merchant"):
            merchant = entities["merchant"].lower().strip()
            df = df[
                df["_merchant_lower"] == merchant
            ]

        if entities.get("category"):
            category = entities["category"].lower().strip()
            df = df[
                df["_cat_lower"] == category
            ]

        return df

    def _top_category(self, df=None):
        target = df if df is not None else self.df

        if target.empty:
            return None

        return target.groupby("category")["amount"].sum().idxmax()

    def _prev_month(self, year, month):
        if month == 1:
            return year - 1, 12

        return year, month - 1

    def _compare_periods(self, start_date, end_date, entities):
        """
        Compare a requested period with its preceding equivalent period.

        Full year: previous calendar year.
        Full month: previous calendar month.
        Custom range: immediately preceding range of equal duration.
        """

        if not start_date or not end_date:
            return {}

        start = pd.Timestamp(start_date)
        end = pd.Timestamp(end_date)

        full = self.df.copy()

        full["_cat_lower"] = full["category"].str.lower().str.strip()
        full["_merchant_lower"] = (
            full["merchant"].str.lower().str.strip()
        )

        # Identify full calendar-year comparison.
        is_full_year = (
            end.year == start.year
            and start.month == 1
            and start.day == 1
            and start.hour == 0
            and start.minute == 0
            and start.second == 0
            and end.month == 12
            and end.day == 31
            and end.hour == 23
            and end.minute == 59
            and end.second == 59
        )

        # Identify full calendar-month comparison.
        is_full_month = (
            start.day == 1
            and start.hour == 0
            and start.minute == 0
            and start.second == 0
            and end.year == start.year
            and end.month == start.month
            and end.day == calendar.monthrange(
                end.year, end.month
            )[1]
            and end.hour == 23
            and end.minute == 59
            and end.second == 59
        )

        if is_full_year:
            previous_start = pd.Timestamp(
                datetime(start.year - 1, 1, 1, 0, 0, 0)
            )

            previous_end = pd.Timestamp(
                datetime(start.year - 1, 12, 31, 23, 59, 59)
            )

            current_label = str(start.year)
            previous_label = str(start.year - 1)

        elif is_full_month:
            previous_year, previous_month = self._prev_month(
                start.year, start.month
            )

            previous_last_day = calendar.monthrange(
                previous_year, previous_month
            )[1]

            previous_start = pd.Timestamp(
                datetime(
                    previous_year,
                    previous_month,
                    1,
                    0,
                    0,
                    0
                )
            )

            previous_end = pd.Timestamp(
                datetime(
                    previous_year,
                    previous_month,
                    previous_last_day,
                    23,
                    59,
                    59
                )
            )

            current_label = start.strftime("%Y-%m")
            previous_label = previous_start.strftime("%Y-%m")

        else:
            # For arbitrary date ranges, compare with the immediately
            # preceding range of equal duration.
            previous_end = start - pd.Timedelta(seconds=1)
            previous_start = previous_end - (end - start)

            current_label = (
                f"{start.strftime('%Y-%m-%d')} to "
                f"{end.strftime('%Y-%m-%d')}"
            )

            previous_label = (
                f"{previous_start.strftime('%Y-%m-%d')} to "
                f"{previous_end.strftime('%Y-%m-%d')}"
            )

        # Select transactions from the current period.
        current_df = full[
            (full["date"] >= start)
            & (full["date"] <= end)
        ]

        # Select transactions from the previous period.
        previous_df = full[
            (full["date"] >= previous_start)
            & (full["date"] <= previous_end)
        ]

        # Apply identical merchant and category filters to both periods.
        current_df = self._apply_entity_filters(
            current_df, entities
        )

        previous_df = self._apply_entity_filters(
            previous_df, entities
        )

        # Apply the minimum amount threshold to both periods.
        amount_threshold = entities.get("amount")

        if amount_threshold is not None:
            current_df = current_df[
                current_df["amount"] >= amount_threshold
            ]

            previous_df = previous_df[
                previous_df["amount"] >= amount_threshold
            ]

        return {
            current_label: int(current_df["amount"].sum()),
            previous_label: int(previous_df["amount"].sum()),
        }
