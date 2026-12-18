FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python \
    HOST=0.0.0.0 \
    PORT=25573 \
    FIXED_BIO_PREFIX="@XIRUSMODZ" \
    FIXED_GUEST_PREFIX="xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸" \
    NO_MATCH_LIMIT=5

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip setuptools && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

RUN python3 setup_udp.py build_ext --inplace || true
RUN mkdir -p /app/teams

EXPOSE 25573

CMD ["python3", "app.py"]
