FROM node:24-alpine AS build

WORKDIR /app

COPY package.json ./
RUN npm install

COPY tsconfig.json postcss.config.js tailwind.config.js ./
COPY src/ ./src/
COPY public/ ./public/

ENV REACT_APP_API_URL=/api

RUN npm run build

FROM nginx:alpine

COPY --from=build /app/build /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

RUN sed -i '/^user /d; s|^pid .*;|pid /tmp/nginx.pid;|' /etc/nginx/nginx.conf \
    && chown -R nginx:nginx /var/cache/nginx \
    && apk add --no-cache libcap-setcap \
    && setcap 'cap_net_bind_service=+ep' /usr/sbin/nginx \
    && apk del libcap-setcap
USER nginx

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
