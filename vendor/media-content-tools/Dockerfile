FROM python:3.6-slim

RUN useradd -r -m -u 1000 -d /home/service service
WORKDIR /home/service

COPY requirements.txt .

RUN pip3 install -r requirements.txt
RUN pip3 install coverage==4.4.2 \
  flake8==3.5.0

COPY build .

# This installs using setup.py which installs all modules in this project.
RUN pip3 install --no-deps .
RUN rm -r media_content_tools

USER service
