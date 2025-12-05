from typing import List, Dict, Optional
from src.utils.logger import AgentLogger


class PlannerAgent:
    """
    Production-grade PlannerAgent.

    Improvements:
    - defensive parsing of query
    - metric classification with fallback
    - adset extraction with validation
    - structured logs (INFO + ERROR)
    - plan schema validation
    - fallback plan for bad inputs
    """

    VALID_METRICS = {"roas", "ctr", "clicks", "impressions"}

    def __init__(self):
        self.logger = AgentLogger()

    # -------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------
    def plan(self, query: str) -> List[Dict]:
        """
        Convert a user query into a structured task plan.
        Never fails. Always returns a valid plan.
        """
        self.logger.log("PlannerAgent.plan", {"query": query}, {"status": "starting"})

        try:
            metric = self._extract_metric(query)
            adset = self._extract_adset(query)

            plan = self._build_plan(metric, adset)

            # Validate correctness of the plan structure
            if not self._validate_plan_schema(plan):
                raise ValueError("Generated plan failed schema validation")

            self.logger.log(
                "PlannerAgent.plan",
                {"query": query},
                {"metric": metric, "adset": adset, "tasks": len(plan)}
            )
            return plan

        except Exception as e:
            # Log hard failure
            self.logger.log_error(
                "PlannerAgent.plan",
                f"Planner failed: {str(e)}",
                {"query": query}
            )
            return self._fallback_plan()

    # -------------------------------------------------------------
    # INTERNAL HELPERS
    # -------------------------------------------------------------
    def _extract_metric(self, query: str) -> str:
        """
        Identify which metric the user is asking about.
        Defaults to 'roas'.
        """
        q = (query or "").lower()

        for m in self.VALID_METRICS:
            if m in q:
                return m

        # fallback
        return "roas"

    def _extract_adset(self, query: str) -> Optional[str]:
        """
        Extract adset name from user query, if any.
        """
        try:
            words = (query or "").lower().split()
            for w in words:
                if "adset" in w:
                    return w.replace("adset", "").strip() or None
            return None
        except Exception:
            return None

    def _build_plan(self, metric: str, adset: Optional[str]) -> List[Dict]:
        """
        Returns the full pipeline task specification.
        """
        return [
            {"task": "load_data"},
            {"task": "fetch_timeseries", "metric": metric, "adset": adset},
            {"task": "analyze_trends", "metric": metric},
            {"task": "evaluate_insights"},
            {"task": "generate_recommendations"},
        ]

    def _validate_plan_schema(self, plan: List[Dict]) -> bool:
        """
        Check if plan structure is correct:

        - list of dicts
        - each element contains 'task'
        """
        if not isinstance(plan, list):
            return False

        for step in plan:
            if not isinstance(step, dict):
                return False
            if "task" not in step:
                return False

        return True

    # -------------------------------------------------------------
    # FALLBACK PLAN
    # -------------------------------------------------------------
    def _fallback_plan(self) -> List[Dict]:
        """
        Used only when planning errors occur.
        This guarantees pipeline never breaks.
        """
        self.logger.log(
            "PlannerAgent.fallback_plan",
            None,
            {"plan": "fallback_used"}
        )

        return [
            {"task": "load_data"},
            {"task": "evaluate_insights"},      # safe minimal tasks
            {"task": "generate_recommendations"},
        ]
