from typing import Any, Dict, NamedTuple, Tuple, Optional

from media_content_tools.utils import _dict_query


class Article(NamedTuple):
    id: str
    created: str
    published: str
    updated: str
    lifetime: int
    hotness: int
    tags: Tuple[str, ...]
    authors: Tuple[str, ...]
    content: str
    section: str
    title: str
    lead: str
    videos: Tuple[int]
    provider: str  # Note! CAPI calls this "newsroom". We want to keep consistency, so let's use "provider".


class Video(NamedTuple):
    id: int = 0
    created: int = 0
    published: int = 0
    updated: int = 0
    title: str = ""
    description: str = ""
    category: Tuple[str, ...] = tuple()
    category_description: str = ""
    tags: Tuple[str, ...] = tuple()
    next_asset: Optional[int] = None
    transcript: str = ""
    status: str = ""
    provider: str = ""


class Tag(NamedTuple):
    id: str
    title: str


class Section(NamedTuple):
    id: str
    title: str


def _extract_content(resp_json: Dict[str, Any]) -> str:
    def get_text(component):
        return component["text"]["value"] if component["type"] == "text" else None
    text_components = [get_text(component) for component in resp_json["components"]]
    return " ".join(c for c in text_components if c is not None)


def _extract_lead(resp_json: Dict[str, Any]) -> str:
    lead_components = [component for component in resp_json["components"] if component.get("subtype") == "lead"]
    if len(lead_components) > 0:
        return " ".join([component["text"]["value"] for component in lead_components])
    else:
        return ""


def _extract_videos(resp_json: Dict[str, Any]) -> Tuple[int]:
    videos = [component for component in resp_json["components"] if component["type"] == "video"]
    return [int(video['videoAsset']['id']) for video in videos]


def parse_article(resp_json: Dict[str, Any]) -> Article:
    """
    Parse the json response from the api into the `Article` definition above.
    :param resp_json: json dictionary object
    :return: parsed article
    """

    return Article(
        id=resp_json["id"],
        created=resp_json["changes"]["created"],
        published=resp_json["changes"]["published"],
        updated=resp_json["changes"]["updated"],
        lifetime=_dict_query(resp_json, ["characteristics", "lifetime"]),
        hotness=_dict_query(resp_json, ["characteristics", "hotness"]),
        tags=tuple(t["title"] for t in _dict_query(resp_json, ["tags"], []) if "title" in t),
        authors=tuple(a["title"] for a in _dict_query(resp_json, ["authors"], []) if "title" in a),
        content=_extract_content(resp_json),
        section=resp_json["section"]["title"],
        title=resp_json["title"].get("value", ""),
        lead=_extract_lead(resp_json),
        videos=tuple(_extract_videos(resp_json)),
        provider=resp_json["newsroom"]
    )


def parse_tag(resp_json: Dict[str, Any]) -> Tag:
    """
    Parse the json response from the api into the `Tag` definition above.
    :param resp_json: json dictionary object
    :return: parsed tag
    """
    return Tag(
        id=resp_json["id"],
        title=resp_json["title"],
    )


def parse_section(resp_json: Dict[str, Any]) -> Section:
    """
    Parse the json response from the api into the `Section` definition above.
    :param resp_json: json dictionary object
    :return: parsed section
    """
    return Section(
        id=resp_json["id"],
        title=resp_json["title"],
    )


def parse_video(resp_json: Dict[str, Any], transcript: Optional[str]=None) -> Video:
    """
    Parse the json response from the api into the `Video` definition above.
    :param resp_json: json dictionary object
    :param transcript: a transcript
    :return: parsed video
    """
    return Video(
        id=resp_json["id"],
        created=resp_json["created"],
        published=resp_json.get("published"),
        updated=resp_json.get("updated"),
        title=resp_json["title"],
        description=resp_json.get("description"),
        category=resp_json["category"]["title"],
        category_description=_dict_query(resp_json, ["category", "additional", "description"]),
        tags=tuple(tag["tag"] for tag in _dict_query(resp_json, ["_embedded", "tags"], [])),
        next_asset=_dict_query(resp_json, ["additional", "nextAsset", "id"]),
        transcript=transcript or "",
        status=resp_json["status"],
        provider=resp_json.get("provider")
    )
