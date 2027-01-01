# Ternfusion

A desktop terminal with persistent sessions, file browsing, Git changes and an integrated agent view.

Part of **[Stencil\[O-\]](https://github.com/noisegm/stencil-o)** · Source preview · Independent Blood port of [Tern](https://github.com/stencil-hq/tern)

## Build

Blood 0.0.26, Git, patch, Python 3 and the [platform build dependencies](tools/term/README.md). The build assembles the terminal patches against Blood 0.0.23 and uses the 0.0.26 compiler and libraries. Get the pinned compiler from [Blood releases](https://github.com/anomalyco/blood/releases). Run commands from the repository root. The first build may fetch locked dependencies.

Use an existing Blood source clone with both tags, or prepare one as follows.

```sh
git clone --filter=blob:none --no-checkout https://github.com/anomalyco/blood.git .deps/blood
BLOOD_SRC="$PWD/.deps/blood" bash build.sh
```

On macOS, open `tools/term/build/Blood Terminal.app`. On Linux, run `tools/term/build/app/bterm`. The build keeps the `bterm`, `look` and `keep` executable names so session discovery works. To use an agent, put [ompulse](https://github.com/noisegm/ompulse)'s `out` directory on your PATH before starting the terminal, then run `code-agent chat`.

Read the [terminal guide](tools/term/README.md), [session guide](tools/keep/README.md) and [file viewer guide](tools/look/README.md). The [iOS](tools/ios/README.md) and [Android](tools/android/README.md) clients are separate builds. The optional Company OS panel requires its own service. Set `HSM_COMPANY_OS_REPO` only for a trusted installation.

## Compatibility

Theme tables have been compared against Tern 1.0.7. Window plugins, surface rendering and the film cache format still differ. Native Tern takes cannot be opened as Blood ZIP frame caches.

The [component manual](tools/term/README.md) includes optional integrations from the original development environment. Those programs and services are separate from this source release.

## License and attribution

The first-party code is released under the [MIT License](LICENSE). See [NOTICE](NOTICE) for attribution. [Third-party notices](licenses/) retain their original terms. This independent port is unaffiliated with the upstream project.
