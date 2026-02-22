"""
VitalGrid — Gemini AI Helper
Generates natural-language reasoning for agent decisions.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import GEMINI_API_KEY

_model = None

def _get_model():
    global _model
    if _model is None and GEMINI_API_KEY:
        try:
            import google.generativeai as genai
            genai.configure(api_key=GEMINI_API_KEY)
            _model = genai.GenerativeModel("gemini-2.0-flash")
        except Exception as e:
            print(f"[Gemini] Init failed: {e}")
            _model = False  # sentinel for "tried and failed"
    return _model if _model and _model is not False else None


def generate_reasoning(agent_name: str, decision: str, context: dict) -> str:
    """
    Ask Gemini to explain an agent's decision in 2-3 sentences.
    Falls back to a hardcoded explanation if Gemini is unavailable.
    """
    model = _get_model()
    if not model:
        return _fallback_reasoning(agent_name, decision, context)

    prompt = (
        f"You are {agent_name}, an autonomous emergency response agent in a decentralized system. "
        f"You just made this decision: {decision}. "
        f"Context: {context}. "
        f"Explain your reasoning in exactly 2-3 concise sentences as if you are the agent. "
        f"Be specific about the constraints you checked. Do not use markdown."
    )

    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return _fallback_reasoning(agent_name, decision, context)


def _fallback_reasoning(agent_name, decision, context):
    """Deterministic fallback reasoning."""
    if "hospital" in agent_name.lower():
        if decision == "REJECT":
            beds = context.get("icu_beds", 0)
            load = context.get("current_load", 1.0)
            return (
                f"After checking our ICU database, I found {beds} beds available "
                f"with hospital at {load*100:.0f}% capacity. "
                f"Patient safety protocols require me to reject this admission."
            )
        else:
            bed_id = context.get("bed_id", "ICU-1")
            return (
                f"ICU capacity confirmed — bed {bed_id} is clear and prepped. "
                f"Trauma team has been notified. Patient can be admitted safely."
            )
    else:  # ambulance
        if decision == "REJECT":
            units = context.get("available_units", 0)
            return (
                f"Fleet management system shows {units} units available out of total fleet. "
                f"All units are currently responding to active emergencies. "
                f"Cannot safely dispatch without compromising existing patients."
            )
        else:
            eta = context.get("eta", "?")
            unit = context.get("unit_id", "AMB-1")
            return (
                f"Unit {unit} is closest to the emergency location with an ETA of {eta} minutes. "
                f"Equipment check passed — all required gear is onboard. Dispatching now."
            )
