"""Generate the Viper's seamless RGBA beam texture with the standard library."""

import struct
import zlib
from pathlib import Path


def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def main():
    width, height = 8, 9
    edge_alpha = (255, 230, 140, 55, 0)
    center = height // 2
    rows = []
    for y in range(height):
        distance = abs(y - center)
        pixel = bytes((255, 255, 255, 255) if distance == 0 else (166, 255, 0, edge_alpha[distance]))
        rows.append(b"\x00" + pixel * width)

    png = b"\x89PNG\r\n\x1a\n"
    png += png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += png_chunk(b"IDAT", zlib.compress(b"".join(rows)))
    png += png_chunk(b"IEND", b"")

    output = Path(__file__).resolve().parents[1] / "assets/images/fx/viper_laser.png"
    output.write_bytes(png)


if __name__ == "__main__":
    main()
