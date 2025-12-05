📘 Kasparro Agentic Facebook Ads Performance Analyst — High-Bar V2

Author: Sauhard Shrivastava
Evaluation Submission: High-Bar V2
Status: Production-grade, multi-agent LLM analytics system

⭐ Overview

This repository implements a production-grade, multi-agent, LLM-powered Facebook Ads performance analytics system.
The system autonomously:

Diagnoses why ROAS changed

Measures performance drivers (CTR, CPC, CVR, Spend, ROAS)

Generates LLM-based hypotheses

Validates hypotheses numerically

Suggests strategic recommendations

Generates upgraded creatives for low-CTR ads

Produces a clean final report with validated insights + creatives + next-steps

This version (High-Bar V2) includes:

Exponential backoff + retry logic

Structured logging with run_id, trace_id, execution_id

LLM failure recovery → reflection → fallback

Schema governance + drift detection

Deterministic fallbacks for every agent

Test suite for core reliability

Improved prompts with structured reasoning

This reflects real-world AI engineering reliability rather than academic prototype work.

🧠 System Architecture
User Query
    │
    ▼
┌───────────────────────┐
│    Planner Agent      │
│  - Builds task graph  │
└──────────┬────────────┘
           ▼
┌───────────────────────┐
│     Data Agent        │
│  - Load data          │
│  - Schema validation  │
│  - Derived metrics    │
│  - Drift detection    │
│  - Low-CTR detection  │
└──────────┬────────────┘
           ▼
┌───────────────────────┐
│   Insight Agent       │
│  - LLM reasoning      │
│  - JSON repair        │
│  - Reflection loop    │
└──────────┬────────────┘
           ▼
┌───────────────────────┐
│  Evaluator Agent      │
│  - Numeric scoring    │
│  - Drift-aware logic  │
│  - Final validation   │
└──────────┬────────────┘
           ▼
┌───────────────────────┐
│ Creative Agent        │
│  - New creatives      │
│  - Multi-angle ideas  │
└──────────┬────────────┘
           ▼
┌───────────────────────┐
│ Recommendation Agent  │
│  - Strategic actions  │
└──────────┬────────────┘
           ▼
┌────────────────────────┐
│ Final Report Builder   │
│   - Insights           │
│   - Creatives          │
│   - Actions            │
└────────────────────────┘

🧱 Project Structure
kasparro-agentic-fb-analyst/
│
├── src/
│   ├── agents/
│   │     ├── planner_agent.py
│   │     ├── data_agent.py
│   │     ├── insight_agent.py
│   │     ├── evaluator_agent.py
│   │     ├── creative_agent.py
│   │     └── recommendation_agent.py
│   │
│   ├── utils/
│   │     ├── llm.py
│   │     └── logger.py
│   │
│   └── errors/
│         ├── llm_error.py
│         └── __init__.py
│
├── prompts/
│   ├── insight_prompt.md
│   ├── creative_prompt.md
│   └── recommendation_prompt.md
│
├── logs/
│   └── agent_runs.jsonl
│
├── reports/
│   ├── insights.json
│   ├── creatives.json
│   ├── recommendations.json
│   └── report.md
│
├── tests/
│
├── run.py
└── README.md

🚀 Running the System
1. Install Requirements
pip install -r requirements.txt

2. Install Ollama + Model
ollama pull llama3

3. Run the analysis
python run.py "Diagnose ROAS drop"


Outputs will be created in:

/reports/insights.json  
/reports/creatives.json  
/reports/recommendations.json  
/reports/report.md  

🧩 Key Engineering Features (High-Bar Requirements)
✅ 1. Reliability: Retry + Exponential Backoff

Every LLM or data-dependent operation is wrapped with:

retries

exponential backoff

jitter

structured logs on each attempt

safe fallback return

Example retry mechanism:

res = attempt_with_retries(fn, max_attempts=3, base_backoff=1.0, jitter=0.5)


This prevents pipeline crashes and simulates production-grade systems.

✅ 2. Observability: Structured Logs

Every agent logs:

timestamp

run_id (per pipeline)

trace_id (per event)

execution_id (per agent call)

runtime_ms

retries

anomalies

error contexts

Format (JSONL):

{
  "timestamp": "...",
  "run_id": "uuid",
  "trace_id": "uuid",
  "agent": "InsightAgent",
  "level": "INFO",
  "execution_id": "uuid",
  "output": {"hypothesis_count": 3}
}


This enables real debugging / monitoring.

✅ 3. Schema Governance

The system enforces:

Required fields

Missing → error log + fallback
Unexpected → warning + detection

Versioned schema (planned)
schema_version = "1.0"
expected_columns = [...]

Drift detection

Z-score based with severity flags (= low, moderate, high)

✅ 4. Prompt Engineering: High-Bar Design

Prompts include:

reasoning scaffolds

examples

validation instructions

reflection loop

strict JSON schema

fallback instructions

LLM errors are auto-repaired using:

reflection → substring extraction → deterministic fallback

✅ 5. Insight Validation (EvaluatorAgent)

Evaluates hypotheses using:

ROAS delta

CTR delta

CPC delta

CVR delta

Spend & Impression shifts

Drift z-score alignment

Uses weighted scoring:

final_conf = 0.4 * numeric_score + 0.6 * llm_conf

📊 Example Outputs
insights.json
{
  "validated_hypotheses": [
    {
      "reason": "CTR increased strongly, improving ROAS.",
      "evidence": "CTR +58% & ROAS +307%",
      "final_confidence": 0.83
    }
  ]
}

creatives.json
{
  "analysis": "...",
  "new_creatives": {
    "headlines": ["Say Goodbye to Wire", "..."],
    "primary_text": [...],
    "hooks": [...],
    "ctas": [...],
    "offer_angles": [...]
  }
}

recommendations.json
{
  "recommendations": [
    "Scale spend strategically.",
    "Improve CTR by refreshing creatives."
  ]
}

🧪 Testing Strategy

Included & required tests:

✔ test_data_agent

schema validation

drift detection

summary metrics correctness

✔ test_evaluator_agent

scoring logic

ROAS/CTR/CPC alignment

✔ test_json_safety

LLM fallback JSON extraction

Additional tests planned

insight fallback behavior

creative agent schema guard

end-to-end pipeline smoke test

🛠 Troubleshooting
❌ LLM returns non-JSON

System auto-repairs by:

direct parse → substring → reflection → fallback

❌ DataAgent returns None

Cause: Missing columns
Fix: Update dataset or schema_config.

❌ Drift severity “high” everywhere

Cause: Very small prev7 std
Fix: Validate dataset quality.

❌ CreativeAgent returns empty ideas

LLM retry triggers; check logs/agent_runs.jsonl.

🧭 Design Decisions
• Multi-agent > Monolithic

Allows observability, modular upgrades, controllability.

• Reflection loops

Ensures JSON correctness without breaking the pipeline.

• Deterministic fallbacks

No agent can block downstream components.

• Weighted confidence scoring

Combines LLM reasoning with quantitative metrics.

🔮 Future Extensions

Dead-letter queue for failed tasks

Real-time dashboards (Prometheus / Grafana)

Streaming token logs

Multi-model fallback (Llama → Mistral → GPT)

Multi-data-source ingestion