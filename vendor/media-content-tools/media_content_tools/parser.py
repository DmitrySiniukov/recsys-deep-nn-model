import json
from io import TextIOWrapper
from typing import List


# TODO: Should this be deprecated/removed?

class Article:
    def __init__(self,
                 id: str,
                 lifetime: int,
                 newsvalue: int,
                 section: str,
                 tags: List[str],
                 content: List[str]):
        self.id = id
        self.lifetime = int(lifetime)
        self.newsvalue = int(newsvalue)
        self.section = section
        self.tags = tags
        self.content = content

    @staticmethod
    def from_dict(json_object: dict):
        return Article(
            id=json_object['id'],
            lifetime=json_object['newsLifetime'],
            newsvalue=json_object['newsValue'],
            section=json_object['section']['id'],
            tags=json_object['tags'],
            content=extract_resource_content(json_object)
        )

    def __str__(self):
        return json.dumps(self.__dict__, ensure_ascii=False)


def loads(json_string: str) -> Article:
    return Article.from_dict(json.loads(json_string))


def load(json_file: TextIOWrapper) -> Article:
    return Article.from_dict(json.load(json_file))


def extract_resource_content(obj: dict) -> List[str]:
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

    return text_content
