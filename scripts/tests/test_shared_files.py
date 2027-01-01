#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 BayanDocs contributors
# SPDX-License-Identifier: MIT-0
#
# Tests of scripts/shared-files.py, which compares the files that the five BayanDocs repositories share. Each test runs the whole script on five small made-up Git repositories in a temporary folder, with a made-up list, after changing one thing in them; the last tests check the real list, scripts/shared-files.toml, against this repository's own files.
# Nothing here uses the network: Git may read only local folders in these tests (GIT_ALLOW_PROTOCOL), also where the script asks for an address on github.com.
#
# scripts/verify.sh runs them; to run them alone: python3 -I -m unittest discover -s scripts/tests -p test_shared_files.py -v

from __future__ import annotations

import contextlib
import functools
import importlib.util
import io
import itertools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]


def load(script: str) -> types.ModuleType:
    """A script of this repository as a module, under a name that the tests of the other scripts do not use."""
    name = f"test_shared_files:{script}"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up while the file loads
    spec.loader.exec_module(module)
    return module


shared_files = load("shared-files.py")

NAMES = ("docs", "bayan-core", "bayan-desktop", "bayan-server", "bayan-web")
REGULAR, EXECUTABLE, SYMBOLIC_LINK, SUBMODULE = "100644", "100755", "120000", "160000"

# The made-up list. named.yml may differ in two places: the repository's name, and a last part that only bayan-core has.
LIST = r"""
[[same]]
paths = ["common.txt", ".github/tool/"]
repositories = "all"
reason = "Every repository uses them."

[[same]]
paths = [".github/named.yml"]
repositories = "all"
reason = "Every repository uses it."

[[same.except]]
place = "the repository's name"
reason = "Each copy names its own repository."
pattern = '''^name: ({repository})$'''

[[same.except]]
place = "the last part"
reason = "Only bayan-core needs it."
repositories = ["bayan-core"]
pattern = '''^end\n(extra: (?s:.*))\Z'''

[[same]]
paths = ["shared/code/"]
repositories = ["bayan-core", "bayan-server"]
reason = "Two repositories use the same code."

[[own]]
paths = ["README.md"]
reason = "Each repository describes itself."

[headers]
bayan-web = "nginx/security-headers.conf"
bayan-server = "http/headers.rs"
reason = "The server sends the web app's headers."
"""

NGINX = b"""# The headers, one a line.
add_header Content-Security-Policy "default-src 'self'; img-src 'self' blob:" always;

add_header Referrer-Policy "no-referrer" always;
"""

RUST = b"""//! The headers that the server sends.
pub const POLICY: &str = "default-src 'self'; img-src 'self' blob:";

pub const SECURITY_HEADERS: [(&str, &str); 2] = [
    ("content-security-policy", POLICY),
    // No address of a document leaves the app.
    (
        "referrer-policy",
        "no-referrer",
    ),
];

fn other() {}
"""

# What Git may use while the tests run: no settings of this machine, no protocol but local folders, and those instead of GitHub (see run_script).
GIT_ENVIRONMENT = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file"}
GIT = shutil.which("git") or "git"

_repositories = tempfile.TemporaryDirectory()
_numbers = itertools.count()


def setUpModule() -> None:
    # Not when this file is loaded: unittest loads all test files first, and cleans up after the first of them.
    unittest.addModuleCleanup(_repositories.cleanup)


def git(folder: Path, *arguments: str, stdin: bytes = b"") -> None:
    environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    subprocess.run([GIT, f"--git-dir={folder}", *arguments], input=stdin, check=True, env={**environment, **GIT_ENVIRONMENT})


@functools.lru_cache(maxsize=None)
def repository(main: tuple, head: tuple | None = None) -> Path:
    """A Git repository whose main branch holds the given files, as (path, (mode, content)) pairs. HEAD is main, or another branch with the files of head."""
    folder = Path(_repositories.name, str(next(_numbers)))
    git(folder, "init", "--quiet", "--bare", "--template=", "--initial-branch=main")
    for branch, files in (("main", main), ("other", head)):
        if files is None:
            continue
        stream = [f"commit refs/heads/{branch}\ncommitter Nobody <nobody@example.invalid> 0 +0000\ndata 0\n".encode()]
        for path, (mode, content) in files:
            name = b'"%s"' % path.encode("utf-8", "surrogateescape").replace(b"\n", b"\\n")
            if mode == SUBMODULE:
                stream.append(b"M %s %s %s\n" % (mode.encode(), content, name))
            else:
                stream.append(b"M %s inline %s\ndata %d\n%s\n" % (mode.encode(), name, len(content), content))
        git(folder, "fast-import", "--quiet", stdin=b"".join(stream))
        git(folder, "symbolic-ref", "HEAD", f"refs/heads/{branch}")
    return folder


def made_up_files(name: str) -> dict[str, tuple[str, bytes]]:
    """The files of a made-up repository before a test changes them, each with its mode."""
    extra = "extra: only bayan-core has this\n" if name == "bayan-core" else ""
    files = {
        "common.txt": (REGULAR, b"first\nsecond\nthird\n"),
        ".github/tool/run.sh": (EXECUTABLE, b"#!/bin/sh\n"),
        ".github/tool/data/numbers.txt": (REGULAR, b"1\n2\n"),
        ".github/named.yml": (REGULAR, f"# This copy names its repository.\nname: {name}\nrule: the same\nend\n{extra}".encode()),
        "README.md": (REGULAR, f"This is {name}.\n".encode()),
        f"src/{name}.txt": (REGULAR, b"No other repository has this file.\n"),
    }
    if name in ("bayan-core", "bayan-server"):
        files["shared/code/one.rs"] = (REGULAR, b"fn one() {}\n")
        files["shared/code/two.rs"] = (REGULAR, b"fn two() {}\n")
    if name == "bayan-web":
        files["nginx/security-headers.conf"] = (REGULAR, NGINX)
    if name == "bayan-server":
        files["http/headers.rs"] = (REGULAR, RUST)
    return files


class SharedFilesCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.list = LIST
        self.files = {name: made_up_files(name) for name in NAMES}
        self.heads: dict[str, dict[str, tuple[str, bytes]]] = {}
        self.path = os.environ.get("PATH", "")

    def put(self, path: str, content: bytes, *repositories: str, mode: str = REGULAR) -> None:
        for name in repositories:
            self.files[name][path] = (mode, content)

    def replace(self, path: str, old: bytes, new: bytes, *repositories: str) -> None:
        for name in repositories:
            mode, content = self.files[name][path]
            self.assertEqual(content.count(old), 1, f"{old!r} must be in {name}'s {path} once")
            self.files[name][path] = (mode, content.replace(old, new))

    def remove(self, path: str, *repositories: str) -> None:
        for name in repositories:
            del self.files[name][path]

    def run_script(self, *, from_github: bool = False) -> tuple[int, str]:
        """Runs the script on the made-up repositories, as five clones in a folder or in the place of the addresses on GitHub. Returns its exit status and what it printed."""
        clones = Path(tempfile.mkdtemp(dir=self.folder))
        for name, files in self.files.items():
            head = self.heads.get(name)
            target = repository(tuple(files.items()), None if head is None else tuple(head.items()))
            (clones / (f"{name}.git" if from_github else name)).symlink_to(target)
        made_up_list = self.folder / "list.toml"
        made_up_list.write_text(self.list, encoding="utf-8")
        environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        environment |= GIT_ENVIRONMENT | {"PATH": self.path, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{clones}/.insteadOf", "GIT_CONFIG_VALUE_0": "https://github.com/BayanDocs/"}
        output = io.StringIO()
        with mock.patch.dict(os.environ, environment, clear=True), mock.patch.multiple(shared_files, LIST=made_up_list, PAUSE=0):
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                status = shared_files.main([] if from_github else ["--clones", str(clones)])
        return status, output.getvalue()

    def assert_same(self, *, from_github: bool = False) -> None:
        status, output = self.run_script(from_github=from_github)
        self.assertEqual((status, [line for line in output.splitlines() if line.startswith("- ")]), (0, []), output)
        self.assertEqual(output.splitlines()[-1], "Everything fits scripts/shared-files.toml, the list of the shared files.")

    def assert_problems(self, *expected: str) -> None:
        """The script must fail with exactly these problems."""
        status, output = self.run_script()
        self.assertEqual((status, [line.removeprefix("- ") for line in output.splitlines() if line.startswith("- ")]), (1, list(expected)), output)
        self.assertRegex(output.splitlines()[-1], rf"^Problems: {len(expected)}\. .*developer/docs\.md explains")

    def assert_cannot_compare(self, message: str, *, from_github: bool = False) -> None:
        status, output = self.run_script(from_github=from_github)
        self.assertEqual(status, 2, output)
        self.assertIn(message, output)


class CopyTests(SharedFilesCase):
    def test_passes_when_every_copy_is_the_same(self) -> None:
        self.assert_same()

    def test_fails_when_a_copy_differs(self) -> None:
        self.replace("common.txt", b"second", b"changed", "bayan-desktop")
        self.assert_problems("common.txt: the copies differ: one version in docs, bayan-core, bayan-server and bayan-web; another in bayan-desktop, from line 2")

    def test_names_every_version_when_there_are_several(self) -> None:
        self.replace("common.txt", b"third\n", b"", "docs")
        self.replace("common.txt", b"first", b"changed", "bayan-core", "bayan-web")
        self.assert_problems("common.txt: the copies differ: one version in bayan-core and bayan-web; another in bayan-desktop and bayan-server, from line 1; another in docs, from line 1")

    def test_fails_when_a_copy_is_empty(self) -> None:
        self.put("common.txt", b"", "docs")
        self.assert_problems("common.txt: the copies differ: one version in bayan-core, bayan-desktop, bayan-server and bayan-web; another in docs, from line 1")

    def test_fails_when_two_repositories_that_share_a_file_differ(self) -> None:
        self.replace("shared/code/two.rs", b"{}", b"{ }", "bayan-server")
        self.assert_problems("shared/code/two.rs: the copies differ: one version in bayan-core; another in bayan-server, from line 1")

    def test_never_prints_what_a_file_holds(self) -> None:
        self.replace("common.txt", b"second", b"marker-in-the-content", "bayan-desktop")
        self.assertNotIn("marker-in-the-content", self.run_script()[1])

    def test_fails_when_a_copy_is_missing(self) -> None:
        self.remove("common.txt", "bayan-core", "bayan-web")
        self.assert_problems("common.txt: missing from bayan-core and bayan-web")

    def test_fails_when_every_copy_is_missing(self) -> None:
        self.remove("common.txt", *NAMES)
        self.remove("shared/code/one.rs", "bayan-core", "bayan-server")
        self.remove("shared/code/two.rs", "bayan-core", "bayan-server")
        self.assert_problems("common.txt: missing from docs, bayan-core, bayan-desktop, bayan-server and bayan-web", "shared/code/: missing from bayan-core and bayan-server")

    def test_fails_when_a_shared_folder_has_a_file_more_or_less_in_one_repository(self) -> None:
        self.put(".github/tool/new.py", b"pass\n", "docs")
        self.remove(".github/tool/data/numbers.txt", "bayan-server")
        self.assert_problems(".github/tool/data/numbers.txt: missing from bayan-server", ".github/tool/new.py: missing from bayan-core, bayan-desktop, bayan-server and bayan-web")

    def test_fails_when_a_repository_that_the_list_does_not_name_has_a_copy(self) -> None:
        self.put("shared/code/one.rs", b"fn one() {}\n", "bayan-web")
        self.assert_problems("shared/code/one.rs: the list does not name it for bayan-web, which has it")

    def test_fails_when_a_copy_has_another_file_mode(self) -> None:
        self.put("common.txt", b"first\nsecond\nthird\n", "bayan-server", mode=EXECUTABLE)
        self.assert_problems("common.txt: the file modes differ: 100644 in docs, bayan-core, bayan-desktop and bayan-web; 100755 in bayan-server")

    def test_fails_when_a_copy_is_a_symbolic_link(self) -> None:
        self.put("common.txt", b"README.md", "bayan-web", mode=SYMBOLIC_LINK)
        self.assert_problems("common.txt: a symbolic link in bayan-web, but shared files must be regular files")

    def test_fails_when_every_copy_is_the_same_symbolic_link(self) -> None:
        self.put("common.txt", b"README.md", *NAMES, mode=SYMBOLIC_LINK)
        self.assert_problems("common.txt: a symbolic link in docs, bayan-core, bayan-desktop, bayan-server and bayan-web, but shared files must be regular files")

    def test_fails_when_a_shared_folder_is_a_symbolic_link(self) -> None:
        self.remove("shared/code/one.rs", "bayan-server")
        self.remove("shared/code/two.rs", "bayan-server")
        self.put("shared/code", b"../src", "bayan-server", mode=SYMBOLIC_LINK)
        self.assert_problems("shared/code/one.rs: missing from bayan-server", "shared/code/two.rs: missing from bayan-server")

    def test_fails_when_a_copy_is_a_submodule(self) -> None:
        self.put("common.txt", b"1" * 40, "docs", mode=SUBMODULE)
        self.assert_problems("common.txt: a submodule in docs, but shared files must be regular files")


class PlaceTests(SharedFilesCase):
    def test_a_copy_may_differ_in_a_named_place(self) -> None:
        self.replace(".github/named.yml", b"only bayan-core has this\n", b"another\ntext\n", "bayan-core")
        self.assert_same()

    def test_fails_when_a_copy_differs_outside_its_places(self) -> None:
        # The line numbers are those of each repository's own copy, places included.
        self.replace(".github/named.yml", b"# This copy", b"# A line more.\n# This copy", "bayan-core")
        self.replace(".github/named.yml", b"rule: the same", b"rule: another", "bayan-web")
        self.assert_problems(
            ".github/named.yml: the copies differ: one version in docs, bayan-desktop and bayan-server; another in bayan-core, from line 1; another in bayan-web, from line 3",
        )

    def test_fails_when_a_copy_lacks_a_place(self) -> None:
        self.replace(".github/named.yml", b"extra: only bayan-core has this\n", b"", "bayan-core")
        self.assert_problems('.github/named.yml: the copy of bayan-core has the place "the last part" 0 times, not 1: the copy or the list is out of date')

    def test_a_place_can_name_the_repository_itself(self) -> None:
        self.replace(".github/named.yml", b"name: bayan-web", b"name: bayan-core", "bayan-web")
        self.assert_problems(
            '.github/named.yml: the copy of bayan-web has the place "the repository\'s name" 0 times, not 1: the copy or the list is out of date',
            ".github/named.yml: the copies differ: one version in docs, bayan-core, bayan-desktop and bayan-server; another in bayan-web, from line 2",
        )

    def test_fails_when_a_copy_has_a_place_less_or_more_often_than_the_list_says(self) -> None:
        # The others need the whole address where docs links to its own files. A link that lacks the address looks the same as docs' own, so only the number tells.
        others = NAMES[1:]
        self.put("links.txt", b"See (one) and (two).\n", "docs")
        self.put("links.txt", b"See (https://docs/one) and (https://docs/two).\n", *others)
        self.list += '\n[[same]]\npaths = ["links.txt"]\nrepositories = "all"\nreason = "a"\n[[same.except]]\nplace = "the address"\nreason = "b"\ntimes = 2\nrepositories = ["bayan-core", "bayan-desktop", "bayan-server", "bayan-web"]\npattern = "\\\\((https://docs/)"\n'
        self.assert_same()
        self.replace("links.txt", b"https://docs/two", b"two", "bayan-web")
        self.assert_problems('links.txt: the copy of bayan-web has the place "the address" 1 time, not 2: the copy or the list is out of date')
        self.replace("links.txt", b"(two)", b"(https://docs/two)", "bayan-web")
        self.list = self.list.replace("times = 2\n", "")
        self.assert_problems(*(f'links.txt: the copy of {name} has the place "the address" 2 times, not 1: the copy or the list is out of date' for name in others))

    def test_fails_when_no_copy_needs_a_place(self) -> None:
        self.list = self.list.replace('[[same.except]]\nplace = "the last part"', '[[same.except]]\nplace = "the rule"\nreason = "a"\npattern = "^rule: (.*)$"\n\n[[same.except]]\nplace = "the last part"')
        self.assert_problems('.github/named.yml: the list lets the copies differ in the place "the rule", but they are the same there: take it off the list')
        self.replace(".github/named.yml", b"rule: the same", b"rule: another", "bayan-web")
        self.assert_same()
        # Whether a place is needed shows only when every copy is there.
        self.remove(".github/named.yml", "bayan-web")
        self.assert_problems(".github/named.yml: missing from bayan-web")

    def test_fails_when_every_copy_is_the_same_although_the_list_names_a_place(self) -> None:
        self.put("new.txt", b"one\ntwo\n", *NAMES)
        self.list += '\n[[same]]\npaths = ["new.txt"]\nrepositories = "all"\nreason = "a"\n[[same.except]]\nplace = "the second line"\nreason = "b"\npattern = "^(two)$"\n'
        self.assert_problems('new.txt: the list lets the copies differ in the place "the second line", but they are the same there: take it off the list')

    def test_places_may_overlap(self) -> None:
        # The place added here begins at the second letter of the name, which is a place of its own.
        self.list = self.list.replace('[[same.except]]\nplace = "the last part"', '[[same.except]]\nplace = "the rule"\nreason = "a"\npattern = "^name: .(.*\\nrule: .*)$"\n\n[[same.except]]\nplace = "the last part"')
        self.replace(".github/named.yml", b"rule: the same", b"rule: another", "bayan-web")
        self.assert_same()
        self.replace(".github/named.yml", b"end\n", b"enD\n", "bayan-desktop")
        self.assert_problems(".github/named.yml: the copies differ: one version in docs, bayan-core, bayan-server and bayan-web; another in bayan-desktop, from line 4")

    def test_fails_when_another_repository_has_the_place_too(self) -> None:
        self.replace(".github/named.yml", b"end\n", b"end\nextra: not allowed here\n", "bayan-desktop")
        self.assert_problems(".github/named.yml: the copies differ: one version in docs, bayan-core, bayan-server and bayan-web; another in bayan-desktop, from line 5")

    def test_fails_when_the_places_leave_nothing_to_compare(self) -> None:
        self.list = self.list.replace("^name: ({repository})$", r"\A((?s:.*))\Z")
        self.assert_problems(*(f".github/named.yml: its places leave nothing to compare in the copy of {name}" for name in NAMES))

    def test_compares_every_byte_outside_the_places(self) -> None:
        # The first byte of a copy, the first one after a place that ends with its line, and the last one.
        self.list = self.list.replace("^name: ({repository})$", r"^(name: {repository}\n)")
        for old, new, line in ((b"# This", b"% This", 1), (b"rule", b"Rule", 3), (b"end\n", b"end", 4)):
            with self.subTest(new=new):
                self.replace(".github/named.yml", old, new, "bayan-web")
                self.assert_problems(f".github/named.yml: the copies differ: one version in docs, bayan-core, bayan-desktop and bayan-server; another in bayan-web, from line {line}")
                self.files["bayan-web"] = made_up_files("bayan-web")

    def test_a_place_may_hold_only_characters_that_show(self) -> None:
        self.replace(".github/named.yml", b"only bayan-core has this\n", "§ 1 · é\n\nand more\n".encode(), "bayan-core")
        self.assert_same()
        for hidden in (b"\r", b"\t", b"\x1b", "\u0085".encode(), "\u00a0".encode(), "\u200b".encode(), "\u2028".encode(), b"\xff"):
            with self.subTest(hidden=hidden):
                self.files["bayan-core"] = made_up_files("bayan-core")
                self.replace(".github/named.yml", b"has this\n", b"has\n" + hidden + b"this\n" + hidden + b"\n", "bayan-core")
                self.assert_problems('.github/named.yml: line 6 of the copy of bayan-core, in the place "the last part", is not UTF-8 or has a character that does not show')
        # Wherever a copy has the place.
        self.list = self.list.replace("^end\\n(extra: (?s:.*))\\Z'''", "^(extra: .*\\n)'''\ntimes = 2")
        self.files["bayan-core"] = made_up_files("bayan-core")
        self.replace(".github/named.yml", b"has this\n", b"has this\nextra: \x7f\n", "bayan-core")
        self.assert_problems('.github/named.yml: line 6 of the copy of bayan-core, in the place "the last part", is not UTF-8 or has a character that does not show')

    def test_compares_bytes_that_are_not_text(self) -> None:
        for name in NAMES:
            self.replace(".github/named.yml", b"rule: the same", b"rule: \xff\x00\xfe", name)
        self.assert_same()
        self.replace(".github/named.yml", b"\xff\x00\xfe", b"\xff\x00\xfd", "bayan-core")
        self.assert_problems(".github/named.yml: the copies differ: one version in docs, bayan-desktop, bayan-server and bayan-web; another in bayan-core, from line 3")


class UnlistedFileTests(SharedFilesCase):
    def test_fails_when_two_repositories_have_a_file_in_github_that_is_not_on_the_list(self) -> None:
        self.put(".github/workflows/new.yml", b"name: New\n", "docs", "bayan-web")
        self.assert_problems(".github/workflows/new.yml: the list does not name it for docs and bayan-web, which have it")

    def test_fails_when_two_repositories_have_a_file_in_the_root_folder_that_is_not_on_the_list(self) -> None:
        self.put("new.toml", b"a = 1\n", "bayan-core", "bayan-server")
        self.assert_problems("new.toml: the list does not name it for bayan-core and bayan-server, which have it")

    def test_takes_names_that_differ_only_in_letter_case_for_the_same_file(self) -> None:
        self.put(".github/funding.yml", b"custom: a\n", "docs")
        self.put(".github/FUNDING.yml", b"custom: b\n", "bayan-web")
        self.put(".github/ISSUE_TEMPLATE/idea.yml", b"name: a\n", "bayan-core")
        self.put(".github/issue_template/idea.yml", b"name: b\n", "bayan-server")
        self.assert_problems(
            ".github/funding.yml: the list does not name it for docs, which has it",
            ".github/ISSUE_TEMPLATE/idea.yml: the list does not name it for bayan-core, which has it",
            ".github/issue_template/idea.yml: the list does not name it for bayan-server, which has it",
            ".github/FUNDING.yml: the list does not name it for bayan-web, which has it",
        )

    def test_takes_a_file_in_github_for_the_one_of_this_name_in_the_root_folder(self) -> None:
        self.put(".github/Common.txt", b"another\n", "bayan-web")
        self.put("named.yml", b"another\n", "docs")
        self.assert_problems("named.yml: the list does not name it for docs, which has it", ".github/Common.txt: the list does not name it for bayan-web, which has it")

    def test_a_file_in_a_folder_of_github_is_another_one_than_in_the_folder_of_this_name(self) -> None:
        self.put(".github/scripts/run.sh", b"one\n", "docs")
        self.put("scripts/run.sh", b"another\n", "bayan-web")
        self.assert_same()

    def test_a_file_that_only_one_repository_has_needs_no_entry(self) -> None:
        self.put(".github/workflows/new.yml", b"name: New\n", "docs")
        self.put("new.toml", b"a = 1\n", "bayan-core")
        self.assert_same()

    def test_a_file_elsewhere_needs_no_entry(self) -> None:
        self.put("src/main.rs", b"fn main() {}\n", "bayan-core", "bayan-server")
        self.assert_same()

    def test_a_file_can_be_the_same_in_some_repositories_and_the_others_own(self) -> None:
        self.put("LICENSE", b"GPL\n", "bayan-core", "bayan-web")
        self.put("LICENSE", b"CC BY\n", "docs")
        self.list = self.list.replace('paths = ["README.md"]', 'paths = ["README.md", "LICENSE"]')
        self.list += '[[same]]\npaths = ["LICENSE"]\nrepositories = ["bayan-core", "bayan-web"]\nreason = "They share a license."\n'
        self.assert_same()
        self.put("LICENSE", b"GPL 3\n", "bayan-web")
        self.assert_problems("LICENSE: the copies differ: one version in bayan-core; another in bayan-web, from line 1")

    def test_two_groups_of_repositories_can_each_share_a_version_of_a_file(self) -> None:
        self.put("LICENSE", b"GPL\n", "bayan-core", "bayan-web")
        self.put("LICENSE", b"CC BY\n", "docs", "bayan-server")
        self.list += "".join(f'\n[[same]]\npaths = ["LICENSE"]\nrepositories = {names}\nreason = "They share a license."\n' for names in ('["bayan-core", "bayan-web"]', '["docs", "bayan-server"]'))
        self.assert_same()
        self.put("LICENSE", b"CC BY\n", "bayan-web")
        self.assert_problems("LICENSE: the copies differ: one version in bayan-core; another in bayan-web, from line 1")

    def test_fails_when_an_entry_for_own_versions_is_out_of_date(self) -> None:
        self.remove("README.md", "docs", "bayan-core", "bayan-desktop", "bayan-server")
        self.list = self.list.replace('paths = ["README.md"]', 'paths = ["README.md", "common.txt", "gone.txt"]')
        self.assert_problems(
            "README.md: the list says that repositories have versions of their own, but no copy needs that",
            "common.txt: the list says that repositories have versions of their own, but no copy needs that",
            "gone.txt: the list says that repositories have versions of their own, but no copy needs that",
        )


class HeaderTests(SharedFilesCase):
    WEB, SERVER = "nginx/security-headers.conf", "http/headers.rs"
    # What the script says about a file of bayan-server that it does not read.
    NO_ARRAY = "it does not declare SECURITY_HEADERS exactly once, at the top level of the file, in the form that this script reads"
    NO_CONSTANT = "entry 1 of SECURITY_HEADERS uses POLICY, which this file does not declare exactly once, at its top level, as a string"
    OTHER_FORM = "has something that this script does not read: a block comment, an attribute, macro_rules, a bracket as a character, or a string with a prefix or over several lines"

    def test_fails_when_a_header_has_another_value(self) -> None:
        self.replace(self.WEB, b"no-referrer", b"same-origin", "bayan-web")
        self.assert_problems("security headers: referrer-policy differs between bayan-web and bayan-server")

    def test_fails_when_a_header_of_the_web_app_is_missing_from_the_server(self) -> None:
        self.put(self.WEB, NGINX + b'add_header X-Content-Type-Options "nosniff" always;\n', "bayan-web")
        self.assert_problems("security headers: x-content-type-options is only in bayan-web")

    def test_fails_when_the_server_has_a_header_more(self) -> None:
        self.replace(self.SERVER, b"; 2] = [\n", b'; 3] = [\n    ("x-frame-options", "DENY"),\n', "bayan-server")
        self.assert_problems("security headers: x-frame-options is only in bayan-server")

    def test_fails_when_a_copy_of_the_headers_is_missing_or_no_regular_file(self) -> None:
        self.remove(self.WEB, "bayan-web")
        self.put(self.SERVER, b"other.rs", "bayan-server", mode=SYMBOLIC_LINK)
        self.assert_problems("security headers: nginx/security-headers.conf is not a regular file in bayan-web", "security headers: http/headers.rs is not a regular file in bayan-server")

    def test_fails_when_it_cannot_read_a_copy_of_the_headers(self) -> None:
        self.put(self.WEB, NGINX + b"include more-headers.conf;\n", "bayan-web")
        self.put(self.SERVER, b"// The headers have moved.\n", "bayan-server")
        self.assert_problems(
            "security headers: cannot read nginx/security-headers.conf of bayan-web: line 5 is neither a comment nor add_header <name> \"<value>\" always;",
            f"security headers: cannot read http/headers.rs of bayan-server: {self.NO_ARRAY}",
        )

    def test_refuses_every_line_of_the_web_app_that_is_not_one_header(self) -> None:
        self.assertEqual(shared_files.read_nginx_headers(NGINX.decode()), [("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:"), ("Referrer-Policy", "no-referrer")])
        for line in (
            "include more-headers.conf;",
            'add_header X-New "a";',  # not sent with every answer
            "add_header X-New a always;",
            'add_header X-New "$host" always;',  # a variable, whose value nginx puts in
            'add_header X-New "a\\"b" always;',
            'add_header X-New "a" always; add_header X-Newer "b" always;',
            '  add_header X-New "a"\n    always;',
        ):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "^line 5 is neither a comment nor add_header"):
                shared_files.read_nginx_headers(NGINX.decode() + line + "\n")

    def test_refuses_every_entry_of_the_server_that_is_not_a_pair_of_texts(self) -> None:
        self.assertEqual(shared_files.read_rust_headers(RUST.decode()), [("content-security-policy", "default-src 'self'; img-src 'self' blob:"), ("referrer-policy", "no-referrer")])
        for old, new, reason in (
            (b"SECURITY_HEADERS: ", b"OTHER_HEADERS: ", self.NO_ARRAY),
            (b"fn other() {}", RUST[RUST.index(b"pub const SECURITY") :], self.NO_ARRAY),
            (b"SECURITY_HEADERS: [(&str, &str); 2] = [", b"SECURITY_HEADERS: &[(&str, &str)] = &[", self.NO_ARRAY),
            (b", POLICY)", b', concat!("a", "b"))', "entry 1 of SECURITY_HEADERS is not a pair of strings"),
            (b"const POLICY: &str", b"static POLICY: &str", self.NO_CONSTANT),
            (b", POLICY)", b", UNKNOWN)", self.NO_CONSTANT.replace("POLICY", "UNKNOWN")),
            (b'"no-referrer",\n    )', b'"no-\\u{72}eferrer",\n    )', "entry 2 of SECURITY_HEADERS is not a pair of strings"),
            (b"; 2] = [", b"; 3] = [", "SECURITY_HEADERS says that it has 3 entries, but 2 were read"),
        ):
            self.assertEqual(RUST.count(old), 1, old)
            with self.subTest(new=new), self.assertRaises(ValueError) as raised:
                shared_files.read_rust_headers(RUST.replace(old, new).decode())
            self.assertEqual(str(raised.exception), reason)

    def test_the_server_may_use_only_forms_that_the_script_reads(self) -> None:
        for old, line, new in (
            ("fn other", 13, "#[inline]\nfn other"),
            ("fn other", 13, "# [inline]\nfn other"),
            ("fn other", 14, "\n#![allow(unused)]\nfn other"),
            ("fn other", 13, "/* a comment */ fn other"),
            ("fn other", 13, "/* a comment\n   of two lines */\nfn other"),
            ("fn other", 13, "macro_rules! other { () => {} }\nfn other"),
            ('"no-referrer"', 9, 'r"no-referrer"'),
            ('"no-referrer"', 9, 'r#"no-referrer"#'),
            ("fn other", 13, 'const BYTES: &[u8] = br"a";\nfn other'),
            ("fn other", 13, 'const LONG: &str = "a\n    b";\nfn other'),
            ("fn other", 13, 'const LONG: &str = "a\\\n    b";\nfn other'),
            ("fn other", 13, "const QUOTE: char = '\"'; // \"\nfn other"),
            ("fn other", 13, "const QUOTE: char = '\\\"'; // \"\nfn other"),
            *(("fn other", 13, f"const BRACKET: char = '{bracket}';\nfn other") for bracket in "()[]{}"),
        ):
            with self.subTest(new=new):
                with self.assertRaises(ValueError) as raised:
                    shared_files.read_rust_headers(RUST.decode().replace(old, new))
                self.assertEqual(str(raised.exception), f"line {line} {self.OTHER_FORM}")
        self.replace(self.SERVER, b"fn other", b"#[inline]\nfn other", "bayan-server")
        self.assert_problems(f"security headers: cannot read http/headers.rs of bayan-server: line 13 {self.OTHER_FORM}")

    def test_the_server_must_declare_the_array_and_its_constants_once(self) -> None:
        for name, reason in (("SECURITY_HEADERS", self.NO_ARRAY), ("POLICY", self.NO_CONSTANT)):
            for code in (
                f'const {name}: &str = "a";\n',
                f'pub static {name}: &str = "a";\n',
                f"static mut {name}: u8 = 1;\n",
                f"fn another() {{\n    const {name}: u8 = 1;\n}}\n",
                f"const // the name follows\n    {name}: u8 = 1;\n",
                f"fn another<const {name}: u8>() {{}}\n",
                f"fn another() -> u8 {{ const {{ const {name}: u8 = 1; {name} }} }}\n",
            ):
                for whole in (RUST.decode() + code, code + RUST.decode()):
                    with self.subTest(whole=whole):
                        with self.assertRaises(ValueError) as raised:
                            shared_files.read_rust_headers(whole)
                        self.assertEqual(str(raised.exception), reason)

    def test_the_server_must_declare_the_array_and_its_constants_at_the_top_level(self) -> None:
        start, array, _ = RUST.decode().split("\n\n")
        for declaration, reason in ((array, self.NO_ARRAY), (start.splitlines()[1], self.NO_CONSTANT)):
            for before, after in (("another! {", "}"), ("another!(", ");"), ("another![", "];"), ("mod another {", "}"), ("fn another() {", "}")):
                for inside in (declaration, "    " + declaration.replace("\n", "\n    ")):
                    with self.subTest(before=before, inside=inside):
                        with self.assertRaises(ValueError) as raised:
                            shared_files.read_rust_headers(RUST.decode().replace(declaration, f"{before}\n{inside}\n{after}"))
                        self.assertEqual(str(raised.exception), reason)

    def test_comments_and_strings_of_the_server_are_not_read_as_code(self) -> None:
        words = "#[inline] /* macro_rules! { const POLICY static SECURITY_HEADERS"
        code = f"""//! {words} "
// {words} "
const POLICY_OF_OTHERS: &str = "{words} // \\"";
const LETTERS: [char; 2] = ['a', 'b'];
fn another() -> &'static str {{ "{words}" }} // {words} "
"""
        for whole in (RUST.decode() + code, code + RUST.decode()):
            self.assertEqual(shared_files.read_rust_headers(whole), shared_files.read_rust_headers(RUST.decode()))

    def test_fails_when_a_header_is_there_twice(self) -> None:
        self.put(self.WEB, NGINX + b'add_header referrer-policy "no-referrer" always;\n', "bayan-web")
        self.replace(self.SERVER, b"; 2] = [\n", b'; 3] = [\n    ("referrer-policy", "no-referrer"),\n', "bayan-server")
        self.assert_problems(
            "security headers: cannot read nginx/security-headers.conf of bayan-web: it has the header referrer-policy twice",
            "security headers: cannot read http/headers.rs of bayan-server: it has the header referrer-policy twice",
        )

    def test_fails_when_there_are_no_headers(self) -> None:
        self.put(self.WEB, b"# Nothing here.\n", "bayan-web")
        self.put(self.SERVER, b"pub const SECURITY_HEADERS: [(&str, &str); 0] = [\n];\n", "bayan-server")
        self.assert_problems("security headers: cannot read nginx/security-headers.conf of bayan-web: it has no headers", "security headers: cannot read http/headers.rs of bayan-server: it has no headers")

    def test_fails_when_a_copy_of_the_headers_is_not_utf_8(self) -> None:
        self.put(self.WEB, NGINX + b"# \xff\n", "bayan-web")
        self.assert_problems("security headers: cannot read nginx/security-headers.conf of bayan-web: it is not UTF-8")


