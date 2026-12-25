#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 BayanDocs contributors
# SPDX-License-Identifier: MIT-0
#
# Keeps the repository baseline of work packages X-001 and X-002 in step with the documents it copies:
#   - .github/pull_request_template.md is the hand-off template of plan/06-agent-workflow.md, word for word;
#   - .github/reuse/ pins the same REUSE as the cloud environment (scripts/cloud-environment-setup.sh), so that CI checks with the tool that agent sessions use;
#   - the workflow-lint workflow pins the same zizmor (.github/workflow-lint/requirements.txt) and pinact (.github/workflows/workflow-lint.yml) as the cloud environment, for the same reason;
#   - .github/typos/requirements.txt and .github/aqtinstall/requirements.txt are copies of req_typos and req_aqtinstall, the setup script's lists of the Python tools that only this repository pins: nothing installs from them, but the supply-chain workflow's pip-audit reads only the *requirements*.txt files that Git tracks, so without them it would never audit those tools, which agent sessions install as root; and every list of the setup script (each req_* function, and the list of each install_python_tool call, whatever its name) must have such a copy among the files that pip-audit audits, so that a list added later cannot go unaudited.
# The other four repositories carry copies of the files of the first three items, and the monthly dependency session updates them together; the two copies of the last item exist only here.
#
# scripts/verify.sh runs these tests; to run them alone: python3 -m unittest discover -s scripts/tests -v

from __future__ import annotations

import importlib.util
import re
import shlex
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def setup_script_requirements(function: str) -> str:
    """The hash-pinned requirements that a req_* function of the cloud environment setup script prints."""
    text = (ROOT / "scripts" / "cloud-environment-setup.sh").read_text(encoding="utf-8")
    match = re.search(rf"^{function}\(\) {{ cat <<'EOF'\n(.*?)\nEOF\n}}", text, re.DOTALL | re.MULTILINE)
    if match is None:
        raise AssertionError(f"{function} is not in scripts/cloud-environment-setup.sh")
    return match.group(1).strip()


def setup_script_lists() -> list[str]:
    """The names of the req_* functions of the cloud environment setup script, each of which prints the hash-pinned requirements of one Python tool that the script installs."""
    text = (ROOT / "scripts" / "cloud-environment-setup.sh").read_text(encoding="utf-8")
    return re.findall(r"^(req_\w+)\(\)", text, re.MULTILINE)


def setup_script_installed_lists() -> list[str]:
    """The function that prints the requirements in every install_python_tool call of the cloud environment setup script: the call's third argument, as req_typos in `start typos install_python_tool typos typos req_typos`, whatever the function is named."""
    text = (ROOT / "scripts" / "cloud-environment-setup.sh").read_text(encoding="utf-8")
    found = []
    for line in text.splitlines():
        if line.lstrip().startswith("#") or not re.search(r"(^|\s)install_python_tool(\s|$)", line):
            continue
        try:
            words = shlex.split(line, comments=True)
        except ValueError as error:
            raise AssertionError(f"cannot read this install_python_tool call of scripts/cloud-environment-setup.sh ({error}): {line}") from error
        if "install_python_tool" not in words:
            continue  # the name inside a quoted string, not a call
        start = words.index("install_python_tool")
        if len(words) < start + 4:
            raise AssertionError(f"this install_python_tool call of scripts/cloud-environment-setup.sh names no requirements function: {line}")
        found.append(words[start + 3])
    return found


def requirements_text(path: Path) -> str:
    """The requirements in a requirements file, without its comment lines."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.startswith("#")).strip()


def requirements_file(name: str, folder: str = "reuse") -> str:
    """A requirements file of .github/<folder>/ without its comment lines."""
    path = ROOT / ".github" / folder / name
    if not path.is_file():
        raise AssertionError(f".github/{folder}/{name} does not exist")
    return requirements_text(path)


def audited_requirements_files() -> list[str]:
    """The requirements files that the supply-chain workflow's pip-audit job audits, relative to the repository: the list of .github/supply-chain/audit_python_tools.py itself (every *requirements*.txt that Git tracks)."""
    spec = importlib.util.spec_from_file_location("audit_python_tools", ROOT / ".github" / "supply-chain" / "audit_python_tools.py")
    assert spec is not None and spec.loader is not None
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    return audit.requirement_files(ROOT)


def setup_script_binary(name: str) -> list[str]:
    """The fields of a BINARIES line of the cloud environment setup script: name, version, URL, SHA-256, path in the archive, fallback source."""
    text = (ROOT / "scripts" / "cloud-environment-setup.sh").read_text(encoding="utf-8")
    lines = re.findall(rf'^  "({re.escape(name)} [^"]*)"$', text, re.MULTILINE)
    if len(lines) != 1:
        raise AssertionError(f"expected one {name} line in BINARIES of scripts/cloud-environment-setup.sh, found {len(lines)}")
    return lines[0].split()


