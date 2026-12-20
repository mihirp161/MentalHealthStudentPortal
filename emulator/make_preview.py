"""Makes the screenshot used for hover previews: a real page of the app inside a browser frame.

    python emulator/make_preview.py <output.jpg>

Needs WeasyPrint, Pillow and pdftoppm (poppler). None of them are needed to run the app.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import weasyprint  # noqa: E402
from PIL import Image  # noqa: E402

from frame import BAR, frame  # noqa: E402

from portal import create_app, seed  # noqa: E402

def main(out):
    db = "/tmp/preview.sqlite3"
    seed.build(db, iterations=500)
    app = create_app(db_path=db, demo=True, secret_key="preview", iterations=500)
    client = app.test_client()
    with client.session_transaction() as s:
        s["uid"], s["role"] = "DD4203", "student"
    page = client.get("/me/").get_data(as_text=True)
    page = re.sub(r'<input type="hidden"[^>]*>', "", page)          # the renderer would draw hidden inputs as text boxes
    css = open(os.path.join(ROOT, "portal/static/portal.css")).read()
    # the renderer's flexbox squeezes the header, so the preview lays it out as one line of inline blocks
    css += ("\n@page { size: 908px 600px; margin: 0 } .top { display: block; white-space: nowrap }"
            " .brand { display: inline-block; font-size: 1.02rem; margin-right: 1.1rem; vertical-align: middle }"
            " .top nav { display: inline-block; font-size: .82rem; vertical-align: middle }"
            " .top nav a, .top nav form { margin-right: .62rem }"
            " .top nav form .linkbtn { display: inline; width: auto; min-width: 0 }")   # it gives buttons a fixed width
    page = page.replace('<link rel="stylesheet" href="/static/portal.css">', "<style>" + css + "</style>")
    weasyprint.HTML(string=page, base_url="/").write_pdf("/tmp/preview.pdf")
    subprocess.run(["pdftoppm", "-r", "96", "-f", "1", "-l", "1", "-png", "-singlefile", "/tmp/preview.pdf", "/tmp/preview_page"], check=True)
    shot = Image.open("/tmp/preview_page.png").convert("RGB")

    w, h = 908, 640
    img = frame(shot.crop((0, 0, w, h - BAR - 1)), "/me/", "DD4203")
    img.save(out, quality=88, optimize=True)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist", "portal-demo-preview.jpg"))
