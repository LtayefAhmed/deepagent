"""
Sandy Lab – AI Usage Monitoring
==================================
Tracks every AI agent action for auditing and transparency.
Logs to both in-memory store and the `ai_actions_log` DB table.

Provides:
  • AIMonitor  – singleton tracker for all agent activity
  • Logging of tool calls, model invocations, token usage
  • Pretty dashboard for CLI output
  • DB persistence of the audit trail
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional


class AIMonitor:
    """Centralized monitor for all AI agent activity in Sandy Lab."""

    def __init__(self):
        self._actions: list[dict[str, Any]] = []
        self._token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        self._tool_call_counts: dict[str, int] = {}
        self._agent_call_counts: dict[str, int] = {}
        self._start_time = datetime.now()
        self._pending_approvals: list[dict] = []

    # ── Logging ────────────────────────────────────────────────────────
    def log_action(
        self,
        agent_name: str,
        action_type: str,
        description: str,
        metadata: Optional[dict] = None,
        status: str = "completed",
    ) -> dict:
        """Log an AI action for auditing.

        Args:
            agent_name: Which agent performed the action (planner, research, inventory, database)
            action_type: Category (tool_call, model_call, delegation, approval_request, etc.)
            description: Human-readable description
            metadata: Extra data (tool args, results, etc.)
            status: completed | pending | rejected | approved
        """
        entry = {
            "id": len(self._actions) + 1,
            "timestamp": datetime.now().isoformat(),
            "agent_name": agent_name,
            "action_type": action_type,
            "description": description,
            "metadata": metadata or {},
            "status": status,
        }
        self._actions.append(entry)

        # Track counts
        if action_type == "tool_call":
            tool_name = metadata.get("tool_name", "unknown") if metadata else "unknown"
            self._tool_call_counts[tool_name] = self._tool_call_counts.get(tool_name, 0) + 1
        self._agent_call_counts[agent_name] = self._agent_call_counts.get(agent_name, 0) + 1

        return entry

    def log_tool_call(self, agent_name: str, tool_name: str, args: dict, result: str = "") -> dict:
        """Convenience: log a tool invocation."""
        return self.log_action(
            agent_name=agent_name,
            action_type="tool_call",
            description=f"Called {tool_name}",
            metadata={"tool_name": tool_name, "arguments": args, "result_preview": result[:200] if result else ""},
        )

    def log_approval_request(self, agent_name: str, tool_name: str, args: dict) -> dict:
        """Log when a write operation requires user approval."""
        entry = self.log_action(
            agent_name=agent_name,
            action_type="approval_request",
            description=f"⚠️ Approval requested for {tool_name}",
            metadata={"tool_name": tool_name, "arguments": args},
            status="pending",
        )
        self._pending_approvals.append(entry)
        return entry

    def log_approval_result(self, action_id: int, approved: bool) -> None:
        """Update a pending approval with the user's decision."""
        for action in self._actions:
            if action["id"] == action_id:
                action["status"] = "approved" if approved else "rejected"
                action["metadata"]["decision_time"] = datetime.now().isoformat()
                break
        self._pending_approvals = [a for a in self._pending_approvals if a["id"] != action_id]

    def log_delegation(self, from_agent: str, to_agent: str, task_description: str) -> dict:
        """Log when the planner delegates to a sub-agent."""
        return self.log_action(
            agent_name=from_agent,
            action_type="delegation",
            description=f"Delegated to {to_agent}",
            metadata={"target_agent": to_agent, "task": task_description[:300]},
        )

    def update_token_usage(self, prompt: int = 0, completion: int = 0) -> None:
        """Accumulate token usage statistics."""
        self._token_usage["prompt_tokens"] += prompt
        self._token_usage["completion_tokens"] += completion
        self._token_usage["total_tokens"] += prompt + completion

    # ── Queries ────────────────────────────────────────────────────────
    def get_actions(self, agent_name: Optional[str] = None, action_type: Optional[str] = None) -> list[dict]:
        """Retrieve logged actions with optional filters."""
        actions = self._actions
        if agent_name:
            actions = [a for a in actions if a["agent_name"] == agent_name]
        if action_type:
            actions = [a for a in actions if a["action_type"] == action_type]
        return actions

    def get_summary(self) -> dict:
        """Get a summary dashboard of all AI activity."""
        elapsed = (datetime.now() - self._start_time).total_seconds()
        return {
            "session_duration_seconds": round(elapsed, 1),
            "total_actions": len(self._actions),
            "actions_by_agent": dict(self._agent_call_counts),
            "actions_by_tool": dict(self._tool_call_counts),
            "token_usage": dict(self._token_usage),
            "pending_approvals": len(self._pending_approvals),
            "approval_stats": {
                "total_requests": sum(1 for a in self._actions if a["action_type"] == "approval_request"),
                "approved": sum(1 for a in self._actions if a.get("status") == "approved"),
                "rejected": sum(1 for a in self._actions if a.get("status") == "rejected"),
                "pending": len(self._pending_approvals),
            },
        }

    # ── Display ────────────────────────────────────────────────────────
    def print_dashboard(self) -> None:
        """Print a formatted monitoring dashboard to the console."""
        summary = self.get_summary()
        print("\n" + "=" * 60)
        print("🔬  SANDY LAB – AI MONITORING DASHBOARD")
        print("=" * 60)
        print(f"  ⏱  Session Duration : {summary['session_duration_seconds']}s")
        print(f"  📊 Total Actions    : {summary['total_actions']}")
        print(f"  🔤 Tokens Used      : {summary['token_usage']['total_tokens']}")
        print()
        print("  📋 Actions by Agent:")
        for agent, count in summary["actions_by_agent"].items():
            print(f"     • {agent:20s} : {count}")
        print()
        print("  🔧 Tool Calls:")
        for tool, count in summary["actions_by_tool"].items():
            print(f"     • {tool:30s} : {count}")
        print()
        approval = summary["approval_stats"]
        print("  🛡️  Approval Gate:")
        print(f"     • Requested : {approval['total_requests']}")
        print(f"     • Approved  : {approval['approved']}")
        print(f"     • Rejected  : {approval['rejected']}")
        print(f"     • Pending   : {approval['pending']}")
        print("=" * 60 + "\n")

    def print_recent_actions(self, n: int = 10) -> None:
        """Print the most recent N actions."""
        recent = self._actions[-n:]
        print(f"\n  📜 Last {len(recent)} Actions:")
        print("  " + "-" * 56)
        for a in recent:
            ts = a["timestamp"].split("T")[1][:8]
            status_icon = {"completed": "✅", "pending": "⏳", "approved": "👍", "rejected": "❌"}.get(a["status"], "❓")
            print(f"  {status_icon} [{ts}] {a['agent_name']:12s} | {a['action_type']:18s} | {a['description']}")
        print()

    # ── DB Persistence ─────────────────────────────────────────────────
    def save_to_db(self, db_manager) -> int:
        """Persist all logged actions to the ai_actions_log table.

        Returns number of rows inserted.
        """
        count = 0
        for action in self._actions:
            db_manager.insert_row("ai_actions_log", {
                "action_type": action["action_type"],
                "description": action["description"],
                "metadata": json.dumps({
                    "agent_name": action["agent_name"],
                    "status": action["status"],
                    **action.get("metadata", {}),
                }),
            })
            count += 1
        return count


# ═══════════════════════════════════════════════════════════════════════════
# Global monitor instance
# ═══════════════════════════════════════════════════════════════════════════

monitor = AIMonitor()
