FROM python:3.12-slim
RUN python -m pip install --no-cache-dir pytest==9.2.0
COPY execution.py /opt/execution.py
USER 65534:65534
WORKDIR /tmp
ENTRYPOINT ["python", "-I", "-B", "/opt/execution.py"]
