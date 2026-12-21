# SAMPLE CODE - for instruction purposes only. Not for production use.
# Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""Tests for utils/headercheck.py: file headers, directory READMEs, baseline, staged mode, opt-out.

Temp trees and synthetic files only.

---
type: code
kind: test
purpose: Cover the header checker against spec cases 1 to 12 plus JS, config and show negatives
status: active
pii: none
tags: [scope/tests, topic/code-metadata]
---
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import headercheck as hc  # noqa: E402
from conftest import run_git  # noqa: E402

META = "type: code\nkind: library\npurpose: Does one synthetic thing\nstatus: active\npii: none\n"
README = "---\ntype: directory\npurpose: Synthetic dir\nstatus: active\npii: none\n---\n\n## Why this exists\n\nBecause.\n"


def py(meta=META, body="x = 1\n"):
    return f'"""Module summary.\n\n---\n{meta}---\n"""\n{body}'


def sh(meta=META):
    lines = "".join(f"# {ln}\n" for ln in ("---\n" + meta + "---").splitlines())
    return "#!/bin/sh\n# Tool summary\n" + lines + "echo hi\n"


def js(meta=META):
    return "/**\n * Tool summary\n * ---\n" + "".join(f" * {ln}\n" for ln in meta.splitlines()) + " * ---\n */\nconsole.log(1);\n"


def tree(tmp_path, files, readme=True):
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if readme:
        for d in {(tmp_path / r).parent for r in files}:
            (d / "README.md").write_text(README)
    return tmp_path


def run(root, *args):
    return hc.main(["check", *args, "--root", str(root)])


def rules(capsys):
    return [ln.split()[1] for ln in capsys.readouterr().out.splitlines() if ":" in ln.split(" ")[0] and len(ln.split()) > 1
            and not ln.startswith("headercheck")]


def test_full_python_header_is_clean(tmp_path, capsys):  # 1
    assert run(tree(tmp_path, {"a.py": py()})) == 0
    assert "0 new, 0 known" in capsys.readouterr().out


def test_no_header(tmp_path, capsys):  # 2
    assert run(tree(tmp_path, {"a.py": "x = 1\n"})) == 1
    assert "no-header" in capsys.readouterr().out


def test_missing_pii_is_fatal_even_when_baselined(tmp_path, capsys):  # 3
    root = tree(tmp_path, {"a.py": py("type: code\nkind: library\npurpose: p\nstatus: active\n")})
    base = tmp_path / "base.json"
    base.write_text(json.dumps(["a.py:missing-key:pii"]))
    assert run(root, "--baseline", str(base)) == 1
    out = capsys.readouterr().out
    assert "missing-key:pii" in out and "[known]" not in out
    hc.main(["baseline", "--write", str(tmp_path / "b2.json"), "--root", str(root)])
    assert "missing-key:pii" not in (tmp_path / "b2.json").read_text()


def test_bad_status_value(tmp_path, capsys):  # 4
    assert run(tree(tmp_path, {"a.py": py(META.replace("active", "wip"))})) == 1
    assert "bad-value:status" in capsys.readouterr().out


def test_shell_comment_block_header(tmp_path, capsys):  # 5
    assert run(tree(tmp_path, {"a.sh": sh()})) == 0
    state, meta, _ = hc.header_of(tmp_path / "a.sh")
    assert state == "ok" and meta["purpose"] == "Does one synthetic thing"


def test_js_block_comment_header(tmp_path):  # 6
    assert run(tree(tmp_path, {"a.js": js()})) == 0
    assert hc.header_of(tmp_path / "a.js")[1]["pii"] == "none"


def test_directory_without_readme_and_without_section(tmp_path, capsys):  # 7
    root = tree(tmp_path, {"pkg/a.py": py()}, readme=False)
    assert run(root) == 1
    assert "dir-no-readme" in capsys.readouterr().out
    (root / "pkg" / "README.md").write_text(README.replace("## Why this exists", "## Other"))
    assert run(root) == 1
    assert "dir-no-section" in capsys.readouterr().out
    (root / "pkg" / "README.md").write_text("no front matter\n\n## Why this exists\n")
    assert run(root) == 1
    assert "dir-no-frontmatter" in capsys.readouterr().out
    (root / "pkg" / "README.md").write_text(README.replace("pii: none\n", ""))
    assert run(root) == 1
    assert "dir-missing-key:pii" in capsys.readouterr().out


