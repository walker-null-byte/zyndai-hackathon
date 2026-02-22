"""
VitalGrid — Web Dashboard Server
Flask app serving the demo UI with SSE log streaming and scenario triggers.
Supports 6 agents (2 hospitals, 2 ambulances, 1 dispatcher, 1 victim proxy).
"""

import json
import time
import queue
import threading
from flask import Flask, render_template, jsonify, request, Response

app = Flask(__name__)

# ── Global references (set by vitalgrid.py launcher) ──
hospital_a_agent = None
hospital_b_agent = None
ambulance_a_agent = None
ambulance_b_agent = None
dispatcher_agent = None
victim_agent = None

# ── SSE Log Queue ──
log_subscribers = []
log_history = []
MAX_LOG_HISTORY = 300
log_lock = threading.Lock()

# ── Scenario result storage ──
scenario_results = {}
scenario_lock = threading.Lock()


def broadcast_log(message: str, source: str = "system"):
    """Push a log entry to all SSE listeners."""
    entry = {
        "timestamp": time.strftime("%H:%M:%S"),
        "message": message,
        "source": source,
    }
    with log_lock:
        log_history.append(entry)
        if len(log_history) > MAX_LOG_HISTORY:
            log_history.pop(0)
        for q in list(log_subscribers):
            try:
                q.put_nowait(entry)
            except queue.Full:
                pass


# ── Routes ──

@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/api/state")
def get_state():
    """Return current agent states."""
    state = {
        "hospital_a": hospital_a_agent.get_state() if hospital_a_agent else {},
        "hospital_b": hospital_b_agent.get_state() if hospital_b_agent else {},
        "ambulance_a": ambulance_a_agent.get_state() if ambulance_a_agent else {},
        "ambulance_b": ambulance_b_agent.get_state() if ambulance_b_agent else {},
    }
    return jsonify(state)


@app.route("/api/scenario/<int:scenario_id>", methods=["POST"])
def run_scenario(scenario_id):
    """Trigger a specific test scenario in a background thread."""
    from config import SCENARIOS

    if scenario_id not in SCENARIOS:
        return jsonify({"error": f"Unknown scenario: {scenario_id}"}), 400

    scenario = SCENARIOS[scenario_id]
    run_id = f"run-{scenario_id}-{int(time.time())}"

    with scenario_lock:
        scenario_results[run_id] = {"status": "running", "scenario": scenario_id}

    def execute_scenario():
        try:
            broadcast_log(f"{'='*55}", "system")
            broadcast_log(f"SCENARIO {scenario_id}: {scenario['name']}", "system")
            broadcast_log(f"{scenario['description']}", "system")
            broadcast_log(f"{'='*55}", "system")

            # Reset all agents
            for agent in [hospital_a_agent, hospital_b_agent, ambulance_a_agent, ambulance_b_agent]:
                if agent:
                    agent.reset_state()

            # Apply overrides
            if hospital_a_agent and scenario.get("hospital_a_override"):
                hospital_a_agent.set_state(scenario["hospital_a_override"])
                broadcast_log(f"Hospital A: ICU beds={hospital_a_agent.get_state()['icu_beds']}", "system")

            if hospital_b_agent and scenario.get("hospital_b_override"):
                hospital_b_agent.set_state(scenario["hospital_b_override"])
                broadcast_log(f"Hospital B: ICU beds={hospital_b_agent.get_state()['icu_beds']}", "system")

            if ambulance_a_agent and scenario.get("ambulance_a_override"):
                ambulance_a_agent.set_state(scenario["ambulance_a_override"])
                broadcast_log(f"Ambulance A: Units={ambulance_a_agent.get_state()['available_units']}", "system")

            if ambulance_b_agent and scenario.get("ambulance_b_override"):
                ambulance_b_agent.set_state(scenario["ambulance_b_override"])
                broadcast_log(f"Ambulance B: Units={ambulance_b_agent.get_state()['available_units']}", "system")

            # Re-discover agents (Dispatcher searches registry again)
            if dispatcher_agent:
                dispatcher_agent.discover_agents()

            # Run emergency
            emergency = dict(scenario["emergency"])
            emergency["timestamp"] = time.time()
            broadcast_log(f"Emergency initiated for patient {emergency['patient_id']}", "system")

            if victim_agent:
                result = victim_agent.initiate_emergency(emergency)
            else:
                result = {"error": "Victim agent not initialized"}

            with scenario_lock:
                scenario_results[run_id] = {
                    "status": "complete",
                    "scenario": scenario_id,
                    "scenario_name": scenario["name"],
                    "result": result,
                }
        except Exception as e:
            broadcast_log(f"ERROR: {e}", "system")
            import traceback
            traceback.print_exc()
            with scenario_lock:
                scenario_results[run_id] = {
                    "status": "error",
                    "scenario": scenario_id,
                    "error": str(e),
                }

    t = threading.Thread(target=execute_scenario, daemon=True)
    t.start()

    return jsonify({
        "run_id": run_id,
        "status": "started",
        "scenario": scenario_id,
        "scenario_name": scenario["name"],
    })


@app.route("/api/result/<run_id>")
def get_result(run_id):
    """Poll for scenario result."""
    with scenario_lock:
        result = scenario_results.get(run_id)
    if result is None:
        return jsonify({"error": "Unknown run_id"}), 404
    return jsonify(result)


@app.route("/api/reset", methods=["POST"])
def reset_agents():
    """Reset all agents to default state."""
    for agent in [hospital_a_agent, hospital_b_agent, ambulance_a_agent, ambulance_b_agent]:
        if agent:
            agent.reset_state()

    broadcast_log("All agent states RESET to defaults", "system")
    return jsonify({"status": "reset"})


@app.route("/api/logs")
def stream_logs():
    """SSE endpoint for real-time log streaming."""
    q = queue.Queue(maxsize=200)
    with log_lock:
        log_subscribers.append(q)

    def event_stream():
        try:
            with log_lock:
                history_snapshot = list(log_history[-50:])
            for entry in history_snapshot:
                yield f"data: {json.dumps(entry)}\n\n"

            while True:
                try:
                    entry = q.get(timeout=30)
                    yield f"data: {json.dumps(entry)}\n\n"
                except queue.Empty:
                    yield f"data: {json.dumps({'timestamp': time.strftime('%H:%M:%S'), 'message': '', 'source': 'heartbeat'})}\n\n"
        finally:
            with log_lock:
                if q in log_subscribers:
                    log_subscribers.remove(q)

    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


def start_web_server(host="0.0.0.0", port=8080):
    """Start the web dashboard."""
    import logging
    log = logging.getLogger('werkzeug')
    log.setLevel(logging.ERROR)
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)