class ListTests(SharedFilesCase):
    """A list that is wrong in any way stops the script before it reads a repository."""

    def test_refuses_a_wrong_list(self) -> None:
        own, all_five, two = 'paths = ["README.md"]', 'repositories = "all"\nreason = "Every repository uses them."', 'reason = "Two repositories use the same code."'
        for old, new, message in (
            ("[[own]]", "[[own]", "the list cannot be read: "),
            ("[[own]]", "[own]", "own in the list must be a list"),
            ("[headers]", "[header]", "the list lacks headers"),
            ("[headers]", '[others]\na = "b"\n[headers]', "the list has a field that it should not have: others"),
            (own, 'path = ["README.md"]', "entry 1 of own lacks paths"),
            (own, own + '\nrepositories = "all"', "entry 1 of own has a field that it should not have: repositories"),
            (own, 'paths = "README.md"', "paths in entry 1 of own must be a list"),
            (own, "paths = []", "paths in entry 1 of own must not be empty"),
            (own, 'paths = ["README.md", ""]', "paths in entry 1 of own must hold only texts that are not empty"),
            (own, 'paths = ["README.md", 1]', "paths in entry 1 of own must hold only texts that are not empty"),
            (own, 'paths = ["README.md", "README.md"]', "paths in entry 1 of own names README.md twice"),
            (own, own + '\nreason = "a"\n[[own]]\n' + own, "own names README.md twice"),
            ('reason = "Each repository describes itself."', 'reason = " "', "reason in entry 1 of own must not be empty"),
            ('reason = "Each repository describes itself."', "", "entry 1 of own lacks reason"),
            ('reason = "Each repository describes itself."', "reason = 1", "reason in entry 1 of own must be a text"),
            (all_five, 'repositories = "every"\nreason = "a"', "repositories in entry 1 of same must be \"all\" or a list"),
            (all_five, 'repositories = ["docs", "bayan-mobile"]\nreason = "a"', "repositories in entry 1 of same names bayan-mobile, which is not one of docs, bayan-core, bayan-desktop, bayan-server and bayan-web"),
            (all_five, 'repositories = ["docs"]\nreason = "a"', "entry 1 of same names only one repository, so there is nothing to compare"),
            (two, "", "entry 3 of same lacks reason"),
            (two, 'reason = ""', "reason in entry 3 of same must not be empty"),
            (two, two + "\nexcepts = []", "entry 3 of same has a field that it should not have: excepts"),
            (two, two + "\nexcept = []", "except in entry 3 of same must not be empty"),
            (two, two + "\nexcept = [1]", "place 1 of entry 3 of same must be a table"),
            ('".github/tool/"]', '"common.txt"]', "paths in entry 1 of same names common.txt twice"),
            ('".github/tool/"]', '".github/tool/", ".github/tool/run.sh"]', "the list names .github/tool/run.sh twice for docs"),
            ('".github/tool/"]', '".github/tool/", ".github/named.yml"]', "the list names .github/named.yml twice for docs"),
            ('".github/tool/"]', '".github/"]', "the list names .github/named.yml twice for docs"),
            ('place = "the last part"', "", "place 2 of entry 2 of same lacks place"),
            ('reason = "Only bayan-core needs it."', 'reason = ""', "reason in place 2 of entry 2 of same must not be empty"),
            ('repositories = ["bayan-core"]', 'repositories = []', "repositories in place 2 of entry 2 of same must not be empty"),
            ('repositories = ["bayan-core"]', 'repository = "bayan-core"', "place 2 of entry 2 of same has a field that it should not have: repository"),
            ('repositories = ["bayan-core"]', "times = 0", "times in place 2 of entry 2 of same must be a whole number above 0"),
            ('repositories = ["bayan-core"]', 'times = "2"', "times in place 2 of entry 2 of same must be a whole number above 0"),
            ('repositories = ["bayan-core"]', "times = true", "times in place 2 of entry 2 of same must be a whole number above 0"),
            ("^name: ({repository})$", "^name: ({repository}$", "the pattern of place 1 of entry 2 of same is not a regular expression"),
            ("^name: ({repository})$", "^name: {repository}$", "the pattern of place 1 of entry 2 of same has no group for the place"),
            ("[headers]", "[[headers]]", "headers must be a table"),
            ('bayan-server = "http/headers.rs"', "", "headers lacks bayan-server"),
            ('bayan-server = "http/headers.rs"', 'bayan-server = ""', "bayan-server in headers must not be empty"),
        ):
            with self.subTest(new=new):
                self.assertEqual(LIST.count(old), 1, old)
                self.list = LIST.replace(old, new)
                self.assert_cannot_compare(f"scripts/shared-files.toml: {message}")

    def test_refuses_a_place_for_a_repository_that_the_entry_does_not_name(self) -> None:
        self.list += "\n[[same]]\n" + 'paths = ["src/"]\nrepositories = ["docs", "bayan-web"]\nreason = "a"\n[[same.except]]\nplace = "a"\nreason = "b"\nrepositories = ["bayan-core"]\npattern = "(a)"\n'
        self.assert_cannot_compare("repositories in place 1 of entry 4 of same names bayan-core, which is not one of docs and bayan-web")

    def test_refuses_a_missing_list(self) -> None:
        with mock.patch.object(shared_files, "LIST", self.folder / "missing.toml"), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(shared_files.main([]), 2)
        self.assertIn("missing.toml", output.getvalue())


