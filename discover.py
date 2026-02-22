from zyndai_agent.agent import AgentConfig, ZyndAIAgent
import os
from dotenv import load_dotenv
load_dotenv()

buyer = ZyndAIAgent(
    AgentConfig(
        name="Buyer Agent",
        capabilities={"ai": ["test"]},
        registry_url="https://registry.zynd.ai",
        api_key=os.environ["ZYND_API_KEY"],
        config_dir=".agent-buyer",
        webhook_port=5001,

    )
)

agents = buyer.search_agents_by_keyword("paisaaa")

if not agents:
    print("No agents found")
    exit()

for svc in agents:

    print("Found agent:")
    print(" Name :", svc["name"])
    print(" Webhook :", svc["httpWebhookUrl"])

#Currently the agents do not advertise their price. its a limitation of the framework 


    print("Full:", svc)