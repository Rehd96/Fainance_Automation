FROM node:20-alpine AS builder

WORKDIR /app

ARG VITE_API_URL=/api
ARG VITE_WS_URL=
ARG VITE_WS_PATH=/socket.io/
ARG VITE_BASE=/
ENV VITE_API_URL=$VITE_API_URL
ENV VITE_WS_URL=$VITE_WS_URL
ENV VITE_WS_PATH=$VITE_WS_PATH
ENV VITE_BASE=$VITE_BASE

COPY package.json .
RUN npm install

COPY . .
RUN npm run build

# ── Serve with Nginx ──────────────────────────────────────────────
FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
