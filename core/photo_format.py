"""
LockTrace photo format
======================
Reads the format and size of an uploaded photo from its bytes, without decoding it.
"""
from typing import Any, Dict, Optional, Tuple

from core.consensus_rules import CR_PHOTO_MAX_BYTES, cr_photo_media

CODEC_WEBP = 0x02
CODEC_JPEG = 0x03
CODEC_NAMES = {CODEC_WEBP: "webp", CODEC_JPEG: "jpeg"}


class PhotoFormatError(ValueError):
    """The file cannot be published as a photo. The message is shown to the user."""


def detect_raw_codec(raw: bytes) -> Optional[int]:
    """Image format from the first bytes, or None. AVIF is not offered: hidden parts in it are hard to find."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) < 16:
        return None
    if raw[0:3] == b"\xff\xd8\xff" and raw[3] >= 0xC0:
        return CODEC_JPEG
    if raw[0:4] == b"RIFF" and raw[8:12] == b"WEBP" and raw[12:15] == b"VP8":
        return CODEC_WEBP
    return None


def extract_image_dimensions(raw: bytes, codec_id: int) -> Optional[Tuple[int, int]]:
    """
    Pure-stdlib binary dimension extractor for Pixel-Flood / Decompression Bomb defense.
    Parses JPEG SOF markers and WebP VP8 / VP8L / VP8X headers.
    """
    n = len(raw)
    if codec_id == CODEC_JPEG:
        pos = 2
        while pos + 4 <= n:
            if raw[pos] != 0xFF:
                break
            while pos < n and raw[pos] == 0xFF:
                pos += 1
            if pos >= n:
                break
            marker = raw[pos]
            pos += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if marker == 0xDA:  # SOS
                break
            if pos + 2 > n:
                break
            seg_len = int.from_bytes(raw[pos:pos + 2], "big")
            if seg_len < 2 or pos + seg_len > n:
                break
            if (0xC0 <= marker <= 0xCF) and marker not in (0xC4, 0xC8, 0xCC):
                if pos + 7 <= n:
                    h = int.from_bytes(raw[pos + 3:pos + 5], "big")
                    w = int.from_bytes(raw[pos + 5:pos + 7], "big")
                    return (w, h)
                return None
            pos += seg_len
        return None

    if codec_id == CODEC_WEBP and n >= 30:
        chunk_id = raw[12:16]
        if chunk_id == b"VP8X" and n >= 30:
            w = 1 + int.from_bytes(raw[24:27], "little")
            h = 1 + int.from_bytes(raw[27:30], "little")
            return (w, h)
        if chunk_id == b"VP8 " and n >= 30:
            # Keyframe signature 0x9D 0x01 0x2A at offset 23..26
            if raw[23:26] == b"\x9d\x01\x2a":
                w = int.from_bytes(raw[26:28], "little") & 0x3FFF
                h = int.from_bytes(raw[28:30], "little") & 0x3FFF
                return (w, h)
            return None
        if chunk_id == b"VP8L" and n >= 25:
            if raw[20] == 0x2F:
                bits = int.from_bytes(raw[21:25], "little")
                w = (bits & 0x3FFF) + 1
                h = ((bits >> 14) & 0x3FFF) + 1
                return (w, h)
            return None
        return None

    return None


def has_extra_data(raw: bytes, codec_id: int) -> bool:
    """
    True if the file holds anything besides the picture: camera or location data, comments, or bytes after its end.
    None of it is visible in the photo, and it could never be deleted from the blockchain.
    """
    n = len(raw)
    if codec_id == CODEC_WEBP:
        if n < 20:
            return True
        pos, end = 12, int.from_bytes(raw[4:8], "little") + 8
        if end != n:
            return True
        first_id = raw[12:16]
        first_size = int.from_bytes(raw[16:20], "little")
        first_pad = first_size % 2
        if pos + 8 + first_size + first_pad > end:
            return True
        if first_pad and raw[pos + 8 + first_size] != 0:
            return True
        if first_id in (b"VP8 ", b"VP8L"):
            return (pos + 8 + first_size + first_pad) != end
        if first_id != b"VP8X" or first_size != 10:
            return True
        flags = raw[20]
        if flags & (0x02 | 0x04 | 0x08):  # animation, XMP, EXIF
            return True
        pos = 12 + 8 + 10
        stage = 0  # 0: before ICCP, 1: after ICCP, 2: after ALPH, 3: after VP8/VP8L
        while pos < end:
            if pos + 8 > end:
                return True
            cid = raw[pos:pos + 4]
            csize = int.from_bytes(raw[pos + 4:pos + 8], "little")
            pad = csize % 2
            if pos + 8 + csize + pad > end:
                return True
            if pad and raw[pos + 8 + csize] != 0:
                return True
            if cid == b"ICCP":
                if stage >= 1 or not (flags & 0x20) or csize > 8192:
                    return True
                stage = 1
            elif cid == b"ALPH":
                if stage >= 2 or not (flags & 0x10):
                    return True
                stage = 2
            elif cid in (b"VP8 ", b"VP8L"):
                if stage >= 3:
                    return True
                stage = 3
            else:
                return True
            pos += 8 + csize + pad
        return pos != end or stage != 3

    if n < 4 or raw[0:2] != b"\xff\xd8":
        return True
    pos = 2
    saw_sos = False
    icc_bytes = 0
    while pos + 1 < n and raw[pos] == 0xFF:
        while pos < n and raw[pos] == 0xFF:
            pos += 1
        if pos >= n:
            return True
        marker = raw[pos]
        pos += 1
        if marker == 0xD9:  # EOI: valid only after at least one scan and with zero trailing bytes
            return (not saw_sos) or (pos != n)
        if marker == 0xDA:  # SOS: scan through entropy-coded data to the next real marker (handles multi-SOS progressive JPEGs)
            saw_sos = True
            while True:
                ff = raw.find(b"\xff", pos)
                if ff < 0:
                    return True
                pos = ff
                while pos < n and raw[pos] == 0xFF:
                    pos += 1
                if pos >= n:
                    return True
                nxt = raw[pos]
                if nxt == 0x00 or (0xD0 <= nxt <= 0xD7):
                    pos += 1
                    continue
                pos -= 1
                break
            continue
        if marker < 0xC0 or (0xD0 <= marker <= 0xD8) or marker >= 0xF0:
            return True
        if pos + 2 > n:
            return True
        seg_len = int.from_bytes(raw[pos:pos + 2], "big")
        if seg_len < 2 or pos + seg_len > n:
            return True
        data = raw[pos + 2:pos + seg_len]
        if 0xE0 <= marker <= 0xEF:
            if marker == 0xE0:
                color_info = len(data) == 14 and data.startswith(b"JFIF\x00") and data[12:14] == b"\x00\x00"
            elif marker == 0xE2:
                icc_bytes += len(data)
                color_info = len(data) >= 14 and data.startswith(b"ICC_PROFILE\x00") and icc_bytes <= 8192
            elif marker == 0xEE:
                color_info = len(data) == 12 and data.startswith(b"Adobe")
            else:
                color_info = False
            if not color_info:
                return True
        pos += seg_len
    return True


def describe_photo(raw: bytes, media_id: str) -> Dict[str, Any]:
    """The on-chain description of a photo file. Raises PhotoFormatError if it cannot be published."""
    if len(raw) > CR_PHOTO_MAX_BYTES:
        raise PhotoFormatError(f"The photo is larger than {CR_PHOTO_MAX_BYTES // 1024} KB.")
    codec = detect_raw_codec(raw)
    if codec is None:
        raise PhotoFormatError("Only JPEG and WebP photos can be published.")
    if has_extra_data(raw, codec):
        raise PhotoFormatError("This file contains camera, location or other extra data. Please remove it before uploading.")
    size = extract_image_dimensions(raw, codec)
    media = {"id": media_id, "bytes": len(raw), "codec": CODEC_NAMES[codec], "w": (size or (0, 0))[0], "h": (size or (0, 0))[1]}
    if cr_photo_media({"media": media}) is None:
        raise PhotoFormatError("The photo has too many pixels or its size cannot be read.")
    return media
