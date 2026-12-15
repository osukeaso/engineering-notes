"""A closed experiment on synthetic 2 x 1 RGBA8 PNGs. No file I/O."""
from io import BytesIO
from struct import pack
from zlib import compress, crc32

from PIL import Image


def chunk(kind: bytes, payload: bytes) -> bytes:
    return pack(">I", len(payload)) + kind + payload + pack(">I", crc32(kind + payload))


def png(samples: bytes, *, comment=False, level=6) -> bytes:
    header = pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0)
    row = b"\x00" + samples  # filter type 0, then two RGBA pixels
    return b"".join([
        b"\x89PNG\r\n\x1a\n",
        chunk(b"IHDR", header),
        chunk(b"tEXt", b"Comment\x00review") if comment else b"",
        chunk(b"IDAT", compress(row, level)),
        chunk(b"IEND", b""),
    ])


def observe(data: bytes, expected: bytes) -> tuple[bytes, ...]:
    with Image.open(BytesIO(data)) as image:
        if (image.size, image.mode) != ((2, 1), "RGBA"):
            raise ValueError("Unexpected dimensions or mode")
        rgba = image.tobytes()
        if rgba != expected:
            raise ValueError("Decoded samples differ from the fixture recipe")
        white = Image.new("RGBA", image.size, (255, 255, 255, 255))
        black = Image.new("RGBA", image.size, (0, 0, 0, 255))
        return (
            data,
            rgba,
            Image.alpha_composite(white, image).tobytes(),
            Image.alpha_composite(black, image).tobytes(),
        )


def main() -> None:
    original = bytes.fromhex("ffffff ff 000000 00")
    alpha = bytes.fromhex("ffffff 80 000000 00")
    hidden = bytes.fromhex("ffffff ff ff0000 00")
    baseline = observe(png(original), original)
    cases = [
        ("control", png(original), original, "YYYY"),
        ("comment", png(original, comment=True), original, "NYYY"),
        ("level 0", png(original, level=0), original, "NYYY"),
        ("alpha", png(alpha), alpha, "NNYN"),
        ("hidden red", png(hidden), hidden, "NNYY"),
    ]
    print("case         size  file  RGBA  white  black  pixel 0 over black")
    for label, data, samples, expected in cases:
        result = observe(data, samples)
        flags = "".join("Y" if a == b else "N" for a, b in zip(baseline, result, strict=True))
        if flags != expected:
            raise AssertionError(f"{label}: expected {expected}, got {flags}")
        f, r, w, b = flags
        print(f"{label:12} {len(data):4}  {f:6}{r:6}{w:7}{b:7}{result[3][:4].hex()}")


if __name__ == "__main__":
    main()
