// Exercise the actual embedded host. Set TERN_HELLO_WINDOW to Tern 1.0.7's
// app/tern-plugins/fixtures/hello/window.luau to compare the same fixture.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

const source = (file) =>
  readFileSync(join(import.meta.dirname, file + ".blood"), "utf8").split('r##"')[1].split('"##')[0];

test("window plugin registers scoped commands, styles and chrome", (t) => {
  const dir = mkdtempSync(join(tmpdir(), "window-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const fixture = process.env.TERN_HELLO_WINDOW;
  writeFileSync(join(dir, "window.luau"), fixture ? readFileSync(fixture) : `
    local tern = require("tern")
    tern.files.button({ id = "greet", title = "Hello files", run = function(files, cx)
      cx:toast("info", files.root, files.selection[1])
    end })
    tern.git.file_item({ id = "greet", title = "Hello file", run = function(file, cx)
      cx:toast("info", file.path)
    end })
    tern.git.line_item({ id = "greet", title = "Hello lines", run = function(lines, cx)
      cx:toast("info", lines.path, lines.side .. " " .. lines.from .. "-" .. lines.to)
    end })
    tern.on("window_start", function(cx) cx:toast("info", "start") end)
    tern.on("unload", function(cx) cx:toast("info", "unload") end)
    tern.on("editor_hover", function(ev, cx)
      assert(ev:read() == "word and word")
      assert(not ev:reply("   "))
      assert(ev:reply("first"))
    end)
    tern.on("editor_hover", function(ev) assert(not ev:reply("second")) end)
    tern.chrome.tab_title(function(tab) return tostring(tab.panes) .. " panes" end)
    tern.css("chrome", "#widgetbar { color: #f5c542; }")
  `);
  const run = (...args) => execFileSync("python3", [
    "-I", "-c", source("bt_luau_host"), source("bt_luau"), source("bt_luau_bundle"),
    "window.luau", ...args,
  ], { cwd: dir, env: { PATH: process.env.PATH, HOME: dir }, encoding: "utf8", timeout: 10000 });
  assert.match(run("list"), /files\.greet\tHello files/);
  assert.match(run("command", "files.greet", "/demo", "/demo/a.txt"), /demo.*a\.txt/);
  assert.match(run("command", "git.file.greet", "/demo", "a.txt"), /a\.txt/);
  assert.match(run("command", "git.line.greet", "/demo", "a.txt", "new", "2", "5"), /a\.txt.*new 2-5/);
  const hover = JSON.stringify({ word: "word", text: "word and word", position: { line: 1, character: 3 } });
  const reply = run("window", "event", "editor_hover", hover);
  if (fixture) {
    assert.match(reply, /\*\*word\*\* · line 2, column 4\s+2 uses in this file/);
  } else {
    assert.equal(reply.trim(), "first");
    assert.match(run("window", "event", "window_start"), /info: start/);
    assert.match(run("window", "event", "unload"), /info: unload/);
  }
  assert.match(run("window", "css", "chrome"), /#f5c542/);
  assert.match(run("window", "chrome", "tab_title", '{"panes":2}'), /2 panes/);
  if (fixture) {
    assert.match(run("command", "say_hi"), /Hello from a plugin/);
    assert.match(run("window", "route", "open", '{"path":"a.json"}'), /hello.counter/);
  }
});
