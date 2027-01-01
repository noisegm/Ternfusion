# Live window helpers for Ternfusion and Blood Chat

The client uses macOS Python 3 in isolated mode to route requests outside
the terminal's server loop. The Luau worker keeps lexical state for a chat.
The AppKit helper renders PNGs offscreen. Both executables and the Luau
CLI are signed when packaging either app.

Build with the Luau 0.751 source archive from luau-lang/luau on GitHub.
Its SHA-256 is `d3646b335c301c2a178ebf4569d4e850941a98ae0a48c53e23d60ce002302112`.
Set `src` to the unpacked source directory and `obj` to an empty build
directory. Run from the repository root on macOS with CMake, Ninja and
the Xcode command line tools installed.

```sh
cmake -G Ninja -S "$src" -B "$obj" -DCMAKE_BUILD_TYPE=MinSizeRel -DLUAU_BUILD_TESTS=OFF
cmake --build "$obj" --target Luau.Repl.CLI -j 4
export BLOOD_LIVE_BIN="$obj/live"
bash tools/term/native/live/build.sh "$src" "$obj" "$BLOOD_LIVE_BIN"
```

For Ternfusion, run `bash build.sh` from the repository root in the same shell
with `BLOOD_SRC` pointing to the pinned Blood source checkout. The build uses
`BLOOD_LIVE_BIN` or looks for compiled helpers in `tools/term/native/live/bin`.

For Blood Chat, run `tools/term/session/build-chat.sh` in this environment. If the variable is unset the packager checks `native/live/bin`
and then the supplied base app for previously built helpers. Rebuild the
helpers after changing the C++ or Objective-C++ code. The packager always
copies the Python and Luau source from this checkout.
