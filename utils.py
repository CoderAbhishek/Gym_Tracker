"""Shared helpers: workbook I/O, date parsing, input validation."""

import os
import datetime
import openpyxl
from constants import EXCEL_FILE, SHEET_HEADERS


def get_workbook():
    """Load existing workbook or create a new one with all required sheets."""
    if os.path.exists(EXCEL_FILE):
        wb = openpyxl.load_workbook(EXCEL_FILE)
    else:
        wb = openpyxl.Workbook()
        # Remove default sheet
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]
    ensure_sheets_exist(wb)
    save_workbook(wb)
    return wb


def ensure_sheets_exist(wb):
    """Create any missing sheets with their header rows."""
    for sheet_name, headers in SHEET_HEADERS.items():
        if sheet_name not in wb.sheetnames:
            ws = wb.create_sheet(sheet_name)
            for col, header in enumerate(headers, 1):
                ws.cell(row=1, column=col, value=header)


def save_workbook(wb):
    """Save workbook with error handling for locked files."""
    try:
        wb.save(EXCEL_FILE)
    except PermissionError:
        print("\n[ERROR] Cannot save — please close gym_tracker_data.xlsx in Excel and try again.")
    except Exception as e:
        print(f"\n[ERROR] Failed to save workbook: {e}")


def parse_date(user_input):
    """Parse date from user input. Accepts 'today' or YYYY-MM-DD format."""
    user_input = user_input.strip().lower()
    if user_input == "today":
        return datetime.date.today()
    try:
        return datetime.datetime.strptime(user_input, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Invalid date format. Use 'today' or YYYY-MM-DD (e.g. 2026-04-07).")


def get_latest_body_weight(wb):
    """Return the most recent body weight entry, or None if no entries exist."""
    ws = wb["Body_Weight"]
    last_weight = None
    for row in ws.iter_rows(min_row=2, max_col=2, values_only=True):
        if row[1] is not None:
            last_weight = float(row[1])
    return last_weight


def get_week_bounds(ref_date):
    """Return (monday, sunday) of the week containing ref_date."""
    monday = ref_date - datetime.timedelta(days=ref_date.weekday())
    sunday = monday + datetime.timedelta(days=6)
    return monday, sunday


def prompt_positive_int(message):
    """Keep prompting until the user enters a positive integer."""
    while True:
        try:
            value = int(input(message))
            if value > 0:
                return value
            print("Please enter a positive number.")
        except ValueError:
            print("Please enter a valid integer.")


def prompt_positive_float(message):
    """Keep prompting until the user enters a positive float."""
    while True:
        try:
            value = float(input(message))
            if value > 0:
                return value
            print("Please enter a positive number.")
        except ValueError:
            print("Please enter a valid number.")


def prompt_non_negative_float(message):
    """Keep prompting until the user enters a non-negative float."""
    while True:
        try:
            value = float(input(message))
            if value >= 0:
                return value
            print("Please enter zero or a positive number.")
        except ValueError:
            print("Please enter a valid number.")


def prompt_choice(message, choices):
    """Display numbered options and return the selected choice string."""
    print(message)
    for i, choice in enumerate(choices, 1):
        print(f"  {i}. {choice}")
    while True:
        try:
            idx = int(input("Enter choice number: "))
            if 1 <= idx <= len(choices):
                return choices[idx - 1]
            print(f"Please enter a number between 1 and {len(choices)}.")
        except ValueError:
            print("Please enter a valid number.")


def prompt_date(message="Enter date (YYYY-MM-DD or 'today'): "):
    """Keep prompting until the user enters a valid date."""
    while True:
        try:
            return parse_date(input(message))
        except ValueError as e:
            print(e)
