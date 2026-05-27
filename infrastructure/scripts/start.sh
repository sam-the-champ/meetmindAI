#!/bin/bash
set -e

echo "🚀 Starting MeetMind..."

# Copy env if missing
if [ ! -f .env ]; then
  cp .env.example .env
  echo "⚠️  .env created from .env.example — fill in your secrets before continuing."
  exit 1
fi

# Start infrastructure first
docker-compose up -d postgres redis
echo "⏳ Waiting for Postgres..."
until docker-compose exec -T postgres pg_isready -U meetmind; do sleep 1; done
echo "✅ Postgres ready"

# Start all services
docker-compose up -d
echo "✅ MeetMind running:"
echo "   Frontend  → http://localhost:3000"
echo "   API       → http://localhost:8000"
echo "   API Docs  → http://localhost:8000/api/docs"
echo "   Flower    → http://localhost:5555"
echo "   Grafana   → http://localhost:3001"
