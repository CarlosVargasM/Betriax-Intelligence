FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir gunicorn==23.0.0 google-auth==2.63.7 requests==2.34.2
ENV PORT=8080 PYTHONUNBUFFERED=1
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 300 betriax_cloud:application"]
