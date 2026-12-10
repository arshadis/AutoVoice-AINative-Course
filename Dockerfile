FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONUTF8=1
ENV LANG=C.UTF-8
ENV HW3_DB=/data/hw3.db

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    ffmpeg tzdata && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY prompts/ ./prompts/
COPY fixtures/ ./fixtures/
COPY .streamlit/config.toml ./.streamlit/config.toml
COPY start.sh .

COPY submission_evidence/ /opt/hw3-evidence/

RUN mkdir -p /data

EXPOSE 8501

CMD ["bash", "start.sh"]
