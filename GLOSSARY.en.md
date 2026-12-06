# wx-video-account-notes Glossary

[简体中文](GLOSSARY.md)

This project downloads videos or images from WeChat Channels share links and extracts structured note materials that an agent turns into Markdown notes. Implementation choices are recorded in the ADRs.

## Distribution

**Plugin marketplace index**: A directory that lets agent hosts discover and install **plugin packages**, recording where each plugin comes from.

**Public plugin marketplace**: A publicly accessible **plugin marketplace index** that accepts contributor proposals to add or update plugin entries.

**Skill package**: A standalone installable capability unit containing the instructions and local processing runtime needed to handle WeChat Channels media posts and produce the final note.

**Plugin package**: A release unit delivered through an agent host's plugin installation entry point, bundling the Skill package together with its plugin manifests.
_Avoid_: client plugin, client package

**Standalone Skill installation**: Installing the Skill package directly into a specific agent host, for example by selecting the host via the `skills` CLI.

**Release commit**: A commit in the source repository corresponding to a specific plugin version that can be registered in a marketplace.

## Processing stages

**Private runtime bootstrap**: The process of preparing an isolated dependency environment and required runtime assets for the current Skill installation before processing a media post for the first time.
_Avoid_: environment installation, dependency installation

**uv preparation**: The stage within runtime bootstrap that confirms an existing compatible uv installation or supplies a missing one.
_Avoid_: private uv acquisition (this stage is no longer restricted to a private copy)

**Private uv**: A copy of uv dedicated to the current Skill installation, used when no compatible uv is available on the machine.

**Private Python**: A Python interpreter dedicated to the current Skill installation.

**Runtime asset bootstrap**: The stage within **private runtime bootstrap** that obtains and verifies the runtime assets required for the target platform, such as FFmpeg and models.
_Avoid_: resource download, dependency installation

## WeChat Channels resolution and Yuanbao login

**WeChat Channels resolution**: The processing stage that runs locally on the user's machine using the **Yuanbao login state** to convert a **WeChat Channels share link** into media URLs and metadata for a **media post**.
_Avoid_: resolution service, server-side resolution (the project no longer relies on a resolver outside the user's machine)

**Yuanbao login state**: The locally stored identity representing that the user is signed in to Yuanbao Web, used by **WeChat Channels resolution** to issue authenticated requests to Yuanbao.
_Avoid_: Yuanbao Cookie (cookies are only part of the data carrying the login state), QQ Cookie, QQ credentials, access token

**Yuanbao login**: The process of obtaining a fresh **Yuanbao login state** via **WeChat QR login** when the **Yuanbao login state** is missing or explicitly rejected by Yuanbao.
_Avoid_: Cookie maintenance, manual Cookie maintenance, auto-renewal, scheduled maintenance

**Yuanbao login ID**: An identifier that distinguishes each **Yuanbao login** attempt and links its progress and outcome. QR refreshes and automatic retries within the same login attempt reuse this identifier.

**Yuanbao login progress**: Information produced during a **Yuanbao login** attempt so the agent knows when to display a QR code, keep waiting, or report the login outcome.

**WeChat QR login**: The human-assisted sign-in method in which the user scans the **Yuanbao login QR code** with WeChat and confirms authorization on their phone; this is the only step in **Yuanbao login** that requires user participation.
_Avoid_: QQ QR login, password login, automatic login

**Yuanbao login QR code**: The QR code scanned with WeChat during a **Yuanbao login** attempt. The image file and terminal characters are two display forms of the same QR code.

**On-demand browser acquisition**: The stage that obtains and verifies the project-private Chromium the first time a **Yuanbao login** is needed; it is not part of **private runtime bootstrap** and does not occur when a valid **Yuanbao login state** is already present.
_Avoid_: browser installation, environment installation

## Content objects

**WeChat Channels share link**: A user-provided share link pointing to WeChat Channels content; serves as the input to the workflow.
_Avoid_: video URL, raw URL (unless explicitly referring to an underlying media URL)

**Media post**: A single processable WeChat Channels publication, either a video post or an image post.
_Avoid_: post, content item (too vague in the domain context)

**Video post**: A **media post** whose primary media is video, usually providing extractable frames and audio, and optionally attached images.
_Avoid_: video, video file (the former can refer to the media file alone)

**Image post**: A media post whose primary media is one or more images, containing no audio for this project to transcribe.
_Avoid_: image, gallery (the former can refer to a single file alone)

## Note artifacts

**Note materials**: Structured intermediate artifacts extracted from a media post—containing raw metadata, visual content, OCR text, ASR text, and processing status—for the agent to turn into the final note.
_Avoid_: final note, summary (note materials are not the reader-facing finished note)

**Final note**: The reader-facing Markdown document generated by the agent from the note materials.
_Avoid_: note materials, recognition output (those are intermediate or partial artifacts)

**Visual frames**: Frames sampled from a **video post** or its attached images, as well as images downloaded from an **image post**, used to understand visual content.
_Avoid_: screenshots (they do not always come from video frames), OCR images (use only when referring specifically to OCR inputs)

**Processing status**: Structured outcome information recording whether each part of the note materials succeeded and why any part failed.
_Avoid_: logs (logs are execution traces, not structured status metadata for note materials)
