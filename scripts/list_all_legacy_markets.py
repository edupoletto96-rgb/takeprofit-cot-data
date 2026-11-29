from pathlib import Path
import re
import pandas as pd
import requests

OUTPUT_PATH = Path("data/cot_legacy_all_markets.csv")
LEGACY_ENDPOINT = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"


def slugify_market(name: str) -> str:
    base = name.split(" - ")[0].strip().upper()
    slug = re.sub(r"[^A-Z0-9]+", "_", base).strip("_")
    return slug or "UNKNOWN"


def to_float_series(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(0.0, index=df.index)
    return pd.to_numeric(df[col], errors="coerce").fillna(0.0)


def fetch_all_legacy(batch_size: int = 50000, max_rows: int = 500000) -> pd.DataFrame:
    all_rows: list[dict] = []
    offset = 0

    while offset < max_rows:
        params = {
            "$order": "report_date_as_yyyy_mm_dd ASC, market_and_exchange_names ASC",
            "$limit": batch_size,
            "$offset": offset,
        }
        resp = requests.get(LEGACY_ENDPOINT, params=params, timeout=60)
        resp.raise_for_status()
        batch = resp.json()
        if not batch:
            break
        all_rows.extend(batch)
        if len(batch) < batch_size:
            break
        offset += batch_size

    if not all_rows:
        raise RuntimeError("Nenhum dado retornado do endpoint Legacy da CFTC.")
    return pd.DataFrame(all_rows)


def build_all_markets_csv() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw_df = fetch_all_legacy()

    raw_df["time"] = pd.to_datetime(
        raw_df["report_date_as_yyyy_mm_dd"], utc=True, errors="coerce"
    )
    raw_df["market_name"] = raw_df.get("market_and_exchange_names", "").astype(str).str.strip()
    raw_df = raw_df.dropna(subset=["time"])
    raw_df = raw_df[raw_df["market_name"] != ""]

    raw_df["market_slug"] = raw_df["market_name"].apply(slugify_market)
    raw_df = raw_df.sort_values(["time", "market_name"]).drop_duplicates(
        subset=["time", "market_name"], keep="last"
    )

    out = pd.DataFrame(index=raw_df.index)
    out["time"] = raw_df["time"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out["market_slug"] = raw_df["market_slug"]
    out["market_name"] = raw_df["market_name"]
    out["cftc_code"] = raw_df.get("cftc_contract_market_code", "").astype(str).str.strip()
    out["noncomm_long"] = to_float_series(raw_df, "noncomm_positions_long_all")
    out["noncomm_short"] = to_float_series(raw_df, "noncomm_positions_short_all")
    out["noncomm_net"] = out["noncomm_long"] - out["noncomm_short"]
    out["comm_long"] = to_float_series(raw_df, "comm_positions_long_all")
    out["comm_short"] = to_float_series(raw_df, "comm_positions_short_all")
    out["comm_net"] = out["comm_long"] - out["comm_short"]
    out["open_interest"] = to_float_series(raw_df, "open_interest_all")

    out.to_csv(OUTPUT_PATH, index=False)

    unique_markets = sorted(out["market_name"].unique())
    print(f"[OK] Arquivo gerado em {OUTPUT_PATH} ({len(out)} linhas, {len(unique_markets)} mercados)")
    for m in unique_markets:
        print(f"  - {m} (slug: {slugify_market(m)})")


if __name__ == "__main__":
    build_all_markets_csv()
