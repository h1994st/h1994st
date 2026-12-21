from pathlib import Path

import pytest

from profile_gen.site import parse_front_matter

FIXTURE = Path(__file__).parent / "fixtures" / "_index.md"


def test_parse_front_matter_reads_intro():
    site = parse_front_matter(FIXTURE.read_text(encoding="utf-8"))
    assert site.intro[0] == "I read LLVM IR so you don't have to."
    assert len(site.intro) == 12


def test_parse_front_matter_rejects_missing_intro():
    with pytest.raises(ValueError):
        parse_front_matter('+++\ntitle = "x"\n[extra]\nlead = "a"\n+++\n')


def test_parse_front_matter_rejects_missing_front_matter():
    with pytest.raises(ValueError):
        parse_front_matter("# no front matter\n")
