"""Makes the figure of the call-back code for the post: Sam's results page after a counselor took the case.

    python emulator/make_figure_callback.py <url of the demo page> <output.png>

It drives the real demo in Chrome with Playwright, the same way a visitor would: Antonio takes Sam's case and sends
a note, then Sam opens the check-in. The panel is drawn inside the same browser frame as the other screenshots in the
post. Needs Playwright, Chrome and Pillow, none of which is needed to run the app. Serve the site first (for example
python3 -m http.server in the site folder), because the demo will not run from file://.
"""
import io
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import frame  # noqa: E402


def main(url, out, chrome=None):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True) if chrome else p.chromium.launch(headless=True)
        page = browser.new_context(viewport={"width": 1400, "height": 1200}).new_page()
        page.goto(url)
        page.wait_for_function("window.__demoReady === true", timeout=180000)
        view = page.frame_locator("#view")

        def see(text):
            view.locator("body").get_by_text(text).first.wait_for(timeout=20000)

        page.locator("#tour li").nth(5).locator("button").click()          # "Taking Sam's case"
        see("Take the case")
        view.locator("button", has_text="Take the case").click()
        see("Say it at the start of the call")
        view.locator("#body").fill("Hi Sam, this is Antonio from the Counseling Center. I will call you today at 3 pm "
                                    "from the number below.")
        view.locator("button", has_text="Send the note").click()
        see("Your note was sent to Sam")
        page.evaluate("window.__demo.loginAs('DD4203').then(() => "
                      "window.__demo.navigate('GET', window.__demo.state.links.sam_latest, null))")
        see("Your call-back code is")
        panel = view.locator(".panel", has_text="Who can see this check-in")
        panel.scroll_into_view_if_needed()
        shot = Image.open(io.BytesIO(panel.screenshot()))
        path = page.locator("#path").inner_text()
        frame(shot, path, "DD4203", width=shot.width + 48, pad=24).save(out)
        browser.close()
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
