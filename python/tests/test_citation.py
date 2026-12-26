import re

import pytest

import hairline as hl

BIBTEX = f"""@Manual{{schrader2026hairline,
  title = {{hairline: Clean, Predictable Figures for Medical and Data Science}},
  author = {{Nikolas Schrader}},
  year = {{2026}},
  note = {{Python package version {hl.__version__}}},
  doi = {{10.5281/zenodo.23456211}},
}}"""


def test_citation_text_matches_the_r_package_wording():
    assert hl.citation() == ("Schrader N (2026). hairline: Clean, Predictable Figures for Medical and Data "
                             f"Science. Python package version {hl.__version__}. doi:10.5281/zenodo.23456211")


def test_citation_bibtex_has_the_same_shape_as_in_r():
    assert hl.citation("bibtex") == BIBTEX


def test_the_readmes_cite_this_version(repo_root):
    if not (repo_root / "r" / "README.md").exists():
        pytest.skip("the other READMEs come with the repository, not with the package")
    for readme in ("README.md", "python/README.md", "r/README.md"):
        cited = re.findall(r"package version (\d+\.\d+\.\d+)", (repo_root / readme).read_text(encoding="utf-8"))
        assert cited and set(cited) == {hl.__version__}, readme


def test_unknown_citation_style_is_named():
    with pytest.raises(ValueError, match="unknown citation style 'apa'; use text or bibtex"):
        hl.citation("apa")
