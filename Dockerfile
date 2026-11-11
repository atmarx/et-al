# Et Al and the constructed libraries: one image, four services
# (campus library, consortium library, the desk, the worker), told apart by
# the command each runs.  Same pinned base as usage-mcp.
FROM python:3.12-slim@sha256:dddfd7e07f9d15aeeca61529320492139d21cac7f0070c00609243e51e4e0016
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY libraries/ libraries/
COPY etal/ etal/
RUN useradd -r -u 10001 svc && mkdir -p /data && chown svc /data
USER svc
EXPOSE 8080
CMD ["python", "-m", "etal.desk"]
