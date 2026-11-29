from pathlib import Path
import pandas as pd
import requests

OUTPUT_PATH = Path("data/legacy_GOLD.csv")
LEGACY_ENDPOINT = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
GOLD_MARKET_NAME = "GOLD - COMMODITY EXCHANGE INC."


def to_float_series(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(0.0, index=df.index)
    return pd.to_numeric(df[col], errors="coerce").fillna(0.0)


def fetch_gold_legacy(limit: int = 10000) -> pd.DataFrame:
    params = {
        "$where": f"market_and_exchange_names = '{GOLD_MARKET_NAME}'",
        "$order": "report_date_as_yyyy_mm_dd ASC",
        "$limit": limit,
    }
    resp = requests.get(LEGACY_ENDPOINT, params=params, timeout=60)
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise RuntimeError(f"Nenhum dado encontrado na CFTC para: {GOLD_MARKET_NAME}")
    return pd.DataFrame(rows)


def build_cot_gold_csv() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    raw_df = fetch_gold_legacy()
    raw_df["time"] = pd.to_datetime(
        raw_df["report_date_as_yyyy_mm_dd"], utc=True, errors="coerce"
    )
    raw_df = raw_df.dropna(subset=["time"])
    raw_df = raw_df.sort_values("time").drop_duplicates(subset=["time"], keep="last")

    out = pd.DataFrame(index=raw_df.index)
    out["time"] = raw_df["time"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out["noncomm_long"] = to_float_series(raw_df, "noncomm_positions_long_all")
    out["noncomm_short"] = to_float_series(raw_df, "noncomm_positions_short_all")
    out["noncomm_net"] = out["noncomm_long"] - out["noncomm_short"]
    out["comm_long"] = to_float_series(raw_df, "comm_positions_long_all")
    out["comm_short"] = to_float_series(raw_df, "comm_positions_short_all")
    out["comm_net"] = out["comm_long"] - out["comm_short"]
    out["open_interest"] = to_float_series(raw_df, "open_interest_all")

    out.to_csv(OUTPUT_PATH, index=False)


if __name__ == "__main__":
    build_cot_gold_csv()
