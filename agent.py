import os
from typing import Literal
from tavily import TavilyClient
from deepagents import create_deep_agent
from langchain.chat_models import init_chat_model

# 1. Configuration des clés
os.environ["GOOGLE_API_KEY"] = "AIzaSyCkH0DDZkD4U3zEn8JksBji3HHvkTl9qRw"
os.environ["TAVILY_API_KEY"] = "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"

tavily_client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])

def internet_search(
    query: str,
    max_results: int = 5,
    topic: Literal["general", "news", "finance"] = "general",
    include_raw_content: bool = False,
):
    """Run a web search"""
    return tavily_client.search(
        query,
        max_results=max_results,
        include_raw_content=include_raw_content,
        topic=topic,
    )

# 2. Initialisation du modèle (Gemini 2.0 Flash)
model = init_chat_model("gemini-2.0-flash", model_provider="google_genai")

research_instructions = "You are an expert researcher. Your job is to conduct thorough research and then write a polished report."

# 3. Création de l'agent
agent = create_deep_agent(
    model=model,
    tools=[internet_search],
    system_prompt=research_instructions,
)

print("Lancement de l'agent (Gemini 2.0 Flash)...")
try:
    result = agent.invoke({"messages": [{"role": "user", "content": "What is langgraph?"}]})
    print("\nRéponse de l'agent :")
    print(result["messages"][-1].content)
except Exception as e:
    print(f"\nUne erreur est survenue : {e}")
