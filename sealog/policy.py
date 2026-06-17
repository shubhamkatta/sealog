from typing import Callable, Literal

from pydantic import BaseModel, ConfigDict


class PolicyDecision(BaseModel):
    allowed: bool
    reason: str
    rule_name: str


class PolicyRule(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    description: str = ""
    action: Literal["allow", "deny"]
    condition: Callable[[dict], bool]


class PolicyEngine:
    def __init__(self, default_action: Literal["allow", "deny"] = "allow"):
        self._default_action = default_action
        self._rules: list[PolicyRule] = []

    def add_rule(self, rule: PolicyRule) -> None:
        self._rules.append(rule)

    def evaluate(self, request: dict) -> PolicyDecision:
        for rule in self._rules:
            if rule.condition(request):
                return PolicyDecision(
                    allowed=rule.action == "allow",
                    reason=rule.description or rule.name,
                    rule_name=rule.name,
                )
        return PolicyDecision(
            allowed=self._default_action == "allow",
            reason="default_policy",
            rule_name="default",
        )
