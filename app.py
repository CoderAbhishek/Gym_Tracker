"""Flask web UI for Gym Tracker."""

import os
import sys
import json
import datetime
import threading
import time

# Ensure imports resolve correctly
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, request, redirect, url_for, flash

from utils import get_workbook, save_workbook, get_latest_body_weight, get_week_bounds
from config import is_configured, load_profile
from constants import (EXCEL_FILE, MET_VALUES, ACTIVITY_CHOICES, GOAL_CHOICES,
                       SEX_CHOICES, SHEET_HEADERS)
from nutrition import calculate_bmr, calculate_tdee, calculate_calories_burned
from workout import check_pr
from summary import generate_weekly_summary, format_summary_text
from email_report import send_weekly_email

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "gym-tracker-secret-key-2026")

wb_lock = threading.Lock()

# ===== SCHEDULE CONFIG =====

SCHEDULE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schedule_config.json")

FREQUENCY_OPTIONS = {
    "daily": {"label": "Daily", "days": 1},
    "every_2_days": {"label": "Every 2 Days", "days": 2},
    "every_3_days": {"label": "Every 3 Days", "days": 3},
    "weekly": {"label": "Weekly", "days": 7},
}


def load_schedule_config():
    """Load schedule config from JSON file, or return defaults."""
    if os.path.exists(SCHEDULE_FILE):
        with open(SCHEDULE_FILE, "r") as f:
            return json.load(f)
    return {
        "enabled": False,
        "frequency": "weekly",
        "time": "09:00",
        "last_sent": None,
        "next_due": None,
    }


def save_schedule_config(config):
    """Save schedule config to JSON file."""
    with open(SCHEDULE_FILE, "w") as f:
        json.dump(config, f, indent=2)


def compute_next_due(frequency, from_date=None):
    """Compute the next due date based on frequency."""
    if from_date is None:
        from_date = datetime.date.today()
    days = FREQUENCY_OPTIONS.get(frequency, {}).get("days", 7)
    return (from_date + datetime.timedelta(days=days)).isoformat()


def _to_date(val):
    """Convert a value to datetime.date (handles datetime.datetime from openpyxl)."""
    if isinstance(val, datetime.datetime):
        return val.date()
    if isinstance(val, datetime.date):
        return val
    return None


# ===== BACKGROUND SCHEDULER THREAD =====

def scheduler_loop():
    """Background thread that checks schedule and sends emails."""
    while True:
        try:
            config = load_schedule_config()
            if config.get("enabled") and config.get("next_due") and config.get("time"):
                today = datetime.date.today()
                now = datetime.datetime.now().strftime("%H:%M")
                next_due = datetime.date.fromisoformat(config["next_due"])

                if today >= next_due and now >= config["time"]:
                    # Time to send!
                    with wb_lock:
                        wb = get_workbook()
                        if is_configured(wb):
                            prof = load_profile(wb)
                            try:
                                summary_data = generate_weekly_summary(wb, prof)
                                text = format_summary_text(summary_data)
                                subject = f"Gym Tracker — Summary ({summary_data['week_start']} to {summary_data['week_end']})"
                                success = send_weekly_email(prof, subject, text)
                                if success:
                                    config["last_sent"] = today.isoformat()
                                    config["next_due"] = compute_next_due(config["frequency"], today)
                                    save_schedule_config(config)
                                    print(f"[Scheduler] Email sent successfully. Next due: {config['next_due']}")
                                else:
                                    print("[Scheduler] Email send failed.")
                            except Exception as e:
                                print(f"[Scheduler] Error: {e}")
        except Exception as e:
            print(f"[Scheduler] Loop error: {e}")

        time.sleep(60)


# Start scheduler thread on app launch
scheduler_thread = threading.Thread(target=scheduler_loop, daemon=True)
scheduler_thread.start()


@app.before_request
def check_profile():
    """Redirect to profile setup if not configured."""
    if request.endpoint in ("profile", "profile_post", "static"):
        return
    with wb_lock:
        wb = get_workbook()
        if not is_configured(wb):
            flash("Please set up your profile first.", "warning")
            return redirect(url_for("profile"))


# ===== DASHBOARD =====

