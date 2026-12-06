# 议题跟踪

[English](issue-tracker.en.md)

需求、规格和缺陷统一用 GitHub Issues。下列 `gh` 命令均加 `--repo muzijin701/wx-video-account-notes`。

## 查询与更新

- 查看议题用 `gh issue view <编号> --json number,title,body,labels,comments`。
- 列出议题用 `gh issue list --state open`，按需加 `--label`、`--json` 或 `--limit`。
- 获得授权后，用 `gh issue create`、`gh issue comment`、`gh issue edit` 或 `gh issue close` 更新。多行正文和评论用 `--body-file` 保留原文。
- 标签含义见[分诊标签](triage-labels.md)。自动发现任务只查议题。用户明确指定 PR 或仅给出编号时，先用 `gh pr view <编号>`，查不到再查议题。

## 任务地图

- `/wayfinder` 用 `wayfinder:map` 标记地图议题，正文保留笔记、已作决定和待澄清项。子议题用 `wayfinder:<类型>` 标记，类型为 `research`、`prototype`、`grilling` 或 `task`。
- 用 `gh issue edit <父编号> --add-sub-issue <子编号>` 关联子议题。CLI 缺少支持时，在父议题维护任务列表，在子议题标注 `Part of #<父编号>`。
- 用 `gh issue edit <子编号> --add-blocked-by <阻塞编号>` 标记依赖。CLI 缺少支持时，在正文标注 `Blocked by: #<编号>` 并核对阻塞议题状态。
- 按地图顺序选首个无开放阻塞项且无人负责的子议题，用 `--add-assignee @me` 认领。
- 解决后记录答案并关闭子议题，将结论和链接补入地图的已作决定部分。
