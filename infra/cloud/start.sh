#!/bin/sh
# Lance l'API (port interne 8000, migrations comprises) et le site Web sur $PORT.
# Le site démarre tout de suite pour que l'hébergeur voie le port ouvert ; l'API le rejoint
# après ses migrations. Si l'un des deux s'arrête, le conteneur s'arrête et l'hébergeur le relance.
cd /app/backend
/app/backend/.venv/bin/python scripts/cloud_start.py &
API_PID=$!
cd /app/web
HOSTNAME=0.0.0.0 node apps/web/server.js &
WEB_PID=$!
while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do sleep 5; done
echo "Un des services s'est arrêté"
exit 1
