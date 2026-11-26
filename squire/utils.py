"""Shared helpers for SQuIRE modules.

Centralizes subprocess execution and a couple of tiny filesystem utilities that
were previously copy-pasted across every step module.

Two command runners are provided:

* :func:`run` executes a command given as a *list* of arguments **without** a
  shell. This is the injection-safe, preferred form: each list element becomes
  exactly one ``argv`` entry, so spaces or shell metacharacters in filenames and
  sample names are handled correctly. Use it for plain commands, optionally with
  a single output redirect via ``stdout=``.

* :func:`run_shell` executes a command *string* through ``/bin/sh -c``. It is
  required for genuine shell pipelines (``|``), redirects, process substitution,
  and the many ``awk``/``join`` one-liners in :mod:`squire.Count`. Prefer
  :func:`run` whenever the command has no shell operators.
"""

import errno
import os
import subprocess


def run(cmd, stdout=None, cwd=None):
    """Run ``cmd`` (a list of arguments) without invoking a shell.

    Parameters
    ----------
    cmd : list
        Command and arguments. Each element becomes exactly one ``argv`` entry,
        so do **not** pack multiple shell words (e.g. ``"BAM Unsorted"``) into a
        single element -- split them into separate list items.
    stdout : str, optional
        Path to a file that captures standard output (equivalent to a shell
        ``> file`` redirect).
    cwd : str, optional
        Working directory for the command.
    """
    cmd = [str(c) for c in cmd]
    if stdout is not None:
        with open(stdout, "w") as out:
            subprocess.check_call(cmd, stdout=out, cwd=cwd)
    else:
        subprocess.check_call(cmd, cwd=cwd)


def run_shell(command, cwd=None):
    """Run ``command`` (a string) through ``/bin/sh -c``.

    Use only for genuine shell pipelines/redirects. Callers are responsible for
    ensuring any interpolated, externally-derived values are shell-safe.
    """
    subprocess.check_call(["/bin/sh", "-c", command], cwd=cwd)


def make_dir(path):
    """Create ``path`` (and parents) if it does not already exist."""
    try:
        original_umask = os.umask(0)
        os.makedirs(path, 0o770)
    except OSError as exception:
        if exception.errno != errno.EEXIST:
            raise
    finally:
        os.umask(original_umask)