class ReadingTests(SharedFilesCase):
    def test_reads_the_main_branches_from_github(self) -> None:
        # In one repository HEAD, the default branch, is not main, and holds something else.
        self.heads["bayan-web"] = {**self.files["bayan-web"], "common.txt": (REGULAR, b"not on main\n")}
        status, output = self.run_script(from_github=True)
        self.assertEqual(status, 0, output)
        self.assertEqual(self.run_script()[0], 1, "with --clones the script must read what each clone has checked out")

    def test_names_the_commits_that_it_compared(self) -> None:
        output = self.run_script()[1]
        for name in NAMES:
            commit = subprocess.run([GIT, f"--git-dir={repository(tuple(self.files[name].items()))}", "rev-parse", "main"], capture_output=True, check=True, text=True).stdout.strip()
            self.assertRegex(output, rf"(?m)^{name} +{commit}$")

    def test_fails_when_a_repository_cannot_be_read(self) -> None:
        for from_github in (False, True):
            with self.subTest(from_github=from_github):
                status, output = self.run_script(from_github=from_github)
                self.assertEqual(status, 0, output)
                files = self.files.pop("bayan-web")
                status, output = self.run_script(from_github=from_github)
                self.files["bayan-web"] = files
                self.assertEqual(status, 2, output)
                self.assertIn("cannot read bayan-web", output)

    def test_fails_when_a_repository_is_empty(self) -> None:
        self.files["bayan-web"] = {}
        self.assert_cannot_compare("cannot read bayan-web: git listed no files")

    def stand_in(self, command: str, action: str) -> None:
        """Puts another program in Git's place: it runs the action, a line of shell script, when it is called for the command, and Git for every other."""
        folder = Path(tempfile.mkdtemp(dir=self.folder))
        (folder / "git").write_text(f'#!/bin/sh\nif [ "$2" = {command} ]; then\n  {action}\nfi\nexec "{GIT}" "$@"\n', encoding="utf-8")
        (folder / "git").chmod(0o755)
        self.path = os.pathsep.join([str(folder), os.environ.get("PATH", "")])

    def test_a_git_that_fails_never_counts_as_a_match(self) -> None:
        # Every copy is the same here, so a script that passed over a failure would say so and exit with 0.
        for command in ("init", "fetch", "rev-parse", "ls-tree", "cat-file"):
            for way, action, message in (
                ("fails", "exit 128", f"git {command} failed with status 128: no message"),
                ("is killed", "kill -KILL $$", f"git {command} failed with status -9: no message"),
                ("prints nothing", "exit 0", "Could not compare the shared files"),
                ("hangs", "exec sleep 60", r"git [a-z][a-z-]+ did not end within 0\.3 seconds"),  # on a slow computer, another command can reach this limit first
            ):
                with self.subTest(command=command, way=way):
                    self.stand_in(command, action)
                    with mock.patch.object(shared_files, "TIMEOUT", 0.3 if way == "hangs" else 60):
                        status, output = self.run_script()
                    self.assertEqual(status, 2, output)
                    self.assertRegex(output, message)

    def test_fails_when_git_cannot_be_started(self) -> None:
        self.path = str(self.folder)
        self.assert_cannot_compare("git cannot be started")

    def test_fails_when_git_does_not_name_the_commit(self) -> None:
        self.stand_in("rev-parse", "echo refs/compared/docs; exit 0")
        self.assert_cannot_compare("cannot read docs: git did not name the commit")

    def test_fails_when_git_leaves_a_program_behind_that_holds_its_output_open(self) -> None:
        self.stand_in("ls-tree", "sleep 5 & exit 0")
        with mock.patch.object(shared_files, "TIMEOUT", 0.3):
            self.assertEqual(self.run_script()[0], 2)

    def test_fails_when_git_gives_other_content_than_the_commit_holds(self) -> None:
        self.stand_in("cat-file", "echo other; exit 0")
        self.assert_cannot_compare("of docs: git gave other content than the commit holds")

    def test_fails_when_git_lists_the_files_in_another_form(self) -> None:
        for listing in ("100644 blob 1234\\tcommon.txt\\0", "100644 tree 1234567890123456789012345678901234567890\\tcommon.txt\\0", "100644 blob 1234567890123456789012345678901234567890\\tcommon.txt"):
            with self.subTest(listing=listing):
                self.stand_in("ls-tree", f"printf '{listing}'; exit 0")
                self.assert_cannot_compare("cannot read docs: git listed its files in a form that this script does not know")

    def test_fails_when_git_lists_a_path_twice(self) -> None:
        entry = "100644 blob 1234567890123456789012345678901234567890\\tcommon.txt\\000"
        self.stand_in("ls-tree", f"printf '{entry}{entry}'; exit 0")
        self.assert_cannot_compare("cannot read docs: git listed a path twice")

    def test_compares_files_whose_names_are_not_utf_8(self) -> None:
        path = "shared/code/caf\udce9.rs"  # Python's way to write the byte E9, an é in Latin-1, which is not valid UTF-8 here
        self.put(path, b"fn three() {}\n", "bayan-core", "bayan-server")
        self.assert_same()
        self.put(path, b"fn four() {}\n", "bayan-server")
        self.assert_problems("shared/code/caf\\udce9.rs: the copies differ: one version in bayan-core; another in bayan-server, from line 1")

    def test_tries_again_when_a_download_fails(self) -> None:
        calls = self.folder / "calls"
        self.stand_in("fetch", f'echo >> "{calls}"; if [ "$(wc -l < "{calls}")" -lt 3 ]; then exit 128; fi')
        self.assert_same(from_github=True)
        self.assertEqual(len(calls.read_bytes()), 2 + len(NAMES), "two downloads failed, and each repository needs one that does not")

    def test_gives_up_when_a_download_fails_three_times(self) -> None:
        calls = self.folder / "calls"
        self.stand_in("fetch", f'echo >> "{calls}"; printf "fatal: a reason\\nand \\377 more\\n" >&2; exit 128')
        with mock.patch.object(shared_files, "time") as time:
            self.assert_cannot_compare("cannot read docs: git fetch failed with status 128: fatal: a reason and \\ufffd more\n", from_github=True)
        self.assertEqual((len(calls.read_bytes()), time.sleep.call_count), (3, 2))

    def test_tries_a_clone_only_once(self) -> None:
        calls = self.folder / "calls"
        self.stand_in("fetch", f'echo >> "{calls}"; exit 128')
        with mock.patch.object(shared_files, "time") as time:
            self.assert_cannot_compare("cannot read docs: git fetch failed with status 128: no message")
        self.assertEqual((len(calls.read_bytes()), time.sleep.call_count), (1, 0))

    def test_git_never_waits_for_a_password(self) -> None:
        self.stand_in("fetch", '[ "$GIT_TERMINAL_PROMPT" = 0 ] || exit 128')
        self.assert_same()

    def test_runs_from_the_command_line_as_the_workflow_runs_it(self) -> None:
        scripts = self.folder / "scripts"
        scripts.mkdir()
        shutil.copy(ROOT / "scripts" / "shared-files.py", scripts)
        (scripts / "shared-files.toml").write_text(LIST, encoding="utf-8")
        clones = self.folder / "clones"
        clones.mkdir()
        for name in NAMES:
            (clones / name).symlink_to(repository(tuple(self.files[name].items())))
        for changed, expected in ((False, 0), (True, 1)):
            if changed:
                (clones / "docs").unlink()
                (clones / "docs").symlink_to(repository((("common.txt", (REGULAR, b"another\n")),)))
            result = subprocess.run([sys.executable, "-I", "scripts/shared-files.py", "--clones", "clones"], cwd=self.folder, capture_output=True, text=True)
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)


