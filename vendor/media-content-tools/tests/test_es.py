import json
import logging
import unittest

from datetime import datetime
from unittest.mock import Mock, patch

from media_content_tools.clients.es import _get_es_terms_query, _get_es_range_timestamps_query, _get_es_bool_query, \
    VideoElasticSearchClient, get_global_id, build_query, Providers


def load_json(path):
    with open(path) as f:
        return json.load(f)


es_result = load_json("tests/resources/es_result_range_query.json")


class TestElasticsearchClient(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Mute any potential log spam.
        logging.basicConfig(level=logging.CRITICAL)

    def test_date_range_query(self):
        mock_from_datetime = Mock()
        mock_from_datetime.timestamp = Mock(return_value=1514764800)
        mock_to_datetime = Mock()
        mock_to_datetime.timestamp = Mock(return_value=1527811200)

        query = load_json("tests/resources/range.json")

        self.assertDictEqual(query, _get_es_range_timestamps_query('created', mock_from_datetime, mock_to_datetime))

    def test_terms_query(self):
        test_query_multi = load_json("tests/resources/multi_terms.json")
        test_query = load_json("tests/resources/terms.json")

        self.assertDictEqual(_get_es_terms_query('id', 1), test_query)
        self.assertDictEqual(_get_es_terms_query('id', [1]), test_query)
        self.assertDictEqual(_get_es_terms_query('id', [1, 42]), test_query_multi)

    def test_bool_query(self):
        test_query = load_json("tests/resources/query.json")

        q = load_json("tests/resources/range.json")
        nq = load_json("tests/resources/must_not.json")

        self.assertDictEqual(_get_es_bool_query([q], [nq]), test_query)

    def test_get_global_id(self):
        video = {"id": 1}
        self.assertEqual(get_global_id(video), "1")
        self.assertEqual(get_global_id(video, "vg"), "vg:1")

        video = {"id": 1, "provider": "vg"}
        self.assertEqual(get_global_id(video), "vg:1")
        self.assertEqual(get_global_id(video, "foo"), "foo:1")

        video = {}
        with self.assertRaises(KeyError):
            get_global_id(video)

    # Delete this test once wt get rid of the possibility of sending the
    # provider as naked string to VideoElasticSearchClient
    @patch("media_content_tools.clients.es.scan", return_value=es_result)
    @patch("media_content_tools.clients.es._parallel_requests_with_nones", return_value=[""] * len(es_result))
    def test_es_client_backwards_compatible(self, mock_es, mock_requests):
        from_date = datetime(2018, 10, 1, 7)
        to_date = datetime(2018, 10, 1, 7, 30)

        video_client = VideoElasticSearchClient(None, "ab")
        self.assertIsNotNone(video_client.get_all(from_date, to_date))
        self.assertIsNotNone(video_client.get_by_ids([267071, 267072, 267073]))
        self.assertIsNotNone(video_client.get_inactive_updates(from_date, to_date))

    @patch("media_content_tools.clients.es.scan", return_value=es_result)
    @patch("media_content_tools.clients.es._parallel_requests_with_nones", return_value=[""] * len(es_result))
    def test_es_client(self, mock_es, mock_requests):
        from_date = datetime(2018, 10, 1, 7)
        to_date = datetime(2018, 10, 1, 7, 30)

        video_client = VideoElasticSearchClient(None, Providers(white_list=["ab"]))
        self.assertIsNotNone(video_client.get_all(from_date, to_date))
        self.assertIsNotNone(video_client.get_by_ids([267071, 267072, 267073]))
        self.assertIsNotNone(video_client.get_inactive_updates(from_date, to_date))

    def test_build_query(self):
        q = load_json("tests/resources/built_query.json")
        query = build_query(Providers(white_list=["foo"]),
                            show_all=True,
                            ids=[1234],
                            from_date=datetime(2018, 1, 1),
                            to_date=datetime(2018, 1, 2),
                            range_field="tested",
                            status="baz",
                            not_status="bar")
        self.assertDictEqual(q, query)

    def test_build_black_list_query(self):
        q = load_json("tests/resources/built_query_black_list.json")
        query = build_query(Providers(black_list=["foo", "bar"]),
                            show_all=True,
                            ids=[1234],
                            from_date=datetime(2018, 1, 1),
                            to_date=datetime(2018, 1, 2),
                            range_field="tested",
                            status="baz",
                            not_status="bar")
        self.assertDictEqual(q, query)