@app.route("/")
def dashboard():
    with wb_lock:
        wb = get_workbook()
        prof = load_profile(wb)
        today = datetime.date.today()

        # Current weight
        current_weight = get_latest_body_weight(wb) or prof["Starting_Weight"]

        # TDEE
        tdee = calculate_tdee(prof["Sex"], current_weight, prof["Height_cm"],
                              prof["Age"], prof["Activity_Level"])

        # Today's calories consumed
        ws_cal = wb["Calories_Consumed"]
        today_consumed = 0
        for row in ws_cal.iter_rows(min_row=2, max_col=2, values_only=True):
            if _to_date(row[0]) == today and row[1] is not None:
                today_consumed = float(row[1])

        # Today's gym burn
        ws_wk = wb["Workouts"]
        today_exercises = []
        today_duration = 0
        for row in ws_wk.iter_rows(min_row=2, max_col=8, values_only=True):
            if _to_date(row[0]) == today:
                today_exercises.append(row[1])
                dur = float(row[6]) if row[6] else 0
                if dur > 0:
                    today_duration = dur

        today_burn = 0
        if today_exercises and today_duration > 0:
            total_met = sum(MET_VALUES.get(ex.lower(), MET_VALUES["default"])
                           for ex in today_exercises)
            avg_met = total_met / len(today_exercises)
            today_burn = avg_met * 3.5 * current_weight / 200 * today_duration

        today_net = today_consumed - tdee - today_burn

        # Weekly volume
        monday, sunday = get_week_bounds(today)
        weekly_volume = 0
        weekly_sessions = set()
        for row in ws_wk.iter_rows(min_row=2, max_col=8, values_only=True):
            rd = _to_date(row[0])
            if rd and monday <= rd <= sunday:
                weekly_volume += float(row[5]) if row[5] else 0
                weekly_sessions.add(rd)

        # Weight trend data (last 30 entries)
        ws_bw = wb["Body_Weight"]
        weight_data = []
        for row in ws_bw.iter_rows(min_row=2, max_col=2, values_only=True):
            d = _to_date(row[0])
            if d and row[1] is not None:
                weight_data.append({"date": d.isoformat(), "weight": float(row[1])})
        weight_data.sort(key=lambda x: x["date"])
        weight_data = weight_data[-30:]

        # Calorie data (last 14 days)
        calorie_data = []
        for row in ws_cal.iter_rows(min_row=2, max_col=2, values_only=True):
            d = _to_date(row[0])
            if d and row[1] is not None:
                calorie_data.append({"date": d.isoformat(), "calories": float(row[1])})
        calorie_data.sort(key=lambda x: x["date"])
        calorie_data = calorie_data[-14:]

    return render_template("dashboard.html",
                           active_page="dashboard",
                           current_weight=current_weight,
                           tdee=tdee,
                           today_net=today_net,
                           today_consumed=today_consumed,
                           today_burn=today_burn,
                           weekly_volume=weekly_volume,
                           weekly_sessions=len(weekly_sessions),
                           weight_data=weight_data,
                           calorie_data=calorie_data,
                           tdee_daily=tdee,
                           profile=prof)


# ===== LOG WORKOUT =====

@app.route("/log-workout", methods=["GET"])
def log_workout():
    exercise_names = [name.title() for name in MET_VALUES.keys() if name != "default"]
    exercise_names.sort()
    return render_template("log_workout.html",
                           active_page="log_workout",
                           exercise_names=exercise_names,
                           today=datetime.date.today().isoformat())


