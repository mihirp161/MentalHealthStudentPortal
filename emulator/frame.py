"""Draws the plain browser frame used around every screenshot of the portal in the post, so they all look alike."""
from PIL import Image, ImageDraw, ImageFont

MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BAR = 46
PAPER = "#f5f6f8"          # the page background of the portal (portal.css --paper)


def frame(shot, path, who, width=908, pad=0):
    """shot is a PIL image of the page, or of one panel when pad > 0. Returns the framed RGB image."""
    w = max(width, shot.width + 2 * pad)
    h = BAR + 1 + shot.height + 2 * pad
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)
    ink = "#26323a"
    d.rectangle([0, 0, w, BAR], fill="#f7f1e3")
    d.line([0, BAR, w, BAR], fill="#d8cfb4", width=1)
    d.line([(26, 15), (18, 23), (26, 31)], fill=ink, width=3)
    d.line([(62, 15), (70, 23), (62, 31)], fill="#b5ad97", width=3)
    d.arc([86, 12, 110, 36], 40, 330, fill=ink, width=3)
    d.polygon([(104, 9), (113, 20), (101, 19)], fill=ink)
    d.rounded_rectangle([122, 8, w - 68, 38], radius=8, fill="#fbf8ef", outline="#cfc6aa")
    d.text((136, 15), "studentportal.demo" + path, font=ImageFont.truetype(MONO, 14), fill=ink)
    d.rounded_rectangle([w - 57, 10, w - 6, 36], radius=7, fill="#fbf8ef", outline="#0f6b6b")
    d.text((w - 50, 15), who, font=ImageFont.truetype(MONO, 12), fill="#0f6b6b")
    img.paste(shot.convert("RGB"), ((w - shot.width) // 2 if pad else 0, BAR + 1 + pad))
    return img
