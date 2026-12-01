import boto3
import concurrent.futures
import functools
import logging
import requests

from datetime import datetime, timezone
from requests_aws4auth import AWS4Auth
from typing import Iterable, Optional, Union, List, Dict, Tuple

logger = logging.getLogger(__name__)

_MAX_PARALLEL_REQUEST_WORKERS = 50

_DATE_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

_DEFAULT_AWS_REGION = "eu-west-1"
_ELASTICSEARCH_SERVICE_NAME = "es"


def _ensure_timezone_aware(date_time: datetime) -> datetime:
    if date_time.tzinfo is None:
        logger.info("Timezone is not provided. Setting timezone to UTC.")
        date_time = date_time.replace(tzinfo=timezone.utc)
    return date_time


def _dict_query(resp_json: Dict, fields: List[str], default_value=None):
    """
    Query a nested list, or if any keys are missing from Dict, return `default_value`.
    """
    if resp_json is None or len(fields) < 1:
        return default_value
    if len(fields) == 1:
        return resp_json.get(fields[0]) or default_value
    else:
        return _dict_query(resp_json.get(fields[0]), fields[1:], default_value)


def _single_request(url: str, auth: Optional[Tuple[str, str]]=None):
    # TODO: add support for retries here.
    try:
        return requests.get(url, auth=auth)
    except Exception as e:
        logger.debug(f"Exception for {url}")
        logger.debug(e)
        return None


def _parallel_requests(urls: Iterable[str], auth: Optional[Tuple[str, str]]=None):
    single_request = functools.partial(_single_request, auth=auth)
    with concurrent.futures.ThreadPoolExecutor(max_workers=_MAX_PARALLEL_REQUEST_WORKERS) as executor:
        return [r for r in executor.map(single_request, urls)]


def _parallel_requests_with_nones(urls: List[Union[None, str]],
                                  n_retries: int=3,
                                  auth: Optional[str]=None):

    logger.debug(f"Making {len(list(filter(None, urls)))} requests for transcripts.")

    def response_handler(r):
        if r is None:
            return None
        if r.status_code == 200:
            r.encoding = 'utf-8'
            return r.text
        else:
            logger.warning(f"Request failed with code {r.status_code}")

    resps = [response_handler(resp) for resp in _parallel_requests([url for url in urls if url is not None], auth)]

    transcripts = [None for _ in urls]
    transcript_indices = [i for i, url in enumerate(urls) if url is not None]
    for i, transcript in zip(transcript_indices, resps):
        transcripts[i] = transcript
    return transcripts


def boto_session_to_auth(sess: boto3.Session,
                         region: str=_DEFAULT_AWS_REGION,
                         service: str=_ELASTICSEARCH_SERVICE_NAME) -> AWS4Auth:
    """Use a boto3 session to get AWS credentials, in the form of an AWS4Auth object"""
    credentials = sess.get_credentials()
    return AWS4Auth(credentials.access_key,
                    credentials.secret_key,
                    region,
                    service,
                    session_token=credentials.token)
