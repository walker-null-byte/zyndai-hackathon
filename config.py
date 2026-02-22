"""
VitalGrid — Shared Configuration
Centralized config for all agents and the web UI.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── API Keys ──────────────────────────────────────────────
ZYND_API_KEY = os.environ.get("ZYND_API_KEY", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
REGISTRY_URL = "https://registry.zynd.ai"

# ── Port Assignments ─────────────────────────────────────
HOSPITAL_A_PORT = 5010
AMBULANCE_A_PORT = 5011
DISPATCHER_PORT = 5012
VICTIM_PORT = 5013
HOSPITAL_B_PORT = 5014
AMBULANCE_B_PORT = 5015
WEB_PORT = 8080

# ── Agent Config Dirs ────────────────────────────────────
HOSPITAL_A_CONFIG = ".agent-hospital-a"
AMBULANCE_A_CONFIG = ".agent-ambulance-a"
DISPATCHER_CONFIG = ".agent-dispatcher"
VICTIM_CONFIG = ".agent-victim"
HOSPITAL_B_CONFIG = ".agent-hospital-b"
AMBULANCE_B_CONFIG = ".agent-ambulance-b"

# ── Default Agent States ─────────────────────────────────
HOSPITAL_A_STATE = {
    "icu_beds": 2,
    "trauma_level": 1,
    "ventilators": 3,
    "current_load": 0.4,
    "name": "City General Hospital"
}

HOSPITAL_B_STATE = {
    "icu_beds": 3,
    "trauma_level": 2,
    "ventilators": 2,
    "current_load": 0.6,
    "name": "Suburban Medical Center"
}

AMBULANCE_A_STATE = {
    "available_units": 2,
    "avg_speed_kmph": 40,
    "equipment": ["basic_life_support", "defibrillator", "oxygen"],
    "base_location_km": 5,
    "name": "Metro EMS Alpha"
}

AMBULANCE_B_STATE = {
    "available_units": 1,
    "avg_speed_kmph": 35,
    "equipment": ["basic_life_support", "oxygen", "trauma_kit"],
    "base_location_km": 8,
    "name": "County Fire EMS"
}

# ── Scenario Presets ─────────────────────────────────────
SCENARIOS = {
    1: {
        "name": "Hospital Rejects — ICU Full → Reroute",
        "description": "Hospital A has zero ICU beds. Hospital B has capacity. Demonstrates rerouting.",
        "hospital_a_override": {"icu_beds": 0, "current_load": 1.0},
        "hospital_b_override": {},  # default — available
        "ambulance_a_override": {"available_units": 2},
        "ambulance_b_override": {},
        "emergency": {
            "patient_id": "P-2024-001",
            "location_km": 5.2,
            "injury_type": "cardiac_arrest",
            "severity": "critical",
            "requires_icu": True,
            "requires_trauma": False,
            "timestamp": None
        }
    },
    2: {
        "name": "Ambulance Rejects — All Units Busy → Reroute",
        "description": "Ambulance A has 0 units. Ambulance B available. Demonstrates rerouting.",
        "hospital_a_override": {"icu_beds": 2},
        "hospital_b_override": {},
        "ambulance_a_override": {"available_units": 0},
        "ambulance_b_override": {},  # default — available
        "emergency": {
            "patient_id": "P-2024-002",
            "location_km": 8.0,
            "injury_type": "trauma",
            "severity": "critical",
            "requires_icu": True,
            "requires_trauma": True,
            "timestamp": None
        }
    },
    3: {
        "name": "Full Success — Coordinated Response",
        "description": "All providers available. Full coordination with x402 commitment.",
        "hospital_a_override": {"icu_beds": 2},
        "hospital_b_override": {},
        "ambulance_a_override": {"available_units": 2},
        "ambulance_b_override": {},
        "emergency": {
            "patient_id": "P-2024-003",
            "location_km": 3.5,
            "injury_type": "cardiac_arrest",
            "severity": "critical",
            "requires_icu": True,
            "requires_trauma": False,
            "timestamp": None
        }
    }
}

# ── Delay Timings (seconds) ──────────────────────────────
DELAY_HOSPITAL_CHECK_DB = 1.0
DELAY_HOSPITAL_EVALUATE = 0.8
DELAY_HOSPITAL_RESERVE = 0.7
DELAY_AMBULANCE_FLEET = 0.8
DELAY_AMBULANCE_ROUTE = 1.0
DELAY_AMBULANCE_DISPATCH = 0.7
DELAY_DISPATCHER_BROADCAST = 0.3
DELAY_DISPATCHER_COLLECT = 0.3
DELAY_VICTIM_EVALUATE = 0.8
DELAY_VICTIM_X402 = 1.0
DELAY_GEMINI = 0.3  # after gemini call
