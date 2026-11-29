from pathlib import Path
import re
import requests

OUTPUT_PATH = Path("data/legacy_markets.csv")
LEGACY_ENDPOINT = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"


def slugify_market(name: str) -> str:
    base = name.split(" - ")[0].strip().upper()
    slug = re.sub(r"[^A-Z0-9]+", "_", base).strip("_")
    return slug or "UNKNOWN"


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Busca uma janela recente ampla o suficiente para pegar os mercados ativos/recentes
    resp = requests.get(
        LEGACY_ENDPOINT,
        params={
            "$select": "market_and_exchange_names,cftc_contract_market_code",
            "$order": "report_date_as_yyyy_mm_dd DESC",
            "$limit": 50000,
        },
        timeout=60,
    )
    resp.raise_for_status()
    rows = resp.json()

    markets: dict[str, str] = {}
    for row in rows:
        name = str(row.get("market_and_exchange_names", "")).strip()
        if name and name not in markets:
            markets[name] = slugify_market(name)

    sorted_names = sorted(markets.keys())

    lines = ["market_name,suggested_slug"]
    for name in sorted_names:
        safe_name = '"' + name.replace('"', '""') + '"'
        lines.append(f"{safe_name},{markets[name]}")

    OUTPUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Total de mercados encontrados: {len(sorted_names)}")
    for name in sorted_names:
        print(f"{name} -> {markets[name]}")


if __name__ == "__main__":
    main()
