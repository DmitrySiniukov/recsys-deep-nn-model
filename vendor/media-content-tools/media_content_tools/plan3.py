import json
import logging

from glob import glob
from media_content_tools.assets import Article
from pathlib import Path
from typing import Dict, List, Any

from .clients import CAPIClient

logger = logging.getLogger(__name__)


def _plan3_extract_content(obj: dict) -> str:
    text_content = [obj['title']]
    for r in obj['resources']:
        if r['type'] == 'subheading':
            if 'text' in r and r['text']:
                text_content.append(r['text'])
        elif r['type'] in ('text', 'fact') and 'paragraphs' in r:
            for p in r['paragraphs']:
                if p['blockType'] in ('heading', 'paragraph', 'quote'):
                    text_content.append(p['text']['value'])
                elif p['blockType'] in ('list:ordered', 'list:unordered'):
                    for item in p['items']:
                        text_content.append(item['value'])
    return " ".join(text_content)


def _plan3_extract_lead(plan3_article: Dict[str, Any]) -> str:
    resources = plan3_article["resources"]
    content = []
    for res in resources:
        if res["type"] == "text" and res.get("subtype") == "lead" and "paragraphs" in res:
            for paragraph in res["paragraphs"]:
                if paragraph["blockType"] == "paragraph":
                    content.append(paragraph["text"]["value"])
            return " ".join(content)
    return ""


def _plan3_extract_videos(plan3_article: Dict[str, Any]):
    videos = []
    for res in plan3_article["resources"]:
        if res["type"] == "video":
            videos.append(res["svpId"])
    return videos


def _plan3_extract_section(plan3_article: Dict[str, Any], capi_client: CAPIClient) -> str:
    section = capi_client.get_sections_by_id([plan3_article["section"]["id"]])
    if len(section) == 0:
        return plan3_article["section"]["id"]
    else:
        return section[0].title


def _plan3_extract_tags(plan3_article: Dict[str, Any], capi_client: CAPIClient) -> List[str]:
    return [tag.title for tag in capi_client.get_tags_by_id([tag["id"] for tag in plan3_article["tags"]])]


def parse_plan3_article(plan3_article: Dict[str, Any],
                        capi_client: CAPIClient) -> Article:
    return Article(
        id=plan3_article["id"],
        provider=plan3_article["newsroom"],
        title=plan3_article["title"],
        section=_plan3_extract_section(plan3_article, capi_client),
        created=plan3_article.get("created"),
        published=plan3_article.get("published"),
        updated=plan3_article.get("updated"),
        lifetime=plan3_article.get("newsLifetime"),
        hotness=plan3_article.get("newsValue"),
        tags=_plan3_extract_tags(plan3_article, capi_client),
        authors=[auth["id"] for auth in plan3_article["authors"]],
        content=_plan3_extract_content(plan3_article),
        lead=_plan3_extract_lead(plan3_article),
        videos=_plan3_extract_videos(plan3_article),
    )


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)

    argparser = argparse.ArgumentParser()
    aa = argparser.add_argument

    aa("--plan3-dir", type=Path, required=True,
       help="Directory containing plan3 articles. Each file in the directory should be an article.")
    aa("--output-file", type=Path, required=True,
       help="Output file. Each line will be a parsed article in json format.")
    aa("--capi-user", type=str, required=True, help="CAPI user.")
    aa("--capi-pwd", type=str, required=True, help="CAPI pwd.")
    aa("--capi-cache-dir", type=Path, default=None, help="CAPI cache dir.")
    aa("--provider", type=str, default="ap", help="The provider that articles come from.")

    args = argparser.parse_args()

    capi_client = CAPIClient(args.capi_user, args.capi_pwd, args.provider, cache_dir=args.capi_cache_dir)
    article_paths = glob(str(args.plan3_dir / "*"))

    with args.output_file.open("w") as fp:

        for i, path in enumerate(article_paths):

            if i % 10000 == 0:
                logger.info(f"Processed {i} / {len(article_paths)} articles."
                            f" {round(i / len(article_paths) * 100, 2)}%.")

            with open(path, "r") as f:
                article = json.load(f)
                art = parse_plan3_article(article, capi_client)
            fp.write(json.dumps(art._asdict()) + "\n")
