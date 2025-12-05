import json
import sys
import traceback
from datetime import datetime

from src.agents.planner_agent import PlannerAgent
from src.agents.data_agent import DataAgent
from src.agents.insight_agent import InsightAgent
from src.agents.evaluator_agent import EvaluatorAgent
from src.agents.creative_agent import CreativeAgent
from src.agents.recommendation_agent import RecommendationAgent
from src.utils.logger import AgentLogger


logger = AgentLogger()   # global run logger (same run_id)


def main(user_query):
    print("\n🔵 Kasparro Agentic FB Analyst Running...\n")

    pipeline_summary = {
        "start_time": datetime.utcnow().isoformat(),
        "query": user_query,
        "steps": {},
        "errors": []
    }

    # ----------------------------------------------------------
    # 0. PLANNER AGENT
    # ----------------------------------------------------------
    try:
        planner = PlannerAgent()
        plan = planner.plan(user_query)
        pipeline_summary["steps"]["planner"] = {"plan": plan}
        print("🧠 Plan:", plan)
    except Exception as e:
        err = f"PlannerAgent failed: {str(e)}"
        pipeline_summary["errors"].append(err)
        logger.log_error("Pipeline", err)
        plan = []


    # ----------------------------------------------------------
    # 1. DATA AGENT
    # ----------------------------------------------------------
    data_agent = DataAgent()
    df, metric_summary, low_ctr = None, {}, []

    try:
        df = data_agent.load_data()
        metric_summary = data_agent.get_summary_metrics(df)
        low_ctr = data_agent.get_low_ctr_creatives(df, threshold=0.01)

        pipeline_summary["steps"]["data_agent"] = {
            "metric_summary": metric_summary,
            "low_ctr_count": len(low_ctr)
        }

        print("\n📊 Metrics Summary:")
        print(json.dumps(metric_summary, indent=2))

    except Exception as e:
        err = f"DataAgent failed: {str(e)}"
        pipeline_summary["errors"].append(err)
        logger.log_error("Pipeline", err)
        metric_summary = {}
        low_ctr = []


    # ----------------------------------------------------------
    # 2. INSIGHT AGENT
    # ----------------------------------------------------------
    hypotheses = {}

    try:
        insight_agent = InsightAgent()
        hypotheses = insight_agent.generate(metric_summary)

        pipeline_summary["steps"]["insight_agent"] = {
            "hypotheses": hypotheses
        }

        print("\n💡 Raw Hypotheses:")
        print(json.dumps(hypotheses, indent=2))

    except Exception as e:
        err = f"InsightAgent failed: {str(e)}"
        pipeline_summary["errors"].append(err)
        logger.log_error("Pipeline", err)
        hypotheses = {"hypotheses": []}


    # ----------------------------------------------------------
    # 3. EVALUATOR AGENT
    # ----------------------------------------------------------
    validated = {}

    try:
        evaluator = EvaluatorAgent()
        validated = evaluator.validate(metric_summary, hypotheses)

        with open("reports/insights.json", "w", encoding="utf-8") as f:
            json.dump(validated, f, indent=2, ensure_ascii=False)

        pipeline_summary["steps"]["evaluator_agent"] = {
            "validated_count": len(validated.get("validated_hypotheses", []))
        }

        print("\n✅ Validated Hypotheses saved → reports/insights.json")

    except Exception as e:
        err = f"EvaluatorAgent failed: {str(e)}"
        pipeline_summary["errors"].append(err)
        logger.log_error("Pipeline", err)
        validated = {"validated_hypotheses": [], "rejected_hypotheses": []}


    # ----------------------------------------------------------
    # 4. CREATIVE AGENT
    # ----------------------------------------------------------
    creative_output = {}

    try:
        creative_agent = CreativeAgent()
        creative_output = creative_agent.generate(low_ctr)

        with open("reports/creatives.json", "w", encoding="utf-8") as f:
            json.dump(creative_output, f, indent=2, ensure_ascii=False)

        pipeline_summary["steps"]["creative_agent"] = {
            "headlines": len(creative_output.get("new_creatives", {}).get("headlines", []))
        }

        print("🎨 Generated creatives saved → reports/creatives.json")

    except Exception as e:
        err = f"CreativeAgent failed: {str(e)}"
        pipeline_summary["errors"].append(err)
        logger.log_error("Pipeline", err)
        creative_output = {"new_creatives": {}}


    # ----------------------------------------------------------
    # 5. RECOMMENDATION AGENT
    # ----------------------------------------------------------
    recommendations = {}

    try:
        recommendation_agent = RecommendationAgent()
        recommendations = recommendation_agent.generate(metric_summary, validated)

        with open("reports/recommendations.json", "w", encoding="utf-8") as f:
            json.dump(recommendations, f, indent=2)

        pipeline_summary["steps"]["recommendation_agent"] = {
            "count": len(recommendations.get("recommendations", []))
        }

    except Exception as e:
        err = f"RecommendationAgent failed: {str(e)}"
        pipeline_summary["errors"].append(err)
        logger.log_error("Pipeline", err)
        recommendations = {"recommendations": []}


    # ----------------------------------------------------------
    # 6. BUILD FINAL REPORT
    # ----------------------------------------------------------
    try:
        report_md = build_report(validated, creative_output, recommendations)
        with open("reports/report.md", "w", encoding="utf-8") as f:
            f.write(report_md)
        print("📄 Final report saved → reports/report.md\n")

    except Exception as e:
        err = f"Report generation failed: {str(e)}"
        pipeline_summary["errors"].append(err)
        logger.log_error("Pipeline", err)


    # ----------------------------------------------------------
    # 7. FINAL SUMMARY LOG
    # ----------------------------------------------------------
    pipeline_summary["end_time"] = datetime.utcnow().isoformat()

    logger.log("Pipeline Summary", {}, pipeline_summary)

    print("🎉 Done!\n")


# ----------------------------------------------------------
# REPORT BUILDER
# ----------------------------------------------------------
def build_report(validated, creatives, recommendations):
    md = "# Kasparro Agentic Facebook Ads Report\n\n"

    # INSIGHTS
    md += "## 📈 Validated Performance Insights\n"
    for h in validated.get("validated_hypotheses", []):
        md += f"- **Reason:** {h['reason']}\n"
        md += f"  - Evidence: {h['evidence']}\n"
        md += f"  - Confidence: {h['final_confidence']}\n\n"

    # CREATIVES
    md += "\n## 🎨 New Creative Recommendations\n"
    nc = creatives.get("new_creatives", {})

    md += "### Headlines\n"
    for x in nc.get("headlines", []):
        md += f"- {x}\n"

    md += "\n### Primary Text Variations\n"
    for x in nc.get("primary_text", []):
        md += f"- {x}\n"

    md += "\n### Hooks\n"
    for x in nc.get("hooks", []):
        md += f"- {x}\n"

    md += "\n### CTAs\n"
    for x in nc.get("ctas", []):
        md += f"- {x}\n"

    md += "\n### Offer Angles\n"
    for x in nc.get("offer_angles", []):
        md += f"- **{x.get('name','')}** — {x.get('description','')}\n"

    # RECOMMENDATIONS
    md += "\n## 🧭 Strategic Recommendations (Next Steps)\n"
    for rec in recommendations.get("recommendations", []):
        md += f"- {rec}\n"

    return md


if __name__ == "__main__":
    user_query = "Diagnose ROAS drop" if len(sys.argv) < 2 else sys.argv[1]
    main(user_query)
