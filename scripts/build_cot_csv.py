from pathlib import Path
import pandas as pd

OUTPUT_PATH = Path("data/cot_sample.csv")


def build_sample_csv() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Exemplo inicial; substitua pela leitura/filtro do relatório da CFTC
    df = pd.DataFrame(
        [
            {
                "timestamp": "2026-11-03T00:00:00Z",
                "comm_long": 120000,
                "comm_short": 145000,
                "noncomm_long": 95000,
                "noncomm_short": 70000,
                "open_interest": 310000,
            },
            {
                "timestamp": "2026-11-10T00:00:00Z",
                "comm_long": 124000,
                "comm_short": 142000,
                "noncomm_long": 98000,
                "noncomm_short": 72000,
                "open_interest": 315000,
            },
        ]
    )

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values("timestamp").drop_duplicates(subset=["timestamp"], keep="last")
    df["comm_net"] = df["comm_long"] - df["comm_short"]
    df["noncomm_net"] = df["noncomm_long"] - df["noncomm_short"]

    df_out = df.copy()
    df_out["timestamp"] = df_out["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    df_out.to_csv(OUTPUT_PATH, index=False)


if __name__ == "__main__":
    build_sample_csv()
