"""Workout logging, volume calculation, and personal record detection."""

import datetime
from utils import (save_workbook, prompt_positive_int, prompt_non_negative_float,
                   prompt_positive_float, prompt_date)


def check_pr(wb, exercise_name, new_weight, new_reps):
    """Check if the given weight/reps is a PR for this exercise.

    Returns (is_pr: bool, message: str or None).
    First-ever entry for an exercise is NOT flagged as a PR.
    """
    ws = wb["Workouts"]
    exercise_lower = exercise_name.lower()

    max_weight = 0
    max_reps_at_max_weight = 0
    has_previous = False

    for row in ws.iter_rows(min_row=2, max_col=8, values_only=True):
        if row[1] is not None and row[1].lower() == exercise_lower:
            has_previous = True
            row_weight = float(row[4]) if row[4] is not None else 0
            row_reps = int(row[3]) if row[3] is not None else 0

            if row_weight > max_weight:
                max_weight = row_weight
                max_reps_at_max_weight = row_reps
            elif row_weight == max_weight and row_reps > max_reps_at_max_weight:
                max_reps_at_max_weight = row_reps

    if not has_previous:
        return False, None

    if new_weight > max_weight:
        return True, f"NEW WEIGHT PR: {new_weight} kg (previous best: {max_weight} kg)"
    elif new_weight >= max_weight and new_reps > max_reps_at_max_weight:
        return True, f"NEW REP PR: {new_reps} reps at {new_weight} kg (previous best: {max_reps_at_max_weight} reps)"

    return False, None


def log_workout(wb):
    """Log a complete workout session with multiple exercises."""
    print("\n========== LOG WORKOUT ==========")

    date = prompt_date("Session date (YYYY-MM-DD or 'today'): ")
    duration = prompt_positive_float("Total session duration (minutes): ")

    ws = wb["Workouts"]
    exercises_logged = 0
    total_volume = 0
    prs = []

    print("\nEnter exercises one by one. Type 'done' when finished.\n")

    while True:
        exercise = input("Exercise name (or 'done'): ").strip().strip("'\"")
        if exercise.lower() == "done":
            if exercises_logged == 0:
                print("No exercises logged. Workout cancelled.")
                return
            break
        if not exercise:
            print("Exercise name cannot be empty.")
            continue

        exercise = exercise.title()
        sets = prompt_positive_int("  Sets: ")
        reps = prompt_positive_int("  Reps: ")
        weight = prompt_non_negative_float("  Weight (kg, 0 for bodyweight): ")

        volume = sets * reps * weight

        # Check for PR before appending (so we don't compare against ourselves)
        is_pr, pr_msg = check_pr(wb, exercise, weight, reps)
        pr_flag = "YES" if is_pr else ""

        # Duration only on first exercise row
        dur_value = duration if exercises_logged == 0 else 0

        ws.append([date, exercise, sets, reps, weight, volume, dur_value, pr_flag])
        exercises_logged += 1
        total_volume += volume

        if is_pr:
            prs.append(pr_msg)
            print(f"  *** {pr_msg} ***")

        print(f"  Logged: {exercise} — {sets}x{reps} @ {weight}kg (volume: {volume}kg)\n")

    save_workbook(wb)

    # Session summary
    print("---------- SESSION SUMMARY ----------")
    print(f"  Date: {date}")
    print(f"  Exercises: {exercises_logged}")
    print(f"  Total Volume: {total_volume:,.0f} kg")
    print(f"  Duration: {duration} min")
    if prs:
        print("  Personal Records:")
        for pr in prs:
            print(f"    * {pr}")
    else:
        print("  No new PRs this session.")
    print("-------------------------------------\n")
