# 前端构建 + Caddy（自动申请 HTTPS 证书）。构建上下文是 frontend/
FROM node:22-alpine AS builder
WORKDIR /app
COPY package*.json ./
# 锁文件记录的是国内镜像地址，在海外服务器上改从官方源下载
RUN npm ci --registry=https://registry.npmjs.org --replace-registry-host=always
COPY . .
ENV VITE_PUBLIC_DEPLOY=1
RUN npm run build

FROM caddy:2-alpine
COPY --from=builder /app/dist /srv
