FROM python:3.11-slim
WORKDIR /desk
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py *.json index.html ./
ENV DB=/data/rescue.db
VOLUME /data
CMD ["sh","-c","test -n \"$DESK_PASSWORD\" && exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log"]
