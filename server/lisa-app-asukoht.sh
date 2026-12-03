#!/usr/bin/env bash
# K-TVA4-26MS: lisab Nginxi asukoha /app/ → õpilase Node'i rakendus (sama port mis /api/).
# Kasutus serveris: sudo bash lisa-app-asukoht.sh
# Võib käivitada korduvalt. Kui nginx -t ebaõnnestub, taastatakse vana seadistus.
set -euo pipefail
CONF=/etc/nginx/sites-available/kursus
[[ $EUID -eq 0 ]] || { echo "Käivita sudo-ga."; exit 1; }
[[ -f $CONF ]] || { echo "Puudub $CONF (käivita enne seadista-server.sh)"; exit 1; }
if grep -q 'location /app/' "$CONF"; then echo "/app/ on juba olemas, midagi ei muudetud."; exit 0; fi

cp "$CONF" "$CONF.enne-app"
TMP=$(mktemp)
awk '
  /location \/api\/ \{/ && !done {
    print "    # Variant B: kogu rakendus (leht + API) aadressil /app/"
    print "    location = /app { return 301 /app/; }"
    print "    location /app/ {"
    print "        if ($api_port = 0) { return 503; }"
    print "        rewrite ^/app/(.*)$ /$1 break;"
    print "        proxy_pass http://127.0.0.1:$api_port;"
    print "        proxy_set_header Host $host;"
    print "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;"
    print "        proxy_set_header X-Forwarded-Proto $scheme;"
    print "    }"
    print ""
    done = 1
  }
  { print }
' "$CONF" > "$TMP"
grep -q 'location /app/' "$TMP" || { echo "Ei leidnud kohta 'location /api/', midagi ei muudetud."; rm -f "$TMP"; exit 1; }
cat "$TMP" > "$CONF"; rm -f "$TMP"

if nginx -t; then
  systemctl reload nginx
  echo "Valmis: http://<kasutaja>.$(cat /etc/kursus-domeen 2>/dev/null || echo '<domeen>')/app/"
  echo "Varukoopia: $CONF.enne-app"
else
  echo "nginx -t ebaõnnestus, taastan vana seadistuse."
  cp "$CONF.enne-app" "$CONF"; exit 1
fi
