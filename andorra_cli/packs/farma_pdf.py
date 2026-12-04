"""Parse the Govern's monthly on-duty pharmacy PDF into the ``farma`` JSON shape.

Standard library only: the roster PDF is small and machine-generated (WPS Writer),
so a narrow reader is enough. It inflates the FlateDecode streams, maps the CID
glyphs back to text through each font's ``/ToUnicode`` CMap, and places every glyph
with the font's ``/W`` widths. Glyphs drawn inside a table cell (a clipping
rectangle) are grouped per cell; free text (the Pas de la Casa block) is grouped
per line and split into columns at wide horizontal gaps.

Anything unexpected yields an empty roster, never an invented pharmacy.
"""
from __future__ import annotations

import re
import zlib

from . import farma

#: A clipping rectangle taller than this is a page/frame clip, not a table cell.
_CELL_MAX_HEIGHT = 100.0
#: Horizontal gap (pt) between glyphs that marks a word break...
_SPACE_GAP = 1.0
#: ...and the wider gap that separates two columns of free text.
_COLUMN_GAP = 6.0

_OBJ = re.compile(rb"(\d+)\s+\d+\s+obj\b(.*?)endobj", re.S)
_LEX = re.compile(
    rb"<([0-9A-Fa-f\s]*)>|(\((?:\\.|[^\\)])*\))|/([^\s/<>\[\]()]+)"
    rb"|([-+]?\d*\.?\d+)|([A-Za-z*'\"]+|\[|\])",
    re.S,
)
_HEX_PAIR = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")
_HEX_TRIPLE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")

#: Weekday names as they head each roster row.
_SETMANA = frozenset(
    {"dilluns", "dimarts", "dimecres", "dijous", "divendres", "dissabte", "diumenge"}
)


# --- low-level PDF reading ---------------------------------------------------

_Obj = tuple[bytes, "bytes | None"]


def _inflate(head: bytes, raw: bytes) -> bytes | None:
    if b"/FlateDecode" not in head:
        return raw
    try:
        return zlib.decompressobj().decompress(raw)
    except zlib.error:
        return None


def _objects(pdf: bytes) -> dict[int, _Obj]:
    """``{number: (dictionary, inflated stream or None)}``, object streams expanded."""
    objs: dict[int, _Obj] = {}
    for match in _OBJ.finditer(pdf):
        head, sep, rest = match.group(2).partition(b"stream")
        data = None
        if sep:
            raw = re.sub(rb"^\r?\n", b"", rest, count=1)
            data = _inflate(head, raw[: raw.rfind(b"endstream")])
        objs[int(match.group(1))] = (head, data)
    for head, data in list(objs.values()):
        first = re.search(rb"/First\s+(\d+)", head)
        if b"/ObjStm" in head and data and first:
            body = data[int(first.group(1)) :]
            pairs = [int(n) for n in re.findall(rb"\d+", data[: int(first.group(1))])]
            offsets = pairs[1::2] + [len(body)]
            for k, num in enumerate(pairs[0::2]):
                objs.setdefault(num, (body[offsets[k] : offsets[k + 1]], None))
    return objs


def _ref(head: bytes, key: bytes) -> int | None:
    match = re.search(rb"/" + key + rb"\s*(\d+)\s+\d+\s+R", head)
    return int(match.group(1)) if match else None


def _value(objs: dict, head: bytes, key: bytes) -> bytes:
    """The raw value of */key* in *head*, following one indirect reference."""
    num = _ref(head, key)
    if num is not None:
        return objs.get(num, (b"", None))[0]
    match = re.search(rb"/" + key + rb"\s*(\[[^\]]*(?:\][^\]/]*)*\]|[\d.]+)", head)
    return match.group(1) if match else b""


def _cmap(data: bytes) -> dict[int, str]:
    """A ``/ToUnicode`` CMap as ``{glyph code: text}``."""
    out: dict[int, str] = {}
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
        for code, text in _HEX_PAIR.findall(block):
            out[int(code, 16)] = bytes.fromhex(text.decode()).decode("utf-16-be", "replace")
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for lo, hi, base in _HEX_TRIPLE.findall(block):
            first, start = int(lo, 16), int(base, 16)
            for code in range(first, int(hi, 16) + 1):
                out[code] = chr(start + code - first)
    return out


