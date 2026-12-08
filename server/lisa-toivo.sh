#!/usr/bin/env bash
# Õpetaja kaust /var/www/toivo + API port Nginxi map'i
set -euo pipefail
U=toivo
DOMEEN=$(cat /etc/kursus-domeen)
MAP=/etc/nginx/kursus-pordid.map

id "$U" &>/dev/null || { echo "Kasutajat $U pole"; exit 1; }

if [[ ! -d "/var/www/$U" ]]; then
  install -d -m 755 -o "$U" -g "$U" "/var/www/$U"
  echo "<h1>Õpetaja demo</h1>" > "/var/www/$U/index.html"
  chown "$U:$U" "/var/www/$U/index.html"
  chmod 644 "/var/www/$U/index.html"
fi

port=$((2000 + $(id -u "$U")))
grep -q "^ *$U " "$MAP" || echo "    $U $port;" >> "$MAP"

nginx -t && systemctl reload nginx
echo "Valmis: http://$U.$DOMEEN  (API port $port)"
