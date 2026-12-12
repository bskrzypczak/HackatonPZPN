# Judge: docker build -t pzpn-scheduler .   then   docker run --rm -v "$PWD/io:/io" pzpn-scheduler --input /io/data.json --output /io/result.json
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY solve.py ./
COPY scheduler ./scheduler

# the jury runs the container as UID 10000 with a read-only file system (only /tmp and the output directory are writable)
USER 10000
ENTRYPOINT ["python", "/app/solve.py", "--basic"]
