<div align="center">

# 🚀 **Kasparro Agentic Analyst**  
### *Production-Grade Multi-Agent LLM System for Ad Performance Diagnostics*

![Header](https://capsule-render.vercel.app/api?type=waving&color=0:2a2a72,100:009ffd&height=220&section=header&text=Kasparro%20Agentic%20Analyst&fontSize=50&animation=fadeIn&fontAlignY=38&desc=Multi-Agent%20LLM%20Ad%20Performance%20System&descAlignY=55&descAlign=50)

---

## 🔖 Badges  
![Status](https://img.shields.io/badge/Status-Production%20Ready-success?style=for-the-badge)
![LLM](https://img.shields.io/badge/LLM-Llama%203-blue?style=for-the-badge&logo=meta)
![Architecture](https://img.shields.io/badge/Architecture-Multi--Agent-orange?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-lightgrey?style=for-the-badge)

</div>

---

# 🧠 **System Architecture**

Kasparro V2 is a resilient, autonomous system that diagnoses ROAS fluctuations, validates hypotheses numerically, and produces strategic + creative outputs.

---

## **🔷 Workflow Diagram (Mermaid — GitHub Native Support)**

```mermaid
graph TD
    A[User Query] --> B[Planner Agent]
    B --> C[Data Agent]
    C --> D[Insight Agent]
    D --> E[Evaluator Agent]
    E --> F[Creative Agent]
    E --> G[Recommendation Agent]
    F --> H[Final Report Builder]
    G --> H
```
🛡️ Engineering Standards (High-Bar V2)
✅ Reliability & Resilience

All I/O + LLM calls use Exponential Backoff + Jitter

Max retry attempts: 3

👁️ Observability & Tracing

Structured JSON logging:

run_id, trace_id, execution_id

Full pipeline replay supported

🔒 Schema Governance

Mandatory field validation

Z-score-based drift detection (7-day history)

⚖️ Validation Pipeline

Final confidence =
0.4 * numeric_score + 0.6 * llm_confidence

🤖 Agent Responsibilities
Agent	Input	Core Functions	Output	Fallback
Planner	Query	Intent parsing, DAG creation	Task Graph	Default 5-step plan
Data Agent	Raw CSV/DB	Schema check, metrics, drift	Metrics + Drift JSON	NULL metrics w/ warnings
Insight	Metrics, Drift	Generates causal hypotheses, JSON repair loop	Hypotheses JSON	Conf=0.0 fallback
Evaluator	Hypotheses	Numeric scoring vs deltas	Validated hypotheses	Score=0 fallback
Creative	Validated hypotheses	Generates hooks, text, CTAs	creatives.json	Generic templates
Recommendation	Validated hypotheses	Scaling/pausing/testing actions	recs.json	Generic advice
🛠️ Tech Stack
Category	Tools
Core	Python, Docker, PyTorch
LLM Ops	Ollama, Llama-3
Testing	Pytest, drift validation tests
📊 Example JSON Artifacts
insights.json
{
  "validated_hypotheses": [
    {
      "reason": "CPC volatility strongly reduced ROAS.",
      "evidence": "CPC +45% & ROAS -22%",
      "final_confidence": 0.91,
      "numeric_score": 0.85
    }
  ]
}

creatives.json
{
  "new_creatives": {
    "headlines": ["Stop Overpaying for Leads"],
    "hooks": ["Are you wasting 50% of your budget?"],
    "ctas": ["Download Case Study"]
  }
}
5. Getting started (local)

Tested on a Python 3.10/3.11 environment. Ollama must be installed and a model pulled locally to run LLM parts.

Clone

git clone https://github.com/<your-username>/kasparro-agentic-fb-analyst-sauhard-shrivastava.git
cd kasparro-agentic-fb-analyst-sauhard-shrivastava


Create and activate a virtualenv (recommended)

python -m venv .venv
source .venv/bin/activate   # macOS/Linux
.venv\Scripts\activate      # Windows (PowerShell)


Install dependencies

pip install -r requirements.txt


Install & run Ollama (local LLM)

Download Ollama: https://ollama.com/download

Pull model (example)

ollama pull llama3


Configure (optional)

Copy config/config.example.yaml → config/config.yaml and adjust:

data_path, low_ctr_threshold, schema_version, model_name, retry/backoff settings

Run a full analysis

python run.py "Diagnose ROAS drop for Campaign A"


View outputs

reports/insights.json

reports/creatives.json

reports/recommendations.json

reports/report.md

logs/agent_runs.jsonl

logs/pipeline_summary.json

6. Tests

Run the included test suite:

pytest -q


Key tests included:

tests/test_data_agent.py — schema validation, sanitization

tests/test_evaluator.py — numeric scoring and final_confidence logic

tests/test_json_safety.py — LLM JSON fallback behaviour

tests/test_pipeline_partial_failure.py — retry/fallback pipeline behaviour

7. Config & tuning

config/config.yaml controls thresholds and runtime behavior. Example entries:

data_path: data/raw_dataset.csv
low_ctr_threshold: 0.01
schema_version: "1.0"
model_name: "llama3"
temperature: 0.2
retries:
  default: 3
  llm: 3
  data_agent: 2
backoff:
  base_seconds: 1.0
  jitter: 0.5


All agents read configuration where relevant (DataAgent thresholds, retry counts used by run.py wrapper).

8. How this meets the reviewer checklist (summary)

Retry & Recovery Logic — implemented via attempt_with_retries and LLM .with_retry(); LLM outputs have multi-stage recovery.

Logging & Observability — structured JSON logs with run/trace/execution ids, runtime_ms, and a pipeline summary file.

Hypothesis Validation — blended numeric+LLM scoring, scoring_breakdown, deterministic fallback and final conclusions.

Schema Governance — schema versioning, missing/extra column detection, drift detection.

Documentation — this README + agent_graph.md + examples + config and tests included.

9. Next steps & recommended improvements (optional)

These would strengthen the V2 submission even more (P1/P2):

Add a minimal dashboard (notebook or Streamlit) that reads logs/pipeline_summary.json and shows trends and anomalies.

Add chunked aggregation for very large CSVs (streaming) to make DataAgent scale.

Add more turnkey unit tests for corner cases (tight negative/NaN rows).

Add an integration test that runs the full pipeline with a small synthetic dataset and asserts outputs.

10. Contributing & license

Contributions are welcome. Please open issues or PRs describing the change.
License: MIT — see LICENSE file.

<div align="center"> Made with ❤️ by **Sauhard Shrivastava** — feel free to ask me to: - shrink this README for GitHub header view, - generate `README_short.md`, or - auto-generate `config.example.yaml`, `pipeline_summary.md` or `agent_graph.md`. </div>
