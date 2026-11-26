# SQuIRE Modernization Notes

This document records the changes made to bring SQuIRE from **Python 2.7** to a
**Python 3** package, fix packaging/installation, repair several latent bugs, and
catalog the deeper issues that still need attention.

The guiding constraint for this pass was: **preserve the tool's analysis logic.**
No algorithms, command-line flags, output formats, or statistical methods were
changed. The work is limited to (a) making the code run under Python 3, (b) making
the package installable with modern tooling, (c) fixing clearly-broken code paths,
and (d) documenting fundamental issues for a future pass.

---

## 1. TL;DR — what changed

| Area | Before | After |
|------|--------|-------|
| Python | 2.7 only (would not even compile under Py3) | Python 3.8+ |
| Packaging | `setup.py` + `setup.cfg`, no `pyproject.toml` | PEP 621 `pyproject.toml` (+ thin `setup.py` shim) |
| Runtime deps | `pyfaidx`, `urllib3[secure]`, `six` (+ `argparse` for <2.7) | `pyfaidx` only |
| CLI imports | implicit relative imports + `sys.path` hacks | proper `from squire import ...` |
| Version lookup | `pkg_resources.get_distribution` | `importlib.metadata` |
| Indentation | `Count.py` mixed tabs **and** spaces (a `TabError`) | 4-space, consistent |
| Bundled-tool lookup | deprecated `pkg_resources.resource_*` | `__file__`-relative path |

After these changes the package installs cleanly with `pip`, the `squire` console
script works, all eight steps are wired up, and the pure-Python steps run under
Python 3.

---

## 2. How to install and run now

```bash
# from a checkout of this repo
python3 -m venv venv
source venv/bin/activate
pip install -e .          # or: pip install .

squire --version          # -> 0.9.9.92
squire --help             # lists Build/Fetch/Clean/Map/Count/Call/Draw/Seek
squire Count -h           # per-step help
```

`pip` installs the single Python dependency (`pyfaidx`). The pipeline still
requires the external command-line bioinformatics tools, which are **not** Python
packages and are not installed by pip:

* `STAR` (alignment, bedgraphs)
* `samtools`
* `bedtools`
* `stringtie`
* `R` + `DESeq2` / `BiocParallel` / `ggplot2` / `pheatmap` / `vsn` / `ggrepel` (for `squire Call`)

