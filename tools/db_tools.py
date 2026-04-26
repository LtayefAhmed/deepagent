"""
Sandy Lab – Database Tools
===========================
Provides CRUD tools for the Sandy Lab PostgreSQL database.
Operates in **mock mode** (in-memory) or **live mode** (psycopg2).

WRITE operations are designed to be gated by `interrupt_on` so the user
must approve every INSERT / UPDATE / DELETE before it hits the database.
"""

from __future__ import annotations

import json
import copy
from datetime import datetime
from typing import Optional

import config


# ═══════════════════════════════════════════════════════════════════════════
# Mock data  –  SpongeBob-themed sample data for Sandy's Treedome Lab
# ═══════════════════════════════════════════════════════════════════════════

_MOCK_DATA: dict[str, list[dict]] = {
    "projects": [
        {"id": 1, "name": "Underwater Rocket", "description": "Build a rocket that works at the bottom of the ocean", "status": "ongoing", "priority": 1, "created_at": "2026-04-20T10:00:00"},
        {"id": 2, "name": "Karate Glove Analyzer", "description": "AI-powered karate move analysis system", "status": "planned", "priority": 2, "created_at": "2026-04-21T09:00:00"},
        {"id": 3, "name": "Nutty Butter Synthesizer", "description": "Synthesize acorn butter from sea-floor minerals", "status": "completed", "priority": 3, "created_at": "2026-04-15T08:00:00"},
    ],
    "inventory": [
        {"id": 1, "name": "Oxygen Tank", "category": "Life Support", "quantity": 15, "unit": "tanks", "min_required": 5, "last_updated": "2026-04-25T12:00:00"},
        {"id": 2, "name": "Acorn Fuel", "category": "Fuel", "quantity": 3, "unit": "barrels", "min_required": 10, "last_updated": "2026-04-24T14:00:00"},
        {"id": 3, "name": "Glass Beakers", "category": "Lab Equipment", "quantity": 50, "unit": "pieces", "min_required": 20, "last_updated": "2026-04-25T09:00:00"},
        {"id": 4, "name": "Rocket Propellant", "category": "Fuel", "quantity": 2, "unit": "liters", "min_required": 15, "last_updated": "2026-04-23T16:00:00"},
        {"id": 5, "name": "Titanium Bolts", "category": "Hardware", "quantity": 200, "unit": "pieces", "min_required": 50, "last_updated": "2026-04-25T11:00:00"},
        {"id": 6, "name": "Water Purifier Filters", "category": "Life Support", "quantity": 8, "unit": "filters", "min_required": 10, "last_updated": "2026-04-22T10:00:00"},
    ],
    "project_requirements": [
        {"id": 1, "project_id": 1, "inventory_id": 2, "required_quantity": 8},
        {"id": 2, "project_id": 1, "inventory_id": 4, "required_quantity": 12},
        {"id": 3, "project_id": 1, "inventory_id": 5, "required_quantity": 100},
        {"id": 4, "project_id": 2, "inventory_id": 3, "required_quantity": 5},
    ],
    "experiments_log": [
        {"id": 1, "project_id": 1, "result": "Rocket ignited but extinguished by surrounding water", "success": False, "notes": "Need waterproof ignition system", "created_at": "2026-04-22T15:00:00"},
        {"id": 2, "project_id": 3, "result": "Successfully synthesized 500ml of acorn butter", "success": True, "notes": "Taste-tested by Sandy - approved!", "created_at": "2026-04-18T11:00:00"},
    ],
    "research_cache": [
        {"id": 1, "topic": "underwater propulsion", "summary": "Ion thrusters and water-jet propulsion are viable underwater.", "source": "Marine Engineering Journal", "created_at": "2026-04-20T13:00:00"},
    ],
    "inventory_transactions": [
        {"id": 1, "inventory_id": 2, "change_amount": -5, "reason": "Used for Underwater Rocket test #1", "created_at": "2026-04-22T14:00:00"},
    ],
    "agent_tasks": [],
    "ai_actions_log": [],
}


# ═══════════════════════════════════════════════════════════════════════════
# Database Manager  –  abstracts mock vs real DB
# ═══════════════════════════════════════════════════════════════════════════

