"""CLI menu entry point for the Gym Log Automator + Health Tracker."""

import os
import sys
import time
import schedule

# Ensure imports work regardless of where the script is run from
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from utils import get_workbook, prompt_date
from config import is_configured, setup_profile, load_profile, update_profile
from workout import log_workout
from nutrition import log_body_weight, log_calories_consumed, get_daily_balance
from summary import generate_weekly_summary, format_summary_text
from email_report import send_weekly_email


MENU = """
========== GYM TRACKER ==========
1. Log Workout
2. Log Body Weight
3. Log Calories Consumed
4. View Daily Energy Balance
5. Generate Weekly Summary
6. Email Weekly Summary
7. View / Update Profile
8. Start Auto-Email Scheduler (Sunday 9 AM)
0. Exit
=================================="""


def main():
    print("\nGym Log Automator + Health Tracker")
    print("----------------------------------")

    wb = get_workbook()

    if not is_configured(wb):
        print("\nFirst-time setup — let's create your profile.\n")
        setup_profile(wb)

    profile = load_profile(wb)
    print(f"\nWelcome, {profile['Name']}!\n")

    while True:
        print(MENU)
        choice = input("Enter choice: ").strip()

        if choice == "1":
            log_workout(wb)
            # Reload workbook to pick up changes
            wb = get_workbook()

        elif choice == "2":
            log_body_weight(wb)

        elif choice == "3":
            log_calories_consumed(wb)

        elif choice == "4":
            date = prompt_date("Date to check (YYYY-MM-DD or 'today'): ")
            get_daily_balance(wb, profile, date)

        elif choice == "5":
            print("\nGenerating weekly summary for the most recent complete week...")
            summary_data = generate_weekly_summary(wb, profile)
            print(format_summary_text(summary_data))

        elif choice == "6":
            print("\nGenerating and emailing weekly summary...")
            summary_data = generate_weekly_summary(wb, profile)
            text = format_summary_text(summary_data)
            print(text)
            subject = f"Gym Tracker — Weekly Summary ({summary_data['week_start']} to {summary_data['week_end']})"
            send_weekly_email(profile, subject, text)

        elif choice == "7":
            update_profile(wb)
            profile = load_profile(wb)

        elif choice == "8":
            _run_scheduler(wb, profile)

        elif choice == "0":
            print("\nGoodbye! Keep pushing those weights.\n")
            sys.exit(0)

        else:
            print("Invalid choice. Please enter 0-8.")


def _run_scheduler(wb, profile):
    """Run the auto-email scheduler. Ctrl+C returns to menu."""
    def scheduled_job():
        print("\n[Scheduler] Generating weekly summary and sending email...")
        try:
            fresh_wb = get_workbook()
            fresh_profile = load_profile(fresh_wb)
            summary_data = generate_weekly_summary(fresh_wb, fresh_profile)
            text = format_summary_text(summary_data)
            subject = f"Gym Tracker — Weekly Summary ({summary_data['week_start']} to {summary_data['week_end']})"
            send_weekly_email(fresh_profile, subject, text)
        except Exception as e:
            print(f"[Scheduler] Error: {e}")

    schedule.clear()
    schedule.every().sunday.at("09:00").do(scheduled_job)

    print("\nAuto-email scheduler started!")
    print("Summary will be emailed every Sunday at 9:00 AM.")
    print("Press Ctrl+C to stop and return to menu.\n")

    try:
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        schedule.clear()
        print("\nScheduler stopped. Returning to menu.\n")


if __name__ == "__main__":
    main()
