import pandas as pd
from src.agents.data_agent import DataAgent, EXPECTED_COLUMNS
from src.utils.logger import AgentLogger

def test_missing_required_columns(tmp_path, monkeypatch):
    # Create CSV missing some columns
    df = pd.DataFrame({
        "campaign_name": ["A"],
        "date": ["2024-01-01"],
        # missing impressions, clicks, ctr, etc.
    })
    
    file_path = tmp_path / "bad_schema.csv"
    df.to_csv(file_path, index=False)

    agent = DataAgent(data_path=str(file_path))

    # Intercept logger calls (we only assert return behavior)
    result = agent.load_data()

    assert result is None, "DataAgent should return None on missing columns"

def test_extra_columns_detected(tmp_path):
    df = pd.DataFrame({
        "campaign_name": ["A"],
        "adset_name": ["X"],
        "date": ["2024-01-01"],
        "spend": [10],
        "impressions": [100],
        "clicks": [5],
        "ctr": [0.05],
        "purchases": [1],
        "revenue": [50],
        "roas": [5],
        "creative_type": ["image"],
        "creative_message": ["Hello"],
        "audience_type": ["broad"],
        "platform": ["facebook"],
        "country": ["IN"],
        "extra_column": ["SHOULD_TRIGGER_WARNING"]  # <–– schema drift
    })

    file_path = tmp_path / "extra_cols.csv"
    df.to_csv(file_path, index=False)

    agent = DataAgent(data_path=str(file_path))
    result = agent.load_data()

    assert result is not None, "Extra columns should NOT break pipeline (warn only)"
    assert "extra_column" not in EXPECTED_COLUMNS

def test_schema_metadata_in_summary(tmp_path):
    df = pd.DataFrame({
        "campaign_name": ["A"] * 20,
        "adset_name": ["X"] * 20,
        "date": pd.date_range("2024-01-01", periods=20).astype(str),
        "spend": [10]*20,
        "impressions": [100]*20,
        "clicks": [5]*20,
        "ctr": [0.05]*20,
        "purchases": [1]*20,
        "revenue": [50]*20,
        "roas": [5]*20,
        "creative_type": ["image"]*20,
        "creative_message": ["hi"]*20,
        "audience_type": ["broad"]*20,
        "platform": ["facebook"]*20,
        "country": ["IN"]*20,
    })

    file_path = tmp_path / "valid.csv"
    df.to_csv(file_path, index=False)

    agent = DataAgent(data_path=str(file_path))
    
    df_loaded = agent.load_data()
    metrics = agent.get_summary_metrics(df_loaded)

    assert "schema_info" in metrics, "Metric summary must include schema_info"
    assert "schema_version" in metrics["schema_info"]