def _cid_widths(spec: bytes) -> dict[int, float]:
    """A CIDFont ``/W`` array (``c [w...]`` and ``c1 c2 w`` forms)."""
    table: dict[int, float] = {}
    tokens = re.findall(rb"\[[^\]]*\]|[\d.]+", spec.strip()[1:-1])
    i = 0
    while i + 1 < len(tokens):
        first = int(float(tokens[i]))
        if tokens[i + 1].startswith(b"["):
            for k, value in enumerate(re.findall(rb"[\d.]+", tokens[i + 1])):
                table[first + k] = float(value)
            i += 2
        else:
            last, value = int(float(tokens[i + 1])), float(tokens[i + 2])
            for code in range(first, last + 1):
                table[code] = value
            i += 3
    return table


class _Font:
    """What text extraction needs from a font: decoding and glyph widths."""

    def __init__(self, objs: dict | None = None, head: bytes = b"") -> None:
        objs = objs or {}
        self.two_byte = b"/Type0" in head
        to_unicode = objs.get(_ref(head, b"ToUnicode"), (b"", None))[1]
        self.umap = _cmap(to_unicode or b"")
        self.default = 1000.0 if self.two_byte else 0.0
        self.widths: dict[int, float] = {}
        if self.two_byte:
            child = re.search(rb"\d+", _value(objs, head, b"DescendantFonts"))
            child_head = objs.get(int(child.group(0)), (b"", None))[0] if child else b""
            dw = re.search(rb"/DW\s+([\d.]+)", child_head)
            self.default = float(dw.group(1)) if dw else 1000.0
            self.widths = _cid_widths(_value(objs, child_head, b"W") or b"[]")
        else:
            first = re.search(rb"/FirstChar\s+(\d+)", head)
            values = re.findall(rb"[\d.]+", _value(objs, head, b"Widths"))
            base = int(first.group(1)) if first else 0
            self.widths = {base + k: float(v) for k, v in enumerate(values)}

    def codes(self, raw: bytes) -> list[int]:
        if self.two_byte:
            return [int.from_bytes(raw[i : i + 2], "big") for i in range(0, len(raw) - 1, 2)]
        return list(raw)

    def text(self, code: int) -> str:
        if code in self.umap:
            return self.umap[code]
        return "" if self.two_byte else bytes([code]).decode("cp1252", "replace")


def _fonts(objs: dict, page: bytes) -> dict[bytes, _Font]:
    """The page's fonts by resource name."""
    resources = _value(objs, page, b"Resources") if _ref(page, b"Resources") else page
    block = re.search(rb"/Font\s*<<(.*?)>>", resources, re.S)
    if block is None:
        num = _ref(resources, b"Font")
        block = re.search(rb"<<(.*?)>>", objs.get(num, (b"", None))[0], re.S)
    return {
        name: _Font(objs, objs.get(int(num), (b"", None))[0])
        for name, num in re.findall(
            rb"/([^\s/<>\[\]]+)\s*(\d+)\s+\d+\s+R", block.group(1) if block else b""
        )
    }


def _literal(raw: bytes) -> bytes:
    """Unescape a PDF literal string body."""
    escapes = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}

    def sub(match: re.Match) -> bytes:
        esc = match.group(1)
        if esc[:1].isdigit():
            return bytes([int(esc, 8) & 0xFF])
        return escapes.get(esc, esc if esc != b"\n" else b"")

    return re.sub(rb"\\([0-7]{1,3}|.)", sub, raw, flags=re.S)


class _Str(bytes):
    """A string operand (as opposed to a name, which is plain ``bytes``)."""


_Matrix = tuple[float, float, float, float, float, float]
_IDENTITY: _Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _mul(m: _Matrix, n: _Matrix) -> _Matrix:
    """The product ``m × n`` of two PDF matrices."""
    a, b, c, d, e, f = m
    p, q, r, s, t, u = n
    return (a * p + b * r, a * q + b * s, c * p + d * r, c * q + d * s,
            e * p + f * r + t, e * q + f * s + u)


