"""Policy engine: allow/deny rules with full audit trail."""

from sealog import Actor, AuditLogger, PolicyEngine, PolicyRule, QueryFilters, SQLiteStorage

# Set up policy rules
policy = PolicyEngine()

policy.add_rule(PolicyRule(
    name="block_database_delete",
    description="Agents cannot delete from the database",
    action="deny",
    condition=lambda r: r.get("action") == "database.delete",
))

policy.add_rule(PolicyRule(
    name="block_pii_access",
    description="Only approved agents can access PII",
    action="deny",
    condition=lambda r: "pii" in r.get("action", "") and r.get("actor", {}).get("agent_id") != "agent_approved",
))

# Set up logger with policy
storage = SQLiteStorage(":memory:")
logger = AuditLogger(storage=storage, policy=policy)

actor = Actor(user_id="user_100", agent_id="agent_cleanup")

# This gets allowed (no matching deny rule)
e1 = logger.log(
    action="model.call",
    actor=actor,
    model="claude-opus-4",
    model_version="20250514",
    input_data="Analyze this log file",
    output="Analysis complete",
    latency_ms=200.0,
    cost_usd=0.01,
)
print(f"model.call       -> {e1.decision}")

# This gets denied (matches block_database_delete)
e2 = logger.log(
    action="database.delete",
    actor=actor,
    model="claude-opus-4",
    model_version="20250514",
    input_data="DELETE FROM customers WHERE inactive = true",
    output="blocked by policy",
    latency_ms=2.0,
)
print(f"database.delete  -> {e2.decision} ({e2.decision_reason})")

# This gets denied (matches block_pii_access, agent not approved)
e3 = logger.log(
    action="pii.lookup",
    actor=actor,
    model="claude-opus-4",
    model_version="20250514",
    input_data="Look up SSN for user 12345",
    output="blocked by policy",
    latency_ms=1.0,
)
print(f"pii.lookup       -> {e3.decision} ({e3.decision_reason})")

# Query all denied events
print(f"\n--- Denied actions ({logger.count(QueryFilters(decision='deny'))}) ---")
for event in logger.query(QueryFilters(decision="deny")):
    print(f"  {event.action}: {event.decision_reason} (actor: {event.actor.agent_id})")

print(f"\nTotal audit trail: {logger.count()} events")