class OutputTests(SharedFilesCase):
    def test_nothing_that_it_prints_can_be_a_command_for_github_actions(self) -> None:
        # GitHub Actions obeys a line that starts with :: and ##[…] anywhere in a line, and file names come from the repositories.
        for name in ("::error::a", "a\n::error::b", "a ##[error]b", "\u001b[31mred"):
            self.put(f".github/{name}", b"a\n", "docs", "bayan-web")
        status, output = self.run_script()
        self.assertEqual(status, 1, output)
        self.assertEqual(output.count("which have it"), 4, output)
        self.assertNotRegex(output, r"(?m)^\s*::")
        self.assertNotIn("##[", output)
        self.assertNotIn("\u001b", output)


class RealListTests(unittest.TestCase):
    """The real list, as far as this repository alone can check it; the nightly run compares the five."""

    CODEOWNERS, CODEQL = ".github/CODEOWNERS", ".github/workflows/codeql.yml"
    # Missing from bayan-web's copy, and allowed to be missing until the comments of .github/CODEOWNERS next change in all five repositories. Remove this test together with its place on the list.
    HALF_SENTENCE = b" and through which sessions would read their settings from the folder it points at"
    # The words of the same line that are docs' own, and what the others have there.
    JOBS_HERE, JOBS_ELSEWHERE = b" (the CodeQL upload, Scorecard and the Pages deployment)", b", the uploads of CodeQL and Scorecard,"

    def setUp(self) -> None:
        self.shared = shared_files.read_list(shared_files.LIST)

    def compare(self, path: str, copies: dict[str, bytes]) -> list[str]:
        [entry] = [entry for entry in self.shared.same if path in entry.paths]
        return shared_files.compare_contents(entry, copies)

    def test_compares_every_repository_that_the_settings_baseline_names(self) -> None:
        # So that nobody forgets this comparison when BayanDocs gets another repository.
        self.assertEqual(sorted(shared_files.REPOSITORIES), sorted(load("github-settings.py").REPOSITORIES))

    def test_fits_the_files_of_this_repository(self) -> None:
        self.assertEqual(shared_files.LIST, ROOT / "scripts" / "shared-files.toml")
        for entry in self.shared.same:
            for path in entry.paths:
                if "docs" not in entry.repositories:
                    self.assertEqual((ROOT / path).exists(), path in self.shared.own, f"{path} is this repository's own file if own names it, and not here if not")
                    continue
                with self.subTest(path=path):
                    self.assertTrue((ROOT / path).is_dir() if path.endswith("/") else (ROOT / path).is_file(), f"{path} is not in this repository")
                    if entry.places:
                        self.assertEqual(shared_files.compare_contents(entry, {"docs": (ROOT / path).read_bytes()}), [])

    def test_code_owners_may_lack_only_the_named_half_sentence(self) -> None:
        docs = (ROOT / self.CODEOWNERS).read_bytes()
        self.assertEqual((docs.count(self.HALF_SENTENCE), docs.count(self.JOBS_HERE)), (1, 1))
        web = docs.replace(self.JOBS_HERE, self.JOBS_ELSEWHERE)

        def compare(changed: bytes) -> list[str]:
            return self.compare(self.CODEOWNERS, {"docs": docs, "bayan-web": changed})

        self.assertEqual(compare(web), [])
        self.assertEqual(compare(web.replace(self.HALF_SENTENCE, b"")), [])
        [line] = [line for line in web.split(b"\n") if self.HALF_SENTENCE in line]
        words = [match.span() for match in re.finditer(rb"\S+", line)]
        self.assertGreater(len(words), 100)
        for start, end in words:
            for changed in (line[:start] + line[end:], line[:end] + b"x" + line[end:]):
                self.assertNotEqual(compare(web.replace(line, changed)), [], f"a change of {line[start:end]!r} went unnoticed")
        self.assertNotEqual(compare(web.replace(line + b"\n", b"")), [])

    def test_own_entries_in_code_owners_must_name_the_same_owner(self) -> None:
        # The last line that matches a path decides who owns it, so an entry with another owner, or with none, could take over a path that all five name.
        docs = (ROOT / self.CODEOWNERS).read_bytes()
        web, vulnerabilities = docs.replace(self.JOBS_HERE, self.JOBS_ELSEWHERE), b"# Where vulnerability reports go: "
        for line, fits in (
            (b"# Why.", True),
            (b"/new/**/*.rs @Gabrielc1925", True),
            (b"/.github/", False),
            (b"/.github/ @somebody-else", False),
            (b"/.github/ @Gabrielc1925 @somebody-else", False),
            (b"/.github/ @somebody-else @Gabrielc1925", False),
            # A path has only characters of ASCII that show, without #.
            (b"/new#/ @Gabrielc1925", False),
            (b"/new\\#/ @Gabrielc1925", False),
            ("/n\u00e9w/ @Gabrielc1925".encode(), False),
        ):
            for changed in (web.replace(vulnerabilities, line + b"\n" + vulnerabilities), web + line + b"\n"):
                with self.subTest(line=line, at_the_end=changed.endswith(line + b"\n")):
                    self.assertEqual(self.compare(self.CODEOWNERS, {"docs": docs, "bayan-web": changed}) == [], fits)

    def code_scanning(self) -> tuple[bytes, bytes, dict[str, list[bytes]]]:
        """This repository's own copy of codeql.yml, the same without the file that only this repository leaves out, and the jobs that the other copies have at the end, in a short form."""
        docs, not_scanned = (ROOT / self.CODEQL).read_bytes(), b"          config: |\n            paths-ignore:\n              - site/mermaid/mermaid.min.js\n"
        self.assertEqual(docs.count(not_scanned), 1)
        rust, cpp = ([b"\n  # What it is for.\n  %s:\n    runs-on: ubuntu-24.04\n\n    # Why.\n    steps: []\n" % job for job in jobs] for jobs in ((b"rust-analysis", b"rust"), (b"ubuntu-packages", b"cpp-analysis", b"cpp")))
        return docs, docs.replace(not_scanned, b""), {"bayan-core": rust, "bayan-desktop": cpp, "bayan-server": rust}

    def test_code_scanning_may_differ_only_where_the_reasons_say(self) -> None:
        docs, shared, own = self.code_scanning()
        languages, jobs = b"language: [actions, python, javascript-typescript]\n", b"".join(own["bayan-core"])
        self.assertEqual(docs.count(languages), 2)
        for name, changed, fits in (
            ("bayan-core", shared + jobs, True),
            ("bayan-core", shared.replace(languages, b"language: [actions]\n") + jobs, True),
            ("bayan-core", shared.replace(languages, b"language: [actions, *]\n") + jobs, False),
            # Still in the last job that all five share.
            ("bayan-core", shared + b"          more: input\n" + jobs, False),
            ("bayan-core", shared + b"\n      - run: another step\n" + jobs, False),
            ("bayan-core", shared + b"\n  # Why.\n      - run: another step\n" + jobs, False),
            ("docs", docs.replace(b"              - site/mermaid/mermaid.min.js\n", b"              - site/mermaid/mermaid.min.js\n              - scripts/\n"), False),
        ):
            with self.subTest(changed=changed[-120:]):
                self.assertEqual(self.compare(self.CODEQL, {"docs": docs, "bayan-core": shared + jobs, name: changed}) == [], fits)

    def test_code_scanning_has_only_the_named_jobs_beside_the_shared_ones(self) -> None:
        docs, shared, own = self.code_scanning()

        def fits(name: str, jobs: list[bytes]) -> bool:
            return self.compare(self.CODEQL, {"docs": docs, name: shared + b"".join(jobs)}) == []

        for name, jobs in own.items():
            self.assertTrue(fits(name, jobs), name)
            self.assertFalse(fits("bayan-web", jobs), "the list names no job of bayan-web's own")
            for index, job in enumerate(jobs):
                with self.subTest(name=name, job=job):
                    self.assertFalse(fits(name, [*jobs[:index], *jobs[index + 1 :]]), "a named job is missing")
                    self.assertFalse(fits(name, [*jobs[:index], job, *jobs[index:]]), "a named job is there twice")
                    self.assertFalse(fits(name, [*jobs[:index], b"\n  another: {runs-on: ubuntu-24.04}" + job, *jobs[index + 1 :]]), "another job stands above a named job's comment")
            for index in range(len(jobs) + 1):
                for another in (b"\n  another:\n    runs-on: ubuntu-24.04\n", b"  another: {runs-on: ubuntu-24.04}\n", b"   another:\n    runs-on: ubuntu-24.04\n", b"another:\n    runs-on: ubuntu-24.04\n"):
                    with self.subTest(name=name, index=index, another=another):
                        self.assertFalse(fits(name, [*jobs[:index], another, *jobs[index:]]))
                        self.assertFalse(fits(name, [*jobs[:index], another, *jobs[index + 1 :]]), "it takes the place of a named job")
        self.assertFalse(fits("bayan-server", own["bayan-desktop"]))
        self.assertFalse(fits("bayan-desktop", own["bayan-server"]))


if __name__ == "__main__":
    unittest.main()
