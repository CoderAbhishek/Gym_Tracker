"""Static data: MET values, activity multipliers, and sheet definitions."""

import os

EXCEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gym_tracker_data.xlsx")

# MET values for common exercises (Metabolic Equivalent of Task)
MET_VALUES = {
    "bench press": 5.0,
    "incline bench press": 5.0,
    "dumbbell press": 5.0,
    "squat": 6.0,
    "front squat": 6.0,
    "deadlift": 6.0,
    "romanian deadlift": 6.0,
    "overhead press": 5.0,
    "barbell row": 5.0,
    "bent over row": 5.0,
    "pull up": 8.0,
    "chin up": 8.0,
    "lat pulldown": 4.5,
    "bicep curl": 3.5,
    "hammer curl": 3.5,
    "tricep extension": 3.5,
    "tricep pushdown": 3.5,
    "leg press": 5.5,
    "leg curl": 4.0,
    "leg extension": 4.0,
    "lunges": 5.0,
    "calf raise": 3.5,
    "lateral raise": 3.5,
    "face pull": 3.5,
    "plank": 3.0,
    "push up": 3.8,
    "dips": 5.0,
    "running": 9.8,
    "cycling": 7.5,
    "rowing": 7.0,
    "jump rope": 10.0,
    "default": 5.0,
}

# Activity level multipliers for TDEE calculation
ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "lightly active": 1.375,
    "moderately active": 1.55,
}

ACTIVITY_CHOICES = ["sedentary", "lightly active", "moderately active"]
GOAL_CHOICES = ["lose weight", "maintain", "gain muscle"]
SEX_CHOICES = ["Male", "Female"]

# Sheet headers — single source of truth
SHEET_HEADERS = {
    "Config": [
        "Name", "Age", "Height_cm", "Sex", "Starting_Weight",
        "Activity_Level", "Fitness_Goal", "Sender_Email",
        "Receiver_Email", "Email_Password",
    ],
    "Workouts": [
        "Date", "Exercise", "Sets", "Reps", "Weight_kg",
        "Volume", "Duration_min", "Is_PR",
    ],
    "Body_Weight": ["Date", "Weight"],
    "Calories_Consumed": ["Date", "Calories"],
    "Weekly_Summary": [
        "Week_Start", "Week_End", "Total_Sessions", "Total_Volume",
        "New_PRs", "Start_Weight", "End_Weight", "Calories_Burned_Gym",
        "BMR_Week", "Calories_Consumed", "Net_Surplus_Deficit", "Trend",
    ],
}
