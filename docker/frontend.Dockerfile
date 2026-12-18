# AIU FindIt - React + Vite Frontend Dockerfile (Multi-stage)
# Build context: repository root (e.g. docker build -f docker/frontend.Dockerfile .)

# ---------- Stage 1: Build ----------
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies from the lockfile first for layer caching.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Copy only the frontend source files needed for the build (never .env or node_modules).
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src

RUN npm run build

# ---------- Stage 2: Production (Nginx) ----------
FROM nginx:1.27-alpine

# Copy the compiled Vite static bundle and custom Nginx reverse-proxy config.
COPY --from=builder /app/dist /usr/share/nginx/html
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
