#FROM python:3.11-slim
#WORKDIR /app
#RUN pip install --no-cache-dir flask requests pyyaml
#COPY requirements.txt .
##RUN pip install --no-cache-dir -r requirements.txt
#COPY server.py .
#CMD ["python", "server.py"]
FROM python:3.11-slim

RUN apt-get update && apt-get install -y docker.io && apt-get clean

WORKDIR /app
COPY . /app

RUN pip install -r requirements.txt

CMD ["python3", "server.py"]
