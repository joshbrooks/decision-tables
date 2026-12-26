"""Every Python example in the documentation runs, and prints what the page shows."""

import contextlib
import io
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parent.parent
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
PYTHON = re.compile(r"^```python\n(.*?)^```\n", re.DOTALL | re.MULTILINE)


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_the_examples_on_a_page_run_in_order(page: Path):
    text = page.read_text()
    shared: dict[str, Any] = {"__name__": page.stem}
    for block in PYTHON.finditer(text):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            exec(compile(block[1], page.name, "exec", dont_inherit=True), shared)
        for name in [name for name in shared if name.startswith("test_")]:
            shared.pop(name)()
        until_next = text[block.end() :].split("```python")[0]
        assert printed.getvalue().strip() in until_next


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_the_links_between_pages_work(page: Path):
    for target in re.findall(r"\]\((?!http)([^)#]+)", page.read_text()):
        assert (page.parent / target).exists(), target
