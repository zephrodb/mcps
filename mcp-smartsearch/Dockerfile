FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir flask requests

COPY . /app

ENV PYTHONUNBUFFERED=1

CMD ["python", "server.py"]

