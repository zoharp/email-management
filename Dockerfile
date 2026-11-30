# Stage 1: frontend
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --omit=dev --ignore-scripts || npm install --omit=dev --ignore-scripts
RUN npm install --no-save vite @vitejs/plugin-react
COPY frontend/ ./
RUN npx vite build

# Stage 2: API (serves the built frontend from /app/frontend/dist)
FROM python:3.12-slim
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# Search by meaning (D33): bake the local embedding model into the image so a machine never downloads it at start
ENV EMBED_CACHE=/app/models
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', cache_dir='/app/models')"
ADD https://github.com/benbjohnson/litestream/releases/download/v0.3.13/litestream-v0.3.13-linux-amd64.tar.gz /tmp/ls.tgz
RUN tar -C /usr/local/bin -xzf /tmp/ls.tgz && rm /tmp/ls.tgz
COPY backend/app ./app
COPY user-manual /app/user-manual
COPY release_notes.json /app/release_notes.json
COPY --from=web /web/dist /app/frontend/dist
COPY litestream.yml /etc/litestream.yml
COPY docker-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENV MAIL_DB=/data/mail.db
EXPOSE 8080
CMD ["/entrypoint.sh"]
