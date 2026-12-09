#!/usr/bin/env bash
# =============================================================================
# K-TVA4-26MS: paigaldab automaatse kontrolli
#   * õpilase leht   http://<kasutaja>.<domeen>/kontroll
#   * õpetaja koond  http://<domeen>/koond/   (ainult kooli võrgust JA parooliga)
#   * systemd timer, mis uuendab neid iga 5 minuti järel
#
# Kasutus serveris (samas kaustas peab olema kontroll.py):
#   sudo bash paigalda-kontroll.sh [koondi-kasutajanimi]
#
# Võib käivitada korduvalt: uuendab skripti, nginxi muudatused tehakse ühe korra.
# Koondi parooli muutmine:  sudo rm /etc/nginx/kursus-koond.htpasswd && sudo bash paigalda-kontroll.sh
# Lisa-IP koondile (nt kodu):  KOOND_LUBATUD="193.40.160.0/26 1.2.3.4" sudo -E bash paigalda-kontroll.sh
#   (mõjub ainult esimesel paigaldusel; hiljem muuda faili /etc/nginx/sites-available/kursus)
# =============================================================================
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Käivita sudo-ga."; exit 1; }

SIIN=$(cd "$(dirname "$0")" && pwd)
[[ -f "$SIIN/kontroll.py" ]] || { echo "Puudub $SIIN/kontroll.py"; exit 1; }
CONF=${KURSUS_NGINX_CONF:-/etc/nginx/sites-available/kursus}
HTPASSWD=/etc/nginx/kursus-koond.htpasswd
LUBATUD=${KOOND_LUBATUD:-193.40.160.0/26}
KOOND_KASUTAJA=${1:-opetaja}
[[ -f $CONF ]] || { echo "Puudub $CONF (käivita enne seadista-server.sh)"; exit 1; }

echo ">> 1/5 Kontrolliskript"
install -d -m 755 /usr/local/lib/kursus /var/lib/kursus/kontroll/opilased /var/lib/kursus/kontroll/koond
install -m 755 "$SIIN/kontroll.py" /usr/local/lib/kursus/kontroll.py
cat > /usr/local/bin/kursus-kontroll <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/local/lib/kursus/kontroll.py "$@"
EOF
chmod 755 /usr/local/bin/kursus-kontroll

echo ">> 2/5 systemd timer (iga 5 min)"
cat > /etc/systemd/system/kursus-kontroll.service <<'EOF'
[Unit]
Description=K-TVA4-26MS õpilaste tööde kontroll
After=network-online.target nginx.service

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/lib/kursus/kontroll.py --vaikne
Nice=10
IOSchedulingClass=idle
TimeoutStartSec=4min
EOF
cat > /etc/systemd/system/kursus-kontroll.timer <<'EOF'
[Unit]
Description=K-TVA4-26MS kontroll iga 5 minuti järel

[Timer]
OnCalendar=*:0/5
AccuracySec=30s

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now kursus-kontroll.timer

echo ">> 3/5 Koondi parool"
if [[ ! -s $HTPASSWD ]]; then
  while :; do
    read -rsp "Koondi parool kasutajale '$KOOND_KASUTAJA': " P1; echo
    read -rsp "Korda parooli: " P2; echo
    [[ -n "$P1" && "$P1" == "$P2" ]] && break
    echo "Paroolid ei klapi või on tühi, proovi uuesti."
  done
  printf '%s:%s\n' "$KOOND_KASUTAJA" "$(openssl passwd -apr1 "$P1")" > "$HTPASSWD"
  unset P1 P2
  chown root:www-data "$HTPASSWD"; chmod 640 "$HTPASSWD"
else
  echo "   olemas ($HTPASSWD), ei muudetud"
fi

echo ">> 4/5 Nginx"
if grep -q 'KURSUS-KONTROLL' "$CONF"; then
  echo "   /kontroll ja /koond/ on juba seadistatud, ei muudetud"
else
  cp "$CONF" "$CONF.enne-kontroll"
  ALLOW=""
  for ip in $LUBATUD; do ALLOW+="        allow $ip;\n"; done
  TMP=$(mktemp)
  awk -v allow="$ALLOW" '
    # Vaikeserver: server-tasandi "return" teeb kõik asukohad kättesaamatuks, viime selle asukohta
    /^    return 200 "K-TVA4-26MS kursuseserver/ && !vaike {
      print "    # KURSUS-KOOND: õpetaja koondleht (kooli võrk JA parool)"
      print "    location /koond/ {"
      printf "%s", allow
      print "        allow 127.0.0.1;"
      print "        deny all;"
      print "        auth_basic \"K-TVA4-26MS koond\";"
      print "        auth_basic_user_file /etc/nginx/kursus-koond.htpasswd;"
      print "        alias /var/lib/kursus/kontroll/koond/;"
      print "        add_header Cache-Control \"no-store\";"
      print "    }"
      print "    location ^~ /.well-known/acme-challenge/ { root /var/www/_acme; }"
      print "    location / {"
      print "    " $0
      print "    }"
      vaike = 1; next
    }
    # Õpilase server: /kontroll (ja ACME HTTPS-i jaoks) enne "location / {"
    /^    location \/ \{$/ && !opilane {
      print "    # KURSUS-KONTROLL: õpilase kontrolli leht"
      print "    location = /kontroll {"
      print "        root /var/lib/kursus/kontroll/opilased;"
      print "        default_type text/html;"
      print "        add_header Cache-Control \"no-store\";"
      print "        try_files /$opilane.html =404;"
      print "    }"
      print "    location ^~ /.well-known/acme-challenge/ { root /var/www/_acme; }"
      print ""
      opilane = 1
    }
    { print }
    END { if (!vaike || !opilane) exit 3 }
  ' "$CONF" > "$TMP" || { echo "Ei leidnud konfist oodatud kohti, midagi ei muudetud."; rm -f "$TMP"; exit 1; }
  cat "$TMP" > "$CONF"; rm -f "$TMP"
  install -d -m 755 /var/www/_acme
  if nginx -t; then
    systemctl reload nginx
    echo "   tehtud, varukoopia: $CONF.enne-kontroll"
  else
    echo "nginx -t ebaõnnestus, taastan vana seadistuse."
    cp "$CONF.enne-kontroll" "$CONF"; exit 1
  fi
fi

echo ">> 5/5 Esimene kontroll"
/usr/local/bin/kursus-kontroll

DOMEEN=$(cat /etc/kursus-domeen)
cat <<EOF

=====================================================================
 Valmis.
   Õpilane:  http://<kasutaja>.$DOMEEN/kontroll
   Koond:    http://$DOMEEN/koond/   (kasutaja: $(cut -d: -f1 "$HTPASSWD"), lubatud: $LUBATUD)
   CSV:      http://$DOMEEN/koond/kontroll.csv
   Käsitsi:  sudo kursus-kontroll
   Timer:    systemctl list-timers kursus-kontroll.timer

 HTTPS: sudo bash lisa-ssl.sh <sinu-e-post>
=====================================================================
EOF
