#!/usr/bin/env bash
# =============================================================================
# K-TVA4-26MS: õpilaste veebilehtede seis reaalajas (top-laadne vaade)
#
# Kasutus:  sudo bash lehed-top.sh [intervall_sekundites]   (vaikimisi 5)
# Klahvid:  q = välju   s = sordi (aeg / nimi / staatus)   r = värskenda kohe
#
# Staatus: ALGNE (ootab deploy'd) · NÄIDIS (nimi muutmata) · TÄIENDATUD · PUUDUB
# Roheline rida = muudetud viimase 5 minuti jooksul, ★ = muutus pärast käivitust
# =============================================================================
set -uo pipefail
export LC_ALL=C.UTF-8
INT="${1:-5}"
SORT=aeg
ALGUS=$(date +%s)

[[ -r /var/www ]] || { echo "Käivita sudo-ga"; exit 1; }

B=$(tput bold); N=$(tput sgr0); G=$(tput setaf 2); Y=$(tput setaf 3)
R=$(tput setaf 1); C=$(tput setaf 6); D=$(tput dim)

tput smcup; tput civis
trap 'tput cnorm; tput rmcup; exit 0' EXIT INT TERM

kogu() {
  for d in /var/www/*/; do
    u=$(basename "$d")
    uid=$(id -u "$u" 2>/dev/null) || continue
    (( uid >= 1000 && uid < 60000 )) || continue
    idx="$d/index.html"
    if   [[ ! -f "$idx" ]];                 then st=PUUDUB
    elif grep -q "ootab deploy'd" "$idx";   then st=ALGNE
    elif grep -q "Eesnimi Perenimi" "$idx"; then st=NÄIDIS
    else                                         st=TÄIENDATUD; fi
    html=$(find "$d" -type f -iname '*.htm*' | wc -l)
    pilt=$(find "$d" -type f \( -iname '*.png' -o -iname '*.jp*g' -o -iname '*.gif' \
             -o -iname '*.webp' -o -iname '*.svg' \) | wc -l)
    ts=$(find "$d" -type f -printf '%T@\n' | sort -n | tail -1); ts=${ts%.*}; ts=${ts:-0}
    pk=""; [[ -f "$idx" ]] && pk=$(grep -oiP '(?<=<title>).*?(?=</title>)' "$idx" | head -1)
    [[ -d "$d/public" ]] && pk="⚠ failid kaustas public/"
    echo "$ts|$u|$st|$html|$pilt|$pk"
  done
}

vaade() {
  local now rida ts u st html pilt pk vanus aeg varv mark
  now=$(date +%s)
  mapfile -t READ < <(kogu)
  case $SORT in
    aeg)     mapfile -t READ < <(printf '%s\n' "${READ[@]}" | sort -t'|' -k1,1nr) ;;
    nimi)    mapfile -t READ < <(printf '%s\n' "${READ[@]}" | sort -t'|' -k2,2) ;;
    staatus) mapfile -t READ < <(printf '%s\n' "${READ[@]}" | sort -t'|' -k3,3 -k1,1nr) ;;
  esac
  local t=0 a=0 n=0 p=0
  for rida in "${READ[@]}"; do
    case $(cut -d'|' -f3 <<<"$rida") in
      TÄIENDATUD) t=$((t+1));; ALGNE) a=$((a+1));; NÄIDIS) n=$((n+1));; PUUDUB) p=$((p+1));;
    esac
  done

  tput cup 0 0; tput ed
  printf '%sK-TVA4-26MS lehed%s  %s  ·  värskendus %ss  ·  sort: %s  ·  q välju  s sordi  r värskenda\n' \
         "$B" "$N" "$(date +%H:%M:%S)" "$INT" "$SORT"
  printf 'Kokku %s:  %s%s täiendatud%s  %s%s näidis%s  %s algne  %s%s puudub%s\n\n' \
         "${#READ[@]}" "$G" "$t" "$N" "$Y" "$n" "$N" "$a" "$R" "$p" "$N"
  printf '%s  %-16s %-11s %4s %5s  %-12s %s%s\n' "$B" KASUTAJA STAATUS HTML PILT MUUDETUD PEALKIRI "$N"

  for rida in "${READ[@]}"; do
    IFS='|' read -r ts u st html pilt pk <<<"$rida"
    vanus=$((now - ts))
    if   (( ts == 0 ));        then aeg="-"
    elif (( vanus < 60 ));     then aeg="${vanus}s tagasi"
    elif (( vanus < 3600 ));   then aeg="$((vanus/60)) min tagasi"
    elif (( vanus < 86400 ));  then aeg="$(date -d @"$ts" +%H:%M)"
    else                            aeg="$(date -d @"$ts" +%d.%m)"; fi
    case $st in TÄIENDATUD) varv=$G;; NÄIDIS) varv=$Y;; PUUDUB) varv=$R;; *) varv=$D;; esac
    mark=" "; (( ts > ALGUS )) && mark="${C}★${N}"
    if (( ts > 0 && vanus < 300 )); then
      printf '%s %s%-16s%s %s%-11s%s %4s %5s  %s%-12s%s %.50s\n' "$mark" "$B$G" "$u" "$N" "$varv" "$st" "$N" "$html" "$pilt" "$G" "$aeg" "$N" "$pk"
    else
      printf '%s %-16s %s%-11s%s %4s %5s  %-12s %.50s\n' "$mark" "$u" "$varv" "$st" "$N" "$html" "$pilt" "$aeg" "$pk"
    fi
  done
}

while true; do
  vaade
  if read -rsn1 -t "$INT" key; then
    case $key in
      q|Q) exit 0 ;;
      s|S) case $SORT in aeg) SORT=nimi;; nimi) SORT=staatus;; *) SORT=aeg;; esac ;;
    esac
  fi
done
