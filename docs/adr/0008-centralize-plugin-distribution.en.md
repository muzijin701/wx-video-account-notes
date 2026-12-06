# ADR 0008: Distribute the plugin package through the public plugin marketplace

[简体中文](0008-centralize-plugin-distribution.md)

Status: Accepted (2026-11-30). The [public plugin marketplace](https://github.com/muzijin701/agent-plugin-marketplace) is live. The maintainer has verified public marketplace installation in Grok Build and display acceptance in Codex Desktop.

[ADR 0006](0006-client-plugin-package-boundary.en.md) establishes `plugin/` as the installable package boundary. [ADR 0007](0007-cross-agent-plugin-distribution.en.md) distributed the plugin via a marketplace index inside the source repository. When two plugin repositories each maintain their own marketplace, users must add separate sources. During a trial installation using this repository's root as the plugin package, Codex CLI copied the separately deployed `server/`, documentation, and tests into its cache—about 14.86 MiB.

Register the plugin package in the standalone `agent-plugin-marketplace` public plugin marketplace. The marketplace accepts external PRs reviewed by the maintainer. The plugin package entry uses `git-subdir` pointing to `plugin/` in this repository and pins to a verified public release commit. This preserves the package boundary from ADR 0006 and updates ADR 0007's choice of the source-repository marketplace as the primary entry point; standalone Skill installation and direct Antigravity installation continue to use the same plugin package.

Light and dark PNG variants of the personal tabby-cat primary logo ship with the package and are referenced by host-supported manifest fields and the plugin README. The resolver server and its tests were still maintained under `server/` in the source repository at the time; that service was later removed under [ADR 0009](0009-local-resolution-with-yuanbao-login.en.md), and the repository no longer contains `server/`.

The marketplace name becomes part of the installation ID, and the compatibility marketplace entry is retired with this migration. Existing users install `wx-video-account-notes@agent-plugin-marketplace` and verify the Skill first, then disable the old installation. Cross-repository sources and pinned commits are verified in the marketplace repository, while this source repository tests the plugin package, standalone Skill, and runtime.

[Codex packaging guide](https://developers.openai.com/plugins/build/plugins#marketplace-metadata) · [Claude Code marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference#git-subdir-plugin-source)

## Distribution notes (2026-12-03)

The public marketplace is the unified alternative entry point for host-native plugins; the project still recommends standalone Skill installation first to cover hosts that do not use marketplaces. Tests and development documentation stay outside `plugin/`. Bump the version only when the delivered plugin package changes: synchronize both plugin manifests and the Skill runtime version, pass checks, tag the release, and then update the pinned commit in the marketplace. Changes limited to documentation or tests outside the plugin package do not require a new release; GitHub Releases may be created as needed.

Users typically open the project README first, so both the Chinese and English READMEs provide copyable native plugin installation commands directly without requiring a detour to the marketplace repository. The marketplace README continues to provide generic commands, and both places must stay aligned. The [pinned release decision](https://github.com/muzijin701/agent-plugin-marketplace/blob/main/docs/adr/0001-pin-tagged-plugin-releases.md) is maintained by the marketplace.
