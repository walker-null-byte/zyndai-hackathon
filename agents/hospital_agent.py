"""
VitalGrid — Hospital Gatekeeper Agent
Autonomous hospital agent that checks ICU capacity, trauma level, and load.
Parameterized so multiple instances (Hospital A, B, etc.) can be created.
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
    DELAY_HOSPITAL_CHECK_DB, DELAY_HOSPITAL_EVALUATE, DELAY_HOSPITAL_RESERVE,
    DELAY_GEMINI
)
from agents.gemini_helper import generate_reasoning

# Module-level log callback (set by launcher)
log_callback = None


def log(message, source="hospital"):
    ts = time.strftime("%H:%M:%S")
    tag = f"[{ts}]"
    print(f"{tag} {message}")
    if log_callback:
        log_callback(message, source)


class HospitalGatekeeperAgent:
    """
    Hospital agent that evaluates emergency requests against real constraints.
    Can be instantiated multiple times with different configs.
    """

    def __init__(self, name, short_id, port, config_dir, default_state, log_source="hospital"):
        self.name = name
        self.short_id = short_id
        self.log_source = log_source
        self.port = port

        # Mutable state
        self.state = dict(default_state)
        self.default_state = dict(default_state)
        self.bed_counter = 0

        log(f"[{short_id}] Initializing {name}...", self.log_source)

        # ZyndAI agent
        self.agent = ZyndAIAgent(AgentConfig(
            name=f"VitalGrid {name}",
            description=f"Hospital Gatekeeper | {name} | Trauma Level {default_state.get('trauma_level', 1)} | ICU capacity",
            capabilities={"hospital": True, "icu": True, "emergency": True, "trauma": True, "vitalgrid": True},
            webhook_port=port,
            registry_url=REGISTRY_URL,
            api_key=ZYND_API_KEY,
            config_dir=config_dir,
        ))

        self.agent.set_custom_agent(self._handle_request)
        self.agent.add_message_handler(self._handle_message)

    def _handle_message(self, message: AgentMessage, *args, **kwargs):
        log(f"[{self.short_id}] 📩 Incoming request from {message.sender_id[:20]}...", self.log_source)
        try:
            data = json.loads(message.content) if isinstance(message.content, str) else message.content
        except (json.JSONDecodeError, TypeError):
            data = {"raw": str(message.content)}

        result = self._evaluate_emergency(data)
        self.agent.set_response(message.message_id, json.dumps(result))

    def _handle_request(self, prompt: str) -> str:
        try:
            data = json.loads(prompt)
        except (json.JSONDecodeError, TypeError):
            data = {"raw": prompt}
        return json.dumps(self._evaluate_emergency(data))

    def _evaluate_emergency(self, emergency: dict) -> dict:
        patient_id = emergency.get("patient_id", "UNKNOWN")

        # Step 1: Check ICU database
        log(f"[{self.short_id}] 🔍 Checking ICU database for patient {patient_id}...", self.log_source)
        time.sleep(DELAY_HOSPITAL_CHECK_DB)

        icu_beds = self.state["icu_beds"]
        trauma_level = self.state["trauma_level"]
        current_load = self.state["current_load"]
        ventilators = self.state["ventilators"]

        log(f"[{self.short_id}]   → ICU beds: {icu_beds} | Load: {current_load*100:.0f}% | Ventilators: {ventilators}", self.log_source)

        # Step 2: Evaluate constraints
        log(f"[{self.short_id}] 🧠 Evaluating admission constraints...", self.log_source)
        time.sleep(DELAY_HOSPITAL_EVALUATE)

        # Decision logic
        if icu_beds <= 0:
            reason = f"ICU FULL — 0 beds available at {self.state.get('name', self.name)}"
            log(f"[{self.short_id}] ❌ REJECT: {reason}", self.log_source)

            # Gemini reasoning
            reasoning = generate_reasoning(
                self.name, "REJECT",
                {"icu_beds": icu_beds, "current_load": current_load, "patient": patient_id}
            )
            time.sleep(DELAY_GEMINI)
            log(f"[{self.short_id}] 💭 AI Reasoning: {reasoning}", self.log_source)

            return {
                "agent": self.short_id,
                "agent_name": self.name,
                "decision": "REJECT",
                "reason": reason,
                "ai_reasoning": reasoning,
                "icu_beds": icu_beds,
                "current_load": current_load,
            }

        if current_load >= 0.95:
            reason = f"Hospital at critical capacity ({current_load*100:.0f}%)"
            log(f"[{self.short_id}] ❌ REJECT: {reason}", self.log_source)
            reasoning = generate_reasoning(self.name, "REJECT", {"icu_beds": icu_beds, "current_load": current_load})
            time.sleep(DELAY_GEMINI)
            log(f"[{self.short_id}] 💭 AI Reasoning: {reasoning}", self.log_source)
            return {
                "agent": self.short_id,
                "agent_name": self.name,
                "decision": "REJECT",
                "reason": reason,
                "ai_reasoning": reasoning,
            }

        severity = emergency.get("severity", "moderate")
        requires_trauma = emergency.get("requires_trauma", False)
        if requires_trauma and trauma_level > 1:
            reason = f"Trauma Level {trauma_level} — cannot handle required trauma surgery"
            log(f"[{self.short_id}] ❌ REJECT: {reason}", self.log_source)
            reasoning = generate_reasoning(self.name, "REJECT", {"trauma_level": trauma_level, "requires_trauma": True})
            time.sleep(DELAY_GEMINI)
            log(f"[{self.short_id}] 💭 AI Reasoning: {reasoning}", self.log_source)
            return {
                "agent": self.short_id,
                "agent_name": self.name,
                "decision": "REJECT",
                "reason": reason,
                "ai_reasoning": reasoning,
            }

        # Step 3: Reserve bed
        self.bed_counter += 1
        bed_id = f"ICU-{self.bed_counter}"
        log(f"[{self.short_id}] 🛏️ Reserving bed {bed_id}...", self.log_source)
        time.sleep(DELAY_HOSPITAL_RESERVE)

        self.state["icu_beds"] -= 1
        self.state["current_load"] = min(1.0, self.state["current_load"] + 0.15)

        log(f"[{self.short_id}] ✅ ACCEPT: Bed {bed_id} reserved for patient {patient_id}", self.log_source)

        reasoning = generate_reasoning(
            self.name, "ACCEPT",
            {"bed_id": bed_id, "icu_beds": self.state["icu_beds"], "patient": patient_id}
        )
        time.sleep(DELAY_GEMINI)
        log(f"[{self.short_id}] 💭 AI Reasoning: {reasoning}", self.log_source)

        return {
            "agent": self.short_id,
            "agent_name": self.name,
            "decision": "ACCEPT",
            "bed_id": bed_id,
            "icu_beds_remaining": self.state["icu_beds"],
            "trauma_level": trauma_level,
            "current_load": self.state["current_load"],
            "ai_reasoning": reasoning,
        }

    # ── State Management ──
    def get_state(self):
        return dict(self.state)

    def set_state(self, overrides):
        self.state.update(overrides)

    def reset_state(self):
        self.state = dict(self.default_state)
        self.bed_counter = 0

    def start(self):
        log(f"[{self.short_id}] {self.name} ONLINE at port {self.port}", self.log_source)
        log(f"[{self.short_id}]   ICU: {self.state['icu_beds']} beds | Trauma: Level {self.state['trauma_level']}", self.log_source)