class DatabaseManager:
    """Unified interface for database operations (mock & live)."""

    def __init__(self):
        self.use_mock = config.USE_MOCK_DB
        self._conn = None
        self._mock = copy.deepcopy(_MOCK_DATA)
        self._id_counters = {
            table: max((r["id"] for r in rows), default=0) + 1
            for table, rows in self._mock.items()
        }

    # ── Connection ─────────────────────────────────────────────────────
    def _get_conn(self):
        if self._conn is None:
            import psycopg2
            self._conn = psycopg2.connect(**config.DB_CONFIG)
            self._conn.autocommit = True
        return self._conn

    # ── Generic query (live) ───────────────────────────────────────────
    def _execute_live(self, query: str, params: tuple = ()):
        import psycopg2.extras
        conn = self._get_conn()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            if cur.description:
                return [dict(row) for row in cur.fetchall()]
            return {"affected_rows": cur.rowcount}

    # ── Generic query (mock) ──────────────────────────────────────────
    def _next_id(self, table: str) -> int:
        nid = self._id_counters.get(table, 1)
        self._id_counters[table] = nid + 1
        return nid

    # ── READ helpers ──────────────────────────────────────────────────
    def get_table(self, table: str, filters: dict | None = None) -> list[dict]:
        if self.use_mock:
            rows = self._mock.get(table, [])
            if filters:
                rows = [r for r in rows if all(r.get(k) == v for k, v in filters.items())]
            return rows
        where = ""
        params: tuple = ()
        if filters:
            clauses = [f"{k} = %s" for k in filters]
            where = " WHERE " + " AND ".join(clauses)
            params = tuple(filters.values())
        return self._execute_live(f"SELECT * FROM {table}{where}", params)

    def insert_row(self, table: str, data: dict) -> dict:
        if self.use_mock:
            data["id"] = self._next_id(table)
            if "created_at" not in data and "last_updated" not in data:
                data["created_at"] = datetime.now().isoformat()
            self._mock.setdefault(table, []).append(data)
            return data
        cols = ", ".join(data.keys())
        vals = ", ".join(["%s"] * len(data))
        result = self._execute_live(
            f"INSERT INTO {table} ({cols}) VALUES ({vals}) RETURNING *",
            tuple(data.values()),
        )
        return result[0] if result else data

    def update_row(self, table: str, row_id: int, updates: dict) -> dict:
        if self.use_mock:
            for row in self._mock.get(table, []):
                if row["id"] == row_id:
                    row.update(updates)
                    return row
            return {"error": f"Row {row_id} not found in {table}"}
        sets = ", ".join(f"{k} = %s" for k in updates)
        params = (*updates.values(), row_id)
        result = self._execute_live(
            f"UPDATE {table} SET {sets} WHERE id = %s RETURNING *", params
        )
        return result[0] if result else {"error": "not found"}

    def delete_row(self, table: str, row_id: int) -> dict:
        if self.use_mock:
            before = len(self._mock.get(table, []))
            self._mock[table] = [r for r in self._mock.get(table, []) if r["id"] != row_id]
            removed = before - len(self._mock[table])
            return {"deleted": removed}
        return self._execute_live(f"DELETE FROM {table} WHERE id = %s", (row_id,))


# ═══════════════════════════════════════════════════════════════════════════
# Singleton DB manager
# ═══════════════════════════════════════════════════════════════════════════
db = DatabaseManager()


# ═══════════════════════════════════════════════════════════════════════════
# Tool functions  –  READ (safe, no approval needed)
# ═══════════════════════════════════════════════════════════════════════════

def query_projects(
    status: Optional[str] = None,
    project_id: Optional[int] = None,
) -> str:
    """Query projects from the database. Optionally filter by status ('planned', 'ongoing', 'completed') or project_id."""
    filters = {}
    if status:
        filters["status"] = status
    if project_id:
        filters["id"] = project_id
    results = db.get_table("projects", filters or None)
    return json.dumps(results, default=str, indent=2)


def query_inventory(
    category: Optional[str] = None,
    item_id: Optional[int] = None,
) -> str:
    """Query inventory items. Optionally filter by category or item_id."""
    filters = {}
    if category:
        filters["category"] = category
    if item_id:
        filters["id"] = item_id
    results = db.get_table("inventory", filters or None)
    return json.dumps(results, default=str, indent=2)


def query_experiments(
    project_id: Optional[int] = None,
    success: Optional[bool] = None,
) -> str:
    """Query experiment logs. Optionally filter by project_id or success status."""
    filters = {}
    if project_id:
        filters["project_id"] = project_id
    if success is not None:
        filters["success"] = success
    results = db.get_table("experiments_log", filters or None)
    return json.dumps(results, default=str, indent=2)


def query_project_requirements(project_id: Optional[int] = None) -> str:
    """Query project material requirements, optionally filtered by project_id."""
    filters = {"project_id": project_id} if project_id else None
    reqs = db.get_table("project_requirements", filters)
    # Enrich with item names
    inventory = {item["id"]: item["name"] for item in db.get_table("inventory")}
    for req in reqs:
        req["item_name"] = inventory.get(req.get("inventory_id"), "Unknown")
    return json.dumps(reqs, default=str, indent=2)


def query_research_cache(topic: Optional[str] = None) -> str:
    """Query cached research results. Optionally filter by topic keyword."""
    rows = db.get_table("research_cache")
    if topic:
        topic_lower = topic.lower()
        rows = [r for r in rows if topic_lower in r.get("topic", "").lower()
                or topic_lower in r.get("summary", "").lower()]
    return json.dumps(rows, default=str, indent=2)


