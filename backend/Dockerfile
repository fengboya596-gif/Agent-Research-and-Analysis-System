FROM python:3.11-slim

WORKDIR /app

# 安装系统依赖（camelot-py 需要 ghostscript；pdfplumber 需要 libpoppler）
RUN apt-get update && apt-get install -y --no-install-recommends \
    ghostscript \
    libpoppler-cpp-dev \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# 先复制依赖文件，利用 Docker 层缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制源码
COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
