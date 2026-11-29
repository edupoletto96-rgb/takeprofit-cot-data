import requests

LEGACY_ENDPOINT = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
TERMS = ["BITCOIN", "ETHER", "ETH", "SOLANA", "SOL"]


def main() -> None:
    resp = requests.get(
        LEGACY_ENDPOINT,
        params={"$limit": 50000, "$order": "report_date_as_yyyy_mm_dd DESC"},
        timeout=60,
    )
    resp.raise_for_status()
    rows = resp.json()

    found: set[tuple[str, str]] = set()
    for row in rows:
        name = str(row.get("market_and_exchange_names", "")).strip()
        code = str(row.get("cftc_contract_market_code", "")).strip()
        upper_name = name.upper()
        if any(term in upper_name for term in TERMS):
            found.add((name, code))

    if not found:
        print("Nenhum contrato cripto encontrado nos últimos 50.000 registros do endpoint Legacy.")
        return

    print("Contratos encontrados no dataset Legacy:")
    for name, code in sorted(found):
        print(f"- market_and_exchange_names: {name!r} | cftc_contract_market_code: {code!r}")


if __name__ == "__main__":
    main()
