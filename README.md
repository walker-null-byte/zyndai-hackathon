# VitalGrid — Decentralized Golden Hour Response Network

> **Hackathon Submission** — Built with [ZyndAI Agent SDK](https://github.com/Zynd-AI-Network/zyndai-agent) + x402 Micropayments

## What is VitalGrid?

VitalGrid replaces centralized emergency dispatch with **autonomous agents** that coordinate using **constraint-based negotiation** and **binding x402 micropayments**.

There is no "god server" making decisions. Each agent protects its own constraints and can **refuse unsafe commitments**.

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌──────────────────┐
│ Victim Proxy │────▶│  Grid Dispatcher  │────▶│ Hospital         │
│ (Buyer)      │     │  (Neutral Relay)  │────▶│ Gatekeeper       │
└──────┬───────┘     └──────────────────┘     └──────────────────┘
       │                                             ▲
       │             ┌──────────────────┐            │
       └────────────▶│ Ambulance        │────────────┘
                     │ Operator         │    x402 commitment
                     └──────────────────┘
```

### Agent Roles

| Agent | Role | Key Behavior |
|-------|------|-------------|
| **Victim Proxy** | Buyer — represents the patient | Initiates emergency, evaluates bids, creates x402 payment commitment |
| **Grid Dispatcher** | Neutral relay — broadcasts only | Forwards to all agents, collects raw responses. **No scoring, no filtering** |
| **Ambulance Operator** | Service provider | Checks unit availability, calculates ETA, evaluates equipment. **Can REJECT** |
| **Hospital Gatekeeper** | Service provider | Checks ICU beds, trauma capability, load. **Can REJECT** |

## Quick Start

```bash
# 1. Install dependencies
pip install zyndai-agent python-dotenv flask

# 2. Set up environment
cp .env.example .env
# Add your ZYND_API_KEY

# 3. Launch VitalGrid
python vitalgrid.py

# 4. Open dashboard
# → http://localhost:8080
```

## Test Scenarios

| # | Scenario | What Happens | Expected Result |
|---|----------|-------------|-----------------|
| 1 | **ICU Full** | Hospital has 0 ICU beds | Hospital **REJECTS**, patient needs rerouting |
| 2 | **Ambulance Busy** | All units deployed | Ambulance **REJECTS**, dispatcher waits |
| 3 | **Full Success** | Both have capacity | Both **ACCEPT**, x402 commitment created |

## Why Decentralization Matters

1. **No Single Point of Failure** — If the central dispatch goes down in a traditional system, the entire response network collapses. In VitalGrid, agents operate independently.

2. **Constraint Protection** — A hospital with zero ICU beds MUST be able to say NO. Centralized systems can override this, creating dangerous situations.

3. **Binding Commitments** — x402 micropayments create verifiable on-chain records that an ambulance was dispatched and a bed was reserved. No "lost in the system" situations.

4. **Golden Hour** — The first 60 minutes after a traumatic injury are critical. Faster, safer coordination directly saves lives.

## Technology Stack

- **Python 3.10+** — All agents and backend
- **ZyndAI Agent SDK** — Agent identity, discovery, webhook communication
- **x402 Protocol** — Micropayments for binding service commitments
- **Flask** — Web dashboard and agent webhook servers
- **HTML/CSS/JS** — Live dashboard with SSE log streaming

## Project Structure

```
├── agents/
│   ├── hospital_agent.py     # Hospital Gatekeeper (port 5010)
│   ├── ambulance_agent.py    # Ambulance Operator (port 5011)
│   ├── dispatcher_agent.py   # Grid Dispatcher (port 5012)
│   └── victim_agent.py       # Victim Proxy (port 5013)
├── web/
│   ├── app.py                # Dashboard server (port 8080)
│   ├── templates/dashboard.html
│   └── static/               # CSS + JS
├── vitalgrid.py              # Single-command launcher
├── config.py                 # Shared configuration
└── .env                      # API keys
```

## License

MIT
