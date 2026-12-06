# How `wx_channels_download` works

[简体中文](wx-channels-architecture.md)

Reviewed: 2026-09-29. This note documents the two acquisition paths in upstream [`ltaoo/wx_channels_download`](https://github.com/ltaoo/wx_channels_download); the Worker shown in the diagram is part of the upstream design. For payload fields and error handling, see the [resolution implementation research](wx-channels-upstream.en.md). Undocumented Web endpoints may change.

## Overview

```mermaid
flowchart LR
    A[WeChat Channels desktop page] --> B[Local proxy intercepts and injects scripts]
    B --> C[Page reads media post info]
    C --> D[WebSocket sends to local Go process]
    D --> E[Download and decrypt on demand]

    F[WeChat Channels share link] --> G[Credential-protected Worker]
    G --> H[Yuanbao parse endpoint]
    H --> I[WeChat Channels feed detail endpoint]
    I --> J[Media URLs and metadata]
```

Both paths solve the same prerequisite problem: obtaining playable media URLs and required metadata for a media post. The desktop path leverages the WeChat page the user is viewing; the share-link path relies on Yuanbao Web login state and the WeChat Channels feed detail endpoint. Once media info is obtained, download handling can be shared, but the two paths have different authentication requirements. [Project README](https://github.com/ltaoo/wx_channels_download/blob/main/README.md), [share-link Worker](https://github.com/ltaoo/wx_channels_download/blob/main/internal/workers/sph/worker.js)

## Path 1: Desktop page and local proxy

1. **Intercept page traffic**: The program runs a local HTTP proxy. It defaults to the system proxy and also supports TUN mode or working alongside Clash. Modifying HTTPS responses requires installing a trusted root certificate on first use, which affects device network proxy and certificate trust settings. [Proxy configuration](https://ltaoo.github.io/wx_channels_download/config/proxy.html), [certificate guide](https://ltaoo.github.io/wx_channels_download/guide/certificate.html)
2. **Inject page logic**: The proxy injects scripts into HTML responses from `channels.weixin.qq.com`, loading different logic for home, detail, and live pages, and also rewrites selected JavaScript responses from `res.wx.qq.com`. The injected scripts render download buttons and read Channels data already loaded by the page. [Interceptor](https://github.com/ltaoo/wx_channels_download/blob/main/pkg/scraper/wxchannels/interceptor.go), [feed detail script](https://github.com/ltaoo/wx_channels_download/blob/main/pkg/scraper/wxchannels/inject/channels.feed.js)
3. **Hand off to the local process**: The injected page scripts connect to the local Go program over WebSocket to exchange page metadata and API call results; the local process then creates download jobs. [Page WebSocket implementation](https://github.com/ltaoo/wx_channels_download/blob/main/pkg/scraper/wxchannels/inject/channels.ws.js)
4. **Download and decrypt on demand**: Some media streams must be decrypted using the retrieved key and encrypted byte range. The source generates a keystream with ISAAC64 and XORs only the encrypted range; a streaming reader seeks the keystream by byte offset so HTTP Range requests play and download cleanly. When `encLimit=0`, the reader passes bytes through unchanged. [ISAAC64 implementation](https://github.com/ltaoo/wx_channels_download/blob/main/pkg/scraper/wxchannels/decrypt.go), [streaming reader](https://github.com/ltaoo/wx_channels_download/blob/main/pkg/scraper/wxchannels/reader.go), [download and decryption](https://github.com/ltaoo/wx_channels_download/blob/main/pkg/scraper/wxchannels/decryptor.go)

This path depends on the desktop WeChat page, proxy/certificate configuration, and page structure. When the page layout changes or the proxy does not capture the relevant traffic, download buttons or media capture may break. [Usage steps](https://ltaoo.github.io/wx_channels_download/guide/step.html)

## Path 2: Share link and Worker

1. The client sends the share link to `POST /api/fetch_video_profile`. The Worker first checks the access credential in `Authorization`; if missing or invalid, it immediately returns `401 {"error":"unauthorized"}` before contacting Yuanbao. [Worker routing and auth](https://github.com/ltaoo/wx_channels_download/blob/main/internal/workers/sph/worker.js)
2. The Worker uses its stored **Yuanbao Web Cookie** to call `yuanbao.tencent.com/api/weixin/get_parse_result`, obtaining `wx_export_id` and `playable_url`, and extracts `token` and `eid` from `playable_url`. [Yuanbao parsing](https://github.com/ltaoo/wx_channels_download/blob/main/internal/workers/sph/worker.js)
3. The Worker passes those two parameters to `channels.weixin.qq.com/finder-preview/api/feed/get_feed_info` to retrieve video or image URLs, title, author, and related metadata, then returns the result to the client. [Feed detail request](https://github.com/ltaoo/wx_channels_download/blob/main/internal/workers/sph/worker.js)

Two distinct credentials must not be confused here: the **Worker access credential** authorizes the caller to use their own Worker, while the **Yuanbao Cookie** allows the Worker to query Yuanbao. Upstream deployment docs require configuring both separately and maintaining the Cookie. The share link alone does not contain enough information to derive media URLs directly. [Deployment docs](https://github.com/ltaoo/wx_channels_download/blob/main/docs/cli/deploy.md), [request chain source](https://github.com/ltaoo/wx_channels_download/blob/main/internal/workers/sph/worker.js)

Upstream also provides a `parse_sph` route on its local Go server that reuses the same two-step query; it still requires Yuanbao login state or a connected WeChat Channels client rather than bypassing authentication. [Local route](https://github.com/ltaoo/wx_channels_download/blob/main/internal/adapter/wxchannels/routes.go), [Yuanbao request implementation](https://github.com/ltaoo/wx_channels_download/blob/main/pkg/scraper/wxchannels/yuanbao.go)

## Relationship to this Skill

This project currently calls the Yuanbao and WeChat Channels endpoints locally using the user's own Yuanbao login state, then downloads and processes media locally to generate notes; see [ADR 0009](../adr/0009-local-resolution-with-yuanbao-login.en.md). The earlier server-side Go resolver implementation is preserved on the `muzijin701/remote-resolver-legacy` branch; see the [historical record](../test-cases.en.md#record) for the 2026-09-29 acceptance run. The diagnosis of the earlier Worker unauthenticated `401` response is kept in the [implementation research](wx-channels-upstream.en.md).
