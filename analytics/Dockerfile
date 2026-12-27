FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DO_NOT_TRACK=1

WORKDIR /analytics

RUN useradd --create-home --uid 1000 analyst && chown analyst:analyst /analytics

COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements-dev.txt

COPY --chown=analyst:analyst . .
USER analyst

ENTRYPOINT ["python", "-m", "pipeline"]
CMD ["--help"]
