"""Profile setup, load, and update — manages the Config sheet."""

import datetime
from constants import SHEET_HEADERS, ACTIVITY_CHOICES, GOAL_CHOICES, SEX_CHOICES
from utils import save_workbook, prompt_positive_int, prompt_positive_float, prompt_choice


def is_configured(wb):
    """Check if a profile has been set up (Config sheet row 2 has data)."""
    ws = wb["Config"]
    return ws.cell(row=2, column=1).value is not None


def setup_profile(wb):
    """Interactive profile setup — writes to Config sheet row 2."""
    print("\n========== PROFILE SETUP ==========")
    ws = wb["Config"]

    name = input("Name: ").strip()
    while not name:
        name = input("Name cannot be empty. Name: ").strip()

    age = prompt_positive_int("Age: ")
    height = prompt_positive_float("Height (cm): ")
    sex = prompt_choice("Biological sex:", SEX_CHOICES)
    starting_weight = prompt_positive_float("Starting body weight (kg): ")
    activity = prompt_choice("Activity level outside gym:", ACTIVITY_CHOICES)
    goal = prompt_choice("Fitness goal:", GOAL_CHOICES)

    sender_default = "automation.abhishekvinod@gmail.com"
    sender = input(f"Sender email [{sender_default}]: ").strip() or sender_default

    receiver_default = "abhishekvinod48@gmail.com"
    receiver = input(f"Receiver email [{receiver_default}]: ").strip() or receiver_default

    print("\nFor email to work, you need a Gmail App Password.")
    print("Create one at: https://myaccount.google.com/apppasswords")
    print("(Requires 2-Step Verification to be enabled on your Google account)")
    email_password = input("Gmail App Password (leave blank to skip): ").strip()

    # Write values to row 2
    values = [name, age, height, sex, starting_weight, activity, goal,
              sender, receiver, email_password]
    for col, val in enumerate(values, 1):
        ws.cell(row=2, column=col, value=val)

    # Create first body weight entry
    bw_ws = wb["Body_Weight"]
    bw_ws.append([datetime.date.today(), starting_weight])

    save_workbook(wb)
    print("\nProfile saved successfully!")
    print("====================================\n")


def load_profile(wb):
    """Read Config row 2 and return as a dict."""
    ws = wb["Config"]
    headers = SHEET_HEADERS["Config"]
    profile = {}
    for col, header in enumerate(headers, 1):
        profile[header] = ws.cell(row=2, column=col).value

    # Type conversions
    if profile["Age"] is not None:
        profile["Age"] = int(profile["Age"])
    if profile["Height_cm"] is not None:
        profile["Height_cm"] = float(profile["Height_cm"])
    if profile["Starting_Weight"] is not None:
        profile["Starting_Weight"] = float(profile["Starting_Weight"])

    return profile


def update_profile(wb):
    """Display current profile and optionally re-run setup."""
    profile = load_profile(wb)
    print("\n========== CURRENT PROFILE ==========")
    for key, val in profile.items():
        if key == "Email_Password":
            display = "****" if val else "(not set)"
        else:
            display = val if val is not None else "(not set)"
        print(f"  {key}: {display}")
    print("=====================================\n")

    choice = input("Update profile? (y/n): ").strip().lower()
    if choice == "y":
        setup_profile(wb)
