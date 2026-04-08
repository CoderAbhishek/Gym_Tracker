"""Body weight tracking, calorie intake, BMR, TDEE, and calorie burn calculations."""

import datetime
from constants import MET_VALUES, ACTIVITY_MULTIPLIERS
from utils import (save_workbook, prompt_positive_float, prompt_date,
                   get_latest_body_weight)


def log_body_weight(wb):
    """Log a body weight entry."""
    print("\n========== LOG BODY WEIGHT ==========")
    date = prompt_date("Date (YYYY-MM-DD or 'today'): ")
    weight = prompt_positive_float("Body weight (kg): ")

    ws = wb["Body_Weight"]
    ws.append([date, weight])
    save_workbook(wb)
    print(f"  Logged: {weight} kg on {date}")
    print("=====================================\n")


def log_calories_consumed(wb):
    """Log daily calorie intake. Handles duplicate dates."""
    print("\n========== LOG CALORIES ==========")
    date = prompt_date("Date (YYYY-MM-DD or 'today'): ")
    calories = prompt_positive_float("Calories consumed: ")

    ws = wb["Calories_Consumed"]

    # Check for existing entry on this date
    existing_row = None
    for row_idx, row in enumerate(ws.iter_rows(min_row=2, max_col=2, values_only=False), 2):
        cell_date = row[0].value
        if isinstance(cell_date, datetime.datetime):
            cell_date = cell_date.date()
        if cell_date == date:
            existing_row = row_idx
            break

    if existing_row:
        current = float(ws.cell(row=existing_row, column=2).value)
        print(f"\n  Existing entry for {date}: {current:.0f} calories")
        print("  1. Overwrite with new value")
        print("  2. Add to existing value")
        while True:
            choice = input("  Choice (1/2): ").strip()
            if choice == "1":
                ws.cell(row=existing_row, column=2, value=calories)
                print(f"  Updated: {calories:.0f} calories on {date}")
                break
            elif choice == "2":
                new_total = current + calories
                ws.cell(row=existing_row, column=2, value=new_total)
                print(f"  Updated: {new_total:.0f} calories on {date} ({current:.0f} + {calories:.0f})")
                break
            else:
                print("  Please enter 1 or 2.")
    else:
        ws.append([date, calories])
        print(f"  Logged: {calories:.0f} calories on {date}")

    save_workbook(wb)
    print("==================================\n")


def calculate_bmr(sex, weight_kg, height_cm, age):
    """Calculate Basal Metabolic Rate using Mifflin-St Jeor equation."""
    if sex == "Male":
        return 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        return 10 * weight_kg + 6.25 * height_cm - 5 * age - 161


def calculate_tdee(sex, weight_kg, height_cm, age, activity_level):
    """Calculate Total Daily Energy Expenditure (BMR * activity multiplier)."""
    bmr = calculate_bmr(sex, weight_kg, height_cm, age)
    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level, 1.2)
    return bmr * multiplier


def calculate_calories_burned(exercise_name, duration_min, body_weight_kg):
    """Calculate calories burned using MET formula.

    Formula: MET * 3.5 * body_weight_kg / 200 * duration_min
    """
    met = MET_VALUES.get(exercise_name.lower(), MET_VALUES["default"])
    return met * 3.5 * body_weight_kg / 200 * duration_min


def get_daily_balance(wb, profile, target_date):
    """Compute and display the energy balance for a single day."""
    print(f"\n========== DAILY BALANCE: {target_date} ==========")

    # Get current body weight (latest entry)
    current_weight = get_latest_body_weight(wb)
    if current_weight is None:
        current_weight = profile["Starting_Weight"]

    # TDEE
    tdee = calculate_tdee(
        profile["Sex"], current_weight, profile["Height_cm"],
        profile["Age"], profile["Activity_Level"]
    )

    # Calories consumed
    ws_cal = wb["Calories_Consumed"]
    consumed = 0
    for row in ws_cal.iter_rows(min_row=2, max_col=2, values_only=True):
        cell_date = row[0]
        if isinstance(cell_date, datetime.datetime):
            cell_date = cell_date.date()
        if cell_date == target_date:
            consumed = float(row[1]) if row[1] is not None else 0
            break

    # Calories burned from workouts
    ws_wk = wb["Workouts"]
    gym_burn = 0
    session_duration = 0
    exercises_today = []

    for row in ws_wk.iter_rows(min_row=2, max_col=8, values_only=True):
        cell_date = row[0]
        if isinstance(cell_date, datetime.datetime):
            cell_date = cell_date.date()
        if cell_date == target_date:
            exercises_today.append(row[1])
            dur = float(row[6]) if row[6] else 0
            if dur > 0:
                session_duration = dur

    if exercises_today and session_duration > 0:
        # Calculate average MET for the session
        total_met = sum(
            MET_VALUES.get(ex.lower(), MET_VALUES["default"])
            for ex in exercises_today
        )
        avg_met = total_met / len(exercises_today)
        gym_burn = avg_met * 3.5 * current_weight / 200 * session_duration

    net = consumed - tdee - gym_burn

    print(f"  Body Weight: {current_weight:.1f} kg")
    print(f"  TDEE (maintenance): {tdee:,.0f} cal")
    print(f"  Calories Consumed: {consumed:,.0f} cal")
    print(f"  Gym Calories Burned: {gym_burn:,.0f} cal")
    print(f"  Net Balance: {net:+,.0f} cal", end="")
    if net > 0:
        print(" (surplus)")
    elif net < 0:
        print(" (deficit)")
    else:
        print(" (balanced)")
    print("=" * 45 + "\n")

    return {
        "date": target_date,
        "weight": current_weight,
        "tdee": tdee,
        "consumed": consumed,
        "gym_burn": gym_burn,
        "net": net,
    }
