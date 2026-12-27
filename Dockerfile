FROM python:3.12-slim
WORKDIR /app
COPY services services
COPY deploy deploy
RUN pip install --no-cache-dir -e services/commerce-api -e services/mcp-server -e services/agent
CMD ["sh", "-c", "alembic -c services/commerce-api/alembic.ini upgrade head && python -m deploy.gateway"]
