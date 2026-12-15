# Validation tool: Python standard library only, nothing to install.
FROM python:3.12-slim
WORKDIR /app
COPY server.py ./
COPY static ./static
# the files may arrive readable by their owner only; the service runs as another user
RUN chmod -R a+rX /app
ENV VT_DATA=/data VT_PORT=8080 PYTHONUNBUFFERED=1
EXPOSE 8080
# /data holds bundle.json (you copy it there) and validation.db (the answers). Mount it from the host.
VOLUME /data
CMD ["python3", "server.py"]
