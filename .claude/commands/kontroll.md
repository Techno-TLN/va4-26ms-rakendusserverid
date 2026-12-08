---
description: Käivita kursuseserveris õpilaste kontroll ja võrdle eelmise korraga
allowed-tools: Bash(ssh:*), Bash(mkdir:*), Bash(ls:*), Read, Write
---

Tee õpilaste tööde seisu kokkuvõte kursuseserverist (juhised: CLAUDE.local.md → „Kontroll ja koond“).

1. Võta värske seis: `ssh <server> 'cat /var/lib/kursus/kontroll/koond/kontroll.csv'`
   (`<server>` = sisselogimine failist CLAUDE.local.md → „Server“).
   Kui kasutaja palus värsket käivitust ($ARGUMENTS sisaldab „värske“), käivita enne
   `ssh -t <server> 'sudo kursus-kontroll --vaikne'` ja lase parool ise sisestada.
2. Salvesta see kausta `hindamine/` nimega `kontroll-YYYYMMDD-HHMM.csv`.
3. Võrdle eelmise faili ja Tahvli 04.12 hinnetega (kui eelmist pole, ütle seda):
   - kes said kohustusliku osa valmis (MA → A),
   - kellel muutus midagi muud (nt CD, demo, API),
   - kes on endiselt algusest (leht puudub),
   - kellel on `cd=0`, kuigi `ssh_kasitsi` on suur (võimalik käsitsi kopeerimine).
4. Anna tulemus lühikese tabelina ja ühe lausega: mida Tahvlis uuendada.
   Tahvlit ära muuda – selleks on `/tahvel`.