Install these via conda/bioconda or your system package manager. See
[§5 Fundamental issues](#5-fundamental-issues-identified-not-changed) for important
version-compatibility caveats (especially `samtools`).

---

## 3. Detailed change log

### 3.1 Packaging

* **Added `pyproject.toml`** (PEP 621):
  * project metadata, `requires-python = ">=3.8"`, `dependencies = ["pyfaidx"]`
  * version is dynamic, read from `squire.__version__`
  * console-script entry point `squire = squire.cli:main`
  * `package-data` includes `squire/software/*` and `squire/call_deseq2.R`
  * classifiers updated to Python 3.8–3.12
* **`setup.py`** reduced to a thin `setup()` shim (metadata now lives in
  `pyproject.toml`). Dropped the old `install_requires` (`urllib3[secure]`, `six`)
  and the Python-2.6/2.7 classifiers.
* **Removed `setup.cfg`** — its only content was the non-standard
  `description-file` key, now superseded by `readme` in `pyproject.toml`.
* **`requirements.txt`** trimmed to `pyfaidx` plus a comment listing the external
  (non-pip) tool dependencies.
* **`MANIFEST.in`** fixed: the old `recursive-include software/*` was malformed; now
  `recursive-include squire/software *`, plus `LICENSE`, `requirements.txt`, and the
  R script.

### 3.2 `squire/cli.py`

* Shebang `#!/bin/env python` → `#!/usr/bin/env python`.
* Version: `pkg_resources.get_distribution("SQuIRE").version` →
  `importlib.metadata.version("SQuIRE")` with a fallback to `squire.__version__`.
* **Imports:** the Py2-only implicit relative imports (`import Build as s1`, …)
  plus the `sys.path.append(cwd)` / `sys.path.append(script_folder)` hacks were
  replaced with explicit package-relative imports (`from squire import Build as s1`,
  …). Removed unused imports (`os`, `shutil`, `subprocess`, `from subprocess import *`).
* **Dispatch bug fixed.** The original tail was:
  ```python
  subargs, extra_args = parser.parse_known_args()
  subargs.func(args=subargs)                      # AttributeError if no step given
  if len(sys.argv) == 1 and not ext_args:         # NameError: 'ext_args'; unreachable
      parser.print_help(); sys.exit(1)
  ```
  It is now:
  ```python
  subargs, extra_args = parser.parse_known_args()
  if not hasattr(subargs, "func"):
      parser.print_help()
      sys.exit(1)
  subargs.func(args=subargs)
  ```
  Running `squire` with no step now prints help and exits 1 (instead of crashing).

### 3.3 Mechanical Python 2 → 3 transforms (applied to all pipeline modules)

Applied to `Build, Fetch, Clean, Map, Count, Call, Draw, Seek,
call_deseq2, call_deseq2_prefilter`:

* Removed `from __future__ import print_function[,division]` (native in Py3).
* Removed `from six import itervalues` and dropped the `six` dependency.
* `os.makedirs(path, 0770)` → `os.makedirs(path, 0o770)` (Py3 octal literal — this
  was the first hard `SyntaxError` in every module).
* `dict.iteritems()` → `dict.items()`, `dict.itervalues()` → `dict.values()`.

### 3.4 `squire/Count.py`

* **Indentation normalized.** The file mixed **tabs** (1,676 lines) and **spaces**
  (62 lines, in `find_file`), which is an outright `TabError` under Python 3.
  All leading tabs were expanded to 4 spaces; `tabnanny` is now clean.
* `sum(itervalues(ID_TagKb_dict))` → `sum(ID_TagKb_dict.values())`.
* `TE_ID = beddict.keys()[0]` → `TE_ID = list(beddict.keys())[0]` — in Py3
  `dict.keys()` returns a non-subscriptable view (`TypeError`).

### 3.5 `squire/Fetch.py`

* `import urllib` / `import urllib2` / `from urllib2 import urlopen` →
  `import urllib.request` + `from urllib.request import urlopen`.
* `urllib.urlretrieve(...)` → `urllib.request.urlretrieve(...)` (all call sites).
* `file(decompressed, 'wb')` → `open(decompressed, 'wb')` (the Py2 `file` builtin
  was removed).
* Removed unused `pkg_resources` and `warnings` imports (copy-paste leftovers from
  `Build.py`).
* **Bug:** three `raise Exception("…", file=sys.stderr)` calls — `Exception()`
  takes no `file=` keyword, so these would raise `TypeError` instead of the intended
  error. Changed to `raise Exception("…")`.

### 3.6 `squire/Build.py`

* Same urllib + `file()`→`open()` fixes as Fetch.
* Replaced the deprecated `pkg_resources.resource_listdir('software', '')` /
  `resource_filename('software', '')` with a `__file__`-relative path:
  ```python
  software_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "software")
  software_list = [f for f in os.listdir(software_folder) if any(i in f for i in software)]
  ```
  This also corrects the resource name — the bundled archives live in the
  `squire.software` package, not a top-level `software` package — and drops the
  runtime dependency on `setuptools`/`pkg_resources`.

### 3.7 `squire/Clean.py`

* **Bug fixed:** `dict_col()` appended to `regex_list`, but `regex_list` was neither
  a parameter nor a global — it was a local of `main()`. Any use of the documented
  wildcard filters (`-c`, `-f`, `-s` with `*`) raised `NameError` in **both** Py2
  and Py3. `regex_list` is now an explicit parameter, threaded through all three
  call sites. Verified end-to-end (see [§4](#4-validation-performed)).

### 3.8 `squire/Call.py` (+ DESeq2 wrappers)

* `import call_deseq2` / `import call_deseq2_prefilter` →
  `from squire import call_deseq2` / `from squire import call_deseq2_prefilter`.
  Implicit relative imports are gone in Py3, so these would have raised
  `ModuleNotFoundError` at runtime once the `sys.path` hacks were removed from the CLI.
* `call_deseq2.py` / `call_deseq2_prefilter.py` received the mechanical transforms
  (§3.3). Their behavior — writing an embedded R script to a temp file that
  `Call.py` then runs with `Rscript` — is unchanged.

### 3.9 `squire/Map.py`

* **Bug fixed:** the `--extra` (non-reference TE) path opened the generated FASTA
  with `open(extra_fapath, 'wb')` and then wrote `str` to it, which is a `TypeError`
  in Py3. Changed to text mode `'w'` (it writes a text FASTA).
* Mechanical transforms (§3.3) otherwise.

### 3.10 `squire/Draw.py`, `squire/Seek.py`

* Mechanical Py3 transforms (§3.3). `Draw.py`'s subprocess calls were migrated to
  the safe runners (§3.12); `Seek.py`'s pre-existing bugs were fixed (§3.14).

### 3.11 `squire/call_deseq2.R`

* `source("https://bioconductor.org/biocLite.R"); biocLite("DESeq2")` →
  a guarded `BiocManager::install("DESeq2")`. `biocLite()` was removed from
  Bioconductor (>= 3.8 / R >= 3.6).
* Note: this standalone `.R` file is **not** the script the pipeline runs — the
  live R is generated as a string by `call_deseq2.py` / `call_deseq2_prefilter.py`.
  It was fixed because it is shipped as package data and is otherwise dead-on-arrival.

---

## 3B. Fundamental-issue fixes (second pass)

The issues originally *documented* in §5 were then worked through. This section
records what was changed; §5 now carries each item's status.

### 3.12 `squire/utils.py` — centralized, safer subprocess execution (§5.1)

* New module `squire/utils.py` provides two command runners plus the shared
  `make_dir` helper:
  * `run(cmd_list, stdout=None, cwd=None)` — runs a command as a **list**, with no
    shell, so spaces/metacharacters in filenames and sample names are handled
    safely. Optional `stdout=` replaces a shell `> file` redirect.
  * `run_shell(command, cwd=None)` — the single documented place that invokes
    `/bin/sh -c`. Used only where a genuine shell is required: pipelines, and the
    STAR/awk/join commands whose multi-word list elements (e.g. `"BAM Unsorted"`,
    `"--runMode genomeGenerate"`, a space-joined FASTA list) rely on shell
    word-splitting.
* Every module was migrated off the scattered
  `subprocess.check_call(["/bin/sh", "-c", " ".join(list)])` pattern. Afterward the
  raw `/bin/sh -c` string appears **only** in `utils.run_shell`.
* Simple commands were converted to injection-safe list form (`run`): `cat`,
  `sort`, `cut`, `samtools view/index/sort`, `bedtools intersect`,
  `bedGraphToBigWig`, `Rscript`, STAR's bedgraph mode, `make`, etc. Count.py's 59
  awk/join pipelines were routed through `run_shell` unchanged (behavior-preserving).
* The duplicated `make_dir` (identical in 9 modules) is now imported from `utils`.
* Fixed a latent bug found during conversion: `Fetch.py` invoked `"genePredToBed "`
  (trailing space in the executable name). The shell tolerated it; list form would
  not — corrected to `"genePredToBed"`.

### 3.13 `squire/Build.py` — no longer edits shell dotfiles (§5.3)

* `Build` previously **appended** `export PATH=…` lines to the user's `~/.bashrc`
  **and** `~/.bash_profile` on every run (duplicating them each time). It now writes
  the PATH entries to a single sourceable `squire_paths.sh` inside the build folder
  and prints instructions to `source` it — the user decides whether to add it to a
  shell profile.
* The `make` calls for bedtools/samtools use the safe `run()` runner; the deprecated
  `pkg_resources` lookup was already removed in the first pass (§3.6).

### 3.14 `squire/Seek.py` — fixed broken input branches (§5.5)

* GTF branch: `gtf(chromosome)` → `gtf(line)`; `gtf.start` (class attribute) →
  `gtfline.start`; undefined `bedline.score` → `gtfline.score`.
* The `gtf` class now tolerates a `.` (no-score) column instead of crashing in
  `float(".")`.
* Single-column `TE_ID` input: `line.split("|")` was called on a list (`line` had
  already been `split("\t")`), raising `AttributeError`; corrected to
  `line[0].split("|")`.
* All three documented input forms (BED, GTF, and `chr|start|stop|name|score|strand`)
  now produce correct FASTA, including reverse-complement on the minus strand.

### 3.15 Embedded DESeq2 R (§5.6)

* `paste(vsd$condition, vsd$type, sep="-")` → `paste(vsd$condition, colnames(vsd),
  sep="-")` in both wrappers (`vsd$type` was always `NA`).

---

## 4. Validation performed

* `python3 -m py_compile` passes for all 12 pipeline modules (`cli` + the 8 steps +
  2 DESeq2 wrappers + `__init__`).
* `tabnanny` is clean on `Count.py`.
* `pip install -e .` into a fresh `venv` succeeds; `pyfaidx` resolves.
* `import squire.{Build,Fetch,Clean,Map,Count,Call,Draw,Seek,call_deseq2,call_deseq2_prefilter,cli}`
  all succeed (confirms the package-relative import chain, including `Call → call_deseq2`).
* CLI: `squire --version` → `0.9.9.92`; `squire --help` and per-step `-h` work;
  bare `squire` prints help and exits 1; missing required args are rejected by argparse.
* `squire/utils.py` runners unit-tested directly, including a filename **with a
  space** passed through `run()` (which the old shell-join form would have split).
* **End-to-end smoke test of `squire Clean`** on a synthetic UCSC Repeatmasker file:
  * correct BED9 output (TE_ID, strand "C"→"-", strand-colored RGB);
  * `*_copies.txt` with correct true-division `Avg.Length`;
  * unwanted chromosome (`chrM`) filtered out;
  * wildcard `-s 'Alu*'` correctly matched only `AluY` — exercising the
    `regex_list` fix from §3.7, a path that previously raised `NameError`.
* **End-to-end smoke test of `squire Seek`** on a tiny FASTA, exercising all three
  input forms — BED, GTF, and `chr|start|stop|name|score|strand` — with correct
  sequences and minus-strand reverse-complement (validates the §3.14 fixes).
* **Fake-tools test of `squire.Map.align_unpaired`**: with stub `STAR`/`samtools`
  on `PATH`, confirmed the alignment step runs under Py3 and that `samtools sort`
  is now invoked as `sort -@ N -o <out.bam> <in.bam>` (the §3.12/§5.2 fix), with
  indexing, STAR-intermediate cleanup, and log rename all working.

> Still not run as a full pipeline: `Count`, `Call`, and the bedgraph paths of
> `Map`/`Draw`, which need real STAR/samtools/bedtools/stringtie/R and input data.
> They compile, import, and (for the converted subprocess calls) build correct
> commands; running them on a real dataset remains a recommended follow-up (§6).

---

## 5. Fundamental issues — status after the second pass

Each item below carries its current status: **FIXED**, **PARTIALLY FIXED**, or
**OPEN** (a decision or work that is out of scope for a logic-preserving pass).

### 5.1 Subprocess calls built as shell strings — **PARTIALLY FIXED** (§3.12)
All execution now goes through `squire/utils.py`. Simple commands use the
injection-safe list form `run()`; the raw `/bin/sh -c` string exists **only** in
`run_shell()`. What remains on `run_shell` by necessity: genuine shell pipelines
(notably Count.py's ~59 `awk`/`join` one-liners) and commands with load-bearing
multi-word list elements. Rewriting the awk pipelines in pure Python would change
the analysis logic and is deliberately left for a dedicated effort. Net effect:
file-path/sample-name handling is now safe for the common commands; the awk-heavy
Count path still assumes shell-safe paths (as it always did).

### 5.2 Old `samtools sort` syntax — **FIXED** (§3.12) ⚠️→✅
`Map.py` now calls `samtools sort -@ N -o <out.bam> <in.bam>` (modern, ≥1.3)
instead of the removed positional-prefix form. Verified with a fake-`samtools`
test (see §4). Note: this now requires samtools ≥ 1.3 (i.e. any current install;
the vendored samtools 1.1 in §5.3 is too old for the modern flag and should not be
relied on). Other tool flags (STAR/stringtie/bedtools) still warrant a review
against current releases when the full pipeline is run.

### 5.3 Bundled tool binaries; `Build` edited shell dotfiles — **PARTIALLY FIXED** (§3.13)
The dotfile footgun is fixed: `Build` no longer appends to `~/.bashrc` /
`~/.bash_profile`; it writes a sourceable `squire_paths.sh` instead. The vendored
34 MB of Linux-x86_64 tarballs (STAR 2.5.3a, bedtools 2.25.0, samtools 1.1,
stringtie 1.3.3b) are **still shipped** — removing them is a repository/policy
decision (it disables `squire Build`), so it was left to the maintainers. The
README already recommends conda/bioconda as the primary install path.

### 5.4 `flag_new.py` is dead, broken code — **OPEN** (decision needed)
Not imported by the CLI, not a documented step, and structurally broken (module-level
mis-indentation; does not compile under Py3). Left reverted to its original state.
Decision needed: fix and wire it in as a real step, or delete it. Not touched because
the fix is unbounded and the module is unused.

### 5.5 `Seek.py` broken input branches — **FIXED** (§3.14)
GTF-branch wrong-variable bugs, the `float(".")` crash on GTF scores, and the
single-column `TE_ID` `list.split` crash are all fixed and tested (§4).

### 5.6 Embedded DESeq2 R `vsd$type` — **FIXED** (§3.15)
Now `paste(vsd$condition, colnames(vsd), sep="-")`. The remaining notes
(`betaPrior=TRUE`, `stringsAsFactors=TRUE`) are valid options worth a review against
the installed DESeq2 version but are not bugs.

### 5.7 Duplicated helpers — **PARTIALLY FIXED** (§3.12)
The identical `make_dir` (9 copies) is now imported from `squire/utils.py`. The other
helpers (`find_file`, `make_tempfile`, `get_basename`, `sort_coord`) have **divergent
signatures** across modules (e.g. `make_tempfile(step, outfolder)` vs
`make_tempfile(basename, step, outfolder)`), so consolidating them would require
reconciling behavior and was left to avoid untestable risk.

### 5.8 Minor — **PARTIALLY ADDRESSED**
* Unused stdlib imports (`operator`, `io`, `itemgetter`, `errno`, `subprocess`,
  `pyfaidx.Fasta` in Clean, …) were removed from the modules touched in this pass.
* `failed_dl()` still has an unreachable `break` after `return` (harmless).
* Logging still uses string concatenation rather than f-strings (harmless).

### Note on running modules directly
Because the modules now use package-relative imports (`from squire import …`,
`from squire.utils import …`), they are meant to run via the `squire` CLI, not as
loose scripts (`python squire/Map.py`). This is standard for a package and is more
correct than the previous `sys.path` hacks.

---

## 6. Recommended next steps

1. **Run the full pipeline on a small dataset** (tiny genome + reads) to exercise
   `Map`/`Count`/`Call` end-to-end against current STAR/samtools/bedtools/stringtie/R,
   and audit any remaining tool-flag deprecations beyond `samtools sort` (§5.2).
2. **Add that dataset as CI** so the pipeline is regression-tested automatically.
3. **Decide the fate of `flag_new.py` (§5.4)** — fix and wire in, or delete.
4. **Decide on the vendored binaries (§5.3)** — drop them in favor of conda, or keep
   `Build` as a documented Linux-only convenience.
5. **Finish the subprocess hardening (§5.1)** — if spaces/metacharacters in paths
   must be supported everywhere, rewrite Count.py's awk/join pipelines in Python
   (a substantial, separately-tested effort).
6. **Further helper consolidation (§5.7)** once signatures are reconciled.
