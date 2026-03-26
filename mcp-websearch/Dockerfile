FROM python:3.11-slim

WORKDIR /app

RUN pip install requests

COPY server.py /app/server.py

CMD ["python3", "server.py"]
