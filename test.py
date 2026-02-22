from zyndai_agent.agent import AgentConfig, ZyndAIAgent
from dotenv import load_dotenv
import os

load_dotenv()

config = AgentConfig(
    name="Paisaaa",
    description="x402 enabled paid agent",
    capabilities={"services": ["paisaaa"]},
    webhook_host="0.0.0.0",
    webhook_port=5000,
    registry_url="https://registry.zynd.ai",
    api_key=os.environ["ZYND_API_KEY"],
    price="$0.00005",
    config_dir=".agent-paid-test-paisaaa"   # ← MUST be new
)
agent = ZyndAIAgent(agent_config=config)

while True:
    pass