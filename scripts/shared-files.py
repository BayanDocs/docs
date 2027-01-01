#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 BayanDocs contributors
# SPDX-License-Identifier: MIT-0
#
# Checks that the files which the BayanDocs repositories share are still the same in all of them (findings L10 of the architecture review of 2026-10-27 and M13 of the one of 2026-11-20). The list of these files, with the places where copies may differ and why, is scripts/shared-files.toml.
# It fails when copies differ, when one is missing or one too many, when one is a symbolic link or has another file mode, when bayan-server's copy of the security headers is not bayan-web's set, and when two or more repositories have a file in .github/ or in the root folder that the list does not name.
#
# It only reads and compares: Git fetches the five main branches into a temporary repository without a working folder, and nothing from them is run. Anything that cannot be read ends the script with an error, so that a failed download never counts as a match.
#
# Usage: python3 -I scripts/shared-files.py [--clones FOLDER]
#   --clones FOLDER   compare what the five clones in FOLDER (FOLDER/docs, FOLDER/bayan-core, …) have committed, to see before a push that a change of a shared file fits in all of them.
# Exit status, as diff has it: 0 when everything fits the list, 1 when something does not, 2 when it could not compare.
# Needs Git, Python 3.11 or later and nothing outside its standard library. .github/workflows/shared-files.yml runs it every night, developer/docs.md explains how to change a shared file, and the tests are in scripts/tests/test_shared_files.py.

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPOSITORIES = ("docs", "bayan-core", "bayan-desktop", "bayan-server", "bayan-web")
LIST = Path(__file__).resolve().with_name("shared-files.toml")

# How many seconds each call of git may take, how often a download is tried, and how many seconds lie between two tries.
TIMEOUT = 120
TRIES = 3
PAUSE = 10

REGULAR_FILES = ("100644", "100755")
OTHER_FILES = {"120000": "a symbolic link", "160000": "a submodule"}


class CannotCompare(Exception):
    """The list, a repository or a file cannot be read, so nothing can be said about the copies."""


# The list


@dataclass(frozen=True)
class Place:
    """A part of a shared file that may differ, in the copies of the repositories it names."""

    name: str
    repositories: Sequence[str]
    pattern: str
    times: int  # how often each of these copies has it

    def compiled(self, repository: str) -> re.Pattern[bytes]:
        return re.compile(self.pattern.replace("{repository}", re.escape(repository)).encode(), re.MULTILINE)


@dataclass(frozen=True)
class Entry:
    """Files that some repositories share. A path that ends in a slash is a folder with everything in it."""

    paths: Sequence[str]
    repositories: Sequence[str]
    places: Sequence[Place]


@dataclass(frozen=True)
class SharedFiles:
    same: Sequence[Entry]
    own: Sequence[str]  # paths of files that several repositories have, each with its own content
    headers: dict[str, str]  # the repositories that define the security headers, each with the path of its file


def check_fields(table: Any, where: str, required: Iterable[str], optional: Iterable[str] = ()) -> None:
    if not isinstance(table, dict):
        raise CannotCompare(f"{where} must be a table")
    for name in required:
        if name not in table:
            raise CannotCompare(f"{where} lacks {name}")
    for name in table:
        if name not in (*required, *optional):
            raise CannotCompare(f"{where} has a field that it should not have: {name}")


def read_field(table: dict[str, Any], name: str, where: str, kind: type) -> Any:
    value = table[name]
    if not isinstance(value, kind):
        raise CannotCompare(f"{name} in {where} must be a {'text' if kind is str else 'list'}")
    if not (value.strip() if kind is str else value):
        raise CannotCompare(f"{name} in {where} must not be empty")
    return value


def read_texts(table: dict[str, Any], name: str, where: str) -> list[str]:
    values = read_field(table, name, where, list)
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise CannotCompare(f"{name} in {where} must hold only texts that are not empty")
        if values.count(value) > 1:
            raise CannotCompare(f"{name} in {where} names {value} twice")
    return values


