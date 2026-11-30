FROM node:20-alpine
WORKDIR /app
COPY package.json server.js ./
ENV NODE_ENV=production PORT=80 DATA_DIR=/data
VOLUME /data
EXPOSE 80
CMD ["node", "server.js"]
