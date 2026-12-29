"""Advice carried over to newer versions, and detection of new models."""
import pytest

from claimreg.__main__ import main
from claimreg.applies import applicable, carried_over_notice
from claimreg.models import check_pages
from claimreg.quotes import check_quotes
from claimreg.validate import validate

from test_validate import claim, make_registry

FAMILIES = {
    "acme": {"versions": ["1", "2", "3"]},
    "acme-big": {"parent": "acme", "versions": ["1", "2", "3"],
                 "inherits": {"3": {"from": "2", "except": ["wrong"]}, "2": {"from": "1"}}},
}


def acme(cid, versions, family="acme-big"):
    return claim(id=cid, **{"conditions__model_family": [family],
                            "conditions__model_versions": versions})


@pytest.fixture
def reg(tmp_path):
    reg = make_registry(tmp_path, acme("own", ["3"]), acme("two", ["2"]), acme("wrong", ["1", "2"]),
                        acme("one", ["1"]), acme("range", ">=2", "acme"))
    reg.families = FAMILIES
    return reg


def rows(reg, version):
    return {c.id: conds for c, conds in applicable(reg, "acme-big", version)}


def test_listed_version_inherits_marks_and_excepts(reg):
    assert rows(reg, "3") == {"own": [], "range": [], "two": ["carried-over-from=2"],
                              "one": ["carried-over-from=1"]}
    assert set(rows(reg, "2")) == {"two", "wrong", "one", "range"}
    assert rows(reg, "1") == {"one": [], "wrong": []}


def test_version_newer_than_all_listed_uses_the_newest(reg):
    got = rows(reg, "3.1")
    assert got["own"] == ["carried-over-from=3"] and got["range"] == ["carried-over-from=3"]
    assert got["two"] == ["carried-over-from=2"] and "wrong" not in got
    notice = carried_over_notice(reg, "acme-big", "3.1", applicable(reg, "acme-big", "3.1"))
    assert notice.startswith("WARNING: acme-big 3.1 is not in the registry yet")


@pytest.mark.parametrize("version", ["2.5", "0", "preview", ""])
def test_other_unlisted_versions_are_errors(reg, version):
    with pytest.raises(ValueError, match="not listed"):
        applicable(reg, "acme-big", version)


def test_notice_only_when_something_is_carried_over(reg):
    assert carried_over_notice(reg, "acme-big", "1", applicable(reg, "acme-big", "1")) is None
    assert "2 claims" in carried_over_notice(reg, "acme-big", "3", applicable(reg, "acme-big", "3"))


def test_applies_prints_the_warning(tmp_path, capsys):
    make_registry(tmp_path, claim())
    assert main(["--root", str(tmp_path), "applies", "--model", "claude-opus",
                 "--version", "99"]) == 0
    out = capsys.readouterr().out
    assert "WARNING: claude-opus 99 is not in the registry yet" in out
    assert "carried-over-from=" in out


def test_validate_checks_inherits(reg):
    assert validate(reg) == []
    reg.families = {**FAMILIES, "acme-big": {"parent": "acme", "versions": ["1", "2", "3"],
                    "inherits": {"2": {"from": "3"}, "3": {"from": "9"},
                                 "1": {"from": "1", "except": ["ghost"]}}}}
    text = "\n".join(m for _, m in validate(reg))
    assert "not an earlier version" in text and "listed versions" in text and "'ghost'" in text


PAGE = {"url": "u", "pattern": r"m/(acme-[0-9.]+)", "seen": ["acme-1"]}


def test_check_pages_reports_only_unseen_models():
    assert list(check_pages([PAGE], lambda u: "m/acme-1 m/acme-2 m/acme-2")) == \
        [("u", ["acme-2"], None)]


def test_check_pages_reports_empty_and_broken_pages():
    [(_, ids, error)] = check_pages([PAGE], lambda u: "moved")
    assert ids == [] and "no model names" in error

    def broken(url):
        raise OSError("down")
    assert list(check_pages([PAGE], broken)) == [("u", [], "down")]


def test_withdrawn_claims_are_not_quote_checked(tmp_path):
    reg = make_registry(tmp_path, claim(), claim(id="gone", status="withdrawn"))
    assert [c.id for c, *_ in check_quotes(reg, fetcher=lambda u: "It helps.")] == ["alpha"]
