import xml.etree.ElementTree as ET

from profile_gen.svg import embed_font, esc, svg_doc


def test_esc_escapes_xml_characters():
    assert esc("a<b & 'c'") == "a&lt;b &amp; &apos;c&apos;"


def test_embed_font_is_a_small_subset():
    css = embed_font("nu1lptr")
    assert css.startswith("@font-face")
    assert "data:font/woff2;base64," in css
    assert len(css) < 20_000


def test_svg_doc_is_valid_xml():
    root = ET.fromstring(svg_doc(840, 100, "", "<g/>", "t"))
    assert root.get("viewBox") == "0 0 840 100"
    assert root.findtext("{http://www.w3.org/2000/svg}title") == "t"


def test_window_is_valid_xml_fragment():
    from conftest import PAL
    from profile_gen.svg import window

    frag = window(840, 200, "stats", PAL)
    root = ET.fromstring(f'<g xmlns="http://www.w3.org/2000/svg">{frag}</g>')
    assert "stats" in "".join(root.itertext())
    assert PAL.surface in frag and PAL.line in frag


def test_missing_glyphs_lists_characters_without_a_glyph():
    from profile_gen.svg import missing_glyphs

    assert missing_glyphs("I read LLVM IR so you don't have to.") == set()
    assert missing_glyphs("ship it 🚀 日本") == {"🚀", "日", "本"}


def test_svg_doc_fills_the_whole_image_box():
    # WebKit rounds the height of an SVG image down to a full pixel. With the
    # default aspect ratio rule, the panel then becomes narrower than the others.
    assert ' preserveAspectRatio="none"' in svg_doc(840, 194, "", "", "t").split(">", 1)[0]
