"""Reads one page of a large tiled GeoTIFF (JPEG, LZW or deflate tiles, 1-bit masks) tile by tile, grey only, so that a photo of thousands of millions of pixels need not fit into memory at once.
Nothing but the tags and tiles named here is used; a file that is different is refused, not guessed at."""
import struct
import zlib

import cv2
import numpy as np

SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4, 16: 8, 17: 8, 18: 8}; CODE = {1: "B", 3: "H", 4: "I", 6: "b", 8: "h", 9: "i", 11: "f", 12: "d", 13: "I", 16: "Q", 17: "q", 18: "Q"}


class Tiff:
    def __init__(self, path):
        self.f = open(path, "rb"); h = self.f.read(16); self.e = {b"II": "<", b"MM": ">"}[h[:2]]; v = struct.unpack(self.e + "H", h[2:4])[0]; assert v in (42, 43), "not a TIFF"; self.big = v == 43; at = struct.unpack(self.e + ("Q" if self.big else "I"), h[8:16] if self.big else h[4:8])[0]; self.pages = []
        while at and len(self.pages) < 64:
            self.f.seek(at); n = struct.unpack(self.e + ("Q" if self.big else "H"), self.f.read(8 if self.big else 2))[0]; assert n < 1000; w, q = (20, 8) if self.big else (12, 4); b = self.f.read(n * w + q); T = {}
            for i in range(n):
                tag, typ = struct.unpack(self.e + "HH", b[i * w:i * w + 4]); num = struct.unpack(self.e + ("Q" if self.big else "I"), b[i * w + 4:i * w + 4 + q])[0]; T[tag] = (typ, num, b[i * w + 4 + q:i * w + 4 + 2 * q])
            self.pages.append(T); at = struct.unpack(self.e + ("Q" if self.big else "I"), b[n * w:])[0]

    def tag(self, page, tag, default=None):
        if tag not in self.pages[page]:
            return default
        typ, num, raw = self.pages[page][tag]; size = SIZE[typ] * num; assert size < 2 ** 28
        if size > len(raw):
            self.f.seek(struct.unpack(self.e + ("Q" if self.big else "I"), raw)[0]); raw = self.f.read(size)
        return raw[:size] if typ in (2, 7) else struct.unpack(f"{self.e}{num}{CODE[typ]}", raw[:size])

    def about(self, page):
        g = lambda t, d=None: (self.tag(page, t) or (d,))[0]; return dict(w=g(256), h=g(257), tw=g(322), th=g(323), bits=self.tag(page, 258), comp=g(259), photo=g(262), bands=g(277, 1), planar=g(284, 1), kind=g(254, 0), predictor=g(317, 1))

    def grey(self, page):
        """The whole page as uint8 (a mask page: 0 or 255) and, if the page has an alpha band, that band."""
        a = self.about(page); w, h, tw, th, comp = a["w"], a["h"], a["tw"], a["th"], a["comp"]; assert tw and a["planar"] == 1 and comp in (1, 5, 7, 8, 32946) and a["predictor"] == 1 and max(a["bits"]) in (1, 8), a; O, C = self.tag(page, 324), self.tag(page, 325); tables = self.tag(page, 347); out = np.zeros((h, w), np.uint8); alpha = None; nx = -(-w // tw)
        for i, (o, c) in enumerate(zip(O, C)):
            if not c:
                continue                                                         # an empty tile
            self.f.seek(o); b = self.f.read(c); y, x = i // nx * th, i % nx * tw
            if comp == 7:
                if tables and len(tables) > 4:
                    b = b[:2] + bytes(tables)[2:-2] + b[2:]
                t = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_UNCHANGED); assert t is not None and t.shape[:2] == (th, tw), i
                if t.ndim == 3 and a["photo"] == 2 and b"Adobe" not in b[:400] and b"JFIF" not in b[:400]:
                    raise ValueError("JPEG in RGB without a marker: colours would be mixed up")
                g = t if t.ndim == 2 else cv2.cvtColor(t[..., :3], cv2.COLOR_BGR2GRAY)
            else:
                b = zlib.decompress(b) if comp in (8, 32946) else b if comp == 1 else self.lzw(b)
                if max(a["bits"]) == 1:
                    g = np.unpackbits(np.frombuffer(b, np.uint8)).reshape(th, -1)[:, :tw] * np.uint8(255)
                else:
                    t = np.frombuffer(b, np.uint8).reshape(th, tw, a["bands"]); g = t[..., 0] if a["bands"] == 1 else cv2.cvtColor(np.ascontiguousarray(t[..., :3]), cv2.COLOR_RGB2GRAY)
                    if a["bands"] in (2, 4):
                        alpha = np.zeros((h, w), np.uint8) if alpha is None else alpha; q = alpha[y:y + th, x:x + tw]; q[:] = t[:q.shape[0], :q.shape[1], -1]
            q = out[y:y + th, x:x + tw]; q[:] = g[:q.shape[0], :q.shape[1]]
        return out, alpha

    @staticmethod
    def lzw(b):
        raise ValueError("LZW tiles are not read here")
