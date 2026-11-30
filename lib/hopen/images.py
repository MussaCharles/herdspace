"""Images in the terminal for hopen --read, with the Kitty graphics protocol.

The reader sends each image to the terminal once, and then draws it with
Unicode placeholders: special characters that the terminal replaces with the
cells of the image. The placeholders are text, so a scroll moves them like
text, and Herdr passes them on like text. The reader never sends an image
again while you scroll. Ghostty and Kitty support this.

PNG goes to the terminal as it is. Another format (JPEG, GIF, WebP) needs a
PNG copy: sips makes it on macOS, and ImageMagick (magick) on Linux. Without
them, the reader shows the name of the image.
"""
import base64
import hashlib
import os
import random
import shutil
import struct
import subprocess

PLACEHOLDER = "\U0010EEEE"
# The marks for the row and the column of a placeholder, from the Kitty
# documentation (rowcolumn-diacritics.txt).
DIACRITICS = [chr(int(code, 16)) for code in (
    "0305 030D 030E 0310 0312 033D 033E 033F 0346 034A 034B 034C 0350 0351 0352 0357 035B 0363 0364 "
    "0365 0366 0367 0368 0369 036A 036B 036C 036D 036E 036F 0483 0484 0485 0486 0487 0592 0593 0594 "
    "0595 0597 0598 0599 059C 059D 059E 059F 05A0 05A1 05A8 05A9 05AB 05AC 05AF 05C4 0610 0611 0612 "
    "0613 0614 0615 0616 0617 0657 0658 0659 065A 065B 065D 065E 06D6 06D7 06D8 06D9 06DA 06DB 06DC "
    "06DF 06E0 06E1 06E2 06E4 06E7 06E8 06EB 06EC 0730 0732 0733 0735 0736 073A 073D 073F 0740 0741 "
    "0743 0745 0747 0749 074A 07EB 07EC 07ED 07EE 07EF 07F0 07F1 07F3 0816 0817 0818 0819 081B 081C "
    "081D 081E 081F 0820 0821 0822 0823 0825 0826 0827 0829 082A 082B 082C 082D 0951 0953 0954 0F82 "
    "0F83 0F86 0F87 135D 135E 135F 17DD 193A 1A17 1A75 1A76 1A77 1A78 1A79 1A7A 1A7B 1A7C 1B6B 1B6D "
    "1B6E 1B6F 1B70 1B71 1B72 1B73 1CD0 1CD1 1CD2 1CDA 1CDB 1CE0 1DC0 1DC1 1DC3 1DC4 1DC5 1DC6 1DC7 "
    "1DC8 1DC9 1DCB 1DCC 1DD1 1DD2 1DD3 1DD4 1DD5 1DD6 1DD7 1DD8 1DD9 1DDA 1DDB 1DDC 1DDD 1DDE 1DDF "
    "1DE0 1DE1 1DE2 1DE3 1DE4 1DE5 1DE6 1DFE 20D0 20D1 20D4 20D5 20D6 20D7 20DB 20DC 20E1 20E7 20E9 "
    "20F0 2CEF 2CF0 2CF1 2DE0 2DE1 2DE2 2DE3 2DE4 2DE5 2DE6 2DE7 2DE8 2DE9 2DEA 2DEB 2DEC 2DED 2DEE "
    "2DEF 2DF0 2DF1 2DF2 2DF3 2DF4 2DF5 2DF6 2DF7 2DF8 2DF9 2DFA 2DFB 2DFC 2DFD 2DFE 2DFF A66F A67C "
    "A67D A6F0 A6F1 A8E0 A8E1 A8E2 A8E3 A8E4 A8E5 A8E6 A8E7 A8E8 A8E9 A8EA A8EB A8EC A8ED A8EE A8EF "
    "A8F0 A8F1 AAB0 AAB2 AAB3 AAB7 AAB8 AABE AABF AAC1 FE20 FE21 FE22 FE23 FE24 FE25 FE26 10A0F 10A38 "
    "1D185 1D186 1D187 1D188 1D189 1D1AA 1D1AB 1D1AC 1D1AD 1D242 1D243 1D244"
).split()]


