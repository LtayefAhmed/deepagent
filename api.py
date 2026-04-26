"""
Sandy Lab – REST API Interface
==================================
FastAPI-based API for the frontend team to integrate with the agent system.
Run: uvicorn api:app --reload --port 8000

Endpoints:
  POST /chat          – Send a message to the agent
  POST /approve       – Approve/reject a pending DB operation
  GET  /monitoring    – Get AI usage monitoring dashboard
  GET  /actions       – Get recent AI actions log
  GET  /health        – Health check
"""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from monitoring import monitor

app = FastAPI(
    title="Sandy Lab AI Agents API",
    description="Multi-agent system for Sandy's Treedome Lab management",
    version="1.0.0",
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Global agent + session state ───────────────────────────────────────────
_agent = None
_checkpointer = None
_sessions: dict[str, dict] = {}


def _get_agent():
    global _agent, _checkpointer
    if _agent is None:
        from agents import create_sandy_lab_agent
        _agent, _checkpointer = create_sandy_lab_agent()
    return _agent


# ── Models ─────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    response: str
    pending_approval: bool = False
    approval_details: Optional[dict] = None


class ApprovalRequest(BaseModel):
    session_id: str
    approved: bool
    action_id: Optional[int] = None


class ApprovalResponse(BaseModel):
    status: str
    response: Optional[str] = None


# ── Endpoints ──────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "sandy-lab-agents"}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Send a message to the Sandy Lab agent system."""
    agent = _get_agent()
    session_id = req.session_id or str(uuid.uuid4())[:8]
    config = {"configurable": {"thread_id": session_id}}

    monitor.log_action("api", "user_request", f"User message: {req.message[:200]}")

    try:
        from langgraph.types import Command

        result = agent.invoke(
            {"messages": [{"role": "user", "content": req.message}]},
            config,
        )

        # Check for pending interrupts
        state = agent.get_state(config)
        if state.next:
            # There's a pending approval
            interrupt_info = {}
            for task in state.tasks:
                if hasattr(task, 'interrupts') and task.interrupts:
                    for intr in task.interrupts:
                        interrupt_info = intr.value if hasattr(intr, 'value') else str(intr)

            entry = monitor.log_approval_request("database", "write_operation", interrupt_info if isinstance(interrupt_info, dict) else {})
            _sessions[session_id] = {"pending_action_id": entry["id"]}

            return ChatResponse(
                session_id=session_id,
                response="⚠️ A database write operation requires your approval.",
                pending_approval=True,
                approval_details=interrupt_info if isinstance(interrupt_info, dict) else {"action": str(interrupt_info)},
            )

        # Extract response
        response_text = ""
        if result and "messages" in result:
            last_msg = result["messages"][-1]
            response_text = last_msg.content if hasattr(last_msg, 'content') else str(last_msg)

        return ChatResponse(
            session_id=session_id,
            response=response_text,
        )

    except Exception as e:
        # Check for interrupt-based pause
        try:
            state = agent.get_state(config)
            if state.next:
                return ChatResponse(
                    session_id=session_id,
                    response="⚠️ A database operation requires your approval.",
                    pending_approval=True,
                )
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/approve", response_model=ApprovalResponse)
async def approve(req: ApprovalRequest):
    """Approve or reject a pending database operation."""
    from langgraph.types import Command

    agent = _get_agent()
    config = {"configurable": {"thread_id": req.session_id}}

    # Log the decision
    session_data = _sessions.get(req.session_id, {})
    action_id = req.action_id or session_data.get("pending_action_id")
    if action_id:
        monitor.log_approval_result(action_id, req.approved)

    try:
        if req.approved:
            result = agent.invoke(Command(resume=True), config)
        else:
            result = agent.invoke(Command(resume="reject"), config)

        response_text = ""
        if result and "messages" in result:
            last_msg = result["messages"][-1]
            response_text = last_msg.content if hasattr(last_msg, 'content') else str(last_msg)

        return ApprovalResponse(
            status="approved" if req.approved else "rejected",
            response=response_text,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/monitoring")
async def get_monitoring():
    """Get the AI usage monitoring dashboard data."""
    return monitor.get_summary()


@app.get("/actions")
async def get_actions(
    agent_name: Optional[str] = None,
    action_type: Optional[str] = None,
    limit: int = 50,
):
    """Get recent AI actions log."""
    actions = monitor.get_actions(agent_name=agent_name, action_type=action_type)
    return {"total": len(actions), "actions": actions[-limit:]}


@app.post("/monitoring/save")
async def save_monitoring():
    """Persist monitoring data to the database."""
    from tools.db_tools import db
    count = monitor.save_to_db(db)
    return {"saved_count": count}
