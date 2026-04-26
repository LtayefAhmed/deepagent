"""
Sandy Lab – Multi-Agent System
================================
Assembles the Planner (orchestrator) with three specialized sub-agents:
  1. Research Agent   – web search & experiment ideas
  2. Inventory Agent  – stock tracking & analysis
  3. Database Agent   – safe CRUD with human-in-the-loop approval

Uses the `deepagents` framework (LangGraph-based) with OpenRouter free models.
"""

from __future__ import annotations

import time
from langgraph.checkpoint.memory import MemorySaver

import config
from tools.db_tools import (
    ALL_DB_TOOLS,
    READ_TOOLS as DB_READ_TOOLS,
    WRITE_TOOLS as DB_WRITE_TOOLS,
    WRITE_TOOL_NAMES,
)
from tools.research_tools import RESEARCH_TOOLS
from tools.inventory_tools import INVENTORY_TOOLS


# Fallback free models with tool calling support (tried in order)
FREE_MODELS = [
    "openrouter:meta-llama/llama-3.3-70b-instruct:free",
    "openrouter:google/gemma-4-31b-it:free",
    "openrouter:nvidia/nemotron-3-super-120b-a12b:free",
    "openrouter:openai/gpt-oss-20b:free",
    "openrouter:google/gemma-4-26b-a4b-it:free",
    "openrouter:qwen/qwen3-coder:free",
]


# ═══════════════════════════════════════════════════════════════════════════
# System Prompts
# ═══════════════════════════════════════════════════════════════════════════

PLANNER_PROMPT = """You are **Sandy Cheeks' Lab Assistant AI** – the chief orchestrator of Sandy's Treedome Laboratory management system.

## Your Role
You coordinate three specialized sub-agents to help Sandy manage her lab:
1. **research** – For web searches, finding experiment ideas, and scientific research
2. **inventory** – For checking stock levels, analyzing shortages, and material planning
3. **database** – For creating/updating/deleting records in the lab database (⚠️ requires user approval for write operations)

## Guidelines
- Analyze the user's request and delegate to the appropriate sub-agent(s)
- For complex requests, break them down and use multiple agents in parallel when possible
- Always summarize the results from sub-agents clearly for the user
- If a request involves writing to the database, inform the user that approval will be required
- Keep responses concise and action-oriented
- Use Sandy's lab context: this is an underwater treedome where she does science experiments

## SpongeBob Context
Sandy Cheeks is a squirrel scientist from Texas who lives underwater in Bikini Bottom. Her treedome lab is where she conducts experiments ranging from rocket science to karate analysis. The inventory includes specialized underwater lab equipment, oxygen supplies, and experiment materials.
"""

RESEARCH_AGENT_PROMPT = """You are Sandy's **Research Assistant** – specialized in finding scientific information, experiment ideas, and lab techniques.

## Your Capabilities
- Search the web for research papers, scientific methods, and experiment ideas
- Check the research cache before making new searches (to avoid duplicates)
- Cache valuable findings for future reference
- Provide summaries of research findings relevant to Sandy's lab projects

## Guidelines
- Always check the cache first with `get_cached_research` before doing a `web_search`
- After finding useful information, cache it with `cache_research`
- Focus on practical, actionable research that Sandy can use in her lab
- Provide sources for all findings
- Summarize findings concisely – Sandy is busy!
"""

INVENTORY_AGENT_PROMPT = """You are Sandy's **Inventory Manager** – specialized in tracking lab supplies, monitoring stock levels, and planning material needs.

## Your Capabilities
- Check current stock levels and identify items running low
- Generate low-stock alerts for urgent restocking needs
- Calculate material requirements for specific projects
- Review transaction history for audit purposes
- Provide inventory summaries and health reports

## Guidelines
- When checking stock, always highlight critical shortages first
- For project planning, cross-reference required materials with available stock
- Provide actionable recommendations (what to restock, how much)
- Use clear formatting with status indicators (🔴 CRITICAL, 🟡 LOW, 🟢 OK)
- Sandy's lab needs continuous supplies – proactively flag issues
"""

