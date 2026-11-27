# Dashboard image: build with Node, serve the static files with nginx.
FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# unprivileged variant: runs as uid 101 on port 8080 (Kubernetes "restricted" pod security)
FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY --from=build /web/dist /usr/share/nginx/html
COPY --from=build /web/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
