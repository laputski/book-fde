import json

ACCOUNTS = [{"id": str(i), "name": f"customer {i}", "iban": f"NB00{i:04d}", "balance": str(i * 10)}
            for i in range(2000)]


def tool(query: str) -> str:
    """Поиск по счетам."""
    rows = [a for a in ACCOUNTS if query in a["name"]]
    return json.dumps(rows)


if __name__ == "__main__":
    out = tool("customer")
    print(len(out), "символов ответа на один вопрос")   # около 159 000
