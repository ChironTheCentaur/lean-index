#!/usr/bin/env python3
"""Theorem index: every public `theorem`/`lemma` in the owner's public Lean repositories.

Stdlib only. Input is a folder of checkouts, one per repository (see scripts/fetch_repos.sh), plus the
profile README whose tracker block lists the statements accepted upstream. Output: theorems.json.

Counted: `theorem` and `lemma` declarations outside comments, not `private`, in `.lean` files that are
our own. Left out: build and package folders (.lake, lake-packages), planted controls (a path naming a
plant or control, or a declaration whose name contains `plant`), and third-party files (a Copyright line
in the first 40 lines that names someone else, or an `Origin:` pointing at another owner's repository).
Rows from generated certificate files (more than CERT_FILE_DECLS declarations in one file, or a Cert/Certs
folder) are kept but flagged, so the page can hide them by default. This is an index of declarations, not a verification: axioms are audited where each proof is written.

  python3 -I index_theorems.py --repos DIR --owner ChironTheCentaur --tracker README.md --out _site
"""
import argparse, datetime, json, os, re, shutil, subprocess, sys

OWN_NAMES = ("Skyler Niedzielski", "ChironTheCentaur", "The Formal Conjectures Authors")
CERT_FILE_DECLS = 200   # a file with more declarations than this is generated certificate data
SKIP_DIRS = {".lake", "lake-packages", ".git", "build", "node_modules"}
DECL_RE = re.compile(r"^[ \t]*(?:@\[[^\]\n]*\][ \t]*)?((?:(?:private|protected|noncomputable|nonrec|scoped)[ \t]+)*)"
                     r"(theorem|lemma)[ \t]+([^\s:({\[]+)")
NS_RE = re.compile(r"^[ \t]*namespace[ \t]+(\S+)")
SEC_RE = re.compile(r"^[ \t]*(?:noncomputable[ \t]+)?section\b[ \t]*(\S*)")
END_RE = re.compile(r"^[ \t]*end\b[ \t]*(\S*)")
COPYRIGHT_RE = re.compile(r"Copyright[^\n]*")
ORIGIN_RE = re.compile(r"Origin:[^\n]*?https://github\.com/([^/\s]+)/")
TICK_RE = re.compile(r"`([^`]+)`")


def strip_comments(text):
    """Blank out comments, keeping every newline so line numbers stay right."""
    out, depth, i = [], 0, 0
    while i < len(text):
        if text.startswith("/-", i):
            depth, i = depth + 1, i + 2
        elif depth and text.startswith("-/", i):
            depth, i = depth - 1, i + 2
        elif depth:
            out.append("\n" if text[i] == "\n" else ""); i += 1
        elif text.startswith("--", i):
            j = text.find("\n", i); i = len(text) if j < 0 else j
        else:
            out.append(text[i]); i += 1
    return "".join(out)


def third_party(text, owner):
    head = "\n".join(text.splitlines()[:40])
    for line in COPYRIGHT_RE.findall(head):
        if not any(n.lower() in line.lower() for n in OWN_NAMES):
            return True
    return any(o.lower() != owner.lower() for o in ORIGIN_RE.findall(head))


def is_control(path):
    return bool(re.search(r"plant|control", path, re.I))


def decls(text):
    """[(qualified name, line)] for public theorem/lemma declarations."""
    out, stack = [], []          # stack of (kind, name): kind 'ns' or 'sec'
    for i, line in enumerate(strip_comments(text).split("\n"), 1):
        m = NS_RE.match(line)
        if m:
            stack.append(("ns", m.group(1))); continue
        m = SEC_RE.match(line)
        if m and not line.lstrip().startswith("sectionVar"):
            stack.append(("sec", m.group(1))); continue
        m = END_RE.match(line)
        if m and stack:
            stack.pop(); continue
        m = DECL_RE.match(line)
        if m and "private" not in m.group(1).split():
            name = m.group(3)
            if name.startswith("_root_."):
                q = name[len("_root_."):]
            else:
                q = ".".join([n for k, n in stack if k == "ns"] + [name])
            if "plant" not in q.lower():
                out.append((q, i))
    return out


def accepted_names(readme_text):
    """Short statement names in the tracker's merged-PR rows (table rows that start with a date)."""
    names = set()
    for line in readme_text.splitlines():
        if line.startswith("| 20"):
            cells = line.strip("|").split("|")
            if len(cells) >= 3:
                names.update(TICK_RE.findall(cells[2]))
    return names


def index(repos_dir, owner, tracker_text):
    acc = accepted_names(tracker_text)
    repos, files, rows, skipped = [], [], [], {"third_party": 0, "control": 0}
    for rname in sorted(os.listdir(repos_dir)):
        root = os.path.join(repos_dir, rname)
        if not os.path.isdir(os.path.join(root, ".git")):
            continue
        sha = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True,
                             check=True).stdout.strip()
        ri = len(repos)
        n_before = len(rows)
        for dp, dns, fns in os.walk(root):
            dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
            for fn in sorted(fns):
                if not fn.endswith(".lean"):
                    continue
                rel = os.path.relpath(os.path.join(dp, fn), root).replace(os.sep, "/")
                if is_control(rel):
                    skipped["control"] += 1; continue
                text = open(os.path.join(dp, fn), encoding="utf-8", errors="replace").read()
                if third_party(text, owner):
                    skipped["third_party"] += 1; continue
                ds = decls(text)
                if not ds:
                    continue
                fi = len(files); files.append(rel)
                cert = 1 if (len(ds) > CERT_FILE_DECLS or re.search(r"(^|/)Certs?(/|$)", rel)) else 0
                for q, ln in ds:
                    up = 1 if any(q == a or q.endswith("." + a) for a in acc) else 0
                    rows.append([q, ri, fi, ln, up, cert])
        if len(rows) > n_before:     # a repository without Lean declarations is not listed
            repos.append({"name": rname, "commit": sha, "url": f"https://github.com/{owner}/{rname}",
                          "count": len(rows) - n_before})
    return {"owner": owner, "repos": repos, "files": files, "rows": rows, "skipped_files": skipped,
            "total": len(rows), "accepted_upstream": sum(r[4] for r in rows),
            "certificate": sum(r[5] for r in rows),
            "built": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", required=True); ap.add_argument("--owner", required=True)
    ap.add_argument("--tracker", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    data = index(a.repos, a.owner, open(a.tracker, encoding="utf-8").read())
    if not data["repos"]:
        raise SystemExit("no repositories found: an empty index is a failed fetch, not an empty account")
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "theorems.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "index.html"), a.out)
    print(json.dumps({"repos": len(data["repos"]), "theorems": data["total"],
                      "accepted_upstream": data["accepted_upstream"], "certificate": data["certificate"],
                      "skipped_files": data["skipped_files"],
                      "per_repo": {r["name"]: r["count"] for r in data["repos"]}}, indent=1))


if __name__ == "__main__":
    main()