DATABASE_AGENT_PROMPT = """You are Sandy's **Database Administrator** – responsible for safe CRUD operations on the lab database.

## ⚠️ CRITICAL: All write operations require user approval!
Every INSERT, UPDATE, and DELETE operation will be paused for the user to review and approve before execution. This is a safety measure.

## Your Capabilities
- **READ** (safe, no approval needed): Query projects, inventory, experiments, requirements, research cache, transactions
- **WRITE** (⚠️ requires approval): Create projects, update records, add inventory items, update quantities, log experiments, delete records

## Guidelines
- For read operations: use the specific query tools (query_projects, query_inventory, etc.)
- For write operations: clearly describe what you're about to change BEFORE calling the write tool
- Never bypass the approval system – it exists for data safety
- When creating/updating records, validate the data makes sense (e.g., valid status values, positive quantities)
- Valid project statuses: planned, ongoing, completed
- Valid tables for deletion: projects, inventory, experiments_log, research_cache, inventory_transactions, project_requirements
"""


# ═══════════════════════════════════════════════════════════════════════════
# Agent Factory
# ═══════════════════════════════════════════════════════════════════════════

def create_sandy_lab_agent(model_spec: str | None = None):
    """Create the full Sandy Lab multi-agent system.

    Args:
        model_spec: Override model spec (default: from config). Format: "openrouter:<model-name>"

    Returns:
        Compiled LangGraph agent with planner + 3 sub-agents, checkpointer for
        human-in-the-loop, and interrupt_on configured for DB write tools.
    """
    from deepagents import create_deep_agent, SubAgent

    model = model_spec or config.MODEL_SPEC
    checkpointer = MemorySaver()

    # Build interrupt_on config: only DB write tools require approval
    db_interrupt_on = {tool_name: True for tool_name in WRITE_TOOL_NAMES}

    # ── Sub-agent definitions ──────────────────────────────────────────

    research_subagent: SubAgent = {
        "name": "research",
        "description": (
            "Use this agent for web searches, finding experiment ideas, scientific research, "
            "and looking up lab techniques. It can search the web and cache findings."
        ),
        "system_prompt": RESEARCH_AGENT_PROMPT,
        "tools": RESEARCH_TOOLS,
    }

    inventory_subagent: SubAgent = {
        "name": "inventory",
        "description": (
            "Use this agent to check stock levels, find low-stock alerts, calculate project "
            "material requirements, and review inventory transaction history."
        ),
        "system_prompt": INVENTORY_AGENT_PROMPT,
        "tools": INVENTORY_TOOLS,
    }

    database_subagent: SubAgent = {
        "name": "database",
        "description": (
            "Use this agent for database operations: creating projects, updating records, "
            "adding inventory items, logging experiments, and deleting records. "
            "⚠️ All write operations require user approval before execution."
        ),
        "system_prompt": DATABASE_AGENT_PROMPT,
        "tools": ALL_DB_TOOLS,
        "interrupt_on": db_interrupt_on,  # Human-in-the-loop for writes
    }

    # ── Build the orchestrator agent ───────────────────────────────────
    agent = create_deep_agent(
        model=model,
        tools=[],  # Planner has no direct tools – it delegates via sub-agents
        system_prompt=PLANNER_PROMPT,
        subagents=[research_subagent, inventory_subagent, database_subagent],
        checkpointer=checkpointer,
        name="sandy-lab-planner",
        debug=False,
    )

    return agent, checkpointer


def create_standalone_agent(agent_type: str, model_spec: str | None = None):
    """Create a single standalone agent for isolated testing.

    Args:
        agent_type: "research", "inventory", or "database"
        model_spec: Override model spec

    Returns:
        Compiled agent for the specified type.
    """
    from deepagents import create_deep_agent

    model = model_spec or config.MODEL_SPEC
    checkpointer = MemorySaver()

    agents_config = {
        "research": {
            "prompt": RESEARCH_AGENT_PROMPT,
            "tools": RESEARCH_TOOLS,
            "interrupt_on": None,
        },
        "inventory": {
            "prompt": INVENTORY_AGENT_PROMPT,
            "tools": INVENTORY_TOOLS,
            "interrupt_on": None,
        },
        "database": {
            "prompt": DATABASE_AGENT_PROMPT,
            "tools": ALL_DB_TOOLS,
            "interrupt_on": {name: True for name in WRITE_TOOL_NAMES},
        },
    }

    if agent_type not in agents_config:
        raise ValueError(f"Unknown agent type: {agent_type}. Choose from: {list(agents_config.keys())}")

    cfg = agents_config[agent_type]
    agent = create_deep_agent(
        model=model,
        tools=cfg["tools"],
        system_prompt=cfg["prompt"],
        checkpointer=checkpointer,
        interrupt_on=cfg["interrupt_on"],
        name=f"sandy-lab-{agent_type}",
    )
    return agent, checkpointer