def git(root, *a):
    run_git(["-C", str(root), *a], check=True, capture_output=True, timeout=30,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@example.com", "PATH": "/usr/bin:/bin", "HOME": str(root)})


def test_staged_ignores_unstaged_files(tmp_path, capsys):  # 8
    root = tree(tmp_path, {"good.py": py(), "bad_unstaged.py": "x = 1\n", "bad_staged.py": "y = 1\n"})
    git(root, "init", "-q")
    git(root, "add", "good.py", "bad_staged.py", "README.md")
    assert run(root, "--staged") == 1
    out = capsys.readouterr().out
    assert "bad_staged.py" in out and "bad_unstaged.py" not in out
    git(root, "reset", "-q", "bad_staged.py")
    assert run(root, "--staged") == 0


def test_staged_outside_a_repo_is_bad_args(tmp_path):
    assert run(tree(tmp_path, {"a.py": py()}), "--staged") == 3


def test_baseline_hides_known_and_shows_new(tmp_path, capsys):  # 9
    root = tree(tmp_path, {"old.py": "x = 1\n"})
    base = tmp_path / "base.json"
    assert hc.main(["baseline", "--write", str(base), "--root", str(root)]) == 0
    assert "old.py:no-header" in json.loads(base.read_text())
    capsys.readouterr()
    assert run(root, "--baseline", str(base)) == 0
    assert "[known]" in capsys.readouterr().out
    (root / "new.py").write_text("z = 1\n")
    assert run(root, "--baseline", str(base)) == 1
    out = capsys.readouterr().out
    assert "new.py:1 no-header" in out and "1 new, 1 known" in out


def test_opt_out_file_skips_subtree_with_notice(tmp_path, capsys):  # 10
    root = tree(tmp_path, {"keep/a.py": py(), "skip/b.py": "x = 1\n", "skip/deep/c.py": "x = 1\n"})
    (root / "skip" / ".headercheck-off").write_text("")
    assert run(root) == 0
    out = capsys.readouterr().out
    assert "skipped skip: opt-out file .headercheck-off" in out and "b.py" not in out


def test_syntax_error_python_is_unparseable_without_crash(tmp_path, capsys):  # 11
    assert run(tree(tmp_path, {"a.py": "def broken(:\n"})) == 1
    assert "unparseable" in capsys.readouterr().out


def test_purpose_over_160_characters(tmp_path, capsys):  # 12
    long = META.replace("Does one synthetic thing", "p" * 200)
    assert run(tree(tmp_path, {"a.py": py(long)})) == 1
    assert "purpose-long" in capsys.readouterr().out
    edge = tmp_path / "edge"
    edge.mkdir()
    assert run(tree(edge, {"b.py": py(META.replace("Does one synthetic thing", "q" * 160))})) == 0


def test_empty_purpose_and_missing_keys(tmp_path, capsys):
    assert run(tree(tmp_path, {"a.py": py(META.replace("Does one synthetic thing", ""))})) == 1
    assert "purpose-empty" in capsys.readouterr().out
    assert run(tree(tmp_path, {"b.py": py("type: code\npii: none\n")})) == 1
    out = capsys.readouterr().out
    assert "missing-key:kind" in out and "missing-key:status" in out


def test_comment_without_metadata_and_bad_pii(tmp_path, capsys):
    assert run(tree(tmp_path, {"a.sh": "#!/bin/sh\n# just a note\necho\n"})) == 1
    assert "no-metadata" in capsys.readouterr().out
    assert run(tree(tmp_path, {"b.py": py(META.replace("pii: none", "pii: secret"))})) == 1
    assert "bad-value:pii" in capsys.readouterr().out


def test_inline_list_values_parse():
    meta, _ = hc.parse_meta(["---", "tags: [a, b, 'c']", "type: code", "---"])
    assert meta["tags"] == ["a", "b", "c"]


def test_python_file_is_not_executed(tmp_path):
    marker = tmp_path / "ran"
    root = tree(tmp_path, {"a.py": py(body=f"open({str(marker)!r}, 'w').write('x')\n")})
    run(root)
    assert not marker.exists()


def test_excluded_dirs_are_skipped_and_bad_baseline_is_bad_args(tmp_path):
    root = tree(tmp_path, {"__pycache__/x.py": "x = 1\n", "a.py": py()})
    assert run(root) == 0
    bad = tmp_path / "bad.json"
    bad.write_text('{"a": 1}')
    assert run(root, "--baseline", str(bad)) == 3
    assert run(root, "--baseline", str(tmp_path / "nope.json")) == 3


def test_show_prints_parsed_header(tmp_path, capsys):
    root = tree(tmp_path, {"a.py": py()})
    assert hc.main(["show", str(root / "a.py")]) == 0
    assert json.loads(capsys.readouterr().out)["meta"]["kind"] == "library"
    assert hc.main(["show", str(root / "ghost.py")]) == 3
    (root / "n.py").write_text("x = 1\n")
    assert hc.main(["show", str(root / "n.py")]) == 1


def test_bad_args_exit_3():
    assert hc.main(["bogus"]) == 3
    assert hc.main(["baseline"]) == 3


def test_kit_default_config_matches_builtin_defaults():
    cfg = json.loads((ROOT / "config" / "headercheck.json").read_text())
    for k in ("code_suffixes", "required_keys", "allowed_status", "allowed_pii", "dir_required_keys", "dir_section", "opt_out_file"):
        assert cfg[k] == hc.DEFAULTS[k]


# ---------------------------------------------------------------- stamped forms (licence header added by a stamper)
BANNER = "SAMPLE CODE - for instruction purposes only. Not for production use."
LIC = (f"{BANNER}\nCopyright (c) 2026 Example Corp\nSPDX-License-Identifier: MIT-0\n")


def hash_lic():
    return "".join(f"# {x}\n" for x in LIC.splitlines())


def slash_lic():
    return "".join(f"// {x}\n" for x in LIC.splitlines())


def test_stamped_readme_banner_above_front_matter_is_accepted(tmp_path, capsys):
    root = tree(tmp_path, {"a.py": py()})
    (root / "README.md").write_text(f"> **{BANNER}**\n\n" + README)
    assert run(root) == 0, capsys.readouterr().out
    (root / "README.md").write_text(f"<!-- {BANNER} -->\n<!-- Copyright (c) 2026 Example -->\n" + README)
    assert run(root) == 0, capsys.readouterr().out


def test_readme_with_other_text_above_front_matter_still_fails(tmp_path, capsys):
    root = tree(tmp_path, {"a.py": py()})
    (root / "README.md").write_text("Some intro.\n\n" + README)
    assert run(root) == 1
    assert "dir-no-frontmatter" in capsys.readouterr().out
    (root / "README.md").write_text("> a quote, not a banner\n\n" + README)
    assert run(root) == 1


def test_stamped_js_licence_above_block_comment_is_accepted(tmp_path):
    assert run(tree(tmp_path, {"a.js": slash_lic() + js()})) == 0
    assert hc.header_of(tmp_path / "a.js")[1]["pii"] == "none"


def test_stamped_js_without_block_comment_is_still_no_header(tmp_path, capsys):
    assert run(tree(tmp_path, {"a.js": slash_lic() + "console.log(1);\n"})) == 1
    assert "no-header" in capsys.readouterr().out


def test_stamped_shell_and_python_licence_before_metadata(tmp_path):
    body = sh().split("\n", 1)[1]                      # the comment block and code, without the shebang
    root = tree(tmp_path, {"a.sh": "#!/bin/sh\n" + hash_lic() + body,
                           "b.sh": "#!/bin/sh\n" + hash_lic() + "\n" + body,
                           "c.py": hash_lic() + py()})
    assert run(root) == 0
    for f in ("a.sh", "b.sh", "c.py"):
        assert hc.header_of(root / f)[0] == "ok", f


def test_licence_only_header_is_no_metadata(tmp_path, capsys):
    root = tree(tmp_path, {"a.sh": "#!/bin/sh\n" + hash_lic() + "echo hi\n", "b.js": slash_lic() + "/* just text */\n"})
    assert run(root) == 1
    out = capsys.readouterr().out
    assert "a.sh:" in out and "no-metadata" in out and "b.js:" in out


def test_unclosed_comments_are_linear_and_safe(tmp_path):
    n = 200000
    lines = ["<!-- x"] * n
    start = time.monotonic()
    assert hc.readme_lead(lines) == 0
    assert time.monotonic() - start < 2.0
    (tmp_path / "a.js").write_text(slash_lic() + "/*\n" + "* line\n" * n)
    start = time.monotonic()
    assert hc.header_of(tmp_path / "a.js")[0] == "no-metadata"
    assert time.monotonic() - start < 2.0
    (tmp_path / "a.sh").write_text("#!/bin/sh\n" + hash_lic() * (n // 3))
    start = time.monotonic()
    assert hc.header_of(tmp_path / "a.sh")[0] == "no-header"
    assert time.monotonic() - start < 2.0