def read_repositories(table: dict[str, Any], where: str, allowed: Sequence[str]) -> Sequence[str]:
    if table["repositories"] == "all":
        return allowed
    if isinstance(table["repositories"], str):
        raise CannotCompare(f'repositories in {where} must be "all" or a list')
    names = read_texts(table, "repositories", where)
    for name in names:
        if name not in allowed:
            raise CannotCompare(f"repositories in {where} names {name}, which is not one of {enumerate_names(allowed)}")
    return [name for name in allowed if name in names]


def read_place(table: Any, where: str, repositories: Sequence[str]) -> Place:
    check_fields(table, where, ("place", "reason", "pattern"), ("repositories", "times"))
    read_field(table, "reason", where, str)
    if "repositories" in table:
        repositories = read_repositories(table, where, repositories)
    times = table.get("times", 1)
    if type(times) is not int or times < 1:
        raise CannotCompare(f"times in {where} must be a whole number above 0")
    place = Place(read_field(table, "place", where, str), repositories, read_field(table, "pattern", where, str), times)
    try:
        groups = place.compiled("docs").groups
    except re.error as error:
        raise CannotCompare(f"the pattern of {where} is not a regular expression: {error}") from error
    if groups == 0:
        raise CannotCompare(f"the pattern of {where} has no group for the place")
    return place


def read_list(path: Path) -> SharedFiles:
    """Reads the list strictly, so that a mistake in it cannot leave a file out of the comparison."""
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CannotCompare(f"the list cannot be read: {error}") from error
    check_fields(table, "the list", ("same", "own", "headers"))

    same = []
    for number, entry in enumerate(read_field(table, "same", "the list", list), 1):
        where = f"entry {number} of same"
        check_fields(entry, where, ("paths", "repositories", "reason"), ("except",))
        read_field(entry, "reason", where, str)
        repositories = read_repositories(entry, where, REPOSITORIES)
        if len(repositories) < 2:
            raise CannotCompare(f"{where} names only one repository, so there is nothing to compare")
        places = read_field(entry, "except", where, list) if "except" in entry else []
        same.append(Entry(read_texts(entry, "paths", where), repositories, [read_place(place, f"place {index} of {where}", repositories) for index, place in enumerate(places, 1)]))
    for repository in REPOSITORIES:
        # In this order a folder stands right before the paths that lie in it.
        paths = sorted(path for entry in same if repository in entry.repositories for path in entry.paths)
        for path, following in zip(paths, paths[1:]):
            if is_named(following, path):
                raise CannotCompare(f"the list names {following} twice for {repository}")

    own: list[str] = []
    for number, entry in enumerate(read_field(table, "own", "the list", list), 1):
        where = f"entry {number} of own"
        check_fields(entry, where, ("paths", "reason"))
        read_field(entry, "reason", where, str)
        own += read_texts(entry, "paths", where)
    for path in own:
        if own.count(path) > 1:
            raise CannotCompare(f"own names {path} twice")

    check_fields(table["headers"], "headers", (*HEADER_READERS, "reason"))
    headers = {name: read_field(table["headers"], name, "headers", str) for name in table["headers"]}
    return SharedFiles(same, own, {name: headers[name] for name in HEADER_READERS})


def is_named(path: str, name: str) -> bool:
    """Whether a path of the list, a file or a folder, names this file."""
    return path == name or (name.endswith("/") and path.startswith(name))


# The repositories


def git(store: Path, *arguments: str) -> bytes:
    """Runs git on the temporary repository and returns what it printed."""
    try:
        result = subprocess.run(
            ["git", f"--git-dir={store}", *arguments],
            capture_output=True,
            timeout=TIMEOUT,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},  # never wait for a password
        )
    except OSError as error:
        raise CannotCompare(f"git cannot be started: {error}") from error
    except subprocess.TimeoutExpired as error:
        raise CannotCompare(f"git {arguments[0]} did not end within {TIMEOUT} seconds") from error
    if result.returncode != 0:
        message = " ".join(result.stderr.decode("utf-8", "replace").split())
        raise CannotCompare(f"git {arguments[0]} failed with status {result.returncode}: {message or 'no message'}")
    return result.stdout


