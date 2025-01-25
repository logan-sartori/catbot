FROM python:3.11-slim

WORKDIR /catbot

COPY requirements.txt /catbot/
RUN pip install --no-cache-dir -r ./requirements.txt

COPY app /catbot/app
COPY config.json /catbot

CMD ["python3", "/catbot/app/catbot.py"]

