import json
import random
import responses
import tempfile
import unittest

from pathlib import Path

from media_content_tools.assets import Article
from media_content_tools.clients import CAPIClient
from media_content_tools.plan3 import parse_plan3_article

random.seed(12345)

CAPI_BASE_URL = "https://test-url.net"
TAG_URL = f"{CAPI_BASE_URL}/entities/v1/ap/tag/abcd-1234"
SECTION_URL = f"{CAPI_BASE_URL}/entities/v1/ap/section/abcd-1234"


def load_json(path):
    with open(path) as f:
        return json.load(f)


def add_article_response(url, expected_json):
    responses.add(
        responses.GET,
        url,
        json=expected_json, match_querystring=True)


def new_capi_client():
    return CAPIClient(
        "testuser",
        "testpwd",
        provider="ap",
        base_url=CAPI_BASE_URL,
        cache_dir=Path(tempfile.mkdtemp()))


class TestPlan3(unittest.TestCase):
    @responses.activate
    def test_parse(self):
        plan3_article = load_json("tests/resources/plan3.json")
        plan3_parsed = Article(**load_json("tests/resources/plan3_parsed.json"))

        expected_tag = load_json("tests/resources/tag.json")
        expected_section = load_json("tests/resources/section.json")

        add_article_response(TAG_URL, expected_tag)
        add_article_response(SECTION_URL, expected_section)

        capi_client = new_capi_client()
        parsed_article = parse_plan3_article(plan3_article, capi_client)
        self.assertEqual(parsed_article.content, plan3_parsed.content)
        self.assertEqual(parsed_article.id, plan3_parsed.id)
        self.assertListEqual(parsed_article.tags, plan3_parsed.tags)
        self.assertEqual(parsed_article.lifetime, plan3_parsed.lifetime)
        self.assertEqual(parsed_article.title, plan3_parsed.title)
        self.assertEqual(parsed_article.lead, plan3_parsed.lead)
        self.assertListEqual(parsed_article.videos, plan3_parsed.videos)
        self.assertEqual(parsed_article.created, plan3_parsed.created)
        self.assertEqual(parsed_article.published, plan3_parsed.published)
        self.assertEqual(parsed_article.updated, plan3_parsed.updated)