@dataclass(frozen=True)
class File:
    mode: str
    blob: str  # the ID under which Git keeps the content


@dataclass(frozen=True)
class Repository:
    """One repository's files at the commit that is compared."""

    name: str
    store: Path
    commit: str
    files: dict[str, File]

    def read(self, path: str) -> bytes:
        blob = self.files[path].blob
        try:
            content = git(self.store, "cat-file", "blob", blob)
            if hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest() != blob:
                raise CannotCompare("git gave other content than the commit holds")
        except CannotCompare as error:
            raise CannotCompare(f"cannot read {path} of {self.name}: {error}") from error
        return content


def fetch(store: Path, name: str, clones: Path | None) -> Repository:
    """Brings a repository's main branch from GitHub into the temporary repository, or what its clone has checked out."""
    source, branch, tries = (f"https://github.com/BayanDocs/{name}.git", "refs/heads/main", TRIES) if clones is None else (str(clones / name), "HEAD", 1)
    for attempt in range(1, tries + 1):
        try:
            git(store, "fetch", "--quiet", "--depth=1", "--no-tags", "--no-recurse-submodules", "--no-auto-maintenance", source, f"+{branch}:refs/compared/{name}")
            break
        except CannotCompare:
            if attempt == tries:
                raise
            time.sleep(PAUSE)
    commit = git(store, "rev-parse", "--verify", f"refs/compared/{name}^{{commit}}").decode().strip()
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise CannotCompare("git did not name the commit")
    listing = git(store, "ls-tree", "-r", "-z", "--full-tree", commit)
    if not listing:
        raise CannotCompare("git listed no files")
    *lines, rest = listing.split(b"\0")
    entries = [re.fullmatch(rb"(\d{6}) (?:blob|commit) ([0-9a-f]{40})\t(.+)", line, re.DOTALL) for line in lines]
    if rest or None in entries:
        raise CannotCompare("git listed its files in a form that this script does not know")
    files = {entry[3].decode("utf-8", "surrogateescape"): File(entry[1].decode(), entry[2].decode()) for entry in entries}
    if len(files) != len(entries):
        raise CannotCompare("git listed a path twice")
    return Repository(name, store, commit, files)


def fetch_all(store: Path, clones: Path | None) -> dict[str, Repository]:
    git(store, "init", "--quiet", "--bare", "--template=")
    repositories = {}
    for name in REPOSITORIES:
        try:
            repositories[name] = fetch(store, name, clones)
        except CannotCompare as error:
            raise CannotCompare(f"cannot read {name}: {error}") from error
    return repositories


# The comparison


