---
name: wx-video-account-notes
description: 根据微信视频号分享链接下载视频或图文图片，提取 OCR/ASR 笔记材料并生成 Markdown 笔记。 Download WeChat Channels videos or image posts from share links, extract OCR/ASR note materials, and write Markdown notes.
disable-model-invocation: true
---

# 微信视频号下载与笔记整理

仅在用户提供 `https://weixin.qq.com/sph/...` 视频号分享链接并要求处理时使用；可指定输出目录、标题或文件名。

## 固定流程

1. Windows 运行 `pwsh -File "scripts/bootstrap.ps1"`；macOS/Linux 运行 `sh scripts/bootstrap.sh`。
2. Windows 运行 `pwsh -File "scripts/invoke_pipeline.ps1" -ShareUrl "https://weixin.qq.com/sph/..."`；macOS/Linux 运行 `sh scripts/invoke_pipeline.sh --share-url "https://weixin.qq.com/sph/..."`。
3. 若输出含 `LOGIN_REQUIRED`，按下节“元宝登录”处理：看到 `LOGIN_QR_READY` 先展示二维码再运行 `login wait`；看到 `LOGIN_IN_PROGRESS` 直接运行 `login wait`。完成扫码后用同一链接重跑第 2 步。以输出标记为准：部分宿主（包括 Codex 的 PowerShell 工具）会将不同的非零退出码统一显示为 1。
   若输出含 `LOGIN_REQUIRED` 和 `LOGIN_OK`，表示登录已完成，同样用同一链接重跑第 2 步。
   若输出含 `LOGIN_STATE_READ_FAILED`，说明本机登录态无法读取，请等用户决定是否重新登录。用户选择重新登录后，运行 `pwsh -File "scripts/login.ps1" start` 或 `sh scripts/login.sh start`。
   若输出含 `LOGIN_FAILED`，按下节对应的失败标记处理。
4. 从 pipeline 输出的 `output:` 路径检查 `note_materials.json` 和 `index.html`；即使命令因部分下载失败返回非零，也检查已生成的归档及处理状态。
5. 根据下述成稿规则写同目录 `<slug>.md`；用户明确不要笔记时跳过。

## 元宝登录

解析使用用户本机保存的元宝登录态；缺失或被元宝拒绝时，pipeline 会自动启动微信扫码登录，不要询问用户是否同意协议，也不要读取或输出登录态文件。

1. 收到 `LOGIN_QR_READY` 后，根据用户看到的界面选择一种展示方式。用宿主提供的界面信息判断，命令是否带 TTY 只描述命令输出。
   - 桌面聊天：按宿主支持的本地图片格式嵌入 `qr_png`，例如 `![微信扫码](<qr_png 绝对路径>)`。
   - 终端：原样展示 `qr_text:` 下的字符码，保留所有空格与换行。
   - 界面不明：Agent 运行 Windows 的 `pwsh -File "scripts/login.ps1" display -LoginId "<标识>"` 或 macOS/Linux 的 `sh scripts/login.sh display --login-id "<标识>"`。收到 `LOGIN_QR_TERMINAL_READY` 时，告诉用户在扫码窗口里扫码。窗口会跟随同一次登录刷新，并在登录结束时关闭。收到 `LOGIN_QR_TERMINAL_STARTING` 时重试一次。窗口不可用时在当前对话尝试嵌入 PNG，仍无法显示就说明当前会话无法展示二维码。若返回 `LOGIN_RESULT_UNAVAILABLE`，用原标识执行等待命令，确认登录是否已结束。
   - 对用户只说明用微信扫码并在手机上确认。Agent 自己运行所有登录命令。
2. 记住启动输出中 `LOGIN_ID` 后的登录标识。展示后马上运行等待命令。Windows 用 `pwsh -File "scripts/login.ps1" wait -LoginId "<标识>"`。macOS/Linux 用 `sh scripts/login.sh wait --login-id "<标识>"`。同一次登录的后续等待继续使用这个标识。
   - `LOGIN_OK`：登录成功，重跑第 2 步。
   - `LOGIN_QR_READY`：二维码已刷新，按上一步展示新码，再次运行等待命令。已打开的扫码窗口会自动更新。
   - `LOGIN_WAITING`：仍在等待，再次运行等待命令。
   - `LOGIN_FAILED LOGIN_STATE_SAVE_FAILED`：告诉用户扫码已确认，但新登录态保存失败，结束本次处理。
   - `LOGIN_FAILED LOGIN_RESULT_UNKNOWN`：告诉用户无法确认本次登录结果。用户决定重新扫码时，由 Agent 运行 `login start` 并使用新的登录标识继续。
   - `LOGIN_RESULT_UNAVAILABLE`：告诉用户该次登录结果已不可用，请用户决定是否重新扫码。
   - `LOGIN_ID_REQUIRED` 或 `LOGIN_ID_INVALID`：检查启动输出中的登录标识，再运行等待命令。
   - 其他 `LOGIN_FAILED <代码>`：后台登录对可重试的失败最多自动尝试三次。失败后用简短的通用说明告知用户任务未完成。用户取消或扫码超时后由用户决定是否重新启动。
3. 首次登录按需下载私有 Chromium。Linux 缺系统库时，将命令报告的缺失项转告用户。

## 输出约定

```text
<output-dir>/<slug>[_N]/
  <slug>.<格式>      # 视频动态
  images/            # 原始图片
  cover.<格式>       # 可用时
  background_music.<格式> # 可用时
  index.html         # 离线归档及失败状态
  note_materials.json
  raw.json
  ocr.txt
  asr.txt
  ocr_frames/
  frames/            # 视频参考帧
  audio/
```

每次创建独立目录；指定输出目录时也在其下创建子目录。图文动态的原图供 OCR 和识图使用；图文无语音转写。原始响应可能含临时媒体访问参数，分享前应检查。

## 成稿规则

- 以 `note_materials.json` 为主，必要时核对 `raw.json`、`ocr.txt`、`asr.txt`；按 [成稿模板](resources/model-note-template.md) 整理，只写材料支持的内容。
- 如果当前模型有识图能力，且材料包含 `visual_frames`，必须读取 `visual_frames` 对应图片（视频参考帧或图文原图），补充 OCR/ASR 无法表达的视觉上下文。

## 失败处理

- 如果自举失败，停止并明确说明失败的资产或命令。
- 如果解析失败，登录问题按上述流程处理；链接格式不正确、媒体动态不可用或网络不可达时，以简短、准确的用户语言说明，不展示内部登录服务名称或状态码，不要自行换用其他解析方式。
- 下载、OCR 或 ASR 失败在材料和最终 Markdown 中明确标记；保留已成功的媒体并说明不完整。

## 实施要求

- 各 Skill 安装有自己的 `.runtime/<os>-<arch>/.venv`。启动器优先使用 PATH 上兼容的 uv，由它复用或下载共享的 CPython 3.13。使用私有 uv 时，Python 存在当前 Skill 的运行时目录里。
- 视频号解析在本机完成，不使用任何远程解析服务。元宝登录态和按需下载的 Chromium 都保存在同一私有运行时目录（`login/`、`browsers/`）：更新或卸载插件会一并清除，之后需要重新扫码。
- 元宝登录态是凭证：不得写入笔记材料、`raw.json`、日志或仓库，不得在对话中输出。