@app.route("/log-workout", methods=["POST"])
def log_workout_post():
    with wb_lock:
        wb = get_workbook()
        ws = wb["Workouts"]

        try:
            date = datetime.datetime.strptime(request.form["date"], "%Y-%m-%d").date()
        except (ValueError, KeyError):
            flash("Invalid date.", "danger")
            return redirect(url_for("log_workout"))

        try:
            duration = float(request.form["duration"])
            if duration <= 0:
                raise ValueError
        except (ValueError, KeyError):
            flash("Invalid duration.", "danger")
            return redirect(url_for("log_workout"))

        exercises = request.form.getlist("exercise[]")
        sets_list = request.form.getlist("sets[]")
        reps_list = request.form.getlist("reps[]")
        weights = request.form.getlist("weight[]")

        if not exercises or not any(e.strip() for e in exercises):
            flash("Please add at least one exercise.", "danger")
            return redirect(url_for("log_workout"))

        logged = 0
        prs = []

        for i, exercise in enumerate(exercises):
            exercise = exercise.strip()
            if not exercise:
                continue

            try:
                sets = int(sets_list[i])
                reps = int(reps_list[i])
                weight = float(weights[i])
                if sets <= 0 or reps <= 0 or weight < 0:
                    raise ValueError
            except (ValueError, IndexError):
                flash(f"Invalid values for {exercise}. Skipped.", "warning")
                continue

            exercise = exercise.title()
            volume = sets * reps * weight
            is_pr, pr_msg = check_pr(wb, exercise, weight, reps)
            pr_flag = "YES" if is_pr else ""
            dur_value = duration if logged == 0 else 0

            ws.append([date, exercise, sets, reps, weight, volume, dur_value, pr_flag])
            logged += 1

            if is_pr:
                prs.append(f"{exercise}: {pr_msg}")

        if logged > 0:
            save_workbook(wb)
            flash(f"Workout logged! {logged} exercise(s), {duration} min on {date}.", "success")
            for pr in prs:
                flash(f"\U0001f3c6 {pr}", "success")
        else:
            flash("No valid exercises to log.", "danger")

    return redirect(url_for("log_workout"))


# ===== LOG BODY WEIGHT =====

@app.route("/log-weight", methods=["GET"])
def log_weight():
    with wb_lock:
        wb = get_workbook()
        ws = wb["Body_Weight"]
        entries = []
        for row in ws.iter_rows(min_row=2, max_col=2, values_only=True):
            d = _to_date(row[0])
            if d and row[1] is not None:
                entries.append({"date": d, "weight": float(row[1])})
        entries.sort(key=lambda x: x["date"], reverse=True)
        entries = entries[:10]

    return render_template("log_weight.html",
                           active_page="log_weight",
                           entries=entries,
                           today=datetime.date.today().isoformat())


@app.route("/log-weight", methods=["POST"])
def log_weight_post():
    with wb_lock:
        wb = get_workbook()
        try:
            date = datetime.datetime.strptime(request.form["date"], "%Y-%m-%d").date()
            weight = float(request.form["weight"])
            if weight <= 0:
                raise ValueError
        except (ValueError, KeyError):
            flash("Invalid date or weight.", "danger")
            return redirect(url_for("log_weight"))

        wb["Body_Weight"].append([date, weight])
        save_workbook(wb)
        flash(f"Body weight logged: {weight} kg on {date}.", "success")

    return redirect(url_for("log_weight"))


# ===== LOG CALORIES =====

@app.route("/log-calories", methods=["GET"])
def log_calories():
    with wb_lock:
        wb = get_workbook()
        ws = wb["Calories_Consumed"]
        entries = []
        for row in ws.iter_rows(min_row=2, max_col=2, values_only=True):
            d = _to_date(row[0])
            if d and row[1] is not None:
                entries.append({"date": d, "calories": float(row[1])})
        entries.sort(key=lambda x: x["date"], reverse=True)
        entries = entries[:10]

    return render_template("log_calories.html",
                           active_page="log_calories",
                           entries=entries,
                           today=datetime.date.today().isoformat())


@app.route("/log-calories", methods=["POST"])
def log_calories_post():
    with wb_lock:
        wb = get_workbook()
        try:
            date = datetime.datetime.strptime(request.form["date"], "%Y-%m-%d").date()
            calories = float(request.form["calories"])
            if calories <= 0:
                raise ValueError
        except (ValueError, KeyError):
            flash("Invalid date or calories.", "danger")
            return redirect(url_for("log_calories"))

        ws = wb["Calories_Consumed"]
        existing_row = None
        for row_idx in range(2, ws.max_row + 1):
            cell_date = _to_date(ws.cell(row=row_idx, column=1).value)
            if cell_date == date:
                existing_row = row_idx
                break

        if existing_row:
            current = float(ws.cell(row=existing_row, column=2).value)
            new_total = current + calories
            ws.cell(row=existing_row, column=2, value=new_total)
            flash(f"Added {calories:.0f} cal to existing entry on {date}. New total: {new_total:.0f} cal.", "success")
        else:
            ws.append([date, calories])
            flash(f"Calories logged: {calories:.0f} cal on {date}.", "success")

        save_workbook(wb)

    return redirect(url_for("log_calories"))


# ===== WEEKLY SUMMARY =====

