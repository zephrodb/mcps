FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir requests pyyaml flask
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
COPY tools.yaml .
CMD ["python", "server.py"]