def query_inventory_transactions(inventory_id: Optional[int] = None) -> str:
    """Query inventory transaction history. Optionally filter by inventory_id."""
    filters = {"inventory_id": inventory_id} if inventory_id else None
    results = db.get_table("inventory_transactions", filters)
    return json.dumps(results, default=str, indent=2)


# ═══════════════════════════════════════════════════════════════════════════
# Tool functions  –  WRITE (⚠ require user approval via interrupt_on)
# ═══════════════════════════════════════════════════════════════════════════

def create_project(
    name: str,
    description: str = "",
    status: str = "planned",
    priority: int = 1,
) -> str:
    """Create a new project in the database. Status must be one of: planned, ongoing, completed."""
    row = db.insert_row("projects", {
        "name": name,
        "description": description,
        "status": status,
        "priority": priority,
    })
    return json.dumps(row, default=str, indent=2)


def update_project(
    project_id: int,
    name: Optional[str] = None,
    description: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[int] = None,
) -> str:
    """Update an existing project. Only provided fields will be changed."""
    updates = {}
    if name is not None:
        updates["name"] = name
    if description is not None:
        updates["description"] = description
    if status is not None:
        updates["status"] = status
    if priority is not None:
        updates["priority"] = priority
    if not updates:
        return json.dumps({"error": "No fields to update"})
    row = db.update_row("projects", project_id, updates)
    return json.dumps(row, default=str, indent=2)


def add_inventory_item(
    name: str,
    category: str,
    quantity: int = 0,
    unit: str = "pieces",
    min_required: int = 0,
) -> str:
    """Add a new item to the inventory."""
    row = db.insert_row("inventory", {
        "name": name,
        "category": category,
        "quantity": quantity,
        "unit": unit,
        "min_required": min_required,
        "last_updated": datetime.now().isoformat(),
    })
    return json.dumps(row, default=str, indent=2)


def update_inventory_quantity(
    item_id: int,
    new_quantity: int,
    reason: str = "",
) -> str:
    """Update the quantity of an inventory item and log the transaction."""
    # Get current quantity for transaction delta
    items = db.get_table("inventory", {"id": item_id})
    if not items:
        return json.dumps({"error": f"Item {item_id} not found"})
    old_qty = items[0]["quantity"]
    delta = new_quantity - old_qty

    # Update inventory
    row = db.update_row("inventory", item_id, {
        "quantity": new_quantity,
        "last_updated": datetime.now().isoformat(),
    })
    # Log transaction
    db.insert_row("inventory_transactions", {
        "inventory_id": item_id,
        "change_amount": delta,
        "reason": reason or f"Quantity updated from {old_qty} to {new_quantity}",
    })
    return json.dumps(row, default=str, indent=2)


def log_experiment(
    project_id: int,
    result: str,
    success: bool,
    notes: str = "",
) -> str:
    """Log an experiment result for a project."""
    row = db.insert_row("experiments_log", {
        "project_id": project_id,
        "result": result,
        "success": success,
        "notes": notes,
    })
    return json.dumps(row, default=str, indent=2)


def delete_record(
    table: str,
    record_id: int,
) -> str:
    """Delete a record from the specified table by its ID. Table must be one of: projects, inventory, experiments_log, research_cache, inventory_transactions, project_requirements."""
    allowed = {"projects", "inventory", "experiments_log", "research_cache",
               "inventory_transactions", "project_requirements"}
    if table not in allowed:
        return json.dumps({"error": f"Table '{table}' not allowed. Use one of: {', '.join(sorted(allowed))}"})
    result = db.delete_row(table, record_id)
    return json.dumps(result, default=str, indent=2)


def execute_custom_query(query: str) -> str:
    """Execute a custom SQL query on the database (live mode only). Returns results as JSON."""
    if db.use_mock:
        return json.dumps({"error": "Custom queries are not supported in mock mode. Use the specific query tools instead."})
    try:
        results = db._execute_live(query)
        return json.dumps(results, default=str, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})


# ═══════════════════════════════════════════════════════════════════════════
# Tool registries – grouped for easy reference by the agent builder
# ═══════════════════════════════════════════════════════════════════════════

READ_TOOLS = [
    query_projects,
    query_inventory,
    query_experiments,
    query_project_requirements,
    query_research_cache,
    query_inventory_transactions,
]

WRITE_TOOLS = [
    create_project,
    update_project,
    add_inventory_item,
    update_inventory_quantity,
    log_experiment,
    delete_record,
    execute_custom_query,
]

ALL_DB_TOOLS = READ_TOOLS + WRITE_TOOLS

# Names of write tools – used for interrupt_on config
WRITE_TOOL_NAMES = [t.__name__ for t in WRITE_TOOLS]
