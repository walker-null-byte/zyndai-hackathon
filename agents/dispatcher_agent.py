"""
VitalGrid — Grid Dispatcher Agent
Neutral relay that DISCOVERS agents via Zynd registry, broadcasts emergencies,
and collects raw responses. Makes NO decisions.
"""

import time
import json
import os
import sys
import requests as req_lib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from zyndai_agent.agent import ZyndAIAgent, AgentConfig
from zyndai_agent.message import AgentMessage
from zyndai_agent.search import SearchAndDiscoveryManager
from config import (
    ZYND_API_KEY, REGISTRY_URL, DISPATCHER_PORT, DISPATCHER_CONFIG,
    DELAY_DISPATCHER_BROADCAST, DELAY_DISPATCHER_COLLECT
)

# Module-level log callback
log_callback = None


def log(message, source="dispatcher"):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {message}")
    if log_callback:
        log_callback(message, source)


class GridDispatcherAgent:
    """
    Neutral broadcast relay. Discovers agents via Zynd Search API,
    then broadcasts emergencies to all discovered providers.
    """

    def __init__(self):
        log("[Dispatcher] Initializing Grid Dispatcher Agent...", "dispatcher")

        self.agent = ZyndAIAgent(AgentConfig(
            name="VitalGrid Grid Dispatcher",
            description="Grid Dispatcher | Emergency Broadcast Relay | Neutral — no scoring or decisions",
            capabilities={"dispatcher": True, "relay": True, "emergency": True, "broadcast": True, "vitalgrid": True},
            webhook_port=DISPATCHER_PORT,
            registry_url=REGISTRY_URL,
            api_key=ZYND_API_KEY,
            config_dir=DISPATCHER_CONFIG,
        ))

        self.agent.set_custom_agent(self._handle_request)
        self.agent.add_message_handler(self._handle_message)

        # Discovery manager
        self.search_manager = SearchAndDiscoveryManager(
            registry_url=REGISTRY_URL
        )

        # Discovered endpoints (populated at runtime)
        self.hospital_endpoints = []
        self.ambulance_endpoints = []

    def discover_agents(self):
        """Use Zynd Search API to discover hospital and ambulance agents."""
        log("[Dispatcher] 🔎 Discovering agents via Zynd Registry...", "dispatcher")

        # Search for hospitals
        log("[Dispatcher]   → Searching for 'hospital vitalgrid'...", "dispatcher")
        time.sleep(DELAY_DISPATCHER_BROADCAST)
        try:
            hospitals = self.search_manager.search_agents_by_keyword("hospital vitalgrid")
            self.hospital_endpoints = []
            seen_urls = set()
            for h in hospitals:
                name = h.get("name", "Unknown Hospital")
                webhook = h.get("httpWebhookUrl", "")
                if webhook and "VitalGrid" in name:
                    sync_url = webhook.rstrip("/") + "/sync" if not webhook.endswith("/sync") else webhook
                    if sync_url not in seen_urls:
                        seen_urls.add(sync_url)
                        self.hospital_endpoints.append({
                            "name": name,
                            "url": sync_url,
                            "agent_id": h.get("agentId", ""),
                        })
                        log(f"[Dispatcher]   ✅ Found: {name} at {webhook}", "dispatcher")
        except Exception as e:
            log(f"[Dispatcher]   ⚠ Hospital search error: {e}", "dispatcher")

        # Search for ambulances
        log("[Dispatcher]   → Searching for 'ambulance vitalgrid'...", "dispatcher")
        time.sleep(DELAY_DISPATCHER_BROADCAST)
        try:
            ambulances = self.search_manager.search_agents_by_keyword("ambulance vitalgrid")
            self.ambulance_endpoints = []
            seen_urls = set()
            for a in ambulances:
                name = a.get("name", "Unknown Ambulance")
                webhook = a.get("httpWebhookUrl", "")
                if webhook and "VitalGrid" in name:
                    sync_url = webhook.rstrip("/") + "/sync" if not webhook.endswith("/sync") else webhook
                    if sync_url not in seen_urls:
                        seen_urls.add(sync_url)
                        self.ambulance_endpoints.append({
                            "name": name,
                            "url": sync_url,
                            "agent_id": a.get("agentId", ""),
                        })
                        log(f"[Dispatcher]   ✅ Found: {name} at {webhook}", "dispatcher")
        except Exception as e:
            log(f"[Dispatcher]   ⚠ Ambulance search error: {e}", "dispatcher")

        total = len(self.hospital_endpoints) + len(self.ambulance_endpoints)
        log(f"[Dispatcher] 📡 Discovery complete: {len(self.hospital_endpoints)} hospitals, {len(self.ambulance_endpoints)} ambulances", "dispatcher")
        return total

    def _handle_message(self, message: AgentMessage, *args, **kwargs):
        log("[Dispatcher] 📩 Emergency broadcast request received", "dispatcher")
        try:
            data = json.loads(message.content) if isinstance(message.content, str) else message.content
        except (json.JSONDecodeError, TypeError):
            data = {"raw": str(message.content)}

        result = self._broadcast_emergency(data)
        self.agent.set_response(message.message_id, json.dumps(result))

    def _handle_request(self, prompt: str) -> str:
        try:
            data = json.loads(prompt)
        except (json.JSONDecodeError, TypeError):
            data = {"raw": prompt}
        return json.dumps(self._broadcast_emergency(data))

    def broadcast_emergency(self, emergency: dict) -> dict:
        """Public API for the Victim Proxy to call directly."""
        return self._broadcast_emergency(emergency)

    def _broadcast_emergency(self, emergency: dict) -> dict:
        patient_id = emergency.get("patient_id", "UNKNOWN")

        log(f"[Dispatcher] 📡 Broadcasting emergency for patient {patient_id}", "dispatcher")
        log(f"[Dispatcher]   Injury: {emergency.get('injury_type', '?')} | Severity: {emergency.get('severity', '?')}", "dispatcher")
        log(f"[Dispatcher] 💰 Using x402 payments | Wallet: {self.agent.pay_to_address}", "dispatcher")

        # Re-discover if no endpoints
        if not self.hospital_endpoints and not self.ambulance_endpoints:
            self.discover_agents()

        hospital_responses = []
        ambulance_responses = []

        # Broadcast to all hospitals
        log(f"[Dispatcher] ─── Broadcasting to {len(self.hospital_endpoints)} hospital(s) ───", "dispatcher")
        for endpoint in self.hospital_endpoints:
            time.sleep(DELAY_DISPATCHER_BROADCAST)
            log(f"[Dispatcher]   → Sending to {endpoint['name']}...", "dispatcher")
            try:
                payload = {"prompt": json.dumps(emergency), "sender_id": "dispatcher"}
                # Use x402_processor for paid requests (auto-handles 402 responses)
                log(f"[Dispatcher]   💳 x402 payment to {endpoint['name']}...", "dispatcher")
                resp = self.agent.x402_processor.post(endpoint["url"], json=payload, timeout=60)
                # Check for x402 payment headers
                payment_resp = resp.headers.get("x-payment-response", "")
                if payment_resp:
                    log(f"[Dispatcher]   ✅ x402 payment confirmed: {payment_resp[:80]}...", "dispatcher")
                if resp.status_code == 200:
                    data = resp.json()
                    response_content = data.get("response", data)
                    if isinstance(response_content, str):
                        try:
                            response_content = json.loads(response_content)
                        except (json.JSONDecodeError, TypeError):
                            pass
                    hospital_responses.append(response_content)
                    decision = response_content.get("decision", "?") if isinstance(response_content, dict) else "?"
                    log(f"[Dispatcher]   ← {endpoint['name']}: {decision}", "dispatcher")
                else:
                    log(f"[Dispatcher]   ← {endpoint['name']} ERROR: HTTP {resp.status_code}", "dispatcher")
                    hospital_responses.append({"agent_name": endpoint["name"], "decision": "ERROR", "reason": f"HTTP {resp.status_code}"})
            except Exception as e:
                log(f"[Dispatcher]   ← {endpoint['name']} ERROR: {e}", "dispatcher")
                hospital_responses.append({"agent_name": endpoint["name"], "decision": "ERROR", "reason": str(e)})

        # Broadcast to all ambulances
        log(f"[Dispatcher] ─── Broadcasting to {len(self.ambulance_endpoints)} ambulance(s) ───", "dispatcher")
        for endpoint in self.ambulance_endpoints:
            time.sleep(DELAY_DISPATCHER_BROADCAST)
            log(f"[Dispatcher]   → Sending to {endpoint['name']}...", "dispatcher")
            try:
                payload = {"prompt": json.dumps(emergency), "sender_id": "dispatcher"}
                # Use x402_processor for paid requests
                log(f"[Dispatcher]   💳 x402 payment to {endpoint['name']}...", "dispatcher")
                resp = self.agent.x402_processor.post(endpoint["url"], json=payload, timeout=60)
                # Check for x402 payment headers
                payment_resp = resp.headers.get("x-payment-response", "")
                if payment_resp:
                    log(f"[Dispatcher]   ✅ x402 payment confirmed: {payment_resp[:80]}...", "dispatcher")
                if resp.status_code == 200:
                    data = resp.json()
                    response_content = data.get("response", data)
                    if isinstance(response_content, str):
                        try:
                            response_content = json.loads(response_content)
                        except (json.JSONDecodeError, TypeError):
                            pass
                    ambulance_responses.append(response_content)
                    decision = response_content.get("decision", "?") if isinstance(response_content, dict) else "?"
                    log(f"[Dispatcher]   ← {endpoint['name']}: {decision}", "dispatcher")
                else:
                    log(f"[Dispatcher]   ← {endpoint['name']} ERROR: HTTP {resp.status_code}", "dispatcher")
                    ambulance_responses.append({"agent_name": endpoint["name"], "decision": "ERROR", "reason": f"HTTP {resp.status_code}"})
            except Exception as e:
                log(f"[Dispatcher]   ← {endpoint['name']} ERROR: {e}", "dispatcher")
                ambulance_responses.append({"agent_name": endpoint["name"], "decision": "ERROR", "reason": str(e)})

        time.sleep(DELAY_DISPATCHER_COLLECT)
        log(f"[Dispatcher] 📋 Collected {len(hospital_responses)} hospital + {len(ambulance_responses)} ambulance responses", "dispatcher")
        log("[Dispatcher] Forwarding RAW responses to Victim Proxy (no filtering)", "dispatcher")

        return {
            "hospital_responses": hospital_responses,
            "ambulance_responses": ambulance_responses,
            "agents_contacted": len(self.hospital_endpoints) + len(self.ambulance_endpoints),
        }

    def start(self):
        log("[Dispatcher] Grid Dispatcher ONLINE", "dispatcher")
        # Discover agents on startup
        self.discover_agents()
