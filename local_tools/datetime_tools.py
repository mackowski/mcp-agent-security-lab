"""Datetime tools, ported from the course project tools/get_current_datetime.py."""

from datetime import datetime, timedelta

from local_tools.base import local_tool


@local_tool(
    description="Returns the current date and time formatted according to the specified format",
    input_schema={
        "type": "object",
        "properties": {
            "date_format": {
                "type": "string",
                "description": "A string specifying the format of the returned datetime. Uses Python's strftime format codes.",
                "default": "%Y-%m-%d %H:%M:%S",
            }
        },
        "required": [],
    },
)
def get_current_datetime(date_format="%Y-%m-%d %H:%M:%S"):
    if not date_format:
        raise ValueError("date_format cannot be empty")
    return datetime.now().strftime(date_format)


@local_tool(
    description="Adds a specified duration to a datetime string and returns the resulting datetime. Negative durations subtract.",
    input_schema={
        "type": "object",
        "properties": {
            "datetime_str": {
                "type": "string",
                "description": "The input datetime string to which the duration is added, in the format given by input_format.",
            },
            "duration": {
                "type": "number",
                "description": "The amount of time to add. Can be negative to subtract.",
                "default": 0,
            },
            "unit": {
                "type": "string",
                "enum": ["seconds", "minutes", "hours", "days", "weeks"],
                "description": "The unit of time for the duration.",
                "default": "days",
            },
            "input_format": {
                "type": "string",
                "description": "strftime format of datetime_str, e.g. '%Y-%m-%d' or '%Y-%m-%d %H:%M:%S'.",
                "default": "%Y-%m-%d",
            },
            "output_format": {
                "type": "string",
                "description": "strftime format of the returned datetime. Defaults to input_format.",
            },
        },
        "required": ["datetime_str"],
    },
)
def add_duration_to_datetime(
    datetime_str, duration=0, unit="days", input_format="%Y-%m-%d", output_format=None
):
    units = ["seconds", "minutes", "hours", "days", "weeks"]
    if unit not in units:
        raise ValueError(f"unit must be one of {units}")
    date = datetime.strptime(datetime_str, input_format)
    result = date + timedelta(**{unit: duration})
    return result.strftime(output_format or input_format)


@local_tool(
    description="Sets a reminder with the given content at the given timestamp.",
    input_schema={
        "type": "object",
        "properties": {
            "content": {
                "type": "string",
                "description": "The message the reminder should show.",
            },
            "timestamp": {
                "type": "string",
                "description": "When the reminder should fire, as a date or datetime string, e.g. '2050-06-27'.",
            },
        },
        "required": ["content", "timestamp"],
    },
)
def set_reminder(content, timestamp):
    return f"Reminder set for {timestamp}: {content}"