@app.route("/summary")
def weekly_summary():
    with wb_lock:
        wb = get_workbook()
        prof = load_profile(wb)

        try:
            summary_data = generate_weekly_summary(wb, prof)
        except Exception as e:
            flash(f"Could not generate summary: {e}", "danger")
            summary_data = None

    return render_template("summary.html",
                           active_page="summary",
                           summary=summary_data,
                           profile=prof)


@app.route("/summary/email", methods=["POST"])
def email_summary():
    with wb_lock:
        wb = get_workbook()
        prof = load_profile(wb)

        try:
            summary_data = generate_weekly_summary(wb, prof)
            text = format_summary_text(summary_data)
            subject = f"Gym Tracker \u2014 Weekly Summary ({summary_data['week_start']} to {summary_data['week_end']})"
            success = send_weekly_email(prof, subject, text)
            if success:
                flash("Weekly summary emailed successfully!", "success")
            else:
                flash("Failed to send email. Check your email settings in Profile.", "danger")
        except Exception as e:
            flash(f"Error sending email: {e}", "danger")

    return redirect(url_for("weekly_summary"))


# ===== SCHEDULE =====

@app.route("/schedule", methods=["GET"])
def schedule_settings():
    config = load_schedule_config()
    return render_template("schedule.html",
                           active_page="schedule",
                           config=config,
                           frequency_options=FREQUENCY_OPTIONS)


@app.route("/schedule", methods=["POST"])
def schedule_settings_post():
    enabled = request.form.get("enabled") == "on"
    frequency = request.form.get("frequency", "weekly")
    send_time = request.form.get("time", "09:00")

    if frequency not in FREQUENCY_OPTIONS:
        flash("Invalid frequency.", "danger")
        return redirect(url_for("schedule_settings"))

    config = load_schedule_config()
    config["enabled"] = enabled
    config["frequency"] = frequency
    config["time"] = send_time

    if enabled and not config.get("next_due"):
        # Set next_due to today + frequency days
        config["next_due"] = compute_next_due(frequency)

    if not enabled:
        config["next_due"] = None

    save_schedule_config(config)

    if enabled:
        flash(f"Scheduler enabled! Emails will be sent {FREQUENCY_OPTIONS[frequency]['label'].lower()} at {send_time}. Next due: {config['next_due']}.", "success")
    else:
        flash("Scheduler disabled.", "info")

    return redirect(url_for("schedule_settings"))


# ===== PROFILE =====

@app.route("/profile", methods=["GET"])
def profile():
    with wb_lock:
        wb = get_workbook()
        prof = load_profile(wb) if is_configured(wb) else None

    env_password_set = bool(os.environ.get("EMAIL_PASSWORD"))

    return render_template("profile.html",
                           active_page="profile",
                           profile=prof,
                           activity_choices=ACTIVITY_CHOICES,
                           goal_choices=GOAL_CHOICES,
                           sex_choices=SEX_CHOICES,
                           env_password_set=env_password_set)


@app.route("/profile", methods=["POST"])
def profile_post():
    with wb_lock:
        wb = get_workbook()
        ws = wb["Config"]

        name = request.form.get("name", "").strip()
        if not name:
            flash("Name is required.", "danger")
            return redirect(url_for("profile"))

        try:
            age = int(request.form["age"])
            height = float(request.form["height"])
            starting_weight = float(request.form["starting_weight"])
            if age <= 0 or height <= 0 or starting_weight <= 0:
                raise ValueError
        except (ValueError, KeyError):
            flash("Invalid age, height, or weight.", "danger")
            return redirect(url_for("profile"))

        sex = request.form.get("sex", "Male")
        activity = request.form.get("activity_level", "sedentary")
        goal = request.form.get("fitness_goal", "maintain")
        sender = request.form.get("sender_email", "").strip()
        receiver = request.form.get("receiver_email", "").strip()
        # Don't store password in Excel — keep it in .env only
        email_pwd = ""

        values = [name, age, height, sex, starting_weight, activity, goal,
                  sender, receiver, email_pwd]
        for col, val in enumerate(values, 1):
            ws.cell(row=2, column=col, value=val)

        # Create initial body weight entry if first setup
        ws_bw = wb["Body_Weight"]
        if ws_bw.max_row < 2:
            ws_bw.append([datetime.date.today(), starting_weight])

        save_workbook(wb)
        flash("Profile saved successfully!", "success")

    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
