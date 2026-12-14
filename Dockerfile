FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501

WORKDIR /app

# تثبيت الاعتماديات أولاً للاستفادة من طبقة الكاش
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# نسخ ملفات التطبيق والتهيئة
COPY config.py app.py ./
COPY core/ ./core/
COPY .streamlit/ ./.streamlit/

# إنشاء مجلد البيانات وتعيين مستخدم غير جذري
RUN mkdir -p /app/data && \
    adduser --disabled-password --gecos "" appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]