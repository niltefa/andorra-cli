"""The stdlib PDF reader behind farmacia_guardia, on small synthetic PDFs that mimic
the two generators seen in the wild: WPS Writer (Type0/Identity-H fonts, one Tj per
glyph, y-down page via ``cm``) and Word (simple WinAnsi fonts, TJ arrays, y-up page,
object streams)."""
from __future__ import annotations

import zlib

from andorra_cli.packs import farma_pdf

# --- a tiny PDF writer --------------------------------------------------------


def _pdf(objects: dict[int, bytes | tuple[bytes, bytes]]) -> bytes:
    """Assemble *objects* (``num: dict`` or ``num: (dict, stream)``) into a PDF."""
    out = [b"%PDF-1.7\n"]
    for num, obj in sorted(objects.items()):
        if isinstance(obj, tuple):
            head, data = obj
            out.append(b"%d 0 obj\n%s\nstream\r\n%s\r\nendstream\nendobj\n" % (num, head, data))
        else:
            out.append(b"%d 0 obj\n%s\nendobj\n" % (num, obj))
    return b"".join(out)


def _flate(head: bytes, data: bytes) -> tuple[bytes, bytes]:
    return head.replace(b">>", b" /Filter /FlateDecode>>", 1), zlib.compress(data)


def _hex(text: str) -> str:
    """Glyph codes for *text* in the identity CMap used below (code = codepoint)."""
    return "".join(f"{ord(ch):04X}" for ch in text)


_CMAP = (
    b"/CIDInit /ProcSet findresource begin\nbegincmap\n"
    b"1 beginbfchar\n<2192> <2192>\nendbfchar\n"
    b"1 beginbfrange\n<0020> <00FF> <0020>\nendbfrange\nendcmap\n"
)


def _wps_cell(x: float, y: float, w: float, h: float, text: str) -> bytes:
    """One table cell the WPS way: clip, then one ``Tj`` per glyph with ``TD`` steps."""
    # every glyph is 600/1000 em wide at size 200 → 120 text units; a space is
    # just a gap (no glyph), as WPS writes it
    glyphs = " ".join("120 0 TD" if ch == " " else f"<{_hex(ch)}>Tj 120 0 TD" for ch in text)
    return (
        f"q {x} {y} {w} {h} re W* n BT /FT1 200 Tf "
        f"0.05 0 0 -0.05 {x + 2} {y + 8} Tm {glyphs} ET Q\n"
    ).encode()


def _wps_pdf(rows: list[list[str]]) -> bytes:
    """A WPS-style roster: y-down page (``cm`` flip), cells 60pt wide, 10pt tall."""
    body = [b"q 1 0 0 -1 0 842 cm\n"]
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            body.append(_wps_cell(20 + 60 * c, 100 + 12 * r, 60, 10, text))
    body.append(b"Q\n")
    return _pdf({
        1: b"<</Type /Catalog /Pages 2 0 R>>",
        2: b"<</Type /Pages /Kids [3 0 R] /Count 1>>",
        3: b"<</Type /Page /Parent 2 0 R /Contents 4 0 R "
           b"/Resources <</Font <</FT1 5 0 R>>>>>>",
        4: _flate(b"<</Length 0>>", b"".join(body)),
        5: b"<</Type /Font /Subtype /Type0 /Encoding /Identity-H "
           b"/DescendantFonts [6 0 R] /ToUnicode 7 0 R>>",
        6: b"<</Type /Font /Subtype /CIDFontType2 /DW 600 /W [32 [600] 65 90 600]>>",
        7: _flate(b"<</Length 0>>", _CMAP),
    })


ROW_4 = ["Divendres", "4", "F. Carroi", "C/ Sant Salvador 2", "F. Carroi", "Tel. 828020"]


def test_wps_roster_cells_become_rows():
    pdf = _wps_pdf([["DATA", "FARMACIA"], ROW_4])
    assert farma_pdf.rows(pdf) == [["DATA", "FARMACIA"], ROW_4]
    out = farma_pdf.parse(pdf, 2026, 12)
    assert out["dies"]["4"] == {
        "setmana": "Divendres",
        "dia_farmacia": "F. Carroi", "dia_adreca": "C/ Sant Salvador 2",
        "nit_farmacia": "F. Carroi", "nit_adreca": "Tel. 828020",
    }
    assert out["mes_nom"] == "desembre" and out["font"].endswith("desembre_2026?download=true")


def test_wps_cell_wrapping_over_two_lines_is_joined():
    content = (
        b"q 20 100 200 30 re W* n BT /FT1 200 Tf "
        b"0.05 0 0 -0.05 22 118 Tm <0041>Tj ET "
        b"BT /FT1 200 Tf 0.05 0 0 -0.05 22 108 Tm <0042>Tj ET Q"
    )
    pdf = _pdf({
        3: b"<</Type /Page /Contents [4 0 R] /Resources <</Font <</FT1 5 0 R>>>>>>",
        4: (b"<</Length 0>>", content),  # an uncompressed stream
        5: b"<</Type /Font /Subtype /Type0 /DescendantFonts 6 0 R /ToUnicode 7 0 R>>",
        6: b"[8 0 R]",  # DescendantFonts given indirectly
        7: _flate(b"<</Length 0>>", _CMAP),
        8: b"<</Type /Font /Subtype /CIDFontType2 /W 9 0 R>>",  # no /DW: 1000
        9: b"[65 [500]]",
    })
    assert farma_pdf.rows(pdf) == [["A B"]]


# --- the Word generator: simple fonts, TJ arrays, y-up, free-text lines ------


