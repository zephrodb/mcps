FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir flask requests pyyaml
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY config.yaml .
CMD ["python", "server.py"]