def workflow_env(workflow: str, variable: str) -> str:
    """The value of a variable that a workflow sets in an env: block, which must be set exactly once."""
    text = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    values = re.findall(rf"^\s+{re.escape(variable)}: (\S+)$", text, re.MULTILINE)
    if len(values) != 1:
        raise AssertionError(f"expected {variable} to be set once in .github/workflows/{workflow}, found {len(values)}")
    return values[0]


class PullRequestTemplateTests(unittest.TestCase):
    def test_the_template_is_the_hand_off_template(self) -> None:
        plan = (ROOT / "plan" / "06-agent-workflow.md").read_text(encoding="utf-8")
        section = plan.split("\n## Hand-off template\n", 1)[1]
        match = re.search(r"```markdown\n(.*?)\n```", section, re.DOTALL)
        self.assertIsNotNone(match, "plan/06-agent-workflow.md has no hand-off template in a ```markdown block")
        assert match is not None
        template = (ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        self.assertEqual(template, match.group(1) + "\n", "update .github/pull_request_template.md in all five repositories to match plan/06-agent-workflow.md")


class ReusePinTests(unittest.TestCase):
    def test_reuse_is_pinned_like_the_cloud_environment(self) -> None:
        self.assertEqual(requirements_file("requirements.txt"), setup_script_requirements("req_reuse"))


class WorkflowLintPinTests(unittest.TestCase):
    def test_zizmor_is_pinned_like_the_cloud_environment(self) -> None:
        self.assertEqual(requirements_file("requirements.txt", folder="workflow-lint"), setup_script_requirements("req_zizmor"))

    def test_pinact_is_pinned_like_the_cloud_environment(self) -> None:
        _, version, url, sha256, *_ = setup_script_binary("pinact")
        self.assertEqual(workflow_env("workflow-lint.yml", "PINACT_VERSION"), version)
        self.assertEqual(workflow_env("workflow-lint.yml", "PINACT_SHA256"), sha256)
        # The workflow downloads the same archive as the setup script.
        self.assertEqual(url, f"https://github.com/suzuki-shunsuke/pinact/releases/download/v{version}/pinact_linux_amd64.tar.gz")
        workflow = (ROOT / ".github" / "workflows" / "workflow-lint.yml").read_text(encoding="utf-8")
        self.assertIn('"https://github.com/suzuki-shunsuke/pinact/releases/download/v$PINACT_VERSION/pinact_linux_amd64.tar.gz"', workflow)


class AuditedCopyTests(unittest.TestCase):
    """typos and aqtinstall, which only this repository pins, are installed from lists in the setup script, which pip-audit does not read: it reads only the *requirements*.txt files that Git tracks. Their tracked copies let the supply-chain workflow audit them, as long as each copy equals its list; and every list of the setup script, a req_* function or the list of an install_python_tool call, needs such a copy, so that one added later cannot go unaudited."""

    def assert_copy(self, function: str, folder: str) -> None:
        self.assertEqual(
            requirements_file("requirements.txt", folder=folder),
            setup_script_requirements(function),
            f"copy {function} of scripts/cloud-environment-setup.sh into .github/{folder}/requirements.txt, below its comment lines",
        )

    def test_the_typos_copy_is_req_typos(self) -> None:
        self.assert_copy("req_typos", "typos")

    def test_the_aqtinstall_copy_is_req_aqtinstall(self) -> None:
        self.assert_copy("req_aqtinstall", "aqtinstall")

    def test_every_list_of_the_setup_script_has_a_copy_that_pip_audit_audits(self) -> None:
        named = setup_script_lists()
        self.assertTrue(named, "found no req_* function in scripts/cloud-environment-setup.sh")
        installed = setup_script_installed_lists()
        self.assertTrue(installed, "found no install_python_tool call in scripts/cloud-environment-setup.sh")
        # The req_* lists, and the list of every install_python_tool call, so that a tool installed from a list named otherwise needs a copy too.
        lists = sorted(set(named) | set(installed))
        audited = {name: requirements_text(ROOT / name) for name in audited_requirements_files()}
        for function in lists:
            with self.subTest(function=function):
                copies = [name for name, text in audited.items() if text == setup_script_requirements(function)]
                self.assertTrue(
                    copies,
                    f"pip-audit audits no copy of {function}: put its lines, below a comment header, in a *requirements*.txt file that Git tracks (as .github/typos/requirements.txt does for req_typos), with a test here that keeps the two equal",
                )


if __name__ == "__main__":
    unittest.main()
