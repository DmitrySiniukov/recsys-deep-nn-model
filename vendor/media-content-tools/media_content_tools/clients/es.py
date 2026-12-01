import logging

from datetime import datetime
from elasticsearch import Elasticsearch, RequestsHttpConnection
from elasticsearch.helpers import scan
from typing import Dict, Union, List, Any, Sequence, Optional
from requests_aws4auth import AWS4Auth

from media_content_tools.utils import _ensure_timezone_aware, _parallel_requests_with_nones
from media_content_tools.assets import parse_video, Video


logger = logging.getLogger(__name__)

TermsQuery = Dict[str, Union[List[str], List[int]]]
RangeQuery = Dict[str, Dict[str, int]]

ES_HOST = 'search-video-updates-domain-a2cvirms6orhu5gmi3jiquyele.eu-west-1.es.amazonaws.com'


class Providers(object):
    """This class represents a set of providers. We can define that set as a while
    list, that is which providers it contains, or a black list, that is which
    providers it should not contain
    """

    def __init__(self,
                 white_list: List[str]=None,
                 black_list: List[str]=None) -> None:

        assert(white_list is None or black_list is None)
        assert(white_list != black_list)

        self._white_list = white_list
        self._black_list = black_list

    def is_white_list(self) -> bool:
        return self._black_list is None

    def providers(self) -> List[str]:
        if self.is_white_list():
            return self._white_list
        else:
            return self._black_list


def connect2es(es_host: str, aws_auth: AWS4Auth) -> Elasticsearch:
    """Use AWS4Auth credentials to connect to an AWS Elasticsearch endpoint."""
    logger.info('Connecting to the ES Endpoint {0}'.format(es_host))
    return Elasticsearch(
        hosts=[{'host': es_host, 'port': 443}],
        http_auth=aws_auth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection)


def get_global_id(video: Dict[str, Any], provider: Optional[str] = None) -> str:
    """Get a global (within the ES index) id
    :param video: a video
    :param provider: provider code (optional)
    :return: id as a string
    """
    provider = provider or video.get('provider')
    if provider is None:
        return str(video['id'])
    return f"{provider}:{video['id']}"


def _get_es_terms_query(field: str, terms: Union[List[str], List[int], str, int]) -> Dict[str, Any]:
    """Produce a terms query in the elasticsearch DSL
    (https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl-terms-query.html).
    Args:
        field:  Field to search
        terms:  Acceptable values of `field`
    Returns:
        Query in elasticsearch DSL
    """
    body = {
        "terms": {}
    }
    query = terms if isinstance(terms, list) else [terms]
    body['terms'][field] = query
    return body


def _get_es_range_timestamps_query(field_name: str, from_date: datetime, to_date: datetime) -> RangeQuery:
    """Produce a query for a range of timestamps in elasticsearch DSL
    (https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl-range-query.html)
    Args:
        field_name: Name of the field containing timestamps.
        from_date:  Datetime of minimum acceptable timestamp.
        to_date:    Datetime of maximum acceptable timestamp.
    Returns:
        Query in elasticsearch DSL
    """
    base = {
        "range": {}
    }
    from_date = _ensure_timezone_aware(from_date)
    to_date = _ensure_timezone_aware(to_date)

    from_timestamp = int(from_date.timestamp())
    to_timestamp = int(to_date.timestamp())

    base["range"][field_name] = {
        "gte": from_timestamp,
        "lte": to_timestamp
    }

    return base


def _get_es_bool_query(queries: Sequence[Union[RangeQuery, TermsQuery]]=None,
                       not_queries: Sequence[Union[RangeQuery, TermsQuery]]=None) -> Dict[str, Any]:
    """Take multiple queries and construct a query in the elasticsearch DSL to combine all their conditions."""
    base = {
        "query": {
            "bool": {
                "filter": [],
                "must_not": []
            }
        }
    }

    if queries is not None:
        for query in queries:
            base["query"]["bool"]["filter"].append(query)

    if not_queries is not None:
        for query in not_queries:
            base["query"]["bool"]["must_not"].append(query)

    return base


