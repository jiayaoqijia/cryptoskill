FROM node:22.20-bookworm
RUN ssh-keygen -t rsa -b 4096 -f /etc/ssh/deploy_key -N ''
COPY . /app
