ARG BASE=ghcr.io/open-meridian/plugin-python:0.38.0
FROM ${BASE}
WORKDIR /plugin
RUN --mount=type=bind,target=/tmp/src,rw pip install --no-cache-dir /tmp/src
USER 65532