def build_query(provider: Providers,
                show_all: Optional[bool]=False,
                ids: Optional[List[str]]=None,
                status: Optional[str]=None,
                not_status: Optional[str]=None,
                range_field: Optional[str]=None,
                from_date: Optional[datetime]=None,
                to_date: Optional[datetime]=None):
    """Function for building ES queries specific to video data

    Args:
        provider:       SVP provider
        show_all:       If True will include videos with any value of `showInNewest`, o/w only with `showInNewest`==True
        ids:            Optional filter on ids
        status:         Optional filter on status
        not_status:     Optional filter on all statuses except `not_status` (for finding non-active videos)
        range_field:    Optional field name on which to perform range query.
        from_date:      Optional lower bound for range_query
        to_date:        Optional upper bound for range_query
    """
    queries = []
    not_queries = []

    if provider.is_white_list():
        queries.append(_get_es_terms_query("provider", provider.providers()))
    else:
        not_queries.append(_get_es_terms_query("provider", provider.providers()))

    if not show_all:
        queries.append(_get_es_terms_query("showInNewest", True))

    if ids is not None:
        queries.append(_get_es_terms_query("id", ids))

    if from_date is not None and to_date is not None and range_field is not None:
        queries.append(_get_es_range_timestamps_query(range_field, from_date, to_date))

    if status is not None:
        queries.append(_get_es_terms_query("status", status))

    if not_status is not None:
        not_queries.append(_get_es_terms_query("status", not_status))

    return _get_es_bool_query(queries, not_queries)


class VideoElasticSearchClient(object):
    def __init__(self,
                 aws_auth: AWS4Auth,
                 svp_provider: Union[str, Providers]=Providers(white_list=["vgtv"]),
                 es_host: str=ES_HOST) -> None:

        # For backwards compatibility. We should remove the option of passing a
        # naked string as provider at some point
        if type(svp_provider) is str:
            self._provider = Providers(white_list=[svp_provider])
        else:
            self._provider = svp_provider

        self._es = connect2es(es_host, aws_auth)
        self._doc_type = "video"
        self._index = "videos"

    def get_by_ids(self, ids: List[str]):
        """Fetch videos by ids. Includes hidden videos"""
        return self._search(show_all=True, ids=ids)

    def get_all(self, from_date: datetime, to_date: datetime, show_all: bool=False, status: str=None) -> List[Video]:
        """Fetch videos by date range in which they were created."""
        return self._search(show_all=show_all,
                            from_date=from_date,
                            to_date=to_date,
                            range_field="created",
                            status=status)

    def get_inactive_updates(self, from_date: datetime, to_date: datetime):
        """Fetch inactive videos updated within date range."""
        return self._search(from_date=from_date, to_date=to_date, range_field="updated", not_status="active")

    def _search(self,
                show_all: bool=False,
                ids: Optional[List[str]]=None,
                status: Optional[str]=None,
                not_status: Optional[str]=None,
                range_field: Optional[str]=None,
                from_date: Optional[datetime]=None,
                to_date: Optional[datetime]=None) -> List[Video]:
        """Given conditions, return relevant Videos"""

        query = build_query(provider=self._provider,
                            show_all=show_all,
                            ids=ids,
                            status=status,
                            not_status=not_status,
                            range_field=range_field,
                            from_date=from_date,
                            to_date=to_date)

        # Get results from ES search
        search_result = self._scan(query)

        # Get transcripts
        urls = [vid.get('transcript') for vid in search_result]
        transcripts = _parallel_requests_with_nones(urls)

        return [parse_video(video, transcript) for video, transcript in zip(search_result, transcripts)]

    def _scan(self, query):
        """Utility for returning all relevant results from an es search."""
        return [result['_source'] for result in scan(self._es,
                                                     index=self._index,
                                                     doc_type=self._doc_type,
                                                     query=query)]
