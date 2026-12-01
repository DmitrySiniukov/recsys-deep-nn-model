DOCKER_TAG ?= latest
DOCKER_IMAGE ?= containers.schibsted.io/mptml/media-content-tools:$(DOCKER_TAG)
DOCKER_BINARY ?= docker
DOCKER_USER ?= service
BUILD_DIR ?= build

.PHONY: pull build docker-shell docker-test docker-test clean

all: build docker-test

# Docker targets
pull:
	$(DOCKER_BINARY) pull $(DOCKER_IMAGE)

build:
	mkdir -p $(BUILD_DIR)
	cp -r .flake8 setup.py bin tests media_content_tools test.sh $(BUILD_DIR)
	$(DOCKER_BINARY) build --rm -t $(DOCKER_IMAGE) .

docker-shell:
	$(DOCKER_BINARY) run --rm -it \
		$(DOCKER_IMAGE) \
		/bin/bash

docker-test:
	$(DOCKER_BINARY) run --rm -it \
		$(DOCKER_IMAGE) \
		./test.sh

clean:
	rm -rf $(BUILD_DIR)
