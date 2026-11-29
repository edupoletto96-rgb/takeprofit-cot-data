from pathlib import Path
import pandas as pd
import requests

DATA_DIR = Path("data")
LEGACY_ENDPOINT = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"

# Chave interna -> termo de busca no campo market_and_exchange_names da CFTC
MARKETS: dict[str, str] = {
    "GOLD": "GOLD - COMMODITY EXCHANGE INC.",
    "SILVER": "SILVER - COMMODITY EXCHANGE INC.",
    "COPPER": "COPPER- #1 - COMMODITY EXCHANGE INC.",
    "EUR": "EURO FX - CHICAGO MERCANTILE EXCHANGE",
    "JPY": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE",
    "GBP": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE",
    "CAD": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE",
    "AUD": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE",
    "CHF": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE",
    "SP500": "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE",
    "NASDAQ": "NASDAQ-100 - CHICAGO MERCANTILE EXCHANGE",
    "DOW": "DJIA - CHICAGO BOARD OF TRADE",
    "WTI": "CRUDE OIL, LIGHT SWEET - NEW YORK MERCANTILE EXCHANGE",
    "NATGAS": "NATURAL GAS - NEW YORK MERCANTILE EXCHANGE",
    "CORN": "CORN - CHICAGO BOARD OF TRADE",
    "SOYBEANS": "SOYBEANS - CHICAGO BOARD OF TRADE",
    "WHEAT": "WHEAT-SRW - CHICAGO BOARD OF TRADE",
    "BTC": "BITCOIN - CHICAGO MERCANTILE EXCHANGE",
    "ETH": "MICRO ETHER - CHICAGO MERCANTILE EXCHANGE",
    "SOL": "SOL - CHICAGO MERCANTILE EXCHANGE",
    "BRL": "BRAZILIAN REAL - CHICAGO MERCANTILE EXCHANGE",
}


def to_float_series(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(0.0, index=df.index)
    return pd.to_numeric(df[col], errors="coerce").fillna(0.0)


def fetch_market_legacy(market_term: str, limit: int = 10000) -> pd.DataFrame:
    # Busca registros que contenham o termo do mercado
    safe_term = market_term.replace("'", "''")
    params = {
        "$where": f"starts_with(market_and_exchange_names, '{safe_term.split(' - ')[0]}')",
        "$order": "report_date_as_yyyy_mm_dd ASC",
        "$limit": limit,
    }
    resp = requests.get(LEGACY_ENDPOINT, params=params, timeout=60)
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    exact = df[df["market_and_exchange_names"] == market_term]
    return exact if not exact.empty else df


def build_all_legacy_csvs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    for key, market_term in MARKETS.items():
        raw_df = fetch_market_legacy(market_term)
        if raw_df.empty:
            print(f"[AVISO] Sem dados encontrados para {key} ({market_term})")
            continue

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

        file_path = DATA_DIR / f"legacy_{key}.csv"
        out.to_csv(file_path, index=False)
        print(f"[OK] Gerado {file_path} ({len(out)} linhas)")


if __name__ == "__main__":
    build_all_legacy_csvs()
