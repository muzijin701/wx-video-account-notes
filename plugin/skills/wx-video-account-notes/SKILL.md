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
4. 从 pipeline 输出的 `output:` 路径检查 `note_materials.json` 和 `index.html`；即使命令因部分下载失败返回非零，也检查已生成的归档及处理状态。
5. 根据下述成稿规则写同目录 `<slug>.md`；用户明确不要笔记时跳过。

## 元宝登录

解析使用用户本机保存的元宝登录态；缺失或被元宝拒绝时，pipeline 会自动启动微信扫码登录，不要询问用户是否同意协议，也不要读取或输出登录态文件。

1. 输出中的 `LOGIN_QR_READY` 表示二维码已就绪。立即在对话中向用户展示：用 `![元宝登录二维码](<qr_png 绝对路径>)` 嵌入图片（遵循宿主支持的本地图片路径格式），并把 `qr_text:` 下的字符码原样放进代码块，作为无法显示图片时的后备；告诉用户用微信扫码并在手机上确认，约 3 分钟内有效。
2. 展示后马上运行登录等待命令：Windows `pwsh -File "scripts/login.ps1" wait`；macOS/Linux `sh scripts/login.sh wait`。按输出标记处理：
   - `LOGIN_OK`：登录成功，重跑第 2 步。
   - `LOGIN_QR_READY`：二维码已刷新，展示新的二维码，再次运行等待命令。
   - `LOGIN_WAITING`：仍在等待，再次运行等待命令。
   - `LOGIN_FAILED <代码>` 或 `LOGIN_NOT_STARTED`：把输出中的说明告诉用户；用户要求重试时运行 `login start`（`login.ps1 start` / `login.sh start`）。
3. 首次登录会先下载约 150–200 MB 的私有 Chromium，需要联网；已有有效登录态时不会下载。Linux 缺系统库时命令只报告缺什么，请把提示转告用户，不要自行提权安装。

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
- 如果解析失败，按输出的提示区分：登录问题按“元宝登录”处理；链接格式不正确、媒体动态不可用、网络不可达或元宝/视频号接口已变化，如实告知用户，不要自行换用其他解析方式。
- 下载、OCR 或 ASR 失败在材料和最终 Markdown 中明确标记；保留已成功的媒体并说明不完整。

## 实施要求

- 优先使用 skill 目录下当前平台的 `.runtime/<os>-<arch>/` 环境，不依赖系统 PATH。
- 视频号解析在本机完成，不使用任何远程解析服务。元宝登录态和按需下载的 Chromium 都保存在同一私有运行时目录（`login/`、`browsers/`）：更新或卸载插件会一并清除，之后需要重新扫码。
- 元宝登录态是凭证：不得写入笔记材料、`raw.json`、日志或仓库，不得在对话中输出。
