"""
EvolutionEngine — applies learning from reflection to improve system behaviour.

Evolution rules encode specific changes to system parameters or agent behaviour
derived from reflection insights.  Rules accumulate over time and are applied
to context dicts before agent execution.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)

# Allowed rule-type literals.
_RULE_TYPES = frozenset(
    {
        "parameter_adjustment",
        "agent_weight_change",
        "query_expansion",
        "blacklist",
        "priority_boost",
    }
)


@dataclass
class EvolutionRule:
    """
    Encodes a specific learned behaviour change.

    Attributes
    ----------
    id:
        Unique rule identifier.
    created_at:
        UTC timestamp when the rule was created.
    trigger:
        Description of what insight triggered this rule.
    rule_type:
        One of ``'parameter_adjustment'`` | ``'agent_weight_change'`` |
        ``'query_expansion'`` | ``'blacklist'`` | ``'priority_boost'``.
    target:
        Agent name or parameter name this rule applies to.
    change:
        Dict describing the actual change to apply.
    active:
        Whether this rule is currently active.
    applied_count:
        Number of times this rule has been applied.
    effectiveness_score:
        Optional 0–1 score reflecting measured effectiveness.
    """

    id: str
    created_at: datetime
    trigger: str
    rule_type: str
    target: str
    change: dict
    active: bool = True
    applied_count: int = 0
    effectiveness_score: float | None = None


class EvolutionEngine:
    """
    Converts reflection action items into :class:`EvolutionRule` objects
    and applies them to execution contexts.
    """

    def __init__(self) -> None:
        self._rules: dict[str, EvolutionRule] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def evolve(self, action_items: list[dict[str, Any]]) -> list[EvolutionRule]:
        """
        Convert reflection *action_items* into :class:`EvolutionRule` objects.

        Each action item should contain:
        - ``action`` — description of the change to make
        - ``priority`` — ``'high'`` | ``'medium'`` | ``'low'``
        - ``agent_affected`` — target agent name (may be ``'all'``)
        - ``expected_improvement`` — expected outcome description

        Parameters
        ----------
        action_items:
            List of action item dicts from :class:`~discovery.reflection.reflection_engine.ReflectionEngine`.

        Returns
        -------
        list[EvolutionRule]
            Newly created rules (all active by default).
        """
        created: list[EvolutionRule] = []
        for item in action_items:
            rule = self._action_to_rule(item)
            self._rules[rule.id] = rule
            created.append(rule)
            log.info(
                "evolution.rule_created",
                rule_id=rule.id,
                rule_type=rule.rule_type,
                target=rule.target,
            )
        return created

    def apply_rules(self, context: dict[str, Any]) -> dict[str, Any]:
        """
        Apply all active evolution rules to *context*.

        Parameters
        ----------
        context:
            Execution context dict (e.g. agent task or configuration).

        Returns
        -------
        dict
            Modified context with evolution rules applied.
        """
        ctx = dict(context)  # shallow copy
        applied = 0
        for rule in self._rules.values():
            if not rule.active:
                continue
            ctx = self._apply_rule(rule, ctx)
            rule.applied_count += 1
            applied += 1
        if applied:
            log.debug("evolution.rules_applied", count=applied)
        return ctx

    def get_active_rules(self) -> list[EvolutionRule]:
        """Return all currently active evolution rules."""
        return [r for r in self._rules.values() if r.active]

    def get_rule(self, rule_id: str) -> EvolutionRule | None:
        """Return the rule with *rule_id*, or ``None``."""
        return self._rules.get(rule_id)

    def deactivate_rule(self, rule_id: str) -> bool:
        """
        Deactivate a rule so it is no longer applied.

        Returns
        -------
        bool
            ``True`` if the rule was found and deactivated.
        """
        rule = self._rules.get(rule_id)
        if rule is None:
            return False
        rule.active = False
        log.info("evolution.rule_deactivated", rule_id=rule_id)
        return True

    def score_rule_effectiveness(self, rule_id: str, score: float) -> bool:
        """
        Record an effectiveness score for a rule.

        Parameters
        ----------
        rule_id:
            Target rule UUID.
        score:
            Effectiveness score in the range 0–1.

        Returns
        -------
        bool
            ``True`` if the rule was found and updated.
        """
        rule = self._rules.get(rule_id)
        if rule is None:
            return False
        rule.effectiveness_score = max(0.0, min(1.0, score))
        return True

    def get_evolution_summary(self) -> dict[str, Any]:
        """
        Return aggregate statistics about evolution rules.

        Returns
        -------
        dict
            Keys: ``total_rules``, ``active_rules``, ``deactivated_rules``,
            ``by_type``, ``total_applications``, ``avg_effectiveness``.
        """
        rules = list(self._rules.values())
        active = [r for r in rules if r.active]
        scored = [r for r in rules if r.effectiveness_score is not None]

        by_type: dict[str, int] = {}
        total_applications = 0
        for r in rules:
            by_type[r.rule_type] = by_type.get(r.rule_type, 0) + 1
            total_applications += r.applied_count

        avg_eff = (
            sum(r.effectiveness_score for r in scored if r.effectiveness_score is not None)
            / len(scored)
            if scored
            else None
        )

        return {
            "total_rules": len(rules),
            "active_rules": len(active),
            "deactivated_rules": len(rules) - len(active),
            "by_type": by_type,
            "total_applications": total_applications,
            "avg_effectiveness": round(avg_eff, 4) if avg_eff is not None else None,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _action_to_rule(self, item: dict[str, Any]) -> EvolutionRule:
        """Map an action-item dict to a :class:`EvolutionRule`."""
        action: str = item.get("action", "")
        agent: str = item.get("agent_affected", "all")
        priority: str = item.get("priority", "medium")
        improvement: str = item.get("expected_improvement", "")

        rule_type = self._infer_rule_type(action)
        change = self._build_change(action, rule_type, priority, improvement)

        return EvolutionRule(
            id=str(uuid.uuid4()),
            created_at=datetime.now(timezone.utc),
            trigger=action,
            rule_type=rule_type,
            target=agent,
            change=change,
        )

    @staticmethod
    def _infer_rule_type(action: str) -> str:
        """Infer the rule type from the action description."""
        action_lower = action.lower()
        if any(kw in action_lower for kw in ("blacklist", "avoid", "exclude", "block")):
            return "blacklist"
        if any(kw in action_lower for kw in ("boost", "prioritise", "prioritize", "elevate")):
            return "priority_boost"
        if any(kw in action_lower for kw in ("expand", "broaden", "widen", "synonym")):
            return "query_expansion"
        if any(kw in action_lower for kw in ("weight", "score", "rank")):
            return "agent_weight_change"
        return "parameter_adjustment"

    @staticmethod
    def _build_change(
        action: str,
        rule_type: str,
        priority: str,
        improvement: str,
    ) -> dict[str, Any]:
        """Build the change payload for a rule."""
        priority_multiplier = {"high": 1.5, "medium": 1.0, "low": 0.5}.get(priority, 1.0)

        if rule_type == "blacklist":
            return {"terms": [action], "reason": improvement}
        if rule_type == "priority_boost":
            return {"boost": priority_multiplier, "reason": improvement}
        if rule_type == "query_expansion":
            return {"terms": [action], "reason": improvement}
        if rule_type == "agent_weight_change":
            return {"weight_delta": -0.1 * priority_multiplier, "reason": improvement}
        # parameter_adjustment — default
        return {
            "action": action,
            "priority": priority,
            "expected_improvement": improvement,
        }

    @staticmethod
    def _apply_rule(rule: EvolutionRule, ctx: dict[str, Any]) -> dict[str, Any]:
        """Apply a single *rule* to *ctx* and return the modified context."""
        rt = rule.rule_type
        tgt = rule.target

        if rt == "parameter_adjustment":
            params = ctx.setdefault("parameters", {})
            params.update(rule.change)

        elif rt == "agent_weight_change":
            weights = ctx.setdefault("agent_weights", {})
            delta = rule.change.get("weight_delta", 0.0)
            weights[tgt] = round(weights.get(tgt, 1.0) + delta, 4)

        elif rt == "query_expansion":
            expansions = ctx.setdefault("query_expansions", [])
            for term in rule.change.get("terms", []):
                if term not in expansions:
                    expansions.append(term)

        elif rt == "blacklist":
            bl = ctx.setdefault("blacklist", [])
            for term in rule.change.get("terms", []):
                if term not in bl:
                    bl.append(term)

        elif rt == "priority_boost":
            boosts = ctx.setdefault("priority_boosts", {})
            boosts[tgt] = rule.change.get("boost", 1.0)

        return ctx
