"""Quick start: log AI actions and query the audit trail."""

from sealog import Actor, AuditLogger, QueryFilters, SQLiteStorage

storage = SQLiteStorage(":memory:")
logger = AuditLogger(storage=storage)

# Log a model call
e1 = logger.log(
    action="model.call",
    actor=Actor(user_id="user_441", agent_id="agent_threat_enrich"),
    model="claude-opus-4",
    model_version="20250514",
    input_data="Summarize the threat report for IOC 192.168.1.1",
    output={"summary": "3 matching IOCs found", "severity": "high"},
    latency_ms=342.0,
    cost_usd=0.0087,
)

# Log a tool invocation
e2 = logger.log(
    action="tool.database_query",
    actor=Actor(user_id="user_441", agent_id="agent_threat_enrich"),
    model="claude-opus-4",
    model_version="20250514",
    input_data={"query": "SELECT * FROM iocs WHERE ip = '192.168.1.1'"},
    output={"rows": 3},
    latency_ms=45.0,
    cost_usd=0.0,
)

# Log another model call
e3 = logger.log(
    action="model.call",
    actor=Actor(user_id="user_220", agent_id="agent_summarizer"),
    model="claude-sonnet-4",
    model_version="20250514",
    input_data="Generate executive summary for Q2 threat landscape",
    output="The Q2 threat landscape shows...",
    latency_ms=890.0,
    cost_usd=0.032,
)

print(f"Logged {logger.count()} events\n")

# Query: all events for user_441
user_events = logger.query(QueryFilters(user_id="user_441"))
print(f"Events for user_441: {len(user_events)}")
for e in user_events:
    print(f"  {e.action} -> {e.decision} ({e.latency_ms}ms, ${e.cost_usd})")

# Verify hash chaining
print(f"\nHash chain:")
print(f"  Event 1: prev_hash='{e1.prev_hash[:16] or '(genesis)'}', hash={e1.event_hash[:16]}...")
print(f"  Event 2: prev_hash={e2.prev_hash[:16]}..., hash={e2.event_hash[:16]}...")
print(f"  Event 3: prev_hash={e3.prev_hash[:16]}..., hash={e3.event_hash[:16]}...")
