#!/usr/bin/env bash
# =============================================================================
# K-TVA4-26MS: HTTPS kursuseserverile (Let's Encrypt)
#
# sslip.io all ei saa teha wildcard-sertifikaati (vajab DNS-i), seega tehakse
# üks sertifikaat, kus on põhidomeen + iga õpilase alamdomeen (max 100 nime).
# Kinnitus käib HTTP kaudu (webroot /var/www/_acme), seega peab port 80 olema
# internetist ligipääsetav.
#
# Kasutus:  sudo bash lisa-ssl.sh <e-post>
#   Käivita uuesti iga kord, kui lisa-opilased.sh lisas uusi õpilasi.
#   Uuendamine käib automaatselt (certbot.timer), pärast uuendust nginx reload.
#
# HTTP jääb tööle samamoodi (ümbersuunamist pole), sest õpilaste deploy
# tervisekontroll kasutab http:// aadressi.
#
# Ohutus: kui nginxi konf on juba enne vigane, ei tehta midagi. Vea korral
# võetakse tagasi ainult selle käivituse muudatused.
# =============================================================================
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Käivita sudo-ga."; exit 1; }
EPOST="${1:?Kasutus: sudo bash $0 <e-post>}"
CONF=${KURSUS_NGINX_CONF:-/etc/nginx/sites-available/kursus}
MAP=/etc/nginx/kursus-pordid.map
SSL_CONF=/etc/nginx/conf.d/kursus-ssl.conf
DOMEEN=$(cat /etc/kursus-domeen)
CERT=kursus
AEG=$(date +%Y%m%d-%H%M%S)

grep -q 'acme-challenge' "$CONF" || { echo "Käivita enne: sudo bash paigalda-kontroll.sh"; exit 1; }
if ! nginx -t 2>/dev/null; then
  nginx -t || true
  echo
  echo "Nginxi seadistus on juba enne seda skripti vigane (vt üleval). Paranda see enne."
  echo "Midagi ei muudetud."
  exit 1
fi

echo ">> 1/4 certbot"
command -v certbot >/dev/null || { apt-get update; apt-get -y install certbot; }
install -d -m 755 /var/www/_acme

echo ">> 2/4 Domeenid"
DOMEENID=("$DOMEEN")
while read -r u; do
  [[ -n "$u" ]] && DOMEENID+=("$u.$DOMEEN")
done < <(sed -n 's/^[[:space:]]*\([a-z0-9-]*\)[[:space:]]\+[0-9]\+;.*/\1/p' "$MAP" | sort -u)
(( ${#DOMEENID[@]} <= 100 )) || { echo "Liiga palju nimesid (${#DOMEENID[@]} > 100)"; exit 1; }
echo "   ${#DOMEENID[@]} nime: ${DOMEENID[*]:0:4} ..."
ARGS=(); for d in "${DOMEENID[@]}"; do ARGS+=(-d "$d"); done

echo ">> 3/4 Sertifikaat (enne proov, et mitte Let's Encrypti limiiti kulutada)"
certbot certonly --webroot -w /var/www/_acme --cert-name "$CERT" "${ARGS[@]}" \
  --non-interactive --agree-tos -m "$EPOST" --dry-run
certbot certonly --webroot -w /var/www/_acme --cert-name "$CERT" "${ARGS[@]}" \
  --non-interactive --agree-tos -m "$EPOST" --expand --keep-until-expiring

install -d /etc/letsencrypt/renewal-hooks/deploy
cat > /etc/letsencrypt/renewal-hooks/deploy/kursus-nginx.sh <<'HOOK'
#!/bin/sh
systemctl reload nginx
HOOK
chmod 755 /etc/letsencrypt/renewal-hooks/deploy/kursus-nginx.sh

echo ">> 4/4 Nginx: port 443"
# Taastamiseks jäetakse meelde ainult selle käivituse muudatused
SSL_OLI=0
if [[ -f $SSL_CONF ]]; then SSL_OLI=1; cp "$SSL_CONF" "$SSL_CONF.enne-$AEG"; fi
KONF_MUUDETUD=0
cat > "$SSL_CONF" <<SSL
# K-TVA4-26MS: sertifikaat kõigile kursuse serveritele (lisa-ssl.sh)
ssl_certificate     /etc/letsencrypt/live/$CERT/fullchain.pem;
ssl_certificate_key /etc/letsencrypt/live/$CERT/privkey.pem;
ssl_session_cache shared:kursus_ssl:10m;
ssl_session_timeout 1d;
SSL
if grep -q 'listen 443' "$CONF"; then
  echo "   443 on juba seadistatud"
else
  cp "$CONF" "$CONF.enne-ssl-$AEG"; KONF_MUUDETUD=1
  sed -i \
    -e 's/^\(    listen \[::\]:80 default_server;\)$/\1\n    listen 443 ssl default_server;\n    listen [::]:443 ssl default_server;/' \
    -e 's/^\(    listen \[::\]:80;\)$/\1\n    listen 443 ssl;\n    listen [::]:443 ssl;/' \
    "$CONF"
fi
if nginx -t; then
  systemctl reload nginx
else
  echo "nginx -t ebaõnnestus, võtan tagasi ainult selle käivituse muudatused."
  if (( KONF_MUUDETUD )); then cp "$CONF.enne-ssl-$AEG" "$CONF"; fi
  if (( SSL_OLI )); then cp "$SSL_CONF.enne-$AEG" "$SSL_CONF"; else rm -f "$SSL_CONF"; fi
  exit 1
fi

sleep 1
echo
curl -sS -o /dev/null -w "   https://$DOMEEN/ -> %{http_code}\n" "https://$DOMEEN/" || true
echo "   Sertifikaat kehtib: $(openssl x509 -enddate -noout -in /etc/letsencrypt/live/$CERT/cert.pem | cut -d= -f2)"
echo "   Nimesid sertifikaadis: $(openssl x509 -noout -ext subjectAltName -in /etc/letsencrypt/live/$CERT/cert.pem | grep -o 'DNS:' | wc -l)"
echo
echo "Valmis. Õpilased: https://<kasutaja>.$DOMEEN  Koond: https://$DOMEEN/koond/"
echo "Uute õpilaste lisamise järel käivita see skript uuesti."
