import json
import random
import string
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch

import responses

from media_content_tools.clients import CAPIClient
from media_content_tools.assets import parse_article, parse_tag


random.seed(12345)


CAPI_BASE_URL = "https://test-url.net"
MULTI_URL = f"{CAPI_BASE_URL}/collections/v1/ap/articles"
ARTICLE_BASE_URL = f"{CAPI_BASE_URL}/entities/v1/ap/article"
ARTICLE1_URL = f"{ARTICLE_BASE_URL}/e1BREl"
ARTICLE2_URL = f"{ARTICLE_BASE_URL}/kaGXg6"
INVALID_ID = "invalidid"
NONARTICLE_URL = f"{CAPI_BASE_URL}/entities/v1/ap/article/{INVALID_ID}"
TAG_URL = f"{CAPI_BASE_URL}/entities/v1/ap/tag/abcd-1234"
NON_TAG_ID = "unknown"
NON_TAG_URL = f"{CAPI_BASE_URL}/entities/v1/ap/tag/{NON_TAG_ID}"
SECTION_URL = f"{CAPI_BASE_URL}/entities/v1/ap/section/abcd-1234"


def add_non_article_response(url: str=NONARTICLE_URL):
    responses.add(
        responses.GET,
        url,
        json=load_json("tests/resources/not_found.json"),
        status=404)


def add_article_response(url, expected_article):
    responses.add(
        responses.GET,
        url,
        json=expected_article, match_querystring=True)


def load_json(path):
    with open(path) as f:
        return json.load(f)


def new_capi_client():
    return CAPIClient(
        "testuser",
        "testpwd",
        provider="ap",
        base_url=CAPI_BASE_URL,
        cache_dir=Path(tempfile.mkdtemp()))


class TestCAPIClient(unittest.TestCase):

    @responses.activate
    @patch("media_content_tools.clients.capi.datetime", Mock(now=Mock(return_value=datetime(2020, 1, 1))))
    def test_get_all(self):
        from_date = datetime(2018, 4, 17)
        to_date = datetime(2018, 4, 17, 19, 0, 0)
        article1 = load_json("tests/resources/article1.json")
        article2 = load_json("tests/resources/article2.json")
        expected_articles = {parse_article(article1), parse_article(article2)}

        add_article_response(f"{MULTI_URL}?"
                             f"dateRange.gte={int(from_date.timestamp()*1000)}&"
                             f"dateRange.lte={int(to_date.timestamp()*1000)}"
                             f"&size=100",
                             load_json("tests/resources/multi.json"))
        add_article_response(ARTICLE1_URL, article1)
        add_article_response(ARTICLE2_URL, article2)

        capi_client = new_capi_client()
        articles = capi_client.get_all(from_date, to_date)
        self.assertEqual(len(articles), 2)
        self.assertSetEqual(set(articles), expected_articles)

    @responses.activate
    @patch("media_content_tools.clients.capi.datetime", Mock(now=Mock(return_value=datetime(2018, 4, 17, 12, 0, 10))))
    def test_get_all_future(self):
        from_date = datetime(2018, 4, 17)
        to_date = datetime(2018, 4, 17, 19, 0, 0)
        to_date_bounded = datetime(2018, 4, 17, 12)
        article1 = load_json("tests/resources/article1.json")
        article2 = load_json("tests/resources/article2.json")
        expected_articles = {parse_article(article1), parse_article(article2)}

        add_article_response(f"{MULTI_URL}?"
                             f"dateRange.gte={int(from_date.timestamp()*1000)}&"
                             f"dateRange.lte={int(to_date_bounded.timestamp()*1000)}"
                             f"&size=100",
                             load_json("tests/resources/multi.json"))
        add_article_response(ARTICLE1_URL, article1)
        add_article_response(ARTICLE2_URL, article2)

        capi_client = new_capi_client()
        articles = capi_client.get_all(from_date, to_date)
        self.assertEqual(len(articles), 2)
        self.assertSetEqual(set(articles), expected_articles)

    @responses.activate
    def test_get_by_ids_existing_id(self):
        expected_article = load_json("tests/resources/article1.json")
        add_article_response(ARTICLE1_URL, expected_article)

        capi_client = new_capi_client()
        articles = capi_client.get_by_ids(["e1BREl"])
        self.assertEqual(len(articles), 1)
        article = articles[0]
        self.assertEqual(article, parse_article(expected_article))

    @responses.activate
    def test_get_tags_by_ids_existing_id(self):
        expected_tag = load_json("tests/resources/tag.json")
        add_article_response(TAG_URL, expected_tag)

        capi_client = new_capi_client()
        tags = capi_client.get_tags_by_id(["abcd-1234"])
        self.assertEqual(len(tags), 1)
        tag = tags[0]
        self.assertEqual(tag, parse_tag(expected_tag))

        # Make sure we are caching properly
        capi_client.get_tags_by_id(["abcd-1234"])
        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_get_section_by_ids_existing_id(self):
        expected_section = load_json("tests/resources/section.json")
        add_article_response(SECTION_URL, expected_section)

        capi_client = new_capi_client()
        sections = capi_client.get_sections_by_id(["abcd-1234"])
        self.assertEqual(len(sections), 1)
        section = sections[0]
        self.assertEqual(section, parse_tag(expected_section))

    @responses.activate
    def test_get_tags_by_id_nonexisting_id(self):
        add_non_article_response(NON_TAG_URL)

        capi_client = new_capi_client()
        tags = capi_client.get_tags_by_id([NON_TAG_ID])
        self.assertEqual(len(tags), 0)

        # Make sure we are caching properly
        capi_client.get_tags_by_id([NON_TAG_ID])
        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_get_by_ids_nonexisting_id(self):
        add_non_article_response()

        capi_client = new_capi_client()
        articles = capi_client.get_by_ids(["invalidid"])
        self.assertEqual(len(articles), 0)

    @responses.activate
    def test_get_by_ids_mixed_ids(self):
        expected_article = load_json("tests/resources/article1.json")

        add_article_response(ARTICLE1_URL, expected_article)
        add_non_article_response()

        capi_client = new_capi_client()
        articles = capi_client.get_by_ids(["e1BREl", "invalidid"])
        self.assertEqual(len(articles), 1)
        article = articles[0]
        self.assertEqual(article, parse_article(expected_article))

    @responses.activate
    def test_get_by_ids_many(self):
        def random_id():
            return "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(5))
        article_ids = [random_id() for _ in range(100)]

        for article_id in article_ids:
            expected_article = load_json("tests/resources/article1.json")
            expected_article["id"] = article_id
            add_article_response(f"{ARTICLE_BASE_URL}/{article_id}", expected_article)

        capi_client = new_capi_client()
        articles = capi_client.get_by_ids(article_ids)
        self.assertEqual(len(articles), len(article_ids))
