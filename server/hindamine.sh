#!/usr/bin/env bash
# =============================================================================
# K-TVA4-26MS: õpilaste tööde kontroll kursuseserveris (hindamise alus)
#
# Kasutus serveris:  sudo bash hindamine.sh [alates-kuupäev]
#   alates-kuupäev   SSH-logi algus, vaikimisi 2026-10-01
#
# Väljund: tabel ekraanile ja CSV /root/hindamine-<kuupäev>.csv (semikoolon,
# Excel avab otse). Skript ainult loeb, midagi ei muuda.
#
# Kontrollid (1 = tehtud, 0 = ei ole):
#   LEHT    /var/www/<k>/index.html on asendatud (pole enam "ootab deploy'd")
#   ALAM    kodutöö 1: lehel on alamleht või pilt
#   CD      deploy-võtmega (kommentaariga võti, nt "github-deploy") on serverisse
#           sisse logitud ehk GitHub Actions on deploy'nud
#   DEMO    /var/www/<k>/demo/index.html on olemas (iseseisev töö, 1. tase)
#   NIMI    demolehe jaluses pole enam "SINU NIMI"
#   LINK    avalehelt on link demo/ lehele
#   TEENUS  ~/.config/systemd/user/notes.service on olemas ja lubatud
#   API     http://127.0.0.1:<port>/api/health vastab "ok"
#   APP     /app/ näitab Kohvik Kase lehte (variant B)
#   SONUM   /api/notes tagastab vähemalt ühe sõnumi (vorm/API on kasutuses)
#
# Hinde ettepanek (mitteeristav):
#   A  = LEHT + CD + DEMO (automaatne deploy töötab ja iseseisva töö 1. tase on serveris)
#   MA = muul juhul. Veerg PUUDU ütleb, mis on puudu.
# =============================================================================
set -uo pipefail
export LC_ALL=C.UTF-8

[[ $EUID -eq 0 ]] || { echo "Käivita sudo-ga: sudo bash $0"; exit 1; }

ALATES="${1:-2026-10-01}"
DOMEEN=$(cat /etc/kursus-domeen 2>/dev/null || echo "193.40.160.3.sslip.io")
KOOLI_VORK="193.40.160."          # kooli avalik vahemik 193.40.160.0/26
CSV="/root/hindamine-$(date +%Y%m%d-%H%M).csv"

# SSH sisselogimised ühte faili (journald ja vajadusel auth.log)
LOGID=$(mktemp)
trap 'rm -f "$LOGID"' EXIT
journalctl --since "$ALATES" -t sshd -t sshd-session -o cat 2>/dev/null \
  | grep 'Accepted publickey' >> "$LOGID" || true
if [[ ! -s "$LOGID" ]]; then
  zcat -f /var/log/auth.log* 2>/dev/null | grep 'Accepted publickey' >> "$LOGID" || true
fi

ok()   { [[ "$1" == 1 ]] && printf '1' || printf '0'; }

echo "KASUTAJA;NIMI;LEHT;ALAM;CD;DEPLOYSID;DEMO;NIMI_OK;LINK;TEENUS;API;APP;SONUM;VIIMANE_MUUDATUS;ETTEPANEK;PUUDU" > "$CSV"
printf '%-12s %-26s %4s %4s %3s %4s %4s %4s %4s %6s %3s %3s %5s %-16s %-3s %s\n' \
  KASUTAJA NIMI LEHT ALAM CD DEPL DEMO NIMI LINK TEENUS API APP SONUM "VIIMANE MUUDATUS" HNE PUUDU

