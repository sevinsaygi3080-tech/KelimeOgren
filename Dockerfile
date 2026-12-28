# Digest sabitlenmistir: ayni imaj her derlemede kullanilir.
# Guncellemek icin: docker buildx imagetools inspect python:3.13-slim
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        git wget ca-certificates file zsync \
        tk8.6 xvfb xauth \
    && rm -rf /var/lib/apt/lists/*

# Proje dosyalari ve bagimliliklar (tek liste: requirements.txt)
WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[dev]"

# appimagetool
RUN wget -q -O /usr/local/bin/appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage \
    && chmod +x /usr/local/bin/appimagetool
