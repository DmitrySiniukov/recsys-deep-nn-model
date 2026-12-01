from setuptools import setup, find_packages

setup(name='media-content-tools',
      version='4.11.1',
      description='Tools for easier downloading and parsing of Schibsted media content',
      url='https://github.schibsted.io/spt-mediaplatform/media-content-tools',
      packages=find_packages(include=["media_content_tools*"]),
      install_requires=[r.strip() for r in open("requirements.txt").readlines()],
      scripts=['bin/parse_media_content', 'bin/capi_cache', 'bin/capi_get_by_ids', 'bin/capi_get_by_time_range'],
      zip_safe=False)
