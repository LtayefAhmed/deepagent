"""
Sandy Lab – Tool & System Integration Test
=============================================
Tests all tools, mock DB, monitoring, and agent creation WITHOUT needing an API key.
Run: python test_tools.py
"""

import json
import sys
import os

# Fix Windows console encoding for emoji
if sys.platform == "win32":
    os.system("")  # Enable ANSI
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ── Colors ──
G = "\033[92m"; R = "\033[91m"; Y = "\033[93m"; C = "\033[96m"; B = "\033[1m"; E = "\033[0m"

passed = 0
failed = 0

def test(name, fn):
    global passed, failed
    try:
        fn()
        print(f"  {G}✅ {name}{E}")
        passed += 1
    except Exception as e:
        print(f"  {R}❌ {name}: {e}{E}")
        failed += 1


def main():
    global passed, failed
    print(f"\n{C}{B}{'='*60}")
    print(f"  🧪 SANDY LAB – Integration Test Suite")
    print(f"{'='*60}{E}\n")

    # ── 1. Config ──────────────────────────────────────────────────
    print(f"{Y}▸ Config{E}")
    def t_config():
        import config
        assert config.USE_MOCK_DB == True, "Mock mode should be True"
        assert "openrouter:" in config.MODEL_SPEC
    test("Config loads correctly", t_config)

    # ── 2. Database Tools – READ ───────────────────────────────────
    print(f"\n{Y}▸ Database Tools (READ){E}")

    def t_query_projects():
        from tools.db_tools import query_projects
        result = json.loads(query_projects())
        assert len(result) == 3, f"Expected 3 projects, got {len(result)}"
        assert result[0]["name"] == "Underwater Rocket"
    test("query_projects() returns mock data", t_query_projects)

    def t_query_projects_filter():
        from tools.db_tools import query_projects
        result = json.loads(query_projects(status="ongoing"))
        assert len(result) == 1
        assert result[0]["name"] == "Underwater Rocket"
    test("query_projects(status='ongoing') filters", t_query_projects_filter)

    def t_query_inventory():
        from tools.db_tools import query_inventory
        result = json.loads(query_inventory())
        assert len(result) == 6, f"Expected 6 items, got {len(result)}"
    test("query_inventory() returns all items", t_query_inventory)

    def t_query_inventory_category():
        from tools.db_tools import query_inventory
        result = json.loads(query_inventory(category="Fuel"))
        assert len(result) == 2
    test("query_inventory(category='Fuel') filters", t_query_inventory_category)

    def t_query_experiments():
        from tools.db_tools import query_experiments
        result = json.loads(query_experiments())
        assert len(result) == 2
    test("query_experiments() returns logs", t_query_experiments)

    def t_query_requirements():
        from tools.db_tools import query_project_requirements
        result = json.loads(query_project_requirements(project_id=1))
        assert len(result) == 3
        assert all("item_name" in r for r in result)
    test("query_project_requirements() with enrichment", t_query_requirements)

    def t_query_research_cache():
        from tools.db_tools import query_research_cache
        result = json.loads(query_research_cache(topic="propulsion"))
        assert len(result) == 1
    test("query_research_cache() keyword search", t_query_research_cache)

    def t_query_transactions():
        from tools.db_tools import query_inventory_transactions
        result = json.loads(query_inventory_transactions())
        assert len(result) >= 1
    test("query_inventory_transactions()", t_query_transactions)

    # ── 3. Database Tools – WRITE ──────────────────────────────────
    print(f"\n{Y}▸ Database Tools (WRITE){E}")

    def t_create_project():
        from tools.db_tools import create_project
        result = json.loads(create_project("Bubble Bot", "Robot that blows bubbles", "planned", 2))
        assert result["name"] == "Bubble Bot"
        assert "id" in result
    test("create_project() inserts into mock", t_create_project)

    def t_update_project():
        from tools.db_tools import update_project
        result = json.loads(update_project(1, status="completed"))
        assert result["status"] == "completed"
    test("update_project() updates mock", t_update_project)

    def t_add_inventory():
        from tools.db_tools import add_inventory_item
        result = json.loads(add_inventory_item("Bubble Solution", "Lab Supplies", 100, "ml", 50))
        assert result["name"] == "Bubble Solution"
    test("add_inventory_item() adds to mock", t_add_inventory)

    def t_update_quantity():
        from tools.db_tools import update_inventory_quantity
        result = json.loads(update_inventory_quantity(1, 20, "Restocked oxygen"))
        assert result["quantity"] == 20
    test("update_inventory_quantity() + logs transaction", t_update_quantity)

    def t_log_experiment():
        from tools.db_tools import log_experiment
        result = json.loads(log_experiment(1, "Waterproof ignition test #2", True, "Success!"))
        assert result["success"] == True
    test("log_experiment() records result", t_log_experiment)

    def t_delete_record():
        from tools.db_tools import delete_record
        result = json.loads(delete_record("research_cache", 1))
        assert result["deleted"] == 1
    test("delete_record() removes from mock", t_delete_record)

    def t_delete_bad_table():
        from tools.db_tools import delete_record
        result = json.loads(delete_record("users", 1))
        assert "error" in result
    test("delete_record() rejects invalid tables", t_delete_bad_table)

    def t_write_tool_names():
        from tools.db_tools import WRITE_TOOL_NAMES
        expected = {"create_project", "update_project", "add_inventory_item",
                    "update_inventory_quantity", "log_experiment", "delete_record", "execute_custom_query"}
        assert set(WRITE_TOOL_NAMES) == expected
    test("WRITE_TOOL_NAMES registry correct", t_write_tool_names)

    # ── 4. Inventory Tools ─────────────────────────────────────────
    print(f"\n{Y}▸ Inventory Tools{E}")

    def t_stock_levels():
        from tools.inventory_tools import check_stock_levels
        result = json.loads(check_stock_levels())
        assert len(result) >= 6
        statuses = [r["status"] for r in result]
        assert any("CRITICAL" in s for s in statuses), "Should have critical items"
    test("check_stock_levels() with status indicators", t_stock_levels)

    def t_low_stock():
        from tools.inventory_tools import get_low_stock_alerts
        result = json.loads(get_low_stock_alerts())
        assert "alerts" in result
        assert result["alert_count"] >= 2, "Should flag low items"
    test("get_low_stock_alerts() finds shortages", t_low_stock)

    def t_project_needs():
        from tools.inventory_tools import calculate_project_needs
        result = json.loads(calculate_project_needs(1))
        assert result["project"] == "Underwater Rocket"
        assert "details" in result
        assert result["can_proceed"] == False, "Should lack materials"
    test("calculate_project_needs() analyzes requirements", t_project_needs)

    def t_inventory_summary():
        from tools.inventory_tools import get_inventory_summary
        result = json.loads(get_inventory_summary())
        assert "total_unique_items" in result
        assert result["items_below_minimum"] >= 1
    test("get_inventory_summary() overview", t_inventory_summary)

    def t_transaction_history():
        from tools.inventory_tools import get_transaction_history
        result = json.loads(get_transaction_history())
        assert len(result) >= 1
    test("get_transaction_history() returns enriched data", t_transaction_history)

    # ── 5. Research Tools ──────────────────────────────────────────
    print(f"\n{Y}▸ Research Tools{E}")

    def t_cached_research():
        from tools.research_tools import get_cached_research
        result = json.loads(get_cached_research(topic="whatever"))
        assert "message" in result  # Nothing in cache after delete
    test("get_cached_research() handles missing topics", t_cached_research)

    def t_cache_research():
        from tools.research_tools import cache_research
        result = json.loads(cache_research("bubble physics", "Bubbles are spherical due to surface tension", "Physics Today"))
        assert result["topic"] == "bubble physics"
    test("cache_research() saves to mock DB", t_cache_research)

    def t_cache_then_find():
        from tools.research_tools import get_cached_research
        result = json.loads(get_cached_research(topic="bubble"))
        assert len(result) >= 1
    test("get_cached_research() finds cached entry", t_cache_then_find)

    # ── 6. Monitoring ──────────────────────────────────────────────
    print(f"\n{Y}▸ Monitoring System{E}")

    def t_monitor_log():
        from monitoring import monitor
        monitor._actions.clear()
        monitor._tool_call_counts.clear()
        monitor._agent_call_counts.clear()
        entry = monitor.log_action("planner", "delegation", "Delegated to research agent")
        assert entry["agent_name"] == "planner"
        assert entry["id"] == 1
    test("log_action() creates entry", t_monitor_log)

    def t_monitor_tool_call():
        from monitoring import monitor
        entry = monitor.log_tool_call("research", "web_search", {"query": "underwater rockets"}, "results...")
        assert entry["action_type"] == "tool_call"
    test("log_tool_call() tracks tool usage", t_monitor_tool_call)

    def t_monitor_approval():
        from monitoring import monitor
        entry = monitor.log_approval_request("database", "create_project", {"name": "Test"})
        assert entry["status"] == "pending"
        monitor.log_approval_result(entry["id"], approved=True)
        assert monitor._actions[-1]["status"] == "approved"  # find by checking last modified
    test("log_approval_request/result() tracks approvals", t_monitor_approval)

    def t_monitor_summary():
        from monitoring import monitor
        summary = monitor.get_summary()
        assert summary["total_actions"] >= 3
        assert "approval_stats" in summary
    test("get_summary() returns dashboard data", t_monitor_summary)

    def t_monitor_save_db():
        from monitoring import monitor
        from tools.db_tools import db
        count = monitor.save_to_db(db)
        assert count >= 3
        logs = db.get_table("ai_actions_log")
        assert len(logs) >= 3
    test("save_to_db() persists to ai_actions_log", t_monitor_save_db)

    # ── 7. Agent Creation (structure only) ─────────────────────────
    print(f"\n{Y}▸ Agent Architecture{E}")

    def t_agent_imports():
        from agents import create_sandy_lab_agent, create_standalone_agent
        from agents import PLANNER_PROMPT, RESEARCH_AGENT_PROMPT, INVENTORY_AGENT_PROMPT, DATABASE_AGENT_PROMPT
        assert "orchestrator" in PLANNER_PROMPT.lower() or "coordinator" in PLANNER_PROMPT.lower() or "coordinate" in PLANNER_PROMPT.lower()
    test("Agent module imports + prompts defined", t_agent_imports)

    def t_api_imports():
        from api import app
        routes = [r.path for r in app.routes]
        assert "/chat" in routes
        assert "/approve" in routes
        assert "/monitoring" in routes
    test("API module imports + routes defined", t_api_imports)

    # ── Summary ────────────────────────────────────────────────────
    total = passed + failed
    print(f"\n{C}{B}{'='*60}{E}")
    if failed == 0:
        print(f"  {G}{B}🎉 ALL {total} TESTS PASSED!{E}")
    else:
        print(f"  {R}{B}❌ {failed}/{total} TESTS FAILED{E}")
    print(f"  {G}✅ Passed: {passed}  {R}❌ Failed: {failed}{E}")
    print(f"{C}{B}{'='*60}{E}\n")

    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
