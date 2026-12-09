#!/usr/bin/env python3
"""Planted self-test for index_theorems.py.

Builds toy repositories holding one planted case of every rule, runs the indexer, and compares the
SET of indexed names (and the sets of upstream / certificate flags) with the expected sets. Then it
applies four breaks, each of which must turn the result red: if a break is not seen, the test fails.

  python3 -I test_index.py
"""
import os, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import index_theorems as ix

OWNER = "Owner"
OWN_HDR = "/-\nCopyright (c) 2026 ChironTheCentaur. All rights reserved.\n-/\n"
TRACKER = "| 2026-12-01 | [#1](u) | Erdős: [`erdos_7`](l) |\n- [#2](u) open, not merged: `open_one`\n"


def write(root, rel, text):
    p = os.path.join(root, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(text)


def make(base, break_=None):
    a = os.path.join(base, "alpha")
    write(a, "A/Main.lean", OWN_HDR + """namespace Foo
theorem own_thm : True := trivial
lemma own_lemma : True := trivial
private theorem hidden : True := trivial
theorem planted_sorry_case : True := trivial
/- theorem in_block_comment : True := trivial -/
-- theorem in_line_comment : True := trivial
section Inner
theorem in_section : True := trivial
end Inner
end Foo
theorem _root_.Bar.rooted : True := trivial
namespace Erdos7
@[category research solved] theorem erdos_7 : True := trivial
end Erdos7
""")
    write(a, "A/Vendored.lean", "/-\nCopyright (c) 2024 Someone Else. All rights reserved.\n-/\ntheorem vendored : True := trivial\n")
    write(a, "A/Ported.lean", "/- Origin: https://github.com/other/repo/blob/x.lean -/\ntheorem ported : True := trivial\n")
    write(a, "Controls/Plant.lean", "theorem control_thm : True := trivial\n")
    write(a, ".lake/packages/mathlib/M.lean", "theorem in_lake : True := trivial\n")
    write(a, "Certs/C.lean", "theorem cert_small : True := trivial\n")
    big = "".join(f"theorem gen_{i} : True := trivial\n" for i in range(ix.CERT_FILE_DECLS + 1))
    write(a, "A/Big.lean", big)
    b = os.path.join(base, "beta")
    write(b, "B.lean", "theorem beta_thm : True := trivial\n")
    if break_ == "comment":       # a declaration inside a comment would be indexed if comments were not stripped
        write(a, "A/Main.lean", open(os.path.join(a, "A/Main.lean")).read().replace("/- theorem in_block", "theorem in_block").replace("trivial -/", "trivial"))
    if break_ == "vendored":      # the vendored file loses its foreign copyright line and must then appear
        write(a, "A/Vendored.lean", "theorem vendored : True := trivial\n")
    if break_ == "no_beta_git":   # a repository that is not a checkout must drop out
        pass
    for r in (a, b):
        if break_ == "no_beta_git" and r == b:
            continue
        subprocess.run(["git", "init", "-q", r], check=True)
        subprocess.run(["git", "-C", r, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A"], check=True)
        subprocess.run(["git", "-C", r, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], check=True)


EXPECT = {"Foo.own_thm", "Foo.own_lemma", "Foo.in_section", "Bar.rooted", "Erdos7.erdos_7", "cert_small",
          "beta_thm"} | {f"gen_{i}" for i in range(ix.CERT_FILE_DECLS + 1)}
EXPECT_UP = {"Erdos7.erdos_7"}
EXPECT_CERT = {"cert_small"} | {f"gen_{i}" for i in range(ix.CERT_FILE_DECLS + 1)}


def check(tracker=TRACKER, break_=None):
    with tempfile.TemporaryDirectory() as t:
        make(t, break_)
        d = ix.index(t, OWNER, tracker)
    names = {r[0] for r in d["rows"]}
    up = {r[0] for r in d["rows"] if r[4]}
    cert = {r[0] for r in d["rows"] if r[5]}
    bad = []
    if names != EXPECT:
        bad.append(f"names: missing {sorted(EXPECT - names)[:5]} extra {sorted(names - EXPECT)[:5]}")
    if up != EXPECT_UP:
        bad.append(f"upstream: {sorted(up)}")
    if cert != EXPECT_CERT:
        bad.append(f"certificate: {len(cert)} names, expected {len(EXPECT_CERT)}")
    if d["skipped_files"] != {"third_party": 2, "control": 1}:
        bad.append(f"skipped: {d['skipped_files']}")
    return bad


def main():
    bad = check()
    print("planted run:", "PASS" if not bad else "FAIL " + "; ".join(bad))
    if bad:
        sys.exit(1)
    breaks = {"comment": dict(break_="comment"), "vendored": dict(break_="vendored"),
              "no_beta_git": dict(break_="no_beta_git"), "tracker_empty": dict(tracker="")}
    seen = 0
    for name, kw in breaks.items():
        b = check(**kw)
        print(f"break {name}:", "seen" if b else "NOT SEEN", "; ".join(b)[:160])
        seen += bool(b)
    print(f"breaks seen {seen}/{len(breaks)}")
    sys.exit(0 if seen == len(breaks) else 1)


if __name__ == "__main__":
    main()
