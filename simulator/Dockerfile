FROM python:3.14-alpine
ENV PYTHONUNBUFFERED=1
COPY simulate.py /
USER 1000
ENTRYPOINT ["python", "/simulate.py"]