def _point(m: _Matrix, x: float, y: float) -> tuple[float, float]:
    return x * m[0] + y * m[2] + m[4], x * m[1] + y * m[3] + m[5]


def _rect(m: _Matrix, x: float, y: float, w: float, h: float) -> tuple:
    """A rectangle in device space, as ``(left, bottom, width, height)``."""
    (x0, y0), (x1, y1) = _point(m, x, y), _point(m, x + w, y + h)
    return (round(min(x0, x1), 1), round(min(y0, y1), 1),
            round(abs(x1 - x0), 1), round(abs(y1 - y0), 1))


class _Text:
    """Text state of one content stream: the matrices, font and spacing."""

    def __init__(self) -> None:
        self.ctm: _Matrix = _IDENTITY
        self.tm: _Matrix = _IDENTITY
        self.tlm: _Matrix = _IDENTITY
        self.font, self.size = _Font(), 0.0
        self.char_space = self.word_space = self.leading = 0.0
        self.hscale = 1.0

    def move(self, tx: float, ty: float) -> None:
        self.tlm = self.tm = _mul((1.0, 0.0, 0.0, 1.0, tx, ty), self.tlm)

    def show(self, raw: bytes, clip, out: list) -> None:
        """Lay out *raw* from the pen, append the run and advance the pen."""
        codes = self.font.codes(raw)
        advance = sum(
            (self.font.widths.get(code, self.font.default) * self.size / 1000
             + self.char_space + (self.word_space if code == 32 else 0.0)) * self.hscale
            for code in codes
        )
        m = _mul(self.tm, self.ctm)
        x0, y = _point(m, 0.0, 0.0)
        x1, _ = _point(m, advance, 0.0)
        text = "".join(self.font.text(code) for code in codes)
        out.append((clip, round(y, 1), min(x0, x1), max(x0, x1), text))
        self.shift(advance)

    def shift(self, tx: float) -> None:
        """Move the pen *tx* units along the text line."""
        self.tm = _mul((1.0, 0.0, 0.0, 1.0, tx, 0.0), self.tm)

    def kern(self, amount: float) -> None:
        """Apply a ``TJ`` adjustment (thousandths of text space, positive = left)."""
        self.shift(-amount / 1000 * self.size * self.hscale)


def _glyphs(content: bytes, fonts: dict[bytes, _Font]) -> list[tuple]:
    """Every shown text run as ``(clip, y, x_start, x_end, text)`` in device space."""
    out: list[tuple] = []
    stack: list = []
    saved: list[tuple] = []
    st = _Text()
    pending = clip = None
    for match in _LEX.finditer(content):
        hexstr, lit, name, num, op = match.groups()
        if num is not None:
            stack.append(float(num))
        elif name is not None:
            stack.append(name)
        elif hexstr is not None:
            digits = re.sub(rb"\s", b"", hexstr).decode()
            stack.append(_Str(bytes.fromhex(digits + "0" * (len(digits) % 2))))
        elif lit is not None:
            stack.append(_Str(_literal(lit[1:-1])))
        elif op not in (b"[", b"]"):
            nums = [v for v in stack if isinstance(v, float)]
            if op == b"q":
                saved.append((st.ctm, clip))
            elif op == b"Q" and saved:
                st.ctm, clip = saved.pop()
            elif op == b"cm" and len(nums) >= 6:
                st.ctm = _mul(tuple(nums[-6:]), st.ctm)
            elif op == b"re" and len(nums) >= 4:
                pending = _rect(st.ctm, *nums[-4:])
            elif op in (b"W", b"W*"):
                clip = pending
            elif op == b"BT":
                st.tm = st.tlm = _IDENTITY
            elif op == b"Tm" and len(nums) >= 6:
                st.tm = st.tlm = tuple(nums[-6:])
            elif op == b"Tf" and len(stack) >= 2 and isinstance(stack[-2], bytes):
                st.font, st.size = fonts.get(stack[-2], _Font()), float(stack[-1])
            elif op in (b"Td", b"TD") and len(nums) >= 2:
                if op == b"TD":
                    st.leading = -nums[-1]
                st.move(nums[-2], nums[-1])
            elif op == b"T*":
                st.move(0.0, -st.leading)
            elif op == b"TL" and nums:
                st.leading = nums[-1]
            elif op == b"Tc" and nums:
                st.char_space = nums[-1]
            elif op == b"Tw" and nums:
                st.word_space = nums[-1]
            elif op == b"Tz" and nums:
                st.hscale = nums[-1] / 100
            elif op in (b"Tj", b"'", b'"') and stack and isinstance(stack[-1], _Str):
                if op == b'"' and len(nums) >= 2:
                    st.word_space, st.char_space = nums[-2], nums[-1]
                if op != b"Tj":
                    st.move(0.0, -st.leading)
                st.show(stack[-1], clip, out)
            elif op == b"TJ":
                for item in stack:
                    if isinstance(item, _Str):
                        st.show(item, clip, out)
                    elif isinstance(item, float):
                        st.kern(item)
            stack = []
    return out


