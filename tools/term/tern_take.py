"""Convert Tern 1.0.7 take.bin captures and Ternfusion numbered PNG caches.

The STNTAKE2 layout follows stencil-hq/tern lib/film/src/archive.rs.
Use a new output file. The numbered PNGs are flat previews. Pass --layers
in both directions to preserve the editable content in a separate ZIP.
"""
import argparse
from contextlib import contextmanager, nullcontext
import io
import json
import math
from pathlib import Path
import struct
import zipfile

from PIL import Image
import xxhash
import zstandard as zstd


SIDE = 128
FOOTER = struct.Struct("<8sQQ")
MAGIC = b"STNTAKE2"
# Per-entry comments carry Tern's timing and CSS viewport without introducing
# extra members. The native ZIP reader expects exactly one PNG per member.
FRAME_INFO = struct.Struct("<8sdff")


def digest(data):
    return xxhash.xxh3_128_intdigest(data).to_bytes(16, "little")


def uint(n):
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def regions(w, h):
    for y in range(0, h, SIDE):
        for x in range(0, w, SIDE):
            yield x, y, min(x + SIDE, w), min(y + SIDE, h)


def check(condition, message):
    if not condition:
        raise ValueError(message)


class Index:
    """Read the subset of Postcard used for the Tern capture index."""

    def __init__(self, src):
        end = src.seek(-FOOTER.size, 2)
        magic, size, checksum = FOOTER.unpack(src.read())
        check(magic == MAGIC and size <= min(end, 256 << 20), "invalid take footer")
        src.seek(end - size)
        data = src.read(size)
        check(xxhash.xxh3_64_intdigest(data) == checksum, "damaged index")
        self.data = io.BytesIO(data)
        self.frames = []
        previous = -math.inf
        for _ in range(self.number()):
            time, w, h = struct.unpack("<dff", self.read(16))
            check(all(map(math.isfinite, (time, w, h))) and time >= previous
                  and min(w, h) > 0, "invalid frame")
            previous = time
            base = self.read(16)
            anchors = {self.name(): self.rect() for _ in range(self.number())}
            layers = {self.name(): (self.read(16), self.rect())
                      for _ in range(self.number())}
            grounds = {self.name(): self.read(4) for _ in range(self.number())}
            self.frames.append((time, w, h, base, layers, anchors, grounds))
        check(self.frames, "empty take")
        self.images = {}
        for _ in range(self.number()):
            key = self.read(16)
            w, h, n = self.number(), self.number(), self.number()
            check(0 < w * h <= Image.MAX_IMAGE_PIXELS, "invalid raster dimensions")
            check(n == ((w + 127) // SIDE) * ((h + 127) // SIDE), "invalid tile count")
            self.images[key] = (w, h, [self.number() for _ in range(n)])
        self.tiles = []
        start = 0
        for _ in range(self.number()):
            key, stop = self.read(16), self.number()
            check(0 < stop - start <= 66000, "invalid tile extent")
            self.tiles.append((start, stop, key))
            start = stop
        check(start == end - size and not self.data.read(1), "invalid take length")
        for _, _, ids in self.images.values():
            check(max(ids) < len(self.tiles), "invalid tile reference")
        for _, _, _, base, layers, _, _ in self.frames:
            check(base in self.images and all(key in self.images for key, _ in layers.values()),
                  "missing frame image")
        self.src = src

    def read(self, n):
        data = self.data.read(n)
        check(len(data) == n, "truncated take index")
        return data

    def number(self):
        n = 0
        for shift in range(0, 64, 7):
            b = self.read(1)[0]
            n |= (b & 127) << shift
            if b < 128:
                return n
        raise ValueError("invalid integer")

    def name(self):
        return self.read(self.number()).decode("utf8")

    def rect(self):
        rect = struct.unpack("<4f", self.read(16))
        check(all(map(math.isfinite, rect)), "invalid rectangle")
        return rect

    def image(self, key):
        w, h, ids = self.images[key]
        out = Image.new("RGBA", (w, h))
        decoder = zstd.ZstdDecompressor()
        for box, tile in zip(regions(w, h), ids):
            x, y, right, bottom = box
            size = (right - x, bottom - y)
            start, stop, expected = self.tiles[tile]
            self.src.seek(start)
            blob = self.src.read(stop - start)
            n = size[0] * size[1] * 4
            check(zstd.frame_content_size(blob) in (n, -1), "invalid tile size")
            raw = decoder.decompress(blob, max_output_size=n)
            check(len(raw) == n and digest(raw) == expected, "damaged tile")
            out.paste(Image.frombytes("RGBA", size, raw), box)
        return out

    def flatten(self, frame):
        _, w, h, base, layers, _, _ = frame
        image = self.image(base)
        sx, sy = image.width / w, image.height / h
        for key, (x, y, width, height) in layers.values():
            size = (round(width * sx), round(height * sy))
            if min(size) <= 0:
                continue
            check(size[0] * size[1] <= Image.MAX_IMAGE_PIXELS, "oversized layer")
            layer = self.image(key).resize(size)
            image.alpha_composite(layer, (round(x * sx), round(y * sy)))
        return image


def image_key(image):
    return digest(struct.pack("<II", *image.size) + image.tobytes())


def unpack(src, dst, layers=None):
    take = Index(src)
    written = set()
    with zipfile.ZipFile(dst, "w") as archive:
        for i, frame in enumerate(take.frames):
            info = zipfile.ZipInfo(f"{i}.png")
            info.comment = FRAME_INFO.pack(MAGIC, *frame[:3])
            preview = take.flatten(frame)
            with archive.open(info, "w") as output:
                preview.save(output, format="PNG")
            if layers is None:
                continue
            _, _, _, base, named, anchors, grounds = frame
            # Only generated image IDs become filenames. A name can include '/'.
            for key in [base, *(k for k, _ in named.values())]:
                path = f"{key.hex()}.png"
                if key not in written:
                    with layers.open(path, "w") as output:
                        take.image(key).save(output, format="PNG")
                    written.add(key)
            metadata = {
                "preview": image_key(preview).hex(),
                "base": base.hex(),
                "anchors": anchors,
                "layers": {name: [key.hex(), rect] for name, (key, rect) in named.items()},
                "grounds": {name: list(color) for name, color in grounds.items()},
            }
            layers.writestr(f"{i}.json", json.dumps(metadata, indent=2))


def encode_map(entries, encode):
    buf = bytearray(uint(len(entries)))
    for name, value in sorted(entries.items()):
        text = name.encode("utf8")
        buf += uint(len(text)) + text + encode(value)
    return buf


def rectangle(rect):
    check(len(rect) == 4 and all(map(math.isfinite, rect)), "invalid rectangle")
    return struct.pack("<4f", *rect)


def read_png(archive, name):
    with archive.open(name) as entry:
        return Image.open(entry, formats=["PNG"]).convert("RGBA")


def pack(src, dst, interval=None, layers=None):
    if interval is not None:
        check(math.isfinite(interval) and interval > 0, "invalid time between frames")
    encoder = zstd.ZstdCompressor()
    images, tiles = {}, {}

    def store(image):
        key = image_key(image)
        if key not in images:
            w, h = image.size
            ids = []
            for box in regions(w, h):
                raw = image.crop(box).tobytes()
                tile = digest(raw)
                if tile not in tiles:
                    dst.write(encoder.compress(raw))
                    tiles[tile] = (len(tiles), dst.tell())
                ids.append(tiles[tile][0])
            images[key] = uint(w) + uint(h) + uint(len(ids)) + b"".join(map(uint, ids))
        return key

    # Editing one shared PNG updates all references to that image. Recompute
    # the content key instead of trusting the filename after an edit.
    keys = {}

    def raster(key):
        if key not in keys:
            check(len(key) == 32 and bytes.fromhex(key).hex() == key, "invalid image ID")
            keys[key] = store(read_png(layers, f"{key}.png"))
        return keys[key]

    with zipfile.ZipFile(src) as archive:
        count = len(archive.infolist())
        check(count > 0, "empty ZIP cache")
        index = bytearray(uint(count))
        previous = -math.inf
        for i in range(count):
            info = archive.getinfo(f"{i}.png")
            image = read_png(archive, info)
            time, width, height = i, *image.size
            if info.comment.startswith(MAGIC):
                check(len(info.comment) == FRAME_INFO.size, "damaged frame metadata")
                _, time, width, height = FRAME_INFO.unpack(info.comment)
            if interval is not None:
                time = i * interval
            check(all(map(math.isfinite, (time, width, height))) and time >= previous
                  and min(width, height) > 0, "invalid frame metadata")
            previous = time
            index += struct.pack("<dff", time, width, height)
            if layers is None:
                index += store(image) + bytes(3)
                continue
            meta = json.loads(layers.read(f"{i}.json"))
            check(meta["preview"] == image_key(image).hex(),
                  f"frame {i} does not match its layer archive")
            index += raster(meta["base"])
            index += encode_map(meta["anchors"], rectangle)
            index += encode_map(meta["layers"], lambda pair: raster(pair[0]) + rectangle(pair[1]))
            index += encode_map(meta["grounds"], lambda rgba: struct.pack("4B", *rgba))
    index += uint(len(images))
    for key, raster in images.items():
        index += key + raster
    index += uint(len(tiles))
    for key, (_, end) in tiles.items():
        index += key + uint(end)
    dst.write(index)
    dst.write(FOOTER.pack(MAGIC, len(index), xxhash.xxh3_64_intdigest(index)))


@contextmanager
def new_file(path):
    with path.open("xb") as output:
        try:
            path.chmod(0o600)
            yield output
        except Exception:
            path.unlink()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--interval", type=float, help="override capture times with a fixed number of beats per PNG")
    parser.add_argument("--layers", type=Path, help="write or read a separate ZIP of editable layers")
    args = parser.parse_args()
    with args.source.open("rb") as src, new_file(args.output) as dst:
        if zipfile.is_zipfile(src):
            with zipfile.ZipFile(args.layers) if args.layers else nullcontext() as layers:
                pack(src, dst, args.interval, layers)
        elif args.layers:
            with new_file(args.layers) as file, zipfile.ZipFile(file, "w") as layers:
                unpack(src, dst, layers)
        else:
            unpack(src, dst)


if __name__ == "__main__":
    main()
