"""Render the same scenarios in Tern and Ternfusion and compare every RGB pixel."""

import argparse
import json
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageChops


DARK = {
    "commands": "cmd+shift+p",
    "palette": "cmd+k",
    "settings": "cmd+,",
    "hosts": "ctrl+cmd+h",
    "files": "ctrl+cmd+e",
    "focus": "cmd+shift+e",
    "peek": "ctrl+alt+down",
    "find": "cmd+f",
    "new-tab": "cmd+t",
    "split-right": "cmd+d",
    "split-down": "cmd+shift+d",
    "scope-tab": "cmd+k tab",
    "commands-escape": "cmd+shift+p escape",
    "settings-escape": "cmd+, escape",
    "peek-escape": "ctrl+alt+down escape",
    "files-again": "ctrl+cmd+e ctrl+cmd+e",
    "focus-again": "ctrl+cmd+e cmd+shift+e",
}
LIGHT = {name: DARK[name] for name in ("commands", "settings")}


def compare(first, second):
    with Image.open(first) as a, Image.open(second) as b:
        if a.size != b.size:
            raise ValueError(f"size mismatch {first} {a.size} vs {second} {b.size}")
        diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
        red, green, blue = diff.split()
        same = ImageChops.lighter(red, ImageChops.lighter(green, blue)).histogram()[0]
        return a.width * a.height - same


def capture(exe, work, output, theme, scripts):
    home = output.parent / "home"
    home.mkdir(exist_ok=True)
    output.mkdir()
    env = dict(HOME=str(home), TERN_CONFIG_DIR=str(home / "tern"),
               USER=os.environ.get("USER", "tester"), SHELL="/bin/sh",
               LANG="en_US.UTF-8", PATH="/usr/bin:/bin:/usr/sbin:/sbin")
    subprocess.run([exe, "shot", scripts, "--out", output, "--theme", theme, "--flat"],
                   cwd=work, env=env, check=True, timeout=240)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tern", type=Path)
    parser.add_argument("bterm", type=Path)
    parser.add_argument("output", type=Path, help="new directory for all images and counts")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir()
    work = out / "project"
    for folder in ("src", "docs", "tests"):
        (work / folder).mkdir(parents=True)
    (work / "README.md").write_text("# Example project\n")
    (work / "src/main.blood").write_text("namespace example\n")
    (work / "data.json").write_text("[]\n")
    results = []
    for theme, size, cases in [("dark", "1040 680", DARK), ("light", "560 520", LIGHT)]:
        scripts = out / f"scripts-{theme}"
        scripts.mkdir()
        for name, keys in cases.items():
            wait = 800 if name.endswith("-again") else 500
            actions = "".join(f"key {key}\nwait {wait}\n" for key in keys.split())
            (scripts / f"{name}.txt").write_text(f"size {size} 1\n{actions}shot {name}\n")
        for label, exe in [("tern", args.tern), ("bterm", args.bterm), ("repeat", args.tern)]:
            (out / label).mkdir(exist_ok=True)
            capture(exe.resolve(strict=True), work, out / label / theme, theme, scripts)
        for name in cases:
            ref = name + ("-dark" if theme == "dark" else "") + ".png"
            original = out / "tern" / theme / ref
            results.append(dict(scene=name, theme=theme,
                                different=compare(original, out / "bterm" / theme / f"{name}.png"),
                                repeat=compare(original, out / "repeat" / theme / ref)))
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    exact = sum(row["different"] == 0 for row in results)
    print(f"{exact}/{len(results)} frames identical. See {out / 'results.json'}")
    return int(exact != len(results))


if __name__ == "__main__":
    raise SystemExit(main())
