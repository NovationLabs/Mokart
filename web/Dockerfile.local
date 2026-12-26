FROM node:24-alpine

WORKDIR /app

COPY package.json ./

RUN npm install

COPY tsconfig.json postcss.config.js tailwind.config.js ./
COPY src/ ./src/
COPY public/ ./public/

EXPOSE 3000

CMD ["npm", "start"]
