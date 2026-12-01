import json
import random
import string
import tempfile
import unittest
import responses

from datetime import datetime
from pathlib import Path

from media_content_tools.clients import SVPAPIClient
from media_content_tools.assets import parse_video


random.seed(12345)

SVP_API_BASE_URL = "http://test-url.net"
TRANSCRIPT_URL = "https://vgtvsub-vh.akamaihd.net/2018/02/5a746d5aee791d348aaa9af0/transcript.txt"
EXAMPLE_TRANSCRIPT = "foo"
MULTI_URL = f"{SVP_API_BASE_URL}/svp/api/v1/vgtv/assets"
VIDEO_URL = f"{MULTI_URL}/133378?appName=test&additional=tags|metadata|nextAsset|settings"
NON_VIDEO_ID = 999999
NON_VIDEO_URL = f"{MULTI_URL}/999999?appName=test&additional=tags|metadata|nextAsset|settings"
PROVIDER_URL = f"{SVP_API_BASE_URL}/svp/api/v1/?appName=test"
SEARCH_URL = f"{SVP_API_BASE_URL}/svp/api/v1/vgtv/search"


def load_json(path):
    with open(path) as f:
        return json.load(f)


def add_response(url, expected_json, status=200):
    responses.add(
        responses.GET,
        url,
        match_querystring=True,
        status=status,
        json=expected_json)


def add_non_video_response():
    add_response(NON_VIDEO_URL, load_json("tests/resources/not_found.json"), status=404)


def add_transcript_response():
    responses.add(
        responses.GET,
        TRANSCRIPT_URL,
        match_querystring=True,
        body=EXAMPLE_TRANSCRIPT)


def new_svp_api_client():
    return SVPAPIClient(
        "test",
        base_url=SVP_API_BASE_URL,
        cache_dir=Path(tempfile.mkdtemp()))


class TestSVPAPIClient(unittest.TestCase):

    @responses.activate
    def test_get_all(self):
        from_date_timestamp = 1525694400
        to_date_timestamp = 1525783246
        from_date = datetime.fromtimestamp(from_date_timestamp)
        to_date = datetime.fromtimestamp(to_date_timestamp)

        # Response with show_all True
        add_response(f"{MULTI_URL}?appName=test&showAll=True"
                     "&sort=-created&filter=streamType::vod|status::active"
                     "&additional=tags|metadata|nextAsset|settings"
                     f"&after={from_date_timestamp}&before={to_date_timestamp}"
                     "&limit=100",
                     load_json("tests/resources/svp_api_response.json"))
        add_transcript_response()

        video = load_json("tests/resources/video.json")

        svp_api_client = new_svp_api_client()
        videos = svp_api_client.get_all(from_date, to_date, True)
        expected_videos = {parse_video(video, EXAMPLE_TRANSCRIPT)}
        self.assertEqual(len(videos), 1)
        self.assertSetEqual(set(videos), expected_videos)

        # Response with show_all False
        add_response(f"{MULTI_URL}?appName=test&showAll=False"
                     "&sort=-created&filter=streamType::vod|status::active"
                     "&additional=tags|metadata|nextAsset|settings"
                     f"&after={from_date_timestamp}&before={to_date_timestamp}"
                     "&limit=100",
                     load_json("tests/resources/svp_api_response.json"))
        add_transcript_response()

        video = load_json("tests/resources/video.json")

        svp_api_client = new_svp_api_client()
        videos = svp_api_client.get_all(from_date, to_date)
        expected_videos = {parse_video(video, EXAMPLE_TRANSCRIPT)}
        self.assertEqual(len(videos), 1)
        self.assertSetEqual(set(videos), expected_videos)

    @responses.activate
    def test_get_by_ids_existing_id(self):
        expected_video = load_json("tests/resources/video.json")
        add_response(VIDEO_URL, expected_video)
        add_transcript_response()

        svp_api_client = new_svp_api_client()
        videos = svp_api_client.get_by_ids([133378])
        video = videos[0]
        self.assertEqual(len(videos), 1)
        self.assertEqual(video, parse_video(expected_video, EXAMPLE_TRANSCRIPT))

    @responses.activate
    def test_get_by_ids_nonexisting_id(self):
        add_non_video_response()
        add_transcript_response()

        svp_api_client = new_svp_api_client()
        videos = svp_api_client.get_by_ids([999999])
        self.assertEqual(len(videos), 0)

    @responses.activate
    def test_get_by_ids_mixed_ids(self):

        expected_video = load_json("tests/resources/video.json")
        add_response(VIDEO_URL, expected_video)
        add_transcript_response()
        add_non_video_response()

        svp_api_client = new_svp_api_client()
        videos = svp_api_client.get_by_ids([133378, 999999])
        video = videos[0]
        self.assertEqual(len(videos), 1)
        self.assertEqual(video, parse_video(expected_video, EXAMPLE_TRANSCRIPT))

    @responses.activate
    def test_get_by_ids_many(self):
        def random_id():
            return "".join(random.choice(string.digits) for _ in range(6))
        video_ids = [random_id() for _ in range(10)]

        for video_id in video_ids:
            expected_video = load_json("tests/resources/video.json")
            expected_video["id"] = video_id
            add_response(f"{MULTI_URL}/{video_id}?appName=test&additional=tags|metadata|nextAsset|settings",
                         expected_video)
        add_transcript_response()

        svp_api_client = new_svp_api_client()
        videos = svp_api_client.get_by_ids(video_ids)
        self.assertEqual(len(videos), len(video_ids))

    @responses.activate
    def test_list_providers(self):
        expected_response = load_json("tests/resources/svp_api_list_providers_response.json")
        expected_providers = load_json("tests/resources/svp_expected_providers.json")
        add_response(PROVIDER_URL, expected_response)
        svp_api_client = new_svp_api_client()
        providers = svp_api_client.list_available_providers()
        self.assertListEqual(providers, expected_providers)

    @responses.activate
    def test_get_non_active_json_iterable(self):
        from_date_timestamp = 1525694400
        to_date_timestamp = 1525783246
        from_date = datetime.fromtimestamp(from_date_timestamp)
        to_date = datetime.fromtimestamp(to_date_timestamp)

        add_response(f"{SEARCH_URL}?appName=test"
                     "&sort=-created&filter=status<>active"
                     f"&after={from_date_timestamp}&before={to_date_timestamp}"
                     "&additional=tags|metadata|nextAsset|settings"
                     "&limit=100",
                     load_json("tests/resources/svp_api_response.json"))
        add_transcript_response()

        video = load_json("tests/resources/video.json")

        svp_api_client = new_svp_api_client()
        videos = svp_api_client.get_non_active(from_date, to_date)
        expected_videos = {parse_video(video, EXAMPLE_TRANSCRIPT)}
        self.assertEqual(len(videos), 1)
        self.assertSetEqual(set(videos), expected_videos)
