FROM node:20-slim

WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install

COPY . .
RUN npm run build

EXPOSE 3000
ENV NEXT_PUBLIC_API_BASE=http://backend:8000
CMD ["npm", "run", "start"]
