import json
import unittest

from datetime import datetime, timezone
from logging import INFO

from media_content_tools.assets import parse_article, parse_video, parse_tag, parse_section
from media_content_tools.utils import _ensure_timezone_aware

dummy_transcript = "foo"


class TestAssets(unittest.TestCase):

    def test_parse_article(self):
        with open("tests/resources/article1.json") as f:
            article = parse_article(json.load(f))

        self.assertEqual(article.id, "e1BREl")
        self.assertEqual(article.authors, ("NTB",))
        self.assertEqual(article.tags, ())
        self.assertEqual(article.section, "Norge")
        self.assertEqual(article.published, "2018-04-17T07:38:57Z")
        self.assertEqual(article.lifetime, 20)
        self.assertEqual(article.hotness, 40)
        self.assertEqual(article.title, "Oslo-pendling med elbil kan koste 71 kroner innen 2025")
        self.assertEqual(article.lead, "I Oslo opphører bompengefritaket for elbiler neste år. "
                         "Ifølge NRK kan det innen 2025 koste 71 kroner å reise mellom Bærum og Oslo.")
        self.assertTupleEqual(article.videos, ())
        self.assertEqual(article.provider, "ap")

    def test_parse_article_no_author(self):
        with open("tests/resources/no_author.json") as f:
            article = parse_article(json.load(f))

        self.assertEqual(article.id, "rP7va")
        self.assertEqual(article.authors, ("Anne Hafstad<br",))
        self.assertEqual(article.tags, ("Helse",))
        self.assertEqual(article.section, "Norge")
        self.assertEqual(article.published, "2001-08-13T22:27:28Z")
        self.assertEqual(article.lifetime, 20)
        self.assertEqual(article.hotness, 10)
        self.assertEqual(article.title, "Nye regler for blå resept")
        self.assertEqual(article.lead,
                         "Det kan bli vanskeligere å øve lobbypress for blå resept i fremtiden. Allerede"
                         " i høst fremmer helseministeren et forslag om nye spilleregler, et arbeid"
                         " som ble satt i gang i vår.")
        self.assertTupleEqual(article.videos, ())
        self.assertEqual(article.provider, "ap")

    def test_parse_tag(self):
        with open("tests/resources/tag.json") as f:
            tag = parse_tag(json.load(f))

        self.assertEqual(tag.id, "abcd-1234")
        self.assertEqual(tag.title, "Brann")

    def test_parse_section(self):
        with open("tests/resources/section.json") as f:
            section = parse_section(json.load(f))

        self.assertEqual(section.id, "abcd-1234")
        self.assertEqual(section.title, "Norge")

    def test_parse_video(self):
        with open("tests/resources/video.json") as f:
            video = parse_video(json.load(f), dummy_transcript)

        self.assertEqual(video.id, 133378)
        self.assertEqual(video.created, 1477645224)
        self.assertEqual(video.published, 1477645528)
        self.assertEqual(video.updated, 1519897161)
        self.assertEqual(video.title, "Derfor er Kardashian-familien kjent: Sex-tapen som endret alt")
        self.assertEqual(video.description, "Millioninntekter, en sex-tape, familiedrama og kjærlighetsforhold. "
                                            "Vi gir deg alt du må vite om Kardashian-familien!")
        self.assertEqual(video.category, "Panelet")
        self.assertEqual(video.category_description,
                         "Harm & Hegseth inviterer gjester i studio for å diskutere siste ukes hendelser.")
        self.assertEqual(video.tags, ("Kourtney Kardashian", "Khloe Kardashian", "Caitlyn Jenner",
                                      "Kendall Jenner", "Kardashian-søstrene"))
        self.assertEqual(video.transcript, "foo")
        self.assertEqual(video.next_asset, 140604)
        self.assertEqual(video.status, "active")
        self.assertEqual(video.provider, "vgtv")

    def test_ensure_datetime(self):
        test_datetime = datetime(2018, 1, 1)
        with self.assertLogs(level=INFO):
            _ensure_timezone_aware(test_datetime)
        self.assertEqual(_ensure_timezone_aware(test_datetime).tzinfo, timezone.utc)

    def test_parse_minimal_video(self):
        with open("tests/resources/minimal_video.json") as f:
            video = parse_video(json.load(f), None)

        self.assertEqual(video.id, 133378)
        self.assertEqual(video.created, 1477645224)
        self.assertIsNone(video.published)
        self.assertIsNone(video.updated)
        self.assertEqual(video.title, "Derfor er Kardashian-familien kjent: Sex-tapen som endret alt")
        self.assertIsNone(video.description)
        self.assertEqual(video.category, "Panelet")
        self.assertIsNone(video.category_description)
        self.assertEqual(video.tags, ())
        self.assertEqual(video.transcript, "")
        self.assertIsNone(video.next_asset)
        self.assertIsNone(video.status)
        self.assertIsNone(video.provider)
