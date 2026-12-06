# ADR 0010: Choose Python based on the uv source

[简体中文](0010-share-python-across-skill-installations.md)

Status: Accepted and implemented.

Accept compatible CPython 3.13 patch releases. When the launcher uses an existing uv from PATH, reuse a compatible interpreter already installed on the machine. If none is available, let uv install Python in its user-level storage.

When the launcher uses the Skill's private uv, use a compatible Python exclusively from that Skill's private runtime. Reuse a valid private interpreter or let uv download one into that runtime. Each Skill installation keeps its own virtual environment for locked dependencies.

This keeps the fallback self-contained while letting people who already use uv share their Python installation.

[ADR 0001](0001-cross-platform-runtime.en.md) defines how the launcher obtains uv itself.