def enumerate_names(names: Sequence[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def group(values: dict[str, Any]) -> list[tuple[Any, list[str]]]:
    """Each value with the names of the repositories that have it, the value that most of them have first."""
    groups: dict[Any, list[str]] = {}
    for name, value in values.items():
        groups.setdefault(value, []).append(name)
    return sorted(groups.items(), key=lambda item: -len(item[1]))


def kept_parts(places: Iterable[Place], name: str, content: bytes) -> list[tuple[int, int]]:
    """The parts of a repository's copy that lie outside its places, each as its start and its end."""
    parts, position = [], 0
    for start, end in sorted(match.span(1) for place in places if name in place.repositories for match in place.compiled(name).finditer(content) if match[1]):
        if start > position:
            parts.append((position, start))
        position = max(position, end)
    return [*parts, (position, len(content))]


def kept_versions(places: Sequence[Place], copies: dict[str, bytes]) -> list[tuple[bytes, list[str]]]:
    """What the copies hold outside their places, with the names of the repositories that have it."""
    return group({name: b"".join(content[start:end] for start, end in kept_parts(places, name, content)) for name, content in copies.items()})


def line_number(content: bytes, parts: Iterable[tuple[int, int]], index: int) -> int:
    """The line of a copy that holds the byte with this index in the copy's kept parts."""
    offset = len(content)
    for start, end in parts:
        if index < end - start:
            offset = start + index
            break
        index -= end - start
    return content.count(b"\n", 0, offset) + 1


def shows(line: bytes) -> bool:
    """Whether a line is UTF-8 and has only characters that show, by str.isprintable()."""
    try:
        return line.decode("utf-8").isprintable()
    except UnicodeDecodeError:
        return False


def compare_contents(entry: Entry, copies: dict[str, bytes]) -> list[str]:
    """What is wrong with the copies of one file: they must be the same outside their places, every place must be there and be needed, and what stands there must be text that shows."""
    problems = []
    for name, content in copies.items():
        for place in entry.places:
            if name not in place.repositories:
                continue
            matches = list(place.compiled(name).finditer(content))
            if len(matches) != place.times:
                problems.append(f'the copy of {name} has the place "{place.name}" {len(matches)} time{"" if len(matches) == 1 else "s"}, not {place.times}: the copy or the list is out of date')
            # The lines of this copy that stand in the place, each with its number.
            lines = [line for match in matches for line in enumerate((match[1] or b"").split(b"\n"), content.count(b"\n", 0, match.start(1)) + 1)]
            if hidden := [number for number, line in lines if not shows(line)]:
                problems.append(f'line {hidden[0]} of the copy of {name}, in the place "{place.name}", is not UTF-8 or has a character that does not show')
    versions = kept_versions(entry.places, copies)
    if entry.places:
        problems += [f"its places leave nothing to compare in the copy of {name}" for kept, names in versions if not kept.strip() for name in names]
    if len(versions) > 1:
        first, names = versions[0]
        texts = [f"one version in {enumerate_names(names)}"]
        for other, names in versions[1:]:
            index = next((index for index, (one, another) in enumerate(zip(first, other)) if one != another), min(len(first), len(other)))
            line = line_number(copies[names[0]], kept_parts(entry.places, names[0], copies[names[0]]), index)
            texts.append(f"another in {enumerate_names(names)}, from line {line}")
        problems.append(f"the copies differ: {'; '.join(texts)}")
    if not problems and len(copies) == len(entry.repositories):
        for place in entry.places:
            if len(kept_versions([other for other in entry.places if other is not place], copies)) == 1:
                problems.append(f'the list lets the copies differ in the place "{place.name}", but they are the same there: take it off the list')
    return problems


def compare_copies(entry: Entry, path: str, repositories: dict[str, Repository]) -> list[str]:
    """What is wrong with the copies of one shared file."""
    files = {name: repositories[name].files.get(path) for name in entry.repositories}
    problems = []
    if missing := [name for name, file in files.items() if file is None]:
        problems.append(f"missing from {enumerate_names(missing)}")
    irregular = {name: OTHER_FILES.get(file.mode, f"an entry of mode {file.mode}") for name, file in files.items() if file and file.mode not in REGULAR_FILES}
    problems += [f"{kind} in {enumerate_names(names)}, but shared files must be regular files" for kind, names in group(irregular)]
    modes = group({name: file.mode for name, file in files.items() if file and file.mode in REGULAR_FILES})
    if len(modes) > 1:
        problems.append(f"the file modes differ: {'; '.join(f'{mode} in {enumerate_names(names)}' for mode, names in modes)}")
    regular = [name for name in files if name not in missing and name not in irregular]
    if entry.places or len({files[name].blob for name in regular}) > 1:  # the same ID means the same content
        problems += compare_contents(entry, {name: repositories[name].read(path) for name in regular})
    return problems


def common_name(path: str) -> str:
    """The same for all paths that count as one file. GitHub finds some of its files whatever the letter case of their names, and looks for them in .github/ before it looks in the root folder."""
    name = path.casefold().removeprefix(".github/")
    return path.casefold() if "/" in name else name


def find_unnamed(shared: SharedFiles, repositories: dict[str, Repository]) -> dict[str, list[str]]:
    """The copies that no entry of same names although it should: each path with the repositories that have it. These are copies of a shared file in other repositories than the list says, and files in .github/ or in the root folder that two or more repositories have."""
    having: dict[str, set[str]] = {}
    for name, repository in repositories.items():
        for path in repository.files:
            having.setdefault(common_name(path), set()).add(name)
    unnamed: dict[str, list[str]] = {}
    for name, repository in repositories.items():
        for path in repository.files:
            entries = [entry for entry in shared.same if any(is_named(path, named) for named in entry.paths)]
            in_common_place = "/" not in path or path.startswith(".github/")
            if not any(name in entry.repositories for entry in entries) and (entries or (in_common_place and len(having[common_name(path)]) > 1)):
                unnamed.setdefault(path, []).append(name)
    return unnamed


def compare(shared: SharedFiles, repositories: dict[str, Repository]) -> list[str]:
    """Everything that does not fit the list, one sentence each."""
    problems = []
    for entry in shared.same:
        for named in entry.paths:
            paths = {path for name in entry.repositories for path in repositories[name].files if is_named(path, named)}
            for path in sorted(paths) or [named]:
                problems += [f"{path}: {problem}" for problem in compare_copies(entry, path, repositories)]
    unnamed = find_unnamed(shared, repositories)
    for path in shared.own:
        if not unnamed.pop(path, None):
            problems.append(f"{path}: the list says that repositories have versions of their own, but no copy needs that")
    for path, names in unnamed.items():
        problems.append(f"{path}: the list does not name it for {enumerate_names(names)}, which {'has' if len(names) == 1 else 'have'} it")
    return problems + [f"security headers: {problem}" for problem in compare_headers(shared.headers, repositories)]


# The security headers


def read_nginx_headers(text: str) -> list[tuple[str, str]]:
    """The headers of bayan-web's file for nginx, which has one add_header line for each."""
    headers = []
    for number, line in enumerate(text.split("\n"), 1):
        if line and not line.startswith("#"):
            match = re.fullmatch(r'add_header ([A-Za-z0-9-]+) "([^"\\$]*)" always;', line)
            if match is None:
                raise ValueError(f'line {number} is neither a comment nor add_header <name> "<value>" always;')
            headers.append((match[1], match[2]))
    return headers


def read_rust_headers(text: str) -> list[tuple[str, str]]:
    """The headers of bayan-server's SECURITY_HEADERS, an array of pairs. A value may be the name of a constant of the same file. The file must declare the array and each of these constants exactly once, at its top level."""
    # The code without its line comments and its strings. What would take a closer reading of Rust than this is refused. A quotation mark after a letter, a quote or a backslash stays, so that strings with a prefix and characters such as '"' are refused.
    code = re.sub(r'''//.*|(?<![\w'\\])"(?:[^"\\\n]|\\.)*"''', " ", text)
    if match := re.search(r'''["#]|'[()[\]{}]'|/\*|macro_rules''', code):
        number = code.count("\n", 0, match.start()) + 1
        raise ValueError(f"line {number} has something that this script does not read: a block comment, an attribute, macro_rules, a bracket as a character, or a string with a prefix or over several lines")

    def declared_once(name: str) -> bool:
        """Whether the code declares the name once, at the top level: every bracket in front of the declaration is closed again."""
        before, *after = re.split(rf"(?:const|static|mut)\W+{name}\b", code)
        return len(after) == 1 and len(re.findall(r"[(\[{]", before)) == len(re.findall(r"[)\]}]", before))

    arrays = re.findall(r"^pub const SECURITY_HEADERS: \[\(&str, &str\); (\d+)\] = \[\n(.*?)^\];$", text, re.MULTILINE | re.DOTALL)
    if len(arrays) != 1 or not declared_once("SECURITY_HEADERS"):
        raise ValueError("it does not declare SECURITY_HEADERS exactly once, at the top level of the file, in the form that this script reads")
    [(length, body)] = arrays
    constants = dict(re.findall(r'^(?:pub )?const ([A-Z0-9_]+): &str = "([^"\\\n]*)";$', text, re.MULTILINE))
    body = re.sub(r"^\s*//.*\n", "", body, flags=re.MULTILINE)
    headers, position = [], 0
    while body[position:].strip():
        match = re.compile(r'\s*\(\s*"([^"\\\n]*)",\s*(?:"([^"\\\n]*)"|([A-Z0-9_]+)),?\s*\),').match(body, position)
        if match is None:
            raise ValueError(f"entry {len(headers) + 1} of SECURITY_HEADERS is not a pair of strings")
        if match[3] and not (match[3] in constants and declared_once(match[3])):
            raise ValueError(f"entry {len(headers) + 1} of SECURITY_HEADERS uses {match[3]}, which this file does not declare exactly once, at its top level, as a string")
        headers.append((match[1], constants[match[3]] if match[3] else match[2]))
        position = match.end()
    if len(headers) != int(length):
        raise ValueError(f"SECURITY_HEADERS says that it has {length} entries, but {len(headers)} were read")
    return headers


HEADER_READERS = {"bayan-web": read_nginx_headers, "bayan-server": read_rust_headers}


def compare_headers(paths: dict[str, str], repositories: dict[str, Repository]) -> list[str]:
    problems: list[str] = []
    sets: dict[str, dict[str, str]] = {}
    for name, path in paths.items():
        file = repositories[name].files.get(path)
        if file is None or file.mode not in REGULAR_FILES:
            problems.append(f"{path} is not a regular file in {name}")
            continue
        headers: dict[str, str] = {}
        try:
            for header, value in HEADER_READERS[name](repositories[name].read(path).decode("utf-8")):
                if header.lower() in headers:
                    raise ValueError(f"it has the header {header.lower()} twice")
                headers[header.lower()] = value
            if not headers:
                raise ValueError("it has no headers")
        except UnicodeDecodeError:
            problems.append(f"cannot read {path} of {name}: it is not UTF-8")
        except ValueError as error:
            problems.append(f"cannot read {path} of {name}: {error}")
        else:
            sets[name] = headers
    if len(sets) == len(paths):
        for header in sorted({header for headers in sets.values() for header in headers}):
            names = [name for name, headers in sets.items() if header in headers]
            if len(names) < len(sets):
                problems.append(f"{header} is only in {enumerate_names(names)}")
            elif len({headers[header] for headers in sets.values()}) > 1:
                problems.append(f"{header} differs between {enumerate_names(names)}")
    return problems


def printable(text: str) -> str:
    """The text without anything that a terminal or GitHub Actions could take for a command: file names come from the repositories, and GitHub Actions obeys lines that begin with :: and ##[…] anywhere in a line."""
    return re.sub(r"[^ -~]|#", lambda character: f"\\u{ord(character[0]):04x}", text)


def main(arguments: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description="Checks that the files which the BayanDocs repositories share are still the same in all of them.")
    parser.add_argument("--clones", type=Path, metavar="FOLDER", help="compare what the five clones in FOLDER have committed, not the main branches on GitHub")
    options = parser.parse_args(arguments)
    try:
        try:
            shared = read_list(LIST)
        except CannotCompare as error:
            raise CannotCompare(f"scripts/shared-files.toml: {error}") from error
        with tempfile.TemporaryDirectory() as folder:
            repositories = fetch_all(Path(folder), options.clones and options.clones.resolve())
            for repository in repositories.values():
                print(f"{repository.name:<13} {repository.commit}")
            problems = compare(shared, repositories)
    except CannotCompare as error:
        print(f"Could not compare the shared files: {printable(str(error))}")
        return 2
    for problem in problems:
        print(f"- {printable(problem)}")
    if problems:
        print(f"Problems: {len(problems)}. The list of the shared files is scripts/shared-files.toml; developer/docs.md explains how to change one in all repositories.")
        return 1
    print("Everything fits scripts/shared-files.toml, the list of the shared files.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
