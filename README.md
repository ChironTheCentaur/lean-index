# Lean theorem index

**Live: https://chironthecentaur.github.io/lean-index/**

A searchable list of every public `theorem` and `lemma` in ChironTheCentaur's public Lean repositories.
Each name links to the line it is stated on, at the commit that was indexed. The page is rebuilt every 3 days
by a GitHub Action from the public repositories alone.

## What is counted

- `theorem` and `lemma` declarations outside comments, not `private`, in `.lean` files.
- Left out: build and package folders (`.lake`, `lake-packages`), planted test controls (a path naming
  a plant or control, or a name containing `plant`), and files copied from other projects (a copyright
  line naming someone else, or an `Origin:` pointing at another owner's repository).
- Rows from generated certificate files (more than 200 declarations in one file, or a `Cert`/`Certs`
  folder) are kept but hidden on the page unless you include them.
- "Accepted upstream" marks a statement named in a merged pull request in the tracker block of the
  profile README.

This is an index of declarations, not a verification: axioms are audited in each repository where the
proof is written.

## Run it

```
python3 -I test_index.py                       # planted self-test: sets compared, 4 breaks must be seen
scripts/fetch_repos.sh ChironTheCentaur src/repos   # needs git and gh
python3 -I index_theorems.py --repos src/repos --owner ChironTheCentaur --tracker src/tracker.md --out _site
```

Stdlib Python only. Licensed Apache-2.0.
