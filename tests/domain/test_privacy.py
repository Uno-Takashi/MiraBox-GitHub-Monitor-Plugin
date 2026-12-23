from github_monitor.domain import privacy


def test_labels():
    assert privacy.label("me/my-plugin", private=False) == "my-plugin"
    assert privacy.label("me/secret", private=True) == "private"
    assert privacy.label("me/secret", private=True, show_private=True) == "secret"
    assert privacy.label("me/secret", private=True, alias="work") == "work"
    assert privacy.label("me/x", private=False, alias="  ") == "x"
    assert privacy.label("", private=False) == ""
    assert privacy.label("me/" + "a" * 40, private=False, alias="b" * 40) == "b" * privacy.MAX_ALIAS


def test_aliases():
    text = "me/a = Alpha\nbad line\n  me/b=Beta  \n=x\nme/c =\n"
    assert privacy.parse_aliases(text) == {"me/a": "Alpha", "me/b": "Beta"}
    assert privacy.parse_aliases("") == {}
    assert privacy.parse_aliases(None) == {}


def test_titles_follow_their_setting():
    assert privacy.title("Fix it", show_titles=False) == ""
    assert privacy.title("Fix it", show_titles=True) == "Fix it"
