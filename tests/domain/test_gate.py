"""The request gate: the only allow-list of what may be sent (constitution, principle I)."""

import pytest

from github_monitor.domain import gate
from github_monitor.domain.errors import RequestRefused

ALLOWED = [
    ("GET", gate.API, "/user"),
    ("GET", gate.API, "/user/repos"),
    ("GET", gate.API, "/repos/octo-org/my.plugin_2/actions/workflows"),
    ("GET", gate.API, "/repos/me/repo/actions/runs"),
    ("GET", gate.API, "/repos/me/repo/releases"),
    ("GET", gate.API, "/repos/me/repo/releases/latest"),
    ("GET", gate.API, "/rate_limit"),
    ("GET", gate.STATUS, "/api/v2/status.json"),
    ("GET", gate.STATUS, "/api/v2/components.json"),
]


@pytest.mark.parametrize(("method", "destination", "path"), ALLOWED)
def test_allowed_requests_pass(method, destination, path):
    gate.check(method, destination, path)


@pytest.mark.parametrize(
    ("method", "destination", "path"),
    [
        ("POST", gate.API, "/user/repos"),
        ("PUT", gate.API, "/notifications"),
        ("GET", gate.API, "/notifications"),
        ("PATCH", gate.API, "/notifications/threads/1"),
        ("DELETE", gate.API, "/repos/me/repo"),
        ("POST", gate.API, "/repos/me/repo/actions/runs/1/rerun"),
        ("GET", gate.API, "/repos/me/repo/actions/runs/1"),
        ("GET", gate.API, "/repos/../../user"),
        ("GET", gate.API, "/repos/me/../actions/runs"),
        ("GET", gate.API, "/repos/me/repo/releases/latest/"),
        ("GET", gate.API, "/api/v2/status.json"),
        ("GET", gate.STATUS, "/user"),
        ("GET", "other", "/user"),
        ("get", gate.API, "/user"),
        ("GET", gate.API, "/user?x=1"),
    ],
)
def test_everything_else_is_refused(method, destination, path):
    with pytest.raises(RequestRefused):
        gate.check(method, destination, path)


def test_graphql_needs_a_query_document():
    gate.check("POST", gate.API, "/graphql", "query { viewer { login } }")
    gate.check("POST", gate.API, "/graphql", "{ viewer { login } }")
    gate.check("POST", gate.API, "/graphql", "query($q: String!) { search(query: $q, type: ISSUE) { issueCount } }")
    with pytest.raises(RequestRefused):
        gate.check("POST", gate.API, "/graphql")
    with pytest.raises(RequestRefused):
        gate.check("POST", gate.API, "/graphql", "")


@pytest.mark.parametrize(
    "document",
    [
        'mutation { addStar(input: {starrableId: "x"}) { clientMutationId } }',
        "query { viewer { login } }\nmutation M { x }",
        "subscription { x }",
        "  mutation{x}",
        "query Q { a } # comment\n mutation { b }",
    ],
)
def test_graphql_mutations_and_subscriptions_are_refused(document):
    with pytest.raises(RequestRefused):
        gate.check("POST", gate.API, "/graphql", document)


def test_words_inside_strings_and_comments_do_not_count():
    gate.check(
        "POST", gate.API, "/graphql", 'query { search(query: "mutation subscription", type: ISSUE) { issueCount } }'
    )
    gate.check("POST", gate.API, "/graphql", "query { viewer { login } } # no mutation here")


def test_the_allow_list_is_exactly_the_documented_one():
    rules = {(r.method, r.destination, r.template) for r in gate.ALLOWED}
    assert len(rules) == len(gate.ALLOWED) == 10
    assert all(method in ("GET", "POST") for method, _, _ in rules)
    assert {(m, t) for m, d, t in rules if m == "POST"} == {("POST", "/graphql")}
