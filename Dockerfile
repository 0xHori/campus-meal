FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home meal && mkdir /app/data /app/inbox && chown meal /app/data /app/inbox
COPY *.py *.sql *.csv ./
COPY web ./web
USER meal
EXPOSE 8765
CMD ["python","-m","uvicorn","fast_app:app","--host","0.0.0.0","--port","8765"]
