"""
Sandy Lab – Interactive Test Runner
======================================
CLI interface to test the multi-agent system locally.
Handles human-in-the-loop approvals for database write operations.

Usage:
    python run.py                  # Full multi-agent mode
    python run.py --agent research # Test single agent
    python run.py --agent inventory
    python run.py --agent database
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid

# Fix Windows console encoding for emoji
if sys.platform == "win32":
    os.system("")
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from langgraph.types import Command

from monitoring import monitor


# ═══════════════════════════════════════════════════════════════════════════
# ANSI colors for pretty output
# ═══════════════════════════════════════════════════════════════════════════

class C:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    END = "\033[0m"


def banner():
    print(f"""
{C.CYAN}{C.BOLD}╔══════════════════════════════════════════════════════════╗
║  🧪  SANDY'S TREEDOME LAB  –  AI Agent System          ║
║  🐿️  Multi-Agent Orchestration with Human-in-the-Loop   ║
╚══════════════════════════════════════════════════════════╝{C.END}
{C.DIM}  Type your request and press Enter.
  Commands:  /dashboard  /actions  /quit  /help{C.END}
""")


def print_agent_msg(agent_name: str, content: str):
    colors = {
        "planner": C.BLUE,
        "research": C.GREEN,
        "inventory": C.YELLOW,
        "database": C.RED,
    }
    color = colors.get(agent_name, C.CYAN)
    icon = {"planner": "🧠", "research": "🔬", "inventory": "📦", "database": "🗄️"}.get(agent_name, "🤖")
    print(f"\n{color}{C.BOLD}{icon} [{agent_name.upper()}]{C.END}")
    print(f"{color}{content}{C.END}")


# ═══════════════════════════════════════════════════════════════════════════
# Human-in-the-loop handler
# ═══════════════════════════════════════════════════════════════════════════

def handle_interrupts(agent, config: dict, state) -> dict | None:
    """Check for pending interrupts and prompt the user for approval.

    Returns the final state after all interrupts are resolved, or None.
    """
    while True:
        state = agent.get_state(config)

        # Check if there are any pending tasks (interrupts)
        if not state.next:
            break

        has_interrupts = False
        for task in state.tasks:
            if hasattr(task, 'interrupts') and task.interrupts:
                has_interrupts = True
                for interrupt in task.interrupts:
                    interrupt_value = interrupt.value if hasattr(interrupt, 'value') else interrupt

                    print(f"\n{C.RED}{C.BOLD}{'='*60}")
                    print(f"  ⚠️  DATABASE WRITE – APPROVAL REQUIRED")
                    print(f"{'='*60}{C.END}")

                    # Display the interrupt details
                    if isinstance(interrupt_value, dict):
                        tool_name = interrupt_value.get("tool_name", "unknown")
                        tool_args = interrupt_value.get("args", {})
                        print(f"  {C.YELLOW}Tool:{C.END}  {tool_name}")
                        print(f"  {C.YELLOW}Args:{C.END}")
                        for k, v in tool_args.items():
                            print(f"    • {k}: {v}")
                    else:
                        print(f"  {C.YELLOW}Action:{C.END} {interrupt_value}")

                    print(f"\n{C.RED}{'─'*60}{C.END}")

                    # Log the approval request
                    entry = monitor.log_approval_request(
                        "database",
                        str(interrupt_value) if not isinstance(interrupt_value, dict)
                        else interrupt_value.get("tool_name", "unknown"),
                        interrupt_value if isinstance(interrupt_value, dict) else {},
                    )

                    # Get user decision
                    while True:
                        decision = input(f"  {C.BOLD}Approve? (y/n/details): {C.END}").strip().lower()
                        if decision in ("y", "yes"):
                            monitor.log_approval_result(entry["id"], approved=True)
                            print(f"  {C.GREEN}✅ Approved – executing...{C.END}")
                            break
                        elif decision in ("n", "no"):
                            monitor.log_approval_result(entry["id"], approved=False)
                            print(f"  {C.RED}❌ Rejected – operation cancelled.{C.END}")
                            break
                        elif decision in ("d", "details"):
                            print(f"\n  Full interrupt data: {interrupt_value}\n")
                        else:
                            print(f"  {C.DIM}Please enter 'y' to approve or 'n' to reject.{C.END}")

                    if decision in ("n", "no"):
                        # Resume with rejection
                        try:
                            result = agent.invoke(
                                Command(resume={"action": "reject", "reason": "User rejected the operation"}),
                                config,
                            )
                        except Exception:
                            # Some models handle rejection differently
                            result = agent.invoke(Command(resume="reject"), config)
                        return result
                    else:
                        # Resume with approval
                        try:
                            result = agent.invoke(Command(resume=True), config)
                        except Exception as e:
                            print(f"  {C.DIM}Resume note: {e}{C.END}")
                            result = agent.invoke(Command(resume=None), config)
                        # Continue loop to check for more interrupts
                        continue

        if not has_interrupts:
            break

    # Return final state
    final_state = agent.get_state(config)
    return final_state.values if hasattr(final_state, 'values') else None


# ═══════════════════════════════════════════════════════════════════════════
# Stream handler – shows agent activity in real-time
# ═══════════════════════════════════════════════════════════════════════════

def process_stream_events(agent, user_input: str, config: dict):
    """Stream agent execution and handle interrupts."""
    import time
    print(f"\n{C.DIM}  Processing...{C.END}")

    max_retries = 3
    for attempt in range(max_retries):
        try:
            result = agent.invoke(
                {"messages": [{"role": "user", "content": user_input}]},
                config,
            )

            # Log the interaction
            monitor.log_action("planner", "user_request", f"User asked: {user_input[:100]}")

            # Extract and display the response
            if result and "messages" in result:
                last_msg = result["messages"][-1]
                content = last_msg.content if hasattr(last_msg, 'content') else str(last_msg)
                if content:
                    print_agent_msg("planner", content)

            return result

        except Exception as e:
            error_str = str(e)

            # Handle rate limiting with retry
            if "TooManyRequests" in error_str or "rate" in error_str.lower():
                wait = (attempt + 1) * 5
                if attempt < max_retries - 1:
                    print(f"  {C.YELLOW}  ⏳ Rate limited. Retrying in {wait}s... ({attempt+1}/{max_retries}){C.END}")
                    time.sleep(wait)
                    continue
                else:
                    print(f"\n{C.RED}  ❌ Rate limited after {max_retries} retries. Try again in a minute.{C.END}")
                    monitor.log_action("system", "error", "Rate limit exceeded")
                    return None

            # Check if this is an interrupt (graph paused for approval)
            if "interrupt" in error_str.lower() or "Interrupt" in type(e).__name__:
                print(f"\n{C.YELLOW}  ⏸️  Agent paused for approval...{C.END}")
                return handle_interrupts(agent, config, None)

            # Check state for interrupts even after exceptions
            try:
                state = agent.get_state(config)
                if state.next:
                    return handle_interrupts(agent, config, state)
            except Exception:
                pass

            print(f"\n{C.RED}  ❌ Error: {e}{C.END}")
            monitor.log_action("system", "error", str(e))
            return None


# ═══════════════════════════════════════════════════════════════════════════
# Main loop
# ═══════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Sandy Lab AI Agent Test Runner")
    parser.add_argument(
        "--agent",
        choices=["research", "inventory", "database"],
        help="Test a single agent in isolation (default: full multi-agent)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override model spec (e.g., 'openrouter:google/gemma-3-27b-it:free')",
    )
    args = parser.parse_args()

    banner()

    # Import and create agent
    print(f"{C.DIM}  Initializing agent system...{C.END}")

    try:
        if args.agent:
            from agents import create_standalone_agent
            agent, checkpointer = create_standalone_agent(args.agent, args.model)
            print(f"{C.GREEN}  ✅ Standalone {args.agent} agent ready!{C.END}")
        else:
            from agents import create_sandy_lab_agent
            agent, checkpointer = create_sandy_lab_agent(args.model)
            print(f"{C.GREEN}  ✅ Multi-agent system ready! (Planner + Research + Inventory + Database){C.END}")
    except Exception as e:
        print(f"{C.RED}  ❌ Failed to initialize: {e}{C.END}")
        print(f"{C.DIM}  Make sure OPENROUTER_API_KEY is set in .env{C.END}")
        sys.exit(1)

    # Session config with thread_id for checkpointing
    thread_id = str(uuid.uuid4())[:8]
    session_config = {"configurable": {"thread_id": thread_id}}
    print(f"{C.DIM}  Session: {thread_id}{C.END}\n")

    # Interactive loop
    while True:
        try:
            user_input = input(f"{C.BOLD}🐿️ Sandy Lab > {C.END}").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n{C.DIM}  Goodbye! 🐿️{C.END}")
            break

        if not user_input:
            continue

        # Handle commands
        if user_input.startswith("/"):
            cmd = user_input.lower()
            if cmd in ("/quit", "/exit", "/q"):
                print(f"\n{C.DIM}  Goodbye! 🐿️{C.END}")
                break
            elif cmd == "/dashboard":
                monitor.print_dashboard()
            elif cmd == "/actions":
                monitor.print_recent_actions(15)
            elif cmd == "/save":
                from tools.db_tools import db
                count = monitor.save_to_db(db)
                print(f"  {C.GREEN}Saved {count} actions to ai_actions_log{C.END}")
            elif cmd == "/help":
                print(f"""
{C.CYAN}  Available commands:{C.END}
    /dashboard  – Show AI monitoring dashboard
    /actions    – Show recent AI actions
    /save       – Save monitoring log to database
    /quit       – Exit the program
    /help       – Show this help message

{C.CYAN}  Example queries:{C.END}
    "What items are low in stock?"
    "Search for underwater propulsion methods"
    "Create a new project called Bubble Analyzer"
    "What materials does the Underwater Rocket need?"
    "Show me all experiment logs"
""")
            else:
                print(f"  {C.DIM}Unknown command. Type /help for options.{C.END}")
            continue

        # Process the user's request
        process_stream_events(agent, user_input, session_config)

    # Final dashboard
    if monitor.get_summary()["total_actions"] > 0:
        monitor.print_dashboard()


if __name__ == "__main__":
    main()
