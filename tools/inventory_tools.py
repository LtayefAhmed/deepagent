"""
Sandy Lab – Inventory Tools
==============================
Read-oriented tools for the Inventory sub-agent to analyze stock levels,
identify shortages, and calculate project material requirements.
"""

from __future__ import annotations

import json
from typing import Optional

from tools.db_tools import db


# ═══════════════════════════════════════════════════════════════════════════
# Tool functions
# ═══════════════════════════════════════════════════════════════════════════

def check_stock_levels(category: Optional[str] = None) -> str:
    """Check current stock levels for all inventory items or a specific category.
    Returns each item with its quantity, minimum required, and stock status (OK / LOW / CRITICAL)."""
    items = db.get_table("inventory")
    if category:
        items = [i for i in items if i.get("category", "").lower() == category.lower()]

    report = []
    for item in items:
        qty = item.get("quantity", 0)
        min_req = item.get("min_required", 0)
        if min_req > 0:
            ratio = qty / min_req
            if ratio < 0.5:
                status = "🔴 CRITICAL"
            elif ratio < 1.0:
                status = "🟡 LOW"
            else:
                status = "🟢 OK"
        else:
            status = "🟢 OK"

        report.append({
            "id": item["id"],
            "name": item["name"],
            "category": item.get("category", ""),
            "quantity": qty,
            "unit": item.get("unit", ""),
            "min_required": min_req,
            "status": status,
        })
    return json.dumps(report, indent=2)


def get_low_stock_alerts() -> str:
    """Get all inventory items that are below their minimum required threshold.
    These items need urgent restocking."""
    items = db.get_table("inventory")
    alerts = []
    for item in items:
        qty = item.get("quantity", 0)
        min_req = item.get("min_required", 0)
        if qty < min_req:
            shortage = min_req - qty
            alerts.append({
                "id": item["id"],
                "name": item["name"],
                "category": item.get("category", ""),
                "current_quantity": qty,
                "min_required": min_req,
                "shortage": shortage,
                "unit": item.get("unit", ""),
                "urgency": "CRITICAL" if qty < min_req * 0.5 else "LOW",
            })
    if not alerts:
        return json.dumps({"message": "All stock levels are adequate. No alerts."})
    alerts.sort(key=lambda x: x["shortage"], reverse=True)
    return json.dumps({
        "alert_count": len(alerts),
        "alerts": alerts,
    }, indent=2)


def calculate_project_needs(project_id: int) -> str:
    """Calculate material requirements for a project and check availability.
    Shows what's needed, what's available, and any shortfalls."""
    reqs = db.get_table("project_requirements", {"project_id": project_id})
    if not reqs:
        return json.dumps({"message": f"No requirements defined for project {project_id}."})

    projects = db.get_table("projects", {"id": project_id})
    project_name = projects[0]["name"] if projects else f"Project #{project_id}"

    inventory = {item["id"]: item for item in db.get_table("inventory")}

    analysis = []
    total_shortfall = 0
    for req in reqs:
        inv_id = req.get("inventory_id")
        item = inventory.get(inv_id, {})
        required = req.get("required_quantity", 0)
        available = item.get("quantity", 0)
        shortfall = max(0, required - available)
        total_shortfall += shortfall

        analysis.append({
            "item_name": item.get("name", "Unknown"),
            "item_id": inv_id,
            "required": required,
            "available": available,
            "shortfall": shortfall,
            "unit": item.get("unit", ""),
            "status": "✅ Sufficient" if shortfall == 0 else "❌ Insufficient",
        })

    return json.dumps({
        "project": project_name,
        "project_id": project_id,
        "total_items_needed": len(analysis),
        "items_with_shortfall": sum(1 for a in analysis if a["shortfall"] > 0),
        "can_proceed": total_shortfall == 0,
        "details": analysis,
    }, indent=2)


def get_transaction_history(
    item_id: Optional[int] = None,
    limit: int = 20,
) -> str:
    """Get inventory transaction history showing all stock changes.
    Optionally filter by item_id. Returns most recent transactions first."""
    txns = db.get_table("inventory_transactions", {"inventory_id": item_id} if item_id else None)
    inventory = {item["id"]: item["name"] for item in db.get_table("inventory")}

    enriched = []
    for t in txns:
        enriched.append({
            "id": t["id"],
            "item_name": inventory.get(t.get("inventory_id"), "Unknown"),
            "item_id": t.get("inventory_id"),
            "change_amount": t.get("change_amount"),
            "reason": t.get("reason", ""),
            "created_at": t.get("created_at", ""),
        })
    enriched.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return json.dumps(enriched[:limit], default=str, indent=2)


def get_inventory_summary() -> str:
    """Get a high-level summary of inventory: total items, categories, total value of stock, and alert count."""
    items = db.get_table("inventory")
    categories = set(i.get("category", "Unknown") for i in items)
    low_count = sum(1 for i in items if i.get("quantity", 0) < i.get("min_required", 0))

    return json.dumps({
        "total_unique_items": len(items),
        "categories": sorted(categories),
        "total_units_in_stock": sum(i.get("quantity", 0) for i in items),
        "items_below_minimum": low_count,
        "health": "⚠️ Attention needed" if low_count > 0 else "✅ All good",
    }, indent=2)


# ═══════════════════════════════════════════════════════════════════════════
# Tool registry
# ═══════════════════════════════════════════════════════════════════════════

INVENTORY_TOOLS = [
    check_stock_levels,
    get_low_stock_alerts,
    calculate_project_needs,
    get_transaction_history,
    get_inventory_summary,
]