def _word_pdf(content: bytes, *, objstm: bool = False) -> bytes:
    font = (b"<</Type /Font /Subtype /TrueType /Encoding /WinAnsiEncoding "
            b"/FirstChar 32 /LastChar 122 /Widths 6 0 R>>")
    widths = b"[" + b" ".join([b"500"] * 91) + b"]"
    objects: dict = {
        3: b"<</Type /Page /Contents 4 0 R /Resources 5 0 R>>",
        4: _flate(b"<</Length 0>>", content),
    }
    if objstm:  # Resources, font and widths live inside a compressed object stream
        inner = [b"<</Font 7 0 R>>", b"<</F1 8 0 R>>", font, widths]
        offsets, body = [], b""
        for part in inner:
            offsets.append(len(body))
            body += part + b"\n"
        header = b" ".join(b"%d %d" % (num, off) for num, off in zip((5, 7, 8, 6), offsets))
        objects[9] = _flate(b"<</Type /ObjStm /N 4 /First %d>>" % (len(header) + 1),
                            header + b"\n" + body)
    else:
        objects.update({5: b"<</Font <</F1 8 0 R>>>>", 8: font, 6: widths})
    return _pdf(objects)


PAS_LINE = (
    b"BT /F1 10 Tf 1 0 0 1 20 500 Tm "
    b"[(Del 7 al 13 de desembre)] TJ "
    b"1 0 0 1 200 500 Tm [(F. de les) -500 (Pistes)] TJ "
    b"1 0 0 1 300 500 Tm (Avda. d\\222Encamp 9) Tj "
    b"1 0 0 1 420 500 Tm <3835363538302D363435353535> Tj ET\n"
)


def test_word_free_text_line_splits_into_columns_and_parses_pas():
    pdf = _word_pdf(PAS_LINE)
    assert farma_pdf.rows(pdf) == [
        ["Del 7 al 13 de desembre", "F. de les Pistes", "Avda. d’Encamp 9", "856580-645555"]
    ]
    pas = farma_pdf.parse(pdf, 2026, 12)["pas"]
    assert pas == [{
        "periode": "Del 7 al 13 de desembre", "farmacia": "F. de les Pistes",
        "adreca": "Avda. d’Encamp 9", "telefon": "856580-645555",
        "dia_ini": 7, "dia_fi": 13,
    }]


def test_word_objects_inside_an_object_stream():
    assert farma_pdf.rows(_word_pdf(PAS_LINE, objstm=True))[0][1] == "F. de les Pistes"


def test_text_state_operators():
    content = (
        b"BT /F1 10 Tf 14 TL 2 Tc 1 Tw 100 Tz 1 0 0 1 20 700 Tm (A) Tj T* (B) Tj "
        b"0 -14 TD (C) Tj (D) ' 0 0 (E) \" ET\n"
        b"q 1 0 0 1 0 -100 cm BT /F1 10 Tf 20 600 Td (\\(x\\)\\\\\\n\\101\\\n) Tj ET Q\n"
    )
    assert farma_pdf.rows(_word_pdf(content)) == [
        ["A"], ["B"], ["C"], ["D"], ["E"], ["(x)\\ A"],
    ]


def test_unknown_font_and_odd_operands_are_tolerated():
    content = (
        b"BT /F9 10 Tf 1 0 0 1 20 700 Tm (zz) Tj ET\n"  # unknown font: WinAnsi guess
        b"BT /F1 10 Tf 1 0 0 1 20 650 Tm <41 4> Tj ET\n"  # odd-length hex is padded
        b"BT 1 0 0 1 20 600 Tm (hi) Tj ET\n"  # no Tf: zero-size font still decodes
        b"BT /F1 10 Tf 1 0 0 1 20 550 Tm /Stray [( )] TJ ET\n"  # name operand, blank run
        b"Tj TJ cm re Tm Td Tf TL Tc Tw Tz ' \" W Q\n"  # operators without operands
    )
    assert farma_pdf.rows(_word_pdf(content)) == [["zz"], ["A@"], ["hi"]]


def test_parse_ignores_unrelated_rows_and_bad_input():
    pdf = _word_pdf(
        b"BT /F1 10 Tf 1 0 0 1 20 700 Tm (Notes de desembre) Tj 1 0 0 1 200 700 Tm (x) Tj "
        b"1 0 0 1 300 700 Tm (y) Tj 1 0 0 1 400 700 Tm (z) Tj ET\n"  # 4 cols, no day number
    )
    assert farma_pdf.parse(pdf, 2026, 12)["pas"] == []
    assert farma_pdf.parse(b"not a pdf", 2026, 12)["dies"] == {}


def test_broken_streams_and_missing_pieces():
    pdf = _pdf({
        3: b"<</Type /Page /Contents 4 0 R /Resources <</Font 5 0 R>>>>",
        4: (b"<</Length 0 /Filter /FlateDecode>>", b"garbage"),  # bad zlib
        5: b"<</F1 6 0 R>>",
        6: b"<</Type /Font /Subtype /Type0>>",  # no descendant font, no ToUnicode
        7: b"<</Type /Page>>",  # no contents, no resources
    })
    assert farma_pdf.rows(pdf) == []


def test_cid_width_ranges_and_missing_font_dict():
    assert farma_pdf._cid_widths(b"[1 3 250 10 [100 200]]") == {
        1: 250.0, 2: 250.0, 3: 250.0, 10: 100.0, 11: 200.0,
    }
    assert farma_pdf._fonts({}, b"<</Type /Page /Resources <</ProcSet []>>>>") == {}
    font = farma_pdf._Font({}, b"<</Type /Font /Subtype /Type1>>")  # no widths/FirstChar
    assert font.widths == {} and font.text(0x41) == "A"
