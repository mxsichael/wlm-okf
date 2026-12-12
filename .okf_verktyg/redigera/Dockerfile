FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir pyyaml pillow tzdata
WORKDIR /data/bundle
# Koden läses från repot (/data/bundle/.okf_verktyg), så en omstart räcker när verktygen uppdateras.
RUN git config --system --add safe.directory '*'
ENV TZ=Europe/Stockholm PYTHONUNBUFFERED=1
EXPOSE 8091
CMD ["python", "-I", "/data/bundle/.okf_verktyg/redigera/app.py", "--bundle", "/data/bundle", "--cache", "/tmp/okf_cache", "--port", "8091"]
