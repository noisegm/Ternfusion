# Ternfusion

A desktop terminal with persistent sessions, file browsing, Git changes and an integrated agent view.

Part of **[Stencil\[O-\]](https://github.com/noisegm/stencil-o)** · Source preview · Independent Blood port of [Tern](https://github.com/stencil-hq/tern)

## Help us reach full parity

People and coding agents are welcome here. Try the same shortcut, theme or plugin in both terminals. A pair of cropped screenshots can explain a bug in seconds. A bug report, a failing test or a small fix is enough to get started.

[Report a difference](https://github.com/noisegm/Ternfusion/issues/new?template=parity.md) · [Find an issue](https://github.com/noisegm/Ternfusion/issues) · [Send a pull request](CONTRIBUTING.md)

## Install

This installs the terminal on Apple Silicon Macs (macOS 15 or later) and on Linux. You need no compiler.

```sh
curl -fsSL https://raw.githubusercontent.com/noisegm/stencil-o/main/install.sh | sh -s -- ternfusion
```

On a Mac, open Blood Terminal in `~/Applications`. Apple has not notarized it. On Linux, run `bterm`; it needs a desktop with Wayland or X11 and a Vulkan driver. Run the same line to update. See [what the installer does](https://github.com/noisegm/stencil-o#install) and how to remove it.

## Build

Blood 0.0.30, Git, patch, Python 3 and the [platform build dependencies](tools/term/README.md). The build assembles the terminal patches against Blood 0.0.23 and uses the 0.0.30 compiler and libraries. Get the pinned compiler from [Blood releases](https://github.com/anomalyco/blood/releases). Run commands from the repository root. The first build may fetch locked dependencies.

Use an existing Blood source clone with both tags, or prepare one as follows.

```sh
git clone --filter=blob:none --no-checkout https://github.com/anomalyco/blood.git .deps/blood
BLOOD_SRC="$PWD/.deps/blood" bash build.sh
```

On macOS, open `tools/term/build/Blood Terminal.app`. On Linux, run `tools/term/build/app/bterm`. The build keeps the `bterm`, `look` and `keep` executable names so session discovery works. To use an agent, put [ompulse](https://github.com/noisegm/ompulse)'s `out` directory on your PATH before starting the terminal, then run `ompulse chat`.

For the macOS `bterm ctl lua`, `canvas` and `browser draw` commands, [build the Luau helpers](tools/term/native/live/README.md) first. Keep `BLOOD_LIVE_BIN` exported when running `bash build.sh`. The app bundles the bridge, interpreters and renderers and signs the executables. The terminal builds without these optional commands when no helper directory is supplied.

If macOS rejects the signature with “resource fork, Finder information, or similar detritus not allowed”, a synced folder may have tagged the app during the build. Use a fresh local build directory outside that folder.

```sh
export HSM_TERM_WORK="$(mktemp -d)"
BLOOD_SRC="$PWD/.deps/blood" bash build.sh
codesign --verify --deep --strict "$HSM_TERM_WORK/Blood Terminal.app"
```

Read the [terminal guide](tools/term/README.md), [session guide](tools/keep/README.md) and [file viewer guide](tools/look/README.md). The [iOS](tools/ios/README.md) and [Android](tools/android/README.md) clients are separate builds. The optional Company OS panel requires its own service. Set `HSM_COMPANY_OS_REPO` only for a trusted installation.

## Film export

For the movie and timeline tests, put `ffmpeg`, `ffprobe` and `lua` on your PATH. Text overlays need FFmpeg’s `drawtext` filter. Check for it with `ffmpeg -hide_banner -filters | grep drawtext`. If nothing matches, use an FFmpeg build that includes the filter. Film scripts use Lua. Window plugins use Luau.

## Compatibility

Remote WebSocket sessions and resize requests use Blood 0.0.30’s `tls.Unaudited` provider, as in upstream bterm. Treat those remote features as experimental.

Theme tables have been compared against Tern 1.0.7. Window plugins, surface rendering and the film cache format still differ. Use the [recording converter](tools/term/README.md#exchange-recordings-with-tern) to exchange Tern 1.0.7 takes and numbered PNG caches. It preserves frame times and viewport sizes. Pass `--layers layers.zip` on both conversions to keep editable base images, layers, anchors and ground colors. The terminal itself displays flattened previews.

The [component manual](tools/term/README.md) includes optional integrations from the original development environment. Those programs and services are separate from this source release.

## License and attribution

The first-party code is released under the [MIT License](LICENSE). See [NOTICE](NOTICE) for attribution. [Third-party notices](licenses/) retain their original terms. This independent port is unaffiliated with the upstream project.
