import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8").replace("\r\n", "\n")


class GameDownloadTests(unittest.TestCase):
    """The game may be saved from the wallet's address but must never run on it."""

    def test_game_file_is_only_ever_a_download(self):
        block = re.search(r"location = /download/Yaban\.html \{(.*?)\n    \}", read("deploy", "nginx_ssl.conf"), re.S).group(1)
        self.assertIn("Content-Disposition 'attachment;", block)
        self.assertIn("default_type application/octet-stream;", block)
        self.assertRegex(block, r"types \{ \}")
        self.assertIn('X-Content-Type-Options "nosniff"', block)
        self.assertIn("default-src 'none'", block)
        self.assertIn("sandbox", block)

    def test_home_page_opens_the_game_on_its_own_address(self):
        home = read("uiv2", "js", "pages-home.js")
        self.assertIn('href="https://yaban.bloctag.space/" target="_blank" rel="noopener"', home)
        self.assertIn('href="/download/Yaban.html" download="Yaban.html"', home)
        for page in ("index.html", "js/pages-home.js"):
            self.assertNotIn("<iframe", read("uiv2", *page.split("/")))


class OpeningFilmTests(unittest.TestCase):
    def test_films_are_small_and_start_without_waiting_for_the_end_of_the_file(self):
        for name in ("intro-wide.mp4", "intro-tall.mp4"):
            data = (ROOT / "uiv2" / "media" / name).read_bytes()
            self.assertLess(len(data), 1_500_000, name)
            self.assertLess(data.index(b"moov"), data.index(b"mdat"), name)
            self.assertIn(name.split("-")[1].split(".")[0], read("uiv2", "js", "intro.js"))

    def test_server_sends_parts_of_a_film(self):
        import server
        with server.app.test_client() as client:
            res = client.get("/uiv2/media/intro-tall.mp4", headers={"Range": "bytes=0-99"})
            self.assertEqual(res.status_code, 206)
            self.assertEqual(res.mimetype, "video/mp4")
            self.assertEqual(len(res.data), 100)
            res.close()
        self.assertIn("url.pathname.endsWith('.mp4')) return;", read("uiv2", "sw.js"))

    def test_film_never_blocks_the_wallet(self):
        js = read("uiv2", "js", "intro.js")
        for guard in ("after(WAIT_MS, close)", "after(LONGEST_MS, leave)", "started.catch(close)",
                      "prefers-reduced-motion: reduce", "saveData", "['', 'home', 'wallet'].includes(page)"):
            self.assertIn(guard, js)
        self.assertIn('id="v2-intro" tabindex="-1" role="region" aria-label="Opening film" hidden>', read("uiv2", "index.html"))


if __name__ == "__main__":
    unittest.main()
