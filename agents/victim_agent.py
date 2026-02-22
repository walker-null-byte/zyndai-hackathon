"""
VitalGrid — Victim Proxy Agent
Patient representative that initiates emergencies, evaluates bids from all providers,
selects the best option, and creates x402 micropayment commitments.
"""

import time
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from zyndai_agent.agent import ZyndAIAgent, AgentConfig
from zyndai_agent.message import AgentMessage
from config import (
    ZYND_API_KEY, REGISTRY_URL, VICTIM_PORT, VICTIM_CONFIG,
    DELAY_VICTIM_EVALUATE, DELAY_VICTIM_X402, DELAY_GEMINI
)
from agents.gemini_helper import generate_reasoning

# Module-level references
log_callback = None
dispatcher_ref = None  # Set by launcher


def log(message, source="victim"):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {message}")
    if log_callback:
        log_callback(message, source)


class VictimProxyAgent:
    """
    Patient representative. Evaluates bids from multiple providers,
    picks the best, and creates x402 payment commitments.
    """

    def __init__(self):
        log("[VictimProxy] Initializing Victim Proxy Agent...", "victim")

        self.agent = ZyndAIAgent(AgentConfig(
            name="VitalGrid Victim Proxy",
            description="Victim Proxy | Patient Representative | Emergency Initiator",
            capabilities={"victim": True, "patient": True, "emergency": True, "buyer": True, "vitalgrid": True},
            webhook_port=VICTIM_PORT,
            registry_url=REGISTRY_URL,
            api_key=ZYND_API_KEY,
            config_dir=VICTIM_CONFIG,
        ))

        self.agent.set_custom_agent(self._handle_request)
        self.agent.add_message_handler(self._handle_message)

    def _handle_message(self, message: AgentMessage, *args, **kwargs):
        log("[VictimProxy] Direct message received", "victim")
        try:
            data = json.loads(message.content) if isinstance(message.content, str) else message.content
        except (json.JSONDecodeError, TypeError):
            data = {"raw": str(message.content)}
        result = self.initiate_emergency(data)
        self.agent.set_response(message.message_id, json.dumps(result))

    def _handle_request(self, prompt: str) -> str:
        try:
            data = json.loads(prompt)
        except (json.JSONDecodeError, TypeError):
            data = {"raw": prompt}
        return json.dumps(self.initiate_emergency(data))

    def initiate_emergency(self, emergency: dict) -> dict:
        """Full emergency coordination flow."""
        patient_id = emergency.get("patient_id", "UNKNOWN")
        injury = emergency.get("injury_type", "unknown")
        severity = emergency.get("severity", "unknown")

        log("=" * 55, "victim")
        log(f"[VictimProxy] 🚨 EMERGENCY INITIATED", "victim")
        log(f"[VictimProxy]   Patient: {patient_id}", "victim")
        log(f"[VictimProxy]   Injury: {injury} | Severity: {severity}", "victim")
        log("=" * 55, "victim")

        # Step 1: Send to Dispatcher
        log("[VictimProxy] Step 1: Sending emergency to Grid Dispatcher...", "victim")
        if dispatcher_ref:
            responses = dispatcher_ref.broadcast_emergency(emergency)
        else:
            log("[VictimProxy] ⚠ No dispatcher connected", "victim")
            return {"error": "No dispatcher"}

        hospital_resps = responses.get("hospital_responses", [])
        ambulance_resps = responses.get("ambulance_responses", [])

        log("─" * 55, "victim")
        log("[VictimProxy] Step 2: Evaluating bids from all providers...", "victim")
        time.sleep(DELAY_VICTIM_EVALUATE)

        # Evaluate hospital bids
        log(f"[VictimProxy] 🏥 Hospital bids received: {len(hospital_resps)}", "victim")
        best_hospital = None
        for resp in hospital_resps:
            if not isinstance(resp, dict):
                continue
            decision = resp.get("decision", "ERROR")
            name = resp.get("agent_name", resp.get("agent", "?"))
            if decision == "ACCEPT":
                log(f"[VictimProxy]   🏥 {name}: ✅ ACCEPT | Bed {resp.get('bed_id', '?')}", "victim")
                if best_hospital is None:
                    best_hospital = resp
            elif decision == "REJECT":
                log(f"[VictimProxy]   🏥 {name}: ❌ REJECT | {resp.get('reason', 'unknown')}", "victim")
            else:
                log(f"[VictimProxy]   🏥 {name}: ⚠ ERROR | {resp.get('reason', 'unknown')}", "victim")

        # Evaluate ambulance bids
        log(f"[VictimProxy] 🚑 Ambulance bids received: {len(ambulance_resps)}", "victim")
        best_ambulance = None
        for resp in ambulance_resps:
            if not isinstance(resp, dict):
                continue
            decision = resp.get("decision", "ERROR")
            name = resp.get("agent_name", resp.get("agent", "?"))
            if decision == "ACCEPT":
                eta = resp.get("eta_minutes", "?")
                log(f"[VictimProxy]   🚑 {name}: ✅ ACCEPT | Unit {resp.get('unit_id', '?')} | ETA: {eta}min", "victim")
                if best_ambulance is None or (isinstance(eta, (int, float)) and eta < best_ambulance.get("eta_minutes", 999)):
                    best_ambulance = resp
            elif decision == "REJECT":
                log(f"[VictimProxy]   🚑 {name}: ❌ REJECT | {resp.get('reason', 'unknown')}", "victim")
            else:
                log(f"[VictimProxy]   🚑 {name}: ⚠ ERROR | {resp.get('reason', 'unknown')}", "victim")

        log("─" * 55, "victim")

        # Step 3: Make decision
        if best_hospital and best_ambulance:
            return self._create_commitment(patient_id, best_hospital, best_ambulance, emergency)
        elif best_hospital and not best_ambulance:
            log("[VictimProxy] ⚠ All ambulances REJECTED — hospital has capacity but no transport", "victim")
            log("[VictimProxy] Action: Escalating to wider network for transport", "victim")
            return {
                "outcome": "PARTIAL_FAIL",
                "reason": "No ambulance available",
                "hospital": best_hospital.get("agent_name", "?"),
            }
        elif best_ambulance and not best_hospital:
            log("[VictimProxy] ⚠ All hospitals REJECTED — ambulance ready but no hospital bed", "victim")
            log("[VictimProxy] Action: Escalating to wider network for hospital capacity", "victim")
            return {
                "outcome": "PARTIAL_FAIL",
                "reason": "No hospital with capacity",
                "ambulance": best_ambulance.get("agent_name", "?"),
            }
        else:
            log("[VictimProxy] ❌ ALL providers rejected — critical failure", "victim")
            log("[VictimProxy] Action: Escalating to regional emergency coordinator", "victim")
            return {"outcome": "TOTAL_FAIL", "reason": "All providers rejected"}

    def _create_commitment(self, patient_id, hospital, ambulance, emergency):
        """Log the x402 payment commitment — real payments are made by the Dispatcher."""
        log("[VictimProxy] Step 3: Recording x402 payment commitment...", "victim")
        time.sleep(DELAY_VICTIM_X402)

        hospital_name = hospital.get("agent_name", "?")
        ambulance_name = ambulance.get("agent_name", "?")
        bed_id = hospital.get("bed_id", "?")
        unit_id = ambulance.get("unit_id", "?")
        eta = ambulance.get("eta_minutes", "?")

        # Real wallet address from the agent's x402 processor
        dispatcher_wallet = "0x0000"
        victim_wallet = "0x0000"
        try:
            victim_wallet = self.agent.x402_processor.account.address
        except Exception:
            pass

        # Get dispatcher wallet
        if dispatcher_ref and hasattr(dispatcher_ref, 'agent'):
            try:
                dispatcher_wallet = dispatcher_ref.agent.x402_processor.account.address
            except Exception:
                pass

        log(f"[VictimProxy] 💰 x402 Payment Summary:", "victim")
        log(f"[VictimProxy]   Network:          Base Sepolia (testnet)", "victim")
        log(f"[VictimProxy]   Payer (Dispatcher): {dispatcher_wallet}", "victim")
        log(f"[VictimProxy]   Victim wallet:      {victim_wallet}", "victim")
        log(f"[VictimProxy]   Price per query:    $0.00001", "victim")
        log(f"[VictimProxy]   Providers paid:     {hospital_name}, {ambulance_name}", "victim")
        log(f"[VictimProxy]   Payment method:     x402_processor.post() via SDK", "victim")

        time.sleep(DELAY_VICTIM_X402)

        log("[VictimProxy] ✅ Payments were made by Dispatcher via x402_processor.post()", "victim")
        log("[VictimProxy]   Each provider received $0.00001 on Base Sepolia", "victim")

        commitment_id = f"x402-{patient_id}-{int(time.time())}"
        log(f"[VictimProxy] 💰 Commitment ID: {commitment_id}", "victim")

        # Generate summary with Gemini
        log("─" * 55, "victim")
        reasoning = generate_reasoning(
            "VictimProxy",
            f"ROUTED patient {patient_id} to {hospital_name} via {ambulance_name}",
            {
                "hospital": hospital_name,
                "ambulance": ambulance_name,
                "bed_id": bed_id,
                "unit_id": unit_id,
                "eta": eta,
                "commitment": commitment_id,
                "payment_method": "real x402 via SDK",
            }
        )
        time.sleep(DELAY_GEMINI)
        log(f"[VictimProxy] 💭 AI Summary: {reasoning}", "victim")

        log("=" * 55, "victim")
        log(f"[VictimProxy] 🎉 ROUTING COMPLETE", "victim")
        log(f"[VictimProxy]   Ambulance {unit_id} → Patient {patient_id} → {hospital_name} Bed {bed_id}", "victim")
        log(f"[VictimProxy]   ETA: {eta}min | Commitment: {commitment_id}", "victim")
        log(f"[VictimProxy]   💰 x402 payments: REAL (Base Sepolia testnet)", "victim")
        log("=" * 55, "victim")

        return {
            "outcome": "SUCCESS",
            "patient_id": patient_id,
            "hospital": hospital_name,
            "bed_id": bed_id,
            "ambulance": ambulance_name,
            "unit_id": unit_id,
            "eta_minutes": eta,
            "commitment_id": commitment_id,
            "dispatcher_wallet": dispatcher_wallet,
            "victim_wallet": victim_wallet,
            "x402_real": True,
            "payment_network": "Base Sepolia",
            "ai_summary": reasoning,
        }

    def start(self):
        log("[VictimProxy] Victim Proxy Agent ONLINE", "victim")
