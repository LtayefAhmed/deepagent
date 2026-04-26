"""Quick script to find OpenRouter free models with tool calling support."""
import requests, os
from dotenv import load_dotenv
load_dotenv()

key = os.getenv("OPENROUTER_API_KEY")
r = requests.get("https://openrouter.ai/api/v1/models", headers={"Authorization": f"Bearer {key}"}, timeout=30)
models = r.json().get("data", [])
free = [m for m in models if ":free" in m.get("id", "")]

print(f"Found {len(free)} free models\n")
print("Models with TOOL CALLING support:")
print("-" * 60)
tool_models = []
for m in sorted(free, key=lambda x: x["id"]):
    caps = m.get("supported_parameters", [])
    has_tools = "tools" in caps or "tool_choice" in caps
    if has_tools:
        tool_models.append(m["id"])
        print(f"  [OK] {m['id']}")

print(f"\n=> {len(tool_models)} free models support tool calling")
if tool_models:
    print(f"\nRecommended: {tool_models[0]}")
