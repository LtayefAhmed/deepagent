"""
Sandy Lab – Research Tools
============================
Web search (via Tavily) and research caching for the Research sub-agent.
"""

from __future__ import annotations

import json
import os
from typing import Literal, Optional

from tools.db_tools import db


# ═══════════════════════════════════════════════════════════════════════════
# Tavily client  –  lazy init so import never fails
# ═══════════════════════════════════════════════════════════════════════════

_tavily = None


def _get_tavily():
    global _tavily
    if _tavily is None:
        from tavily import TavilyClient
        api_key = os.environ.get("TAVILY_API_KEY", "")
        if not api_key:
            raise RuntimeError("TAVILY_API_KEY is not set – cannot perform web search.")
        _tavily = TavilyClient(api_key=api_key)
    return _tavily


# ═══════════════════════════════════════════════════════════════════════════
# Tool functions
# ═══════════════════════════════════════════════════════════════════════════

def web_search(
    query: str,
    max_results: int = 5,
    topic: Literal["general", "news", "finance"] = "general",
) -> str:
    """Search the web for information on a given topic. Returns summarized results with sources.
    Use this for finding research papers, experiment ideas, scientific methods, and lab techniques."""
    try:
        client = _get_tavily()
        results = client.search(
            query,
            max_results=max_results,
            topic=topic,
            include_raw_content=False,
        )
        # Format results cleanly
        formatted = []
        for r in results.get("results", []):
            formatted.append({
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "snippet": r.get("content", "")[:500],
            })
        return json.dumps({
            "query": query,
            "results_count": len(formatted),
            "results": formatted,
        }, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Search failed: {str(e)}"})


def get_cached_research(topic: Optional[str] = None) -> str:
    """Check if research on a topic already exists in the cache before performing a new search.
    Returns cached summaries matching the topic keyword."""
    rows = db.get_table("research_cache")
    if topic:
        topic_lower = topic.lower()
        rows = [
            r for r in rows
            if topic_lower in r.get("topic", "").lower()
            or topic_lower in r.get("summary", "").lower()
        ]
    if not rows:
        return json.dumps({"message": f"No cached research found for '{topic}'. Consider running a web_search."})
    return json.dumps(rows, default=str, indent=2)


def cache_research(
    topic: str,
    summary: str,
    source: str = "",
) -> str:
    """Save research results to the cache for future reference.
    Use after conducting a web search to avoid duplicate searches."""
    row = db.insert_row("research_cache", {
        "topic": topic,
        "summary": summary,
        "source": source,
    })
    return json.dumps(row, default=str, indent=2)


# ═══════════════════════════════════════════════════════════════════════════
# Tool registry
# ═══════════════════════════════════════════════════════════════════════════

RESEARCH_TOOLS = [
    web_search,
    get_cached_research,
    cache_research,
]
