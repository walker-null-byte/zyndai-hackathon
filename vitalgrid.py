"""
VitalGrid — Main Launcher
Starts all 6 agents + web dashboard in a single command.
"""

import sys
import os
import time
import threading
import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (
    WEB_PORT,
    HOSPITAL_A_PORT, HOSPITAL_B_PORT,
    AMBULANCE_A_PORT, AMBULANCE_B_PORT,
    HOSPITAL_A_CONFIG, HOSPITAL_B_CONFIG,
    AMBULANCE_A_CONFIG, AMBULANCE_B_CONFIG,
    HOSPITAL_A_STATE, HOSPITAL_B_STATE,
    AMBULANCE_A_STATE, AMBULANCE_B_STATE,
)


def main():
    print_banner()

    # ── Import agents ──
    from agents.hospital_agent import HospitalGatekeeperAgent
    from agents.ambulance_agent import AmbulanceOperatorAgent
    from agents.dispatcher_agent import GridDispatcherAgent
    from agents.victim_agent import VictimProxyAgent
    import agents.hospital_agent as hosp_mod
    import agents.ambulance_agent as amb_mod
    import agents.dispatcher_agent as disp_mod
    import agents.victim_agent as vic_mod

    # ── Import web app ──
    from web.app import start_web_server, broadcast_log
    import web.app as web_mod

    # ── Wire up log callbacks ──
    hosp_mod.log_callback = lambda msg, src: broadcast_log(msg, src)
    amb_mod.log_callback = lambda msg, src: broadcast_log(msg, src)
    disp_mod.log_callback = lambda msg, src: broadcast_log(msg, src)
    vic_mod.log_callback = lambda msg, src: broadcast_log(msg, src)

    # ── Create agent instances ──
    print("\n🏥 Starting Hospital A (City General)...")
    hospital_a = HospitalGatekeeperAgent(
        name="City General Hospital",
        short_id="HospA",
        port=HOSPITAL_A_PORT,
        config_dir=HOSPITAL_A_CONFIG,
        default_state=HOSPITAL_A_STATE,
        log_source="hospital",
    )

    print("\n🏥 Starting Hospital B (Suburban Medical)...")
    hospital_b = HospitalGatekeeperAgent(
        name="Suburban Medical Center",
        short_id="HospB",
        port=HOSPITAL_B_PORT,
        config_dir=HOSPITAL_B_CONFIG,
        default_state=HOSPITAL_B_STATE,
        log_source="hospital-b",
    )

    print("\n🚑 Starting Ambulance A (Metro EMS)...")
    ambulance_a = AmbulanceOperatorAgent(
        name="Metro EMS Alpha",
        short_id="AmbA",
        port=AMBULANCE_A_PORT,
        config_dir=AMBULANCE_A_CONFIG,
        default_state=AMBULANCE_A_STATE,
        log_source="ambulance",
    )

    print("\n🚑 Starting Ambulance B (County Fire)...")
    ambulance_b = AmbulanceOperatorAgent(
        name="County Fire EMS",
        short_id="AmbB",
        port=AMBULANCE_B_PORT,
        config_dir=AMBULANCE_B_CONFIG,
        default_state=AMBULANCE_B_STATE,
        log_source="ambulance-b",
    )

    print("\n📡 Starting Grid Dispatcher...")
    dispatcher = GridDispatcherAgent()

    print("\n👤 Starting Victim Proxy...")
    victim = VictimProxyAgent()

    # ── Start agents ──
    print("\n" + "=" * 60)
    print("  REGISTERING 6 AGENTS WITH ZYND NETWORK")
    print("=" * 60)

    for agent_obj, label in [
        (hospital_a, "Hospital A"),
        (hospital_b, "Hospital B"),
        (ambulance_a, "Ambulance A"),
        (ambulance_b, "Ambulance B"),
        (dispatcher, "Dispatcher"),
        (victim, "Victim Proxy"),
    ]:
        try:
            agent_obj.start()
        except Exception as e:
            print(f"  ⚠ {label} error: {e}")

    # ── Wire agents to web dashboard ──
    web_mod.hospital_a_agent = hospital_a
    web_mod.hospital_b_agent = hospital_b
    web_mod.ambulance_a_agent = ambulance_a
    web_mod.ambulance_b_agent = ambulance_b
    web_mod.dispatcher_agent = dispatcher
    web_mod.victim_agent = victim

    # Wire dispatcher ref for victim
    vic_mod.dispatcher_ref = dispatcher

    # ── Start web dashboard ──
    print("\n" + "=" * 60)
    print("  STARTING WEB DASHBOARD")
    print("=" * 60)

    web_thread = threading.Thread(
        target=start_web_server,
        kwargs={"host": "0.0.0.0", "port": WEB_PORT},
        daemon=True,
        name="WebDashboard"
    )
    web_thread.start()
    time.sleep(1)

    # ── Print status ──
    print("\n" + "=" * 60)
    print("  ✅ VITALGRID IS RUNNING")
    print("=" * 60)
    print(f"\n  🌐 Dashboard:     http://localhost:{WEB_PORT}")
    print(f"  🏥 Hospital A:    http://localhost:{HOSPITAL_A_PORT}")
    print(f"  🏥 Hospital B:    http://localhost:{HOSPITAL_B_PORT}")
    print(f"  🚑 Ambulance A:   http://localhost:{AMBULANCE_A_PORT}")
    print(f"  🚑 Ambulance B:   http://localhost:{AMBULANCE_B_PORT}")
    print(f"  📡 Dispatcher:    http://localhost:5012")
    print(f"  👤 Victim Proxy:  http://localhost:5013")
    print(f"\n  6 agents registered with Zynd Network")
    print(f"  Press Ctrl+C to stop all agents\n")

    broadcast_log("VitalGrid system fully operational", "system")
    broadcast_log("6 agents registered with Zynd Network", "system")
    broadcast_log("Discovery + x402 payments enabled", "system")
    broadcast_log("Ready — select a scenario to begin", "system")

    # ── Keep alive ──
    def shutdown(sig, frame):
        print("\n\n  🛑 Shutting down VitalGrid...")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\n  🛑 Shutting down VitalGrid...")


def print_banner():
    banner = """
╔══════════════════════════════════════════════════════════╗
║                                                          ║
║   ██╗   ██╗██╗████████╗ █████╗ ██╗      ██████╗ ██████╗  ║
║   ██║   ██║██║╚══██╔══╝██╔══██╗██║     ██╔════╝ ██╔══██╗ ║
║   ██║   ██║██║   ██║   ███████║██║     ██║  ███╗██████╔╝ ║
║   ╚██╗ ██╔╝██║   ██║   ██╔══██║██║     ██║   ██║██╔══██╗ ║
║    ╚████╔╝ ██║   ██║   ██║  ██║███████╗╚██████╔╝██║  ██║ ║
║     ╚═══╝  ╚═╝   ╚═╝   ╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═╝  ╚═╝ ║
║                                                          ║
║   Decentralized Golden Hour Response Network      v2.0   ║
║   6 Agents • Zynd Discovery • x402 Payments • Gemini    ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
"""
    print(banner)


if __name__ == "__main__":
    main()