def png_size(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    return None


def size_of(path):
    """The (width, height) of the image in PATH in pixels, or None. It reads
    the header of a PNG, GIF, or JPEG file only."""
    try:
        with open(path, "rb") as f:
            head = f.read(32)
            if png_size(head):
                return png_size(head)
            if head[:6] in (b"GIF87a", b"GIF89a"):
                return struct.unpack("<HH", head[6:10])
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    marker = f.read(2)
                    if len(marker) < 2 or marker[0] != 0xFF:
                        return None
                    if marker[1] in (0xD8, 0x01) or 0xD0 <= marker[1] <= 0xD7:
                        continue
                    length = struct.unpack(">H", f.read(2))[0]
                    if 0xC0 <= marker[1] <= 0xCF and marker[1] not in (0xC4, 0xC8, 0xCC):
                        height, width = struct.unpack(">HH", f.read(5)[1:5])
                        return width, height
                    f.seek(length - 2, 1)
    except (OSError, struct.error):
        return None
    return None


def can_show(path):
    """True when the reader can send the image of PATH: a PNG file, or another
    format when sips or ImageMagick can make a PNG copy."""
    try:
        with open(path, "rb") as f:
            if png_size(f.read(32)):
                return True
    except OSError:
        return False
    return bool(shutil.which("sips") or shutil.which("magick"))


def png_copy(path, cache):
    """A PNG file with the image of PATH: PATH itself, or a copy in CACHE.
    None when no program can make the copy."""
    try:
        with open(path, "rb") as f:
            if png_size(f.read(32)):
                return path
        stat = os.stat(path)
    except OSError:
        return None
    key = hashlib.sha256(f"{os.path.realpath(path)}:{stat.st_mtime_ns}:{stat.st_size}".encode()).hexdigest()[:24]
    target = os.path.join(cache, key + ".png")
    if os.path.isfile(target):
        return target
    os.makedirs(cache, exist_ok=True)
    if shutil.which("sips"):
        command = ["sips", "-s", "format", "png", path, "--out", target]
    elif shutil.which("magick"):
        command = ["magick", path + "[0]", target]
    else:
        return None
    try:
        subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return target if os.path.isfile(target) else None


def box(size, width, max_rows, cell, px_width=0):
    """The (cols, rows) of an image of SIZE pixels in a space WIDTH cells wide,
    at most MAX_ROWS high. CELL is the (width, height) of a cell in pixels.
    PX_WIDTH is the width that the HTML asks for, if any."""
    if not size or not size[0] or not size[1]:
        return None
    px_w, px_h = size
    if px_width and px_width < px_w:
        px_w, px_h = px_width, px_h * px_width / px_w
    cell_w, cell_h = cell
    cols = max(1, min(width, round(px_w / cell_w)))
    rows = max(1, round(cols * cell_w * px_h / px_w / cell_h))
    if rows > max_rows:
        rows = max_rows
        cols = max(1, min(width, round(rows * cell_h * px_w / px_h / cell_w)))
    if cols > len(DIACRITICS):
        return None
    return cols, min(rows, len(DIACRITICS))


def rows_of(image_id, cols, rows):
    """The placeholder text of each row of an image: the color code with the
    image id, then one placeholder per cell. Only the first cell names its
    row and column. The next cells of the row follow from it."""
    color = "\033[38;2;%d;%d;%dm" % ((image_id >> 16) & 255, (image_id >> 8) & 255, image_id & 255)
    return [color + PLACEHOLDER + DIACRITICS[r] + DIACRITICS[0] + PLACEHOLDER * (cols - 1) + "\033[39m"
            for r in range(rows)]


class Terminal:
    """The images that this reader sent to the terminal."""

    def __init__(self, write, cache):
        self.write, self.cache = write, cache
        self.sent = {}
        self.next_id = random.randint(0x100000, 0xEFFFFF)

    def image_id(self, path, cols, rows):
        """The id of the image of PATH at COLS x ROWS. The first call sends the
        image and makes its virtual placement. None if it cannot be sent."""
        key = (path, cols, rows)
        if key in self.sent:
            return self.sent[key]
        png = png_copy(path, self.cache)
        data = None
        if png:
            try:
                with open(png, "rb") as f:
                    data = base64.standard_b64encode(f.read())
            except OSError:
                data = None
        if not data:
            self.sent[key] = None
            return None
        image_id = self.next_id
        self.next_id += 1
        out = []
        for start in range(0, len(data), 4096):
            chunk = data[start:start + 4096].decode()
            more = 1 if start + 4096 < len(data) else 0
            if start == 0:
                out.append(f"\033_Ga=T,U=1,f=100,t=d,q=2,i={image_id},c={cols},r={rows},m={more};{chunk}\033\\")
            else:
                out.append(f"\033_Gm={more};{chunk}\033\\")
        self.write("".join(out))
        self.sent[key] = image_id
        return image_id

    def clear(self):
        """Free the images of this reader in the terminal."""
        self.write("".join(f"\033_Ga=d,d=I,q=2,i={i}\033\\" for i in self.sent.values() if i))
        self.sent = {}
