from pathlib import Path
import time
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

OUTPUT_PATH = Path("data/legacy_ALL.csv")
LEGACY_ENDPOINT = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"

MARKETS: dict[str, str] = {
    "gold": "GOLD - COMMODITY EXCHANGE INC.",
    "silver": "SILVER - COMMODITY EXCHANGE INC.",
    "copper": "COPPER- #1 - COMMODITY EXCHANGE INC.",
    "eur": "EURO FX - CHICAGO MERCANTILE EXCHANGE",
    "jpy": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE",
    "gbp": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE",
    "cad": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE",
    "aud": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE",
    "chf": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE",
    "sp500": "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE",
    "nasdaq": "NASDAQ-100 - CHICAGO MERCANTILE EXCHANGE",
    "dow": "DJIA - CHICAGO BOARD OF TRADE",
    "wti": "WTI FINANCIAL CRUDE OIL - NEW YORK MERCANTILE EXCHANGE",
    "natgas": "NATURAL GAS - NEW YORK MERCANTILE EXCHANGE",
    "corn": "CORN - CHICAGO BOARD OF TRADE",
    "soybeans": "SOYBEANS - CHICAGO BOARD OF TRADE",
    "wheat": "WHEAT-SRW - CHICAGO BOARD OF TRADE",
    "brl": "BRAZILIAN REAL - CHICAGO MERCANTILE EXCHANGE",
    "btc": "BITCOIN - CHICAGO MERCANTILE EXCHANGE",
    "eth": "MICRO ETHER - CHICAGO MERCANTILE EXCHANGE",
    "sol": "MICRO SOL - CHICAGO MERCANTILE EXCHANGE",
    "dxy": "USD INDEX - ICE FUTURES U.S.",
}


def create_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=5,
        connect=5,
        read=5,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": "takeprofit-cot-updater/1.0"})
    return session


def to_float_series(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(0.0, index=df.index)
    return pd.to_numeric(df[col], errors="coerce").fillna(0.0)


def fetch_market_df(
    session: requests.Session,
    market_term: str,
    limit: int = 10000,
) -> pd.DataFrame:
    safe_term = market_term.replace("'", "''")
    prefix = safe_term.split(" - ")[0]
    params = {
        "$where": f"starts_with(market_and_exchange_names, '{prefix}')",
        "$order": "report_date_as_yyyy_mm_dd ASC",
        "$limit": limit,
    }
    resp = session.get(LEGACY_ENDPOINT, params=params, timeout=60)
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    exact = df[df["market_and_exchange_names"] == market_term]
    if not exact.empty:
        df = exact

    df["time"] = pd.to_datetime(
        df["report_date_as_yyyy_mm_dd"], utc=True, errors="coerce"
    )
    df = df.dropna(subset=["time"]).sort_values("time").drop_duplicates(subset=["time"], keep="last")

    noncomm_long = to_float_series(df, "noncomm_positions_long_all")
    noncomm_short = to_float_series(df, "noncomm_positions_short_all")
    comm_long = to_float_series(df, "comm_positions_long_all")
    comm_short = to_float_series(df, "comm_positions_short_all")

    out = pd.DataFrame({
        "time": df["time"],
        "noncomm_net": noncomm_long - noncomm_short,
        "comm_net": comm_long - comm_short,
    })
    return out


def build_master_csv() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    merged: pd.DataFrame | None = None
    session = create_session()

    for key, market_term in MARKETS.items():
        mdf = fetch_market_df(session, market_term)
        time.sleep(0.5)

        if mdf.empty:
            print(f"[AVISO] Sem dados para {key} ({market_term})")
            continue

        renamed = mdf.rename(columns={
            "noncomm_net": f"{key}_noncomm_net",
            "comm_net": f"{key}_comm_net",
        })
        if merged is None:
            merged = renamed
        else:
            merged = pd.merge(merged, renamed, on="time", how="outer")

    if merged is None or merged.empty:
        raise RuntimeError("Nenhum dado consolidado foi gerado.")

    merged = merged.sort_values("time").drop_duplicates(subset=["time"], keep="last").ffill().fillna(0.0)
    merged["time"] = merged["time"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    merged.to_csv(OUTPUT_PATH, index=False)
    print(f"[OK] Gerado {OUTPUT_PATH} com {len(merged)} linhas e {len(merged.columns)} colunas.")


if __name__ == "__main__":
    build_master_csv()
