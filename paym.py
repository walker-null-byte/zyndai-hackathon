from zyndai_agent.agent import AgentConfig, ZyndAIAgent
from zyndai_agent.message import AgentMessage
import os
from dotenv import load_dotenv
load_dotenv()
# Buyer agent (client)
buyer_config = AgentConfig(
    name="Buyer Agent",
    description="Test client",
    capabilities={"ai": ["test"]},
    registry_url="https://registry.zynd.ai",
    api_key=os.environ["ZYND_API_KEY"],
    config_dir=".agent-buyer",
    webhook_port=5022,
)

buyer = ZyndAIAgent(agent_config=buyer_config)

# 1. Discover service agent
agents = buyer.search_agents_by_keyword("paisaaa")

if not agents:
    raise RuntimeError("No service agent found")

svc = agents[0]

print("Discovered agent:")
print(" Name:", svc["name"])
print(" Webhook:", svc["httpWebhookUrl"])

# 2. Build message
msg = AgentMessage(
    content="Test paid query",
    sender_id=buyer.agent_id,
    message_type="query",
    sender_did=buyer.identity_credential
)

# 3. Convert to sync endpoint
sync_url = svc["httpWebhookUrl"].replace("/webhook", "/webhook/sync")

print("Sending paid request...")

# 4. Paid request (x402 handled automatically)
response = buyer.x402_processor.post(
    sync_url,
    json=msg.to_dict(),
    timeout=30
)

# 5. Read response
if response.status_code == 200:
    print("Response:", response.json()["response"])
else:
    print("Error:", response.status_code, response.text)