import io
import unittest
import zipfile

from PIL import Image

from tern_take import FRAME_INFO, MAGIC, Index, pack, unpack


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

    def test_index_corruption(self):
        data = bytearray(self.take.getvalue())
        data[-25] ^= 1
        with self.assertRaisesRegex(ValueError, "damaged index"):
            Index(io.BytesIO(data))


if __name__ == "__main__":
    unittest.main()