def _join(runs: list[tuple[float, float, float, str]], column_gap: float | None) -> list[str]:
    """Join ``(y, x0, x1, text)`` runs top-down, left-right; split at *column_gap*."""
    columns, text, prev = [], "", None
    for y, x0, x1, chunk in sorted(runs, key=lambda r: (-r[0], r[1])):
        if prev is not None:
            gap = x0 - prev[2]
            if column_gap is not None and y == prev[0] and gap > column_gap:
                columns.append(text)
                text = ""
            elif y != prev[0] or gap > _SPACE_GAP:
                text += " "
        text += chunk
        prev = (y, x0, x1)
    columns.append(text)
    return [" ".join(col.split()) for col in columns]


def rows(pdf: bytes) -> list[list[str]]:
    """The PDF's text as rows of cells, top to bottom.

    Table cells sharing a top edge form one row (left to right); each line of free
    text is its own row, split into columns at wide gaps. Empty cells are dropped.
    """
    objs = _objects(pdf)
    cells: dict[tuple, list] = {}
    lines: dict[float, list] = {}
    for head, _ in objs.values():
        if not re.search(rb"/Type\s*/Page\b", head):
            continue
        refs = re.search(rb"/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)", head)
        content = b"".join(
            objs.get(int(num), (b"", None))[1] or b""
            for num in re.findall(rb"(\d+)\s+\d+\s+R", refs.group(1) if refs else b"")
        )
        for clip, y, x0, x1, text in _glyphs(content, _fonts(objs, head)):
            if not text.strip():
                continue
            if clip is not None and clip[3] < _CELL_MAX_HEIGHT:
                cells.setdefault(clip, []).append((y, x0, x1, text))
            else:
                lines.setdefault(y, []).append((y, x0, x1, text))
    keyed: dict[float, list] = {}
    for clip, runs in cells.items():
        keyed.setdefault(round(clip[1] + clip[3]), []).append((clip[0], _join(runs, None)[0]))
    out = {top: [text for _, text in sorted(row)] for top, row in keyed.items()}
    for y, runs in lines.items():
        out.setdefault(y, _join(runs, _COLUMN_GAP))
    return [row for _, row in sorted(out.items(), reverse=True)]


# --- roster ------------------------------------------------------------------


def parse(pdf: bytes, year: int, month: int) -> dict:
    """The month's roster in the ``farma`` JSON shape (``dies`` may be empty)."""
    dies: dict[str, dict] = {}
    pas: list[dict] = []
    for row in rows(pdf):
        if len(row) == 6 and row[0].lower() in _SETMANA and row[1].isdigit():
            dies[str(int(row[1]))] = {
                "setmana": row[0],
                "dia_farmacia": row[2], "dia_adreca": row[3],
                "nit_farmacia": row[4], "nit_adreca": row[5],
            }
        elif len(row) == 4 and farma.MESOS[month - 1] in row[0].lower():
            days = [int(n) for n in re.findall(r"\d+", row[0])]
            if days:
                pas.append({
                    "periode": row[0], "farmacia": row[1], "adreca": row[2],
                    "telefon": row[3], "dia_ini": min(days), "dia_fi": max(days),
                })
    return {
        "any": year, "mes": month, "mes_nom": farma.MESOS[month - 1],
        "font": farma.pdf_url(year, month), "dies": dies, "pas": pas,
    }
