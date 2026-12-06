import argparse
import json
import re
import tomllib
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
VERSION_TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")


def check_versions(root: Path, tag: str) -> None:
    plugin = root / "plugin"
    runtime = plugin / "skills/wx-video-account-notes/pyproject.toml"
    versions = {
        manifest: json.loads(manifest.read_text(encoding="utf-8"))["version"]
        for manifest in (plugin / "plugin.json", plugin / ".claude-plugin/plugin.json")
    }
    versions[runtime] = tomllib.loads(runtime.read_text(encoding="utf-8"))["project"]["version"]
    expected = tag.removeprefix("v")
    mismatches = [
        f"{path.relative_to(root).as_posix()} has {version!r}, expected {expected!r}"
        for path, version in versions.items()
        if version != expected
    ]
    if mismatches:
        raise ValueError("\n".join(mismatches))


def extract_section(path: Path, tag: str) -> str:
    text = path.read_text(encoding="utf-8")
    headings = list(re.finditer(r"(?m)^## (.+)$", text))
    sections = [
        text[heading.end():end].strip()
        for heading, end in zip(headings, [match.start() for match in headings[1:]] + [len(text)])
        if heading[1].split(maxsplit=1)[0] == tag
    ]
    if len(sections) != 1 or not sections[0]:
        raise ValueError(f"{path.name} must contain exactly one nonempty section for {tag}")
    return sections[0]


def release_notes(root: Path, tag: str) -> str:
    chinese = extract_section(root / "CHANGELOG.md", tag)
    english = extract_section(root / "CHANGELOG.en.md", tag)
    return f"## 简体中文\n\n{chinese}\n\n## English\n\n{english}\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare bilingual GitHub release notes.")
    parser.add_argument("tag", help="Release tag in vX.Y.Z format")
    parser.add_argument("--check-version", action="store_true", help="Validate the three package versions")
    args = parser.parse_args()
    if VERSION_TAG.fullmatch(args.tag) is None:
        parser.error("tag must be in vX.Y.Z format")
    try:
        if args.check_version:
            check_versions(REPO_ROOT, args.tag)
        else:
            print(release_notes(REPO_ROOT, args.tag), end="")
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
