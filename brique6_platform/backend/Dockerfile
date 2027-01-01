FROM python:3.12-slim

WORKDIR /app
COPY brique6_platform/backend/requirements.txt brique6_platform/backend/requirements.txt
RUN pip install --no-cache-dir -r brique6_platform/backend/requirements.txt

COPY shared shared
COPY brique1_nlp brique1_nlp
COPY brique2_serving brique2_serving
COPY brique3_rag brique3_rag
COPY brique4_agent brique4_agent
COPY brique5_sec_eval brique5_sec_eval
COPY brique6_platform/__init__.py brique6_platform/__init__.py
COPY brique6_platform/backend brique6_platform/backend

ENV AI_MODE=mock
ENV B6_DATA_DIR=/tmp/iliacode-data

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "brique6_platform.backend.main:app", "--host", "0.0.0.0", "--port", "8000"]

