FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m mythos
COPY . .
USER mythos
ENV PORT=8000 MYTHOS_ENV=production
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(chr(80)+chr(79)+chr(82)+chr(84),8000)}/health')"
CMD ["sh","-c","gunicorn -b 0.0.0.0:${PORT:-8000} app:app"]
