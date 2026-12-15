FROM node:24-slim

WORKDIR /app

COPY package.json package-lock.json ./
COPY install-dependencies.sh /usr/local/bin/kitab-frontend-dependencies
RUN sh /usr/local/bin/kitab-frontend-dependencies

COPY . .

EXPOSE 5173

ENTRYPOINT ["sh", "/usr/local/bin/kitab-frontend-dependencies"]
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
