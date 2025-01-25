FROM python:3.11-slim

WORKDIR /catbot

COPY requirements.txt .
RUN pip install --no-cache-dir -r ./requirements.txt

COPY app ./app
COPY config.json .

CMD ["python3", "-u", "/catbot/app/catbot.py"]

