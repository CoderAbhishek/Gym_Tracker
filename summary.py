"""Weekly summary aggregation and formatted text output."""

import datetime
from constants import MET_VALUES
from utils import save_workbook, get_week_bounds, get_latest_body_weight
from nutrition import calculate_bmr


def generate_weekly_summary(wb, profile, week_end_date=None):
    """Aggregate all metrics for a Mon-Sun week and save to Weekly_Summary sheet.

    If week_end_date is None, uses last Sunday (most recent complete week).
    Returns a summary dict.
    """
    today = datetime.date.today()

    if week_end_date is None:
        # Find last Sunday
        days_since_sunday = (today.weekday() + 1) % 7
        if days_since_sunday == 0:
            days_since_sunday = 7
        week_end_date = today - datetime.timedelta(days=days_since_sunday)

    monday, sunday = get_week_bounds(week_end_date)

    # Current body weight for calculations
    current_weight = get_latest_body_weight(wb)
    if current_weight is None:
        current_weight = profile["Starting_Weight"]

    # --- Workouts ---
    ws_wk = wb["Workouts"]
    session_dates = set()
    total_volume = 0
    new_prs = []
    session_data = {}  # date -> {exercises: [], duration: float}

    for row in ws_wk.iter_rows(min_row=2, max_col=8, values_only=True):
        cell_date = row[0]
        if isinstance(cell_date, datetime.datetime):
            cell_date = cell_date.date()
        if cell_date is None or not (monday <= cell_date <= sunday):
            continue

        session_dates.add(cell_date)
        volume = float(row[5]) if row[5] is not None else 0
        total_volume += volume

        if row[7] == "YES":
            exercise = row[1]
            weight = row[4]
            new_prs.append(f"{exercise} {weight}kg")

        if cell_date not in session_data:
            session_data[cell_date] = {"exercises": [], "duration": 0}
        session_data[cell_date]["exercises"].append(row[1])
        dur = float(row[6]) if row[6] else 0
        if dur > 0:
            session_data[cell_date]["duration"] = dur

    total_sessions = len(session_dates)
    prs_str = ", ".join(new_prs) if new_prs else "None"

    # --- Calories burned (gym) ---
    calories_burned_gym = 0
    for date_key, data in session_data.items():
        if data["duration"] > 0 and data["exercises"]:
            total_met = sum(
                MET_VALUES.get(ex.lower(), MET_VALUES["default"])
                for ex in data["exercises"]
            )
            avg_met = total_met / len(data["exercises"])
            burn = avg_met * 3.5 * current_weight / 200 * data["duration"]
            calories_burned_gym += burn

    # --- Body weight (start/end of week) ---
    ws_bw = wb["Body_Weight"]
    weight_entries = []
    for row in ws_bw.iter_rows(min_row=2, max_col=2, values_only=True):
        cell_date = row[0]
        if isinstance(cell_date, datetime.datetime):
            cell_date = cell_date.date()
        if cell_date is not None and row[1] is not None:
            weight_entries.append((cell_date, float(row[1])))

    weight_entries.sort(key=lambda x: x[0])

    # Find closest weight to monday and sunday
    start_weight = _find_closest_weight(weight_entries, monday)
    end_weight = _find_closest_weight(weight_entries, sunday)

    if start_weight is None:
        start_weight = current_weight
    if end_weight is None:
        end_weight = current_weight

    # --- BMR for the week ---
    bmr_daily = calculate_bmr(
        profile["Sex"], current_weight, profile["Height_cm"], profile["Age"]
    )
    bmr_week = bmr_daily * 7

    # --- Calories consumed ---
    ws_cal = wb["Calories_Consumed"]
    calories_consumed = 0
    for row in ws_cal.iter_rows(min_row=2, max_col=2, values_only=True):
        cell_date = row[0]
        if isinstance(cell_date, datetime.datetime):
            cell_date = cell_date.date()
        if cell_date is not None and monday <= cell_date <= sunday:
            calories_consumed += float(row[1]) if row[1] is not None else 0

    # --- Net surplus/deficit ---
    total_expenditure = calories_burned_gym + bmr_week
    net = calories_consumed - total_expenditure

    # --- Trend ---
    if net > 500:
        trend = "Trending: Weight Gain"
    elif net < -500:
        trend = "Trending: Weight Loss"
    else:
        trend = "Trending: Maintenance"

    # Build summary dict
    summary = {
        "week_start": monday,
        "week_end": sunday,
        "total_sessions": total_sessions,
        "total_volume": total_volume,
        "new_prs": prs_str,
        "start_weight": start_weight,
        "end_weight": end_weight,
        "calories_burned_gym": calories_burned_gym,
        "bmr_week": bmr_week,
        "calories_consumed": calories_consumed,
        "net": net,
        "trend": trend,
    }

    # Append to Weekly_Summary sheet
    ws_sum = wb["Weekly_Summary"]
    ws_sum.append([
        monday, sunday, total_sessions, total_volume, prs_str,
        start_weight, end_weight, round(calories_burned_gym),
        round(bmr_week), round(calories_consumed), round(net), trend,
    ])
    save_workbook(wb)

    return summary


def _find_closest_weight(weight_entries, target_date):
    """Find the weight entry closest to target_date."""
    if not weight_entries:
        return None

    closest = None
    min_diff = None
    for entry_date, weight in weight_entries:
        diff = abs((entry_date - target_date).days)
        if min_diff is None or diff < min_diff:
            min_diff = diff
            closest = weight
    return closest


def format_summary_text(summary):
    """Format a summary dict into a readable multi-line string."""
    weight_change = summary["end_weight"] - summary["start_weight"]
    change_sign = "+" if weight_change >= 0 else ""
    total_expenditure = summary["calories_burned_gym"] + summary["bmr_week"]

    lines = [
        "========== WEEKLY SUMMARY ==========",
        f"Week: {summary['week_start']} to {summary['week_end']}",
        "",
        "TRAINING",
        f"  Total Sessions: {summary['total_sessions']}",
        f"  Total Volume: {summary['total_volume']:,.0f} kg",
        f"  New PRs: {summary['new_prs']}",
        "",
        "BODY COMPOSITION",
        f"  Start Weight: {summary['start_weight']:.1f} kg",
        f"  End Weight: {summary['end_weight']:.1f} kg",
        f"  Change: {change_sign}{weight_change:.1f} kg",
        "",
        "ENERGY BALANCE",
        f"  Calories Burned (Gym): {summary['calories_burned_gym']:,.0f}",
        f"  Base Metabolism (Week): {summary['bmr_week']:,.0f}",
        f"  Total Expenditure: {total_expenditure:,.0f}",
        f"  Calories Consumed: {summary['calories_consumed']:,.0f}",
        f"  Net: {summary['net']:+,.0f} ({'Surplus' if summary['net'] >= 0 else 'Deficit'})",
        "",
        f"TREND: {summary['trend']}",
        "====================================",
    ]
    return "\n".join(lines)
