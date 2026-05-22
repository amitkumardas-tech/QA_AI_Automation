FROM python:3.11-slim

WORKDIR /load-testing

COPY requirements.txt /load-testing/requirements.txt
RUN pip install --no-cache-dir -r /load-testing/requirements.txt

COPY . /load-testing

EXPOSE 8089

ENTRYPOINT ["locust", "-f", "locustfile.py"]
