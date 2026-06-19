"""Tests for sealog.policy — PolicyRule, PolicyEngine, PolicyDecision."""

import pytest

from sealog.policy import PolicyDecision, PolicyEngine, PolicyRule


# ---------------------------------------------------------------------------
# PolicyDecision
# ---------------------------------------------------------------------------


class TestPolicyDecision:
    def test_allowed_true(self):
        pd = PolicyDecision(allowed=True, reason="ok", rule_name="r1")
        assert pd.allowed is True
        assert pd.reason == "ok"
        assert pd.rule_name == "r1"

    def test_allowed_false(self):
        pd = PolicyDecision(allowed=False, reason="blocked", rule_name="block-rule")
        assert pd.allowed is False
        assert pd.reason == "blocked"
        assert pd.rule_name == "block-rule"


# ---------------------------------------------------------------------------
# PolicyRule
# ---------------------------------------------------------------------------


class TestPolicyRule:
    def test_allow_rule_creation(self):
        rule = PolicyRule(
            name="allow-all",
            action="allow",
            condition=lambda req: True,
        )
        assert rule.name == "allow-all"
        assert rule.action == "allow"
        assert rule.condition({}) is True

    def test_deny_rule_with_condition(self):
        rule = PolicyRule(
            name="deny-expensive",
            description="Deny expensive models",
            action="deny",
            condition=lambda req: req.get("model") == "gpt-4",
        )
        assert rule.condition({"model": "gpt-4"}) is True
        assert rule.condition({"model": "gpt-3.5"}) is False

    def test_default_description_is_empty(self):
        rule = PolicyRule(name="r", action="allow", condition=lambda r: True)
        assert rule.description == ""

    def test_invalid_action_rejected(self):
        with pytest.raises(Exception):
            PolicyRule(name="r", action="warn", condition=lambda r: True)

    def test_callable_condition(self):
        def check(req):
            return req.get("cost", 0) > 1.0

        rule = PolicyRule(name="cost-check", action="deny", condition=check)
        assert rule.condition({"cost": 2.0}) is True
        assert rule.condition({"cost": 0.5}) is False


# ---------------------------------------------------------------------------
# PolicyEngine — default behavior
# ---------------------------------------------------------------------------


class TestPolicyEngineDefaults:
    def test_default_allow_when_no_rules(self):
        engine = PolicyEngine(default_action="allow")
        decision = engine.evaluate({"action": "chat"})
        assert decision.allowed is True

    def test_default_deny_when_no_rules(self):
        engine = PolicyEngine(default_action="deny")
        decision = engine.evaluate({"action": "chat"})
        assert decision.allowed is False

    def test_default_action_is_allow(self):
        engine = PolicyEngine()
        decision = engine.evaluate({})
        assert decision.allowed is True

    def test_default_returns_policy_decision(self):
        engine = PolicyEngine()
        decision = engine.evaluate({})
        assert isinstance(decision, PolicyDecision)


# ---------------------------------------------------------------------------
# PolicyEngine — single rule matching
# ---------------------------------------------------------------------------


class TestPolicyEngineSingleRule:
    def test_allow_rule_matches(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(
                name="allow-chat",
                action="allow",
                condition=lambda r: r.get("action") == "chat",
            )
        )
        decision = engine.evaluate({"action": "chat"})
        assert decision.allowed is True
        assert decision.rule_name == "allow-chat"

    def test_deny_rule_matches(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(
                name="deny-gpt4",
                action="deny",
                condition=lambda r: r.get("model") == "gpt-4",
            )
        )
        decision = engine.evaluate({"model": "gpt-4"})
        assert decision.allowed is False
        assert decision.rule_name == "deny-gpt4"

    def test_rule_does_not_match_falls_to_default_allow(self):
        engine = PolicyEngine(default_action="allow")
        engine.add_rule(
            PolicyRule(
                name="deny-gpt4",
                action="deny",
                condition=lambda r: r.get("model") == "gpt-4",
            )
        )
        decision = engine.evaluate({"model": "gpt-3.5"})
        assert decision.allowed is True

    def test_rule_does_not_match_falls_to_default_deny(self):
        engine = PolicyEngine(default_action="deny")
        engine.add_rule(
            PolicyRule(
                name="allow-chat",
                action="allow",
                condition=lambda r: r.get("action") == "chat",
            )
        )
        decision = engine.evaluate({"action": "embed"})
        assert decision.allowed is False


# ---------------------------------------------------------------------------
# PolicyEngine — first-match-wins
# ---------------------------------------------------------------------------


class TestPolicyEngineFirstMatchWins:
    def test_deny_before_allow(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(name="deny-all", action="deny", condition=lambda r: True)
        )
        engine.add_rule(
            PolicyRule(name="allow-all", action="allow", condition=lambda r: True)
        )
        decision = engine.evaluate({})
        assert decision.allowed is False
        assert decision.rule_name == "deny-all"

    def test_allow_before_deny(self):
        engine = PolicyEngine()
        engine.add_rule(
            PolicyRule(name="allow-all", action="allow", condition=lambda r: True)
        )
        engine.add_rule(
            PolicyRule(name="deny-all", action="deny", condition=lambda r: True)
        )
        decision = engine.evaluate({})
        assert decision.allowed is True
        assert decision.rule_name == "allow-all"

    def test_first_non_matching_skipped(self):
        engine = PolicyEngine(default_action="deny")
        engine.add_rule(
            PolicyRule(name="skip-me", action="allow", condition=lambda r: False)
        )
        engine.add_rule(
            PolicyRule(name="match-me", action="allow", condition=lambda r: True)
        )
        decision = engine.evaluate({})
        assert decision.allowed is True
        assert decision.rule_name == "match-me"


# ---------------------------------------------------------------------------
# PolicyEngine — complex scenarios
# ---------------------------------------------------------------------------


class TestPolicyEngineComplex:
    def test_multiple_deny_rules(self):
        engine = PolicyEngine(default_action="allow")
        engine.add_rule(
            PolicyRule(
                name="deny-expensive",
                action="deny",
                condition=lambda r: r.get("cost_usd", 0) > 1.0,
            )
        )
        engine.add_rule(
            PolicyRule(
                name="deny-gpt4",
                action="deny",
                condition=lambda r: r.get("model") == "gpt-4",
            )
        )
        # Expensive request hits first rule
        d1 = engine.evaluate({"cost_usd": 5.0, "model": "gpt-3.5"})
        assert d1.allowed is False
        assert d1.rule_name == "deny-expensive"

        # GPT-4 but cheap hits second rule
        d2 = engine.evaluate({"cost_usd": 0.01, "model": "gpt-4"})
        assert d2.allowed is False
        assert d2.rule_name == "deny-gpt4"

        # Cheap non-GPT-4 falls to default allow
        d3 = engine.evaluate({"cost_usd": 0.01, "model": "gpt-3.5"})
        assert d3.allowed is True

    def test_no_rules_empty_request(self):
        engine = PolicyEngine()
        decision = engine.evaluate({})
        assert decision.allowed is True