while IFS=: read -r u _ uid _ gecos home _; do
  (( uid >= 1001 && uid < 60000 )) || continue
  www="/var/www/$u"
  [[ -d "$www" ]] || continue
  nimi="${gecos%%,*}"
  port=$((2000 + uid))

  # LEHT
  leht=0
  if [[ -f "$www/index.html" ]] && ! grep -q "ootab deploy'd" "$www/index.html"; then leht=1; fi

  # ALAM: vähemalt 2 HTML-faili väljaspool demo/ või mõni pilt
  alam=0
  html_arv=$(find "$www" -path "$www/demo" -prune -o -type f -name '*.html' -print 2>/dev/null | wc -l)
  pilt_arv=$(find "$www" -path "$www/demo" -prune -o -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.gif' -o -iname '*.svg' -o -iname '*.webp' \) -print 2>/dev/null | wc -l)
  (( html_arv >= 2 || pilt_arv >= 1 )) && alam=1

  # CD: sisselogimised deploy-võtmega (kommentaariga võti; GitHubist tulnud võtmetel kommentaari pole)
  deploy=0
  ak="$home/.ssh/authorized_keys"
  if [[ -s "$ak" ]]; then
    while IFS= read -r rida; do
      [[ -z "$rida" || "$rida" == \#* ]] && continue
      kommentaar=$(awk '{print $3}' <<<"$rida")
      [[ -n "$kommentaar" ]] || continue
      fp=$(ssh-keygen -lf <(echo "$rida") 2>/dev/null | awk '{print $2}')
      [[ -n "$fp" ]] || continue
      n=$(grep -F "for $u from" "$LOGID" | grep -cF "$fp" || true)
      deploy=$((deploy + n))
    done < "$ak"
  fi
  cd_ok=0; (( deploy > 0 )) && cd_ok=1

  # DEMO, NIMI, LINK
  demo=0; nimi_ok=0; link=0
  if [[ -f "$www/demo/index.html" ]]; then
    demo=1
    grep -rqs "SINU NIMI" "$www/demo" --include='*.html' || nimi_ok=1
  fi
  grep -qsE 'href="(\./)?demo/?' "$www/index.html" && link=1

  # TEENUS
  teenus=0
  if [[ -f "$home/.config/systemd/user/notes.service" && \
        -e "$home/.config/systemd/user/default.target.wants/notes.service" ]]; then teenus=1; fi

  # API
  api=0
  curl -fsS --max-time 3 "http://127.0.0.1:$port/api/health" 2>/dev/null | grep -q '"ok"' && api=1

  # APP (variant B, nginx /app/)
  app=0
  curl -fsS --max-time 3 -H "Host: $u.$DOMEEN" "http://127.0.0.1/app/" 2>/dev/null | grep -qi 'Kohvik' && app=1

  # SONUM
  sonum=0
  if (( api == 1 )); then
    curl -fsS --max-time 3 "http://127.0.0.1:$port/api/notes" 2>/dev/null | grep -q '"text"' && sonum=1
  fi

  viimane=$(find "$www" -type f -printf '%TY-%Tm-%Td %TH:%TM\n' 2>/dev/null | sort | tail -n1)

  puudu=()
  (( leht )) || puudu+=("leht deploy'mata")
  (( cd_ok )) || puudu+=("automaatne deploy")
  (( demo )) || puudu+=("Kohvik Kase leht")
  if (( leht && cd_ok && demo )); then hinne="A"; else hinne="MA"; fi
  (( demo && ! nimi_ok )) && puudu+=("(nimi jaluses)")
  (( demo && ! link )) && puudu+=("(link avalehelt)")
  puudu_txt=""
  for p in "${puudu[@]}"; do puudu_txt+="${puudu_txt:+, }$p"; done

  echo "$u;$nimi;$leht;$alam;$cd_ok;$deploy;$demo;$nimi_ok;$link;$teenus;$api;$app;$sonum;$viimane;$hinne;$puudu_txt" >> "$CSV"
  printf '%-12s %-26.26s %4s %4s %3s %4s %4s %4s %4s %6s %3s %3s %5s %-16s %-3s %s\n' \
    "$u" "$nimi" "$leht" "$alam" "$cd_ok" "$deploy" "$demo" "$nimi_ok" "$link" "$teenus" "$api" "$app" "$sonum" "${viimane:--}" "$hinne" "$puudu_txt"
done < <(getent passwd | sort -t: -k1,1)

echo
echo "A: $(grep -c ';A;' "$CSV")   MA: $(grep -c ';MA;' "$CSV")"
echo "SSH-logi kirjeid alates $ALATES: $(wc -l < "$LOGID")"
echo "CSV: $CSV"
