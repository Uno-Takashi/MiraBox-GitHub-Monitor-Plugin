"""The request gate's allow-list is exactly the table in contracts/github.md (constitution, principle I), and every
GraphQL document the plugin sends passes the gate."""

import re
from pathlib import Path

from github_monitor.adapters.github import queries
from github_monitor.domain import gate

CONTRACT = Path(__file__).resolve().parents[1] / "specs" / "001-github-monitor" / "contracts" / "github.md"


def contract_rows() -> set[tuple[str, str, str]]:
    text = CONTRACT.read_text(encoding="utf-8")
    section = text.split("The request gate's allow-list, exactly", 1)[1].split("\n\n", 2)[1]
    rows = set()
    for line in section.splitlines():
        m = re.match(r"\| (GET|POST) \| (api|status) \| `([^`]+)`", line)
        if m:
            rows.add((m.group(1), m.group(2), m.group(3)))
    return rows


def test_gate_and_contract_agree():
    assert contract_rows() == {(r.method, r.destination, r.template) for r in gate.ALLOWED}


def test_every_graphql_document_passes_the_gate():
    for document in queries.ALL_DOCUMENTS:
        gate.check("POST", gate.API, "/graphql", document)
    for n in (1, 5, 20):
        gate.check("POST", gate.API, "/graphql", queries.search_counts(n))
        gate.check("POST", gate.API, "/graphql", queries.alerts(n))
