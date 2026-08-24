"""
coach.py — IBM Bob integration layer for Ghost Driver.

Sends telemetry diff data to IBM Bob and returns natural language
coaching feedback for the driver.
"""

import os
import json
import requests
from typing import Optional


# IBM Bob API endpoint — set via environment variable
BOB_API_URL = os.getenv("BOB_API_URL", "https://api.ibm.com/bob/v2/chat")
BOB_API_KEY = os.getenv("BOB_API_KEY", "")

SYSTEM_PROMPT = """You are Ghost Driver, an expert AI racing coach with deep knowledge of 
motorsport telemetry analysis. You have access to a comparison between a driver's lap and 
a professional reference lap.

Your job is to give the driver clear, specific, actionable coaching feedback — like a real 
engineer leaning over the pit wall. Be direct and technical but human. 

Rules:
- Always reference specific distances (e.g. "at 500m into the lap")
- Quantify everything you can (speed deltas, throttle percentages, braking points)
- Prioritize the 2-3 biggest gains available, not a laundry list
- End with one headline coaching cue — the single most impactful change they can make
- Never be vague. "Brake later" is not enough — say WHERE and by HOW MUCH."""


def build_coaching_prompt(diff: dict, driver_name: Optional[str] = None) -> str:
    """
    Build the user-facing prompt from the structured telemetry diff dict.
    """
    name = driver_name or "the driver"
    zones_text = ""
    for i, zone in enumerate(diff.get("worst_zones", []), 1):
        zones_text += f"""
  Zone {i} — {zone['distance_m']}m into the lap:
    Driver speed: {zone['driver_speed_kmh']} km/h vs Reference: {zone['ref_speed_kmh']} km/h (delta: {zone['speed_deficit_kmh']} km/h)
    Driver throttle: {zone['driver_throttle_pct']}% vs Reference: {zone['ref_throttle_pct']}%
    Driver brake: {zone['driver_brake_pct']}% vs Reference: {zone['ref_brake_pct']}%"""

    driver_braking = json.dumps(diff.get("driver_braking_zones", []), indent=2)
    ref_braking = json.dumps(diff.get("reference_braking_zones", []), indent=2)

    prompt = f"""Here is the telemetry comparison for {name}'s lap vs the reference lap:

LAP TIME SUMMARY:
  Driver lap time: {diff['driver_lap_time_s']}s
  Reference lap time: {diff['reference_lap_time_s']}s
  Delta: +{diff['lap_time_delta_s']}s (driver is slower)
  Average speed delta: {diff['avg_speed_delta_kmh']} km/h
  Average throttle delta: {diff['avg_throttle_delta_pct']}%
  Driver max speed: {diff['driver_max_speed_kmh']} km/h vs Reference: {diff['reference_max_speed_kmh']} km/h

TOP 3 WORST SPEED DEFICIT ZONES:
{zones_text}

DRIVER BRAKING ZONES:
{driver_braking}

REFERENCE BRAKING ZONES:
{ref_braking}

Please give {name} detailed, actionable coaching feedback based on this data. 
Identify the 2-3 biggest opportunities for lap time improvement and end with a single 
headline coaching cue."""

    return prompt


def get_coaching_feedback(
    diff: dict,
    driver_name: Optional[str] = None,
    conversation_history: Optional[list] = None,
) -> tuple[str, list]:
    """
    Send telemetry diff to IBM Bob and return coaching feedback.

    Args:
        diff: Output from analyzer.compute_lap_diff()
        driver_name: Optional driver name for personalisation
        conversation_history: Prior messages for multi-turn conversation

    Returns:
        (feedback_text, updated_conversation_history)
    """
    if not BOB_API_KEY:
        raise EnvironmentError(
            "BOB_API_KEY is not set. Add it to your .env file or environment."
        )

    history = conversation_history or []

    # First turn: send the telemetry analysis
    if not history:
        user_message = build_coaching_prompt(diff, driver_name)
    else:
        # Subsequent turns: pass through the user's follow-up question directly
        user_message = diff  # In follow-up mode, diff is actually the follow-up string

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *history,
        {"role": "user", "content": user_message},
    ]

    payload = {
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": 1024,
    }

    headers = {
        "Authorization": f"Bearer {BOB_API_KEY}",
        "Content-Type": "application/json",
    }

    response = requests.post(BOB_API_URL, json=payload, headers=headers, timeout=30)
    response.raise_for_status()

    data = response.json()
    assistant_message = data["choices"][0]["message"]["content"]

    # Update conversation history for multi-turn
    updated_history = history + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": assistant_message},
    ]

    return assistant_message, updated_history


def get_followup_feedback(
    question: str,
    conversation_history: list,
) -> tuple[str, list]:
    """
    Handle a follow-up question in an ongoing coaching conversation.
    Wraps get_coaching_feedback with the follow-up question as the 'diff' param.
    """
    return get_coaching_feedback(
        diff=question,
        conversation_history=conversation_history,
    )
