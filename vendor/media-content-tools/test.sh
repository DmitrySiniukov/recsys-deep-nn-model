#!/usr/bin/env bash

set -e

flake8
coverage run --source=media_content_tools -m unittest discover -s tests
coverage report -m
