FROM python:3.12-slim
ENV TZ=Europe/Stockholm PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir tzdata
# Koden läses från repot (monteras som /kod), så en omstart räcker när mallen uppdateras.
CMD ["sh", "-c", "python -I /kod/server.py --data /data --port ${PORT:-8091}"]
