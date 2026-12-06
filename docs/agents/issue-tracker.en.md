# Issue tracker

[简体中文](issue-tracker.md)

Use GitHub Issues for requirements, specifications, and bugs. Add `--repo muzijin701/wx-video-account-notes` to each `gh` command below.

## Read and update

- Read an issue with `gh issue view <number> --json number,title,body,labels,comments`.
- List issues with `gh issue list --state open` and add `--label`, `--json`, or `--limit` as needed.
- When authorized, update the tracker with `gh issue create`, `gh issue comment`, `gh issue edit`, or `gh issue close`. Use `--body-file` to preserve multiline bodies and comments.
- Follow the [triage labels](triage-labels.en.md). Automatic request discovery searches issues only. For a named PR or a bare number, try `gh pr view <number>` first, then look for an issue if needed.

## Task maps

- `/wayfinder` labels the map issue `wayfinder:map` and keeps Notes, Decisions-so-far, and Fog in its body. Label child issues with `wayfinder:<type>`, where the type is `research`, `prototype`, `grilling`, or `task`.
- Link children with `gh issue edit <parent> --add-sub-issue <child>`. If the CLI lacks support, maintain a task list in the parent and write `Part of #<parent>` in the child.
- Add dependencies with `gh issue edit <child> --add-blocked-by <blocker>`. If the CLI lacks support, write `Blocked by: #<number>` in the issue body and check the blocker's state.
- In map order, select the first unassigned child with no open blockers and claim it with `--add-assignee @me`.
- Record the answer and close the resolved child, then add the conclusion and link to the map's Decisions-so-far section.
