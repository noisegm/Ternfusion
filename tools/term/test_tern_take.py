import getpass
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image
import xxhash

from tern_take import FOOTER, FRAME_INFO, MAGIC, Index, pack, unpack


class TakeTest(unittest.TestCase):
    def setUp(self):
        self.zip = io.BytesIO()
        with zipfile.ZipFile(self.zip, "w") as archive:
            for n, color in enumerate(["red", "blue", "red"]):
                frame = Image.new("RGBA", (257, 130), color)
                frame.putpixel((256, 129), (13, 17, 19, 0))
                with archive.open(f"{n}.png", "w") as out:
                    frame.save(out, format="PNG")
        self.take = io.BytesIO()
        pack(self.zip, self.take, 0.25)

    def test_tiles_and_timing(self):
        index = Index(self.take)
        self.assertEqual([f[0] for f in index.frames], [0, 0.25, 0.5])
        self.assertEqual(len(index.images), 2)
        self.assertEqual(len(index.tiles), 8)
        restored = io.BytesIO()
        unpack(self.take, restored)
        with zipfile.ZipFile(self.zip) as before, zipfile.ZipFile(restored) as after:
            self.assertEqual(before.namelist(), after.namelist())
            for name in before.namelist():
                with before.open(name) as a, after.open(name) as b:
                    self.assertEqual(Image.open(a).tobytes(), Image.open(b).tobytes())

    def test_variable_beats_and_css_viewport_survive_zip(self):
        times = (0.0, 0.125, 0.75)
        with zipfile.ZipFile(self.zip, "a") as archive:
            for info, time in zip(archive.infolist(), times):
                info.comment = FRAME_INFO.pack(MAGIC, time, 128.5, 65)
            archive.comment = b"test"
        native, cache, restored = io.BytesIO(), io.BytesIO(), io.BytesIO()
        pack(self.zip, native)
        unpack(native, cache)
        pack(cache, restored)
        self.assertEqual([f[:3] for f in Index(restored).frames],
                         [(t, 128.5, 65) for t in times])
        override = io.BytesIO()
        pack(cache, override, 0.5)
        self.assertEqual([f[0] for f in Index(override).frames], [0, 0.5, 1])

    def layered_take(self):
        # Mirror the 129x2 placement fixture from Tern v1.0.7 archive.rs.
        # Add a ground color and construct the Postcard frames independently
        # of the converter's named map writer.
        cache, native = io.BytesIO(), io.BytesIO()
        image = Image.new("RGBA", (129, 2), (10, 20, 30, 0))
        with zipfile.ZipFile(cache, "w") as archive:
            for i in range(2):
                with archive.open(f"{i}.png", "w") as entry:
                    image.save(entry, "PNG")
                image.putpixel((128, 1), (255, 0, 0, 128))
        pack(cache, native)
        first, changed = (frame[3] for frame in Index(native).frames)
        data = native.getvalue()
        _, size, _ = FOOTER.unpack(data[-FOOTER.size:])
        start = len(data) - FOOTER.size - size
        # Two plain frames precede the image and tile tables.
        tables = data[start + 1 + 2 * (16 + 16 + 3):-FOOTER.size]
        rect = struct.pack("<4f", 20, 30, 4, 5)
        button = b"\x01\x06button"
        index = (b"\x03" + struct.pack("<dff", 1, 129, 2) + first + bytes(3)
                 + struct.pack("<dff", 3, 129, 2) + changed + button + rect
                 + button + first + rect + button + bytes([10, 20, 30, 255])
                 + struct.pack("<dff", 7, 129, 2) + changed + bytes(3) + tables)
        return io.BytesIO(data[:start] + index + FOOTER.pack(
            MAGIC, len(index), xxhash.xxh3_64_intdigest(index)))

    def test_layered_take_round_trip(self):
        take = self.layered_take()
        previews, sidecar, restored = io.BytesIO(), io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(sidecar, "w") as layers:
            unpack(take, previews, layers)
        with zipfile.ZipFile(previews) as cache:
            self.assertEqual(cache.namelist(), ["0.png", "1.png", "2.png"])
        with zipfile.ZipFile(sidecar) as layers:
            self.assertEqual(len(layers.namelist()), 5)
            pack(previews, restored, layers=layers)
        self.assertEqual(take.getvalue(), restored.getvalue())
        result = Index(restored)
        self.assertEqual(len(result.tiles), 3)
        self.assertEqual(result.frames[1][4]["button"],
                         (result.frames[0][3], (20, 30, 4, 5)))
        self.assertEqual(result.frames[1][5]["button"], (20, 30, 4, 5))
        self.assertEqual(result.frames[1][6]["button"], bytes([10, 20, 30, 255]))

    def test_edit_layer_and_retime(self):
        take = self.layered_take()
        previews, sidecar, edited, restored = (io.BytesIO() for _ in range(4))
        with zipfile.ZipFile(sidecar, "w") as layers:
            unpack(take, previews, layers)
        with zipfile.ZipFile(sidecar) as src, zipfile.ZipFile(edited, "w") as dst:
            meta = json.loads(src.read("1.json"))
            image, rect = meta["layers"]["button"]
            rect[:] = [2, 1, 1, 1]
            for name in src.namelist():
                if name == "1.json":
                    dst.writestr(name, json.dumps(meta))
                elif name == image + ".png":
                    with dst.open(name, "w") as out:
                        Image.new("RGBA", (129, 2), "lime").save(out, "PNG")
                else:
                    dst.writestr(name, src.read(name))
        with zipfile.ZipFile(edited) as layers:
            pack(previews, restored, interval=0.5, layers=layers)
        result = Index(restored)
        self.assertEqual([f[0] for f in result.frames], [0, 0.5, 1])
        frame = result.frames[1]
        self.assertNotEqual(frame[4]["button"][0].hex(), image)
        self.assertEqual(result.flatten(frame).getpixel((2, 1)), (0, 255, 0, 255))
        self.assertEqual(result.image(frame[3]).getpixel((2, 1)), (10, 20, 30, 0))

    def test_wrong_layer_archive(self):
        previews, sidecar = io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(sidecar, "w") as layers:
            unpack(self.layered_take(), previews, layers)
        with zipfile.ZipFile(sidecar) as layers:
            with self.assertRaisesRegex(ValueError, "does not match"):
                pack(self.zip, io.BytesIO(), layers=layers)

    @unittest.skipUnless(os.environ.get("TERN_BIN"), "set TERN_BIN to compare with Tern")
    def test_tern_recut(self):
        """Render a real layer in Tern, then let Tern recut only the rebuilt take."""
        tern = Path(os.environ["TERN_BIN"]).resolve()
        converter = Path(__file__).resolve().with_name("tern_take.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            cache = root / "cache"
            cache.mkdir(mode=0o700)
            project = root / "compare.lua"
            project.write_text("""
local movie = film {bpm = 120, fps = 4, width = 640, height = 400}
local take = movie:take('commands', {width = 640, height = 400, dark = true})
take:before('ready'):track('palette', '#pal .cmdk')
take:at(0.25):key('Meta+k'):finish(1)
movie:shot('commands', 0, 1, {lifts = {film.lift('palette', 0.5, 0.5, 44)}})
return movie
""", encoding="utf8")

            def render(mode, output):
                env = {"HOME": str(home), "SHELL": "/bin/sh", "LANG": "en_US.UTF-8",
                       "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "USER": getpass.getuser()}
                subprocess.run([tern, "film", project, "--still", "0.75", "--cache", cache,
                                "--out", output, mode], env=env, cwd=root, check=True, timeout=90)

            render("--fresh", "before.png")
            take, = cache.rglob("take.bin")
            original = take.rename(root / "original.bin")
            for source, dest in [(original, "frames.zip"), ("frames.zip", take)]:
                subprocess.run([sys.executable, converter, source, dest, "--layers", "layers.zip"],
                               cwd=root, check=True, timeout=60)
            with original.open("rb") as src, take.open("rb") as dst:
                before, after = Index(src), Index(dst)
                self.assertTrue(any("palette" in frame[4] for frame in before.frames))
                self.assertEqual(before.frames, after.frames)
                self.assertEqual(before.images.keys(), after.images.keys())
                for key in before.images:
                    self.assertEqual(before.image(key).tobytes(), after.image(key).tobytes())
            render("--recut", "after.png")
            with Image.open(root / "before.png") as a, Image.open(root / "after.png") as b:
                self.assertEqual(a.size, b.size)
                self.assertEqual(a.convert("RGBA").tobytes(), b.convert("RGBA").tobytes())

    def test_index_corruption(self):
        data = bytearray(self.take.getvalue())
        data[-25] ^= 1
        with self.assertRaisesRegex(ValueError, "damaged index"):
            Index(io.BytesIO(data))


if __name__ == "__main__":
    unittest.main()
