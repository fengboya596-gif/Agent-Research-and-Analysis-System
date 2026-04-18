# ── Stage 1: 构建 ─────────────────────────────────────────────────────────────
FROM node:20-alpine AS builder

WORKDIR /app

# 接收后端 URL 构建参数（bake 进静态资源）
ARG NEXT_PUBLIC_BACKEND_URL=http://127.0.0.1:8000
ENV NEXT_PUBLIC_BACKEND_URL=$NEXT_PUBLIC_BACKEND_URL

COPY package.json package-lock.json ./
RUN npm ci --prefer-offline

COPY . .
RUN npm run build

# ── Stage 2: 运行（最小镜像）─────────────────────────────────────────────────
FROM node:20-alpine AS runner

WORKDIR /app
ENV NODE_ENV=production

# standalone 模式只需复制这三个目录
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static     ./.next/static
COPY --from=builder /app/public           ./public 2>/dev/null || true

EXPOSE 3000

CMD ["node", "server.js"]
