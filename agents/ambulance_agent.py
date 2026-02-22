"""
VitalGrid — Ambulance Operator Agent
Autonomous ambulance agent that checks fleet status, calculates ETA, and manages dispatch.
Parameterized so multiple instances (Ambulance A, B, etc.) can be created.
"""

import time
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from zyndai_agent.agent import ZyndAIAgent, AgentConfig
from zyndai_agent.message import AgentMessage
from config import (
    ZYND_API_KEY, REGISTRY_URL,
    DELAY_AMBULANCE_FLEET, DELAY_AMBULANCE_ROUTE, DELAY_AMBULANCE_DISPATCH,
    DELAY_GEMINI
)
from agents.gemini_helper import generate_reasoning

# Module-level log callback
log_callback = None


def log(message, source="ambulance"):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {message}")
    if log_callback:
        log_callback(message, source)


class AmbulanceOperatorAgent:
    """
    Ambulance agent that manages fleet dispatch with constraint checking.
    Can be instantiated multiple times with different configs.
    """

    def __init__(self, name, short_id, port, config_dir, default_state, log_source="ambulance"):
        self.name = name
        self.short_id = short_id
        self.log_source = log_source
        self.port = port

        self.state = dict(default_state)
        self.default_state = dict(default_state)
        self.unit_counter = 0

        log(f"[{short_id}] Initializing {name}...", self.log_source)

        self.agent = ZyndAIAgent(AgentConfig(
            name=f"VitalGrid {name}",
            description=f"Ambulance Operator | {name} | EMS Fleet | Emergency dispatch",
            capabilities={"ambulance": True, "ems": True, "emergency": True, "dispatch": True, "vitalgrid": True},
            webhook_port=port,
            registry_url=REGISTRY_URL,
            api_key=ZYND_API_KEY,
            config_dir=config_dir,
        ))

        self.agent.set_custom_agent(self._handle_request)
        self.agent.add_message_handler(self._handle_message)

    def _handle_message(self, message: AgentMessage, *args, **kwargs):
        log(f"[{self.short_id}] 📩 Incoming dispatch request from {message.sender_id[:20]}...", self.log_source)
        try:
            data = json.loads(message.content) if isinstance(message.content, str) else message.content
        except (json.JSONDecodeError, TypeError):
            data = {"raw": str(message.content)}

        result = self._evaluate_dispatch(data)
        self.agent.set_response(message.message_id, json.dumps(result))

    def _handle_request(self, prompt: str) -> str:
        try:
            data = json.loads(prompt)
        except (json.JSONDecodeError, TypeError):
            data = {"raw": prompt}
        return json.dumps(self._evaluate_dispatch(data))

    def _calculate_eta(self, distance_km: float) -> float:
        speed = self.state["avg_speed_kmph"]
        return round((distance_km / speed) * 60, 1)

    def _evaluate_dispatch(self, emergency: dict) -> dict:
        patient_id = emergency.get("patient_id", "UNKNOWN")

        # Step 1: Query fleet status
        log(f"[{self.short_id}] 🔍 Querying fleet management system...", self.log_source)
        time.sleep(DELAY_AMBULANCE_FLEET)

        available = self.state["available_units"]
        equipment = self.state.get("equipment", [])
        total_units = self.default_state["available_units"]

        log(f"[{self.short_id}]   → Units: {available}/{total_units} available | Equipment: {', '.join(equipment)}", self.log_source)

        # Step 2: Calculate optimal route
        distance = emergency.get("location_km", self.state.get("base_location_km", 5))
        log(f"[{self.short_id}] 🗺️ Calculating optimal route ({distance}km)...", self.log_source)
        time.sleep(DELAY_AMBULANCE_ROUTE)
        eta = self._calculate_eta(float(distance))
        log(f"[{self.short_id}]   → ETA: {eta} minutes at {self.state['avg_speed_kmph']} km/h", self.log_source)

        # Decision: check availability
        if available <= 0:
            reason = f"All ambulance units currently deployed ({available}/{total_units})"
            log(f"[{self.short_id}] ❌ REJECT: {reason}", self.log_source)

            reasoning = generate_reasoning(
                self.name, "REJECT",
                {"available_units": available, "total": total_units, "patient": patient_id}
            )
            time.sleep(DELAY_GEMINI)
            log(f"[{self.short_id}] 💭 AI Reasoning: {reasoning}", self.log_source)

            return {
                "agent": self.short_id,
                "agent_name": self.name,
                "decision": "REJECT",
                "reason": reason,
                "ai_reasoning": reasoning,
                "available_units": available,
            }

        # Check ETA threshold (>30 min is too far)
        if eta > 30:
            reason = f"ETA too long ({eta}min) — patient at risk"
            log(f"[{self.short_id}] ❌ REJECT: {reason}", self.log_source)
            reasoning = generate_reasoning(self.name, "REJECT", {"eta": eta, "distance": distance})
            time.sleep(DELAY_GEMINI)
            log(f"[{self.short_id}] 💭 AI Reasoning: {reasoning}", self.log_source)
            return {
                "agent": self.short_id,
                "agent_name": self.name,
                "decision": "REJECT",
                "reason": reason,
                "ai_reasoning": reasoning,
            }

        # Step 3: Dispatch unit
        self.unit_counter += 1
        unit_id = f"AMB-{self.short_id[-1]}{self.unit_counter}"
        log(f"[{self.short_id}] 🚑 Dispatching unit {unit_id}...", self.log_source)
        time.sleep(DELAY_AMBULANCE_DISPATCH)

        self.state["available_units"] -= 1

        log(f"[{self.short_id}] ✅ ACCEPT: Unit {unit_id} dispatched | ETA: {eta}min", self.log_source)

        reasoning = generate_reasoning(
            self.name, "ACCEPT",
            {"unit_id": unit_id, "eta": eta, "equipment": equipment, "patient": patient_id}
        )
        time.sleep(DELAY_GEMINI)
        log(f"[{self.short_id}] 💭 AI Reasoning: {reasoning}", self.log_source)

        return {
            "agent": self.short_id,
            "agent_name": self.name,
            "decision": "ACCEPT",
            "unit_id": unit_id,
            "eta_minutes": eta,
            "equipment": equipment,
            "units_remaining": self.state["available_units"],
            "ai_reasoning": reasoning,
        }

    # ── State Management ──
    def get_state(self):
        return dict(self.state)

    def set_state(self, overrides):
        self.state.update(overrides)

    def reset_state(self):
        self.state = dict(self.default_state)
        self.unit_counter = 0

    def start(self):
        log(f"[{self.short_id}] {self.name} ONLINE at port {self.port}", self.log_source)
        log(f"[{self.short_id}]   Units: {self.state['available_units']} | Equipment: {', '.join(self.state.get('equipment', []))}", self.log_source)
