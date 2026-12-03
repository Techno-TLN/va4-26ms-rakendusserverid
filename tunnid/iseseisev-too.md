# Iseseisev töö – veebileht automaatse deployga serverisse

K-TVA4-26MS · 03.12.2026

## Mida sa täna ehitad?

Saad valmis veebilehe: väljamõeldud **Kohvik Kase** kolmeleheküljelise saidi (avaleht, menüü, kontakt). Sinu ülesanne on panna see **päris serverisse**, nii et igaüks saab selle lingi kaudu brauseris avada, ka telefonis.

Sa ei kopeeri faile käsitsi. Ehitad **automaatse tee**: lükkad muudatuse GitHubi, GitHub kontrollib selle üle ja paneb ise serverisse.

```text
sinu arvuti → GitHub (PR) → kontroll (CI) → server → brauser
```

Samamoodi töötavad ka päris veebifirmad: keegi ei lae faile käsitsi üles, iga muudatus läbib kontrolli ja jõuab kasutajani automaatselt. Lisatasemel hakkab lehe tagasisidevorm päriselt tööle: saadetud sõnumid salvestuvad sinu enda serveriprogrammi (API).

## Tänane ülesanne lühidalt

Täna paned näidislehe kursuseserverisse sama teed pidi, mida harjutasid 2. kohtumisel: **haru → Pull Request → CI kontroll → merge → automaatne deploy**.

**Tulemus:** leht avaneb aadressil `http://<kasutaja>.193.40.160.3.sslip.io/demo/`, jalusesse on kirjutatud sinu nimi ja sinu repo Actions vaates on CI ja Deploy rohelised.

| Tase | Aeg | Kohustuslik? | Tulemus |
| --- | --- | --- | --- |
| 1. tase | ~2 h | jah | näidisleht on serveris, sinu nime ja värvidega, ning avalehelt lingitud |
| 2. tase | ~30–60 min | soovitatav | leht töötab telefonis, Lighthouse'i tulemus on README-s |
| 3.–4. tase | ~2 h | lisa, kui tund on 4 h | vali A: kontaktivorm salvestab sõnumid sinu API kaudu, või B: kogu leht töötab sinu Node.js rakendusena |

Tee töö **iseseisvalt ja järjest**. Iga sammu lõpus on rida **Kontroll**. Kui kontroll ei õnnestu, ära liigu edasi: vaata jaotist [Kui jääd hätta](#kui-jääd-hätta-küsi-ai-lt-ekraanipildiga) ja küsi kõigepealt abi AI-lt. Õpetaja poole pöördu siis, kui AI-ga 10 minutit edasi ei jõua või kui viga on serveris (nt `503`, mida sa ise parandada ei saa).

## Enne alustamist

Kontrolli, et 2. kohtumise seis on alles. Kui mõni punkt ei tööta, paranda see esimesena: muidu ei jõua leht serverisse.

- [ ] Sul on GitHubis kursuse repo, kus on kaustad `public/` ja `.github/workflows/` (failid `ci.yml` ja `deploy.yml`).
- [ ] Repo **Actions** vaates on viimane **Deploy** roheline.
- [ ] Sinu leht avaneb aadressil `http://<kasutaja>.193.40.160.3.sslip.io`.
- [ ] Repo on sinu arvutis kloonitud ja `git pull` töötab.

Kui 2. kohtumine jäi pooleli, tee kõigepealt läbi fail [`tunnid/02.md`](02.md) (harjutused 1–3).

**Näidisleht** asub selles repos kaustas [`naide/demoleht/`](../naide/demoleht/):

```text
naide/demoleht/
├── index.html      ← avaleht
├── menuu.html
├── kontakt.html    ← tagasisidevorm (hakkab tööle 3. tasemel)
├── style.css
├── vorm.js
└── img/
```

Laadi see repo alla (**Code → Download ZIP**) või tee `git pull`, kui sul on see juba kloonitud.

## 1. tase (kohustuslik, ~2 h): näidisleht serverisse

Näidisleht läheb sinu olemasoleva lehe alamkausta `public/demo/`. Sinu `deploy.yml` kopeerib kogu `public/` kausta serverisse, seega workflow'sid muutma ei pea.

### Samm 1. Tee uus haru

```bash
cd <sinu-repo-kaust>
git switch main
git pull
git switch -c demo
```

**Kontroll:** `git status` näitab rida `On branch demo`.

### Samm 2. Kopeeri näidisleht oma repo kausta

Tee oma repos kaust `public/demo/` ja kopeeri sinna **kausta `naide/demoleht/` sisu**, mitte kausta ennast. Tulemus:

```text
public/
├── index.html          ← sinu senine leht
└── demo/
    ├── index.html      ← Kohvik Kase avaleht
    ├── menuu.html
    ├── kontakt.html
    ├── style.css
    ├── vorm.js
    └── img/
```

**Kontroll:** fail `public/demo/index.html` on olemas, mitte `public/demo/demoleht/index.html`.

### Samm 3. Tee leht enda omaks

1. Asenda kõigis kolmes HTML-failis jaluses tekst `SINU NIMI` oma nimega.
2. Muuda failis `style.css` real `:root` kaks värvi: `--pruun` ja `--roheline`. Vali värvid näiteks lehel [coolors.co](https://coolors.co).
3. Ava `public/demo/index.html` oma arvutis brauseris ja vaata tulemust.
4. Lisa oma senise lehe faili `public/index.html` `<body>` sisse link:

```html
<a href="demo/">Kohvik Kase leht</a>
```

**Kontroll:** leht avaneb arvutis sinu värvidega ja jaluses on sinu nimi.

### Samm 4. Kontrolli HTML-i enne PR-i

Sama kontrolli teeb hiljem CI. Kui teed selle enne, on PR kohe roheline.

```bash
npx --yes html-validate "public/**/*.html"
```

Näidisleht on valiidne. Kui käsk annab vigu, tekkisid need sinu muudatustest. Kopeeri **kogu veateade** ja vastav fail AI-le ning küsi: „Paranda need html-validate vead.“ Kui arvutis pole Node.js-i, jäta see samm vahele: CI näitab samad vead PR-is.

**Kontroll:** käsk lõpeb ilma veateadeteta.

### Samm 5. Commit, push ja Pull Request

```bash
git add public/
git commit -m "Lisa Kohvik Kase leht"
git push -u origin demo
```

Ava GitHubis oma repo. Üleval on nupp **Compare & pull request**: vajuta seda ja seejärel **Create pull request**.

**Kontroll:** PR-i all olev kontroll `html-kontroll` muutub roheliseks. Kui see on punane, vajuta **Details**, loe logi ja paranda viga samas harus. Iga uus `git push` käivitab kontrolli uuesti.

### Samm 6. Merge ja deploy

1. Kui CI on roheline, vajuta **Merge pull request** → **Confirm merge**.
2. Ava vaheleht **Actions** ja oota, kuni **Deploy** on roheline (tavaliselt alla minuti).
3. Ava brauseris `http://<kasutaja>.193.40.160.3.sslip.io/demo/`. Kui näed vana seisu, vajuta **Ctrl+F5**.

**Kontroll:** kõik kolm lehte avanevad, menüü lingid töötavad ja avalehe link viib Kohvik Kase lehele.

### Tavalised vead

| Sümptom | Tõenäoline põhjus |
| --- | --- |
| `404 Not Found` aadressil `/demo/` | Failid on ühe kausta võrra liiga sügaval (`public/demo/demoleht/`). |
| Leht on ilma stiilideta | Fail `style.css` puudub või oled selle nime muutnud. |
| Deploy on punane: `Permission denied (publickey)` | Deploy-võtmega on probleem. Vaata [`tunnid/02.md`](02.md) tabelit „Tüüpilised vead“. |
| `git push` ei lase `main` harusse | See on õige: `main` on kaitstud. Tööta harus ja tee PR. |
| Kontaktilehel on kiri „API ei vasta veel“ | See on 1. tasemel normaalne. Vorm hakkab tööle 3. tasemel. |

## 2. tase (soovitatav, 30–60 min): lehe kvaliteet

Siin vaatad, kuidas leht päris serveris töötab. Iga parandus läheb serverisse sama teed: uus haru, PR, CI ja merge.

1. **Telefonivaade.** Ava leht Chrome'is, vajuta **F12** ja seejärel **Ctrl+Shift+M**. Vali ülevalt telefon, nt *iPhone 12 Pro*. Kontrolli kõiki kolme lehte.
2. **Lighthouse.** Arendaja tööriistades ava vaheleht **Lighthouse**, vali **Mobile** ja vajuta **Analyze page load**. Eesmärk on vähemalt **90** punkti kategooriates *Performance*, *Accessibility* ja *Best Practices*.
3. **Kontrolli oma värve.** Kui *Accessibility* näitab viga „Background and foreground colors do not have a sufficient contrast ratio“, on sinu valitud värvid liiga sarnased. Paranda need failis `style.css`.
4. **README.** Lisa repo `README.md` faili lehe aadress, Lighthouse'i tulemuste ekraanipilt ning üks lause selle kohta, mida parandasid.

**Kontroll:** README-s on link ja Lighthouse'i pilt, kõik kolm kategooriat on vähemalt 90 ning leht on telefonivaates loetav.

## Variant A (3.–4. tase, ~2 h): kontaktivorm hakkab tööle

See osa on neile, kelle tund kestab 4 tundi või kes said 1. ja 2. tasemega varem valmis. Vali **kas variant A või B**.

Kohvik Kase lehel `kontakt.html` on vorm, mis saadab sõnumi aadressile `/api/notes`. Fail `vorm.js` on juba valmis. Puudu on ainult see, et sinu API peab serveris töötama.

### Samm 1. API töötab serveris

Kui tegid 3. kohtumise harjutused 2 ja 3 läbi ja aadress `http://<kasutaja>.193.40.160.3.sslip.io/api/health` vastab `{"status":"ok"…}`, mine kohe sammu 2 juurde.

Kui ei teinud, tee need iseseisvalt läbi failist [`tunnid/03.md`](03.md). Pordi pead teadma ainult sina ja selle saad serveris ise teada:

```bash
ssh <kasutaja>@193.40.160.3.sslip.io
echo $((2000 + $(id -u)))     # see on sinu API port
```

Pane see number faili `notes.service` reale `Environment=PORT=…`.

Kui sul on Windows ja `rsync` ei tööta, tee see osa jaotise [WinSCP-ga: rakendus serverisse teenusena](#winscp-ga-rakendus-serverisse-teenusena-3-kohtumise-harjutus-2) järgi.

**Kontroll:** `/api/health` vastab brauseris. Kui tuleb `502 Bad Gateway`, ei tööta rakendus: vaata `systemctl --user status notes`. Kui tuleb `503`, pole sinu porti serveris määratud: siis pöördu õpetaja poole.

### Samm 2. Proovi vormi

Ava `http://<kasutaja>.193.40.160.3.sslip.io/demo/kontakt.html`, täida vorm ja saada see.

**Kontroll:** näed teadet „Aitäh!“, sõnum ilmub plokki „Viimased sõnumid“ ja aadress `/api/notes` näitab seda.

### Samm 3. Lisaülesanded (vali üks või mitu)

- [ ] API kontrollib sisendit: tühi või üle 500 märgi pikkune tekst saab vastuseks `400`.
- [ ] Andmed ei kao taaskäivitusel: API salvestab need faili `~/app/notes.json`. Proovi `systemctl --user restart notes` abil.
- [ ] Lehel saab sõnumit kustutada (`DELETE /api/notes/:id`).
- [ ] Deploy workflow'l on tervisekontrolli samm ([`tunnid/03.md`](03.md), harjutus 3) ja see on roheline.

## Variant B (3.–4. tase, ~2 h): leht Node.js rakendusena

See on variandi A asemel valitav variant. Siin ei tule Kohvik Kase leht enam Nginxist, vaid **sinu oma Node.js rakendusest**. See näitab lehe faile ja vastab API päringutele ühes protsessis. Nii töötavad ka päris veebirakendused: server on programm, mis peab töötama, muidu lehte pole.

```text
brauser → Nginx (/app/) → sinu Node.js rakendus (port 2000+UID) → lehe failid + /api/
```

**Tulemus:** leht avaneb aadressil `http://<kasutaja>.193.40.160.3.sslip.io/app/` ja kontaktivorm salvestab sõnumid sama rakenduse kaudu.

### Samm 1. Võta valmis rakendus

Kopeeri selle repo kaust [`naide/node-rakendus/`](../naide/node-rakendus/) oma repo kaustaks `app/`. Kui sul on 3. kohtumisest kaust `app/` juba olemas, asenda selle sisu. Rakendusel ei ole sõltuvusi, `npm install` pole vaja.

```text
app/
├── server.js        ← rakendus: lehe failid + API
├── notes.service    ← systemd teenus
└── public/          ← Kohvik Kase leht (sama mis naide/demoleht/)
```

Kui tegid 1. tasemel lehele oma nime ja värvid, kopeeri ka need muudatused kausta `app/public/`.

### Samm 2. Proovi oma arvutis

```bash
cd app
node server.js
```

Ava `http://127.0.0.1:3000/`, mine lehele **Kontakt** ja saada vorm. Terminalis näed iga päringut eraldi real. Rakenduse peatad klahvidega **Ctrl+C**.

**Kontroll:** leht avaneb stiilidega ja sõnum ilmub plokki „Viimased sõnumid“.

### Samm 3. Teenus serveris

Kui tegid 3. kohtumisel teenuse `notes`, on see juba olemas ja käivitab pärast deployd uue `server.js` faili. Mine sammu 4 juurde.

Kui ei teinud, logi serverisse sisse ja tee teenus. Pordi saad serverist ise teada:

```bash
ssh <kasutaja>@193.40.160.3.sslip.io
echo $((2000 + $(id -u)))                     # sinu port
mkdir -p ~/app ~/.config/systemd/user
nano ~/.config/systemd/user/notes.service    # kleebi notes.service sisu, pane oma PORT
systemctl --user daemon-reload
systemctl --user enable notes
```

Windowsis saad selle sammu teha ka WinSCP-ga: vaata jaotist [WinSCP-ga: rakendus serverisse teenusena](#winscp-ga-rakendus-serverisse-teenusena-3-kohtumise-harjutus-2).

### Samm 4. Deploy ja CI

Lisa faili `.github/workflows/deploy.yml` lõppu need sammud. Kui need on seal kommentaarina, eemalda kommentaarimärgid ja paranda viimane aadress.

```yaml
      - name: rsync rakendus
        run: rsync -avz --delete ./app/ "${{ secrets.SERVER_USER }}@${{ secrets.SERVER_HOST }}:~/app/"
      - name: Taaskäivita rakendus
        run: ssh "${{ secrets.SERVER_USER }}@${{ secrets.SERVER_HOST }}" "systemctl --user restart notes"
      - name: Tervisekontroll
        run: |
          sleep 2
          curl -fsS "http://${{ secrets.SERVER_USER }}.193.40.160.3.sslip.io/app/api/health"
```

Failis `.github/workflows/ci.yml` muuda HTML-i kontrolli rida nii, et kontrollitakse ka rakenduse lehti:

```yaml
        run: npx --yes html-validate "public/**/*.html" "app/public/**/*.html"
```

Seejärel tee nagu 1. tasemel: haru, PR, roheline CI ja merge.

**Kontroll:** Deploy on roheline koos tervisekontrolliga ja `http://<kasutaja>.193.40.160.3.sslip.io/app/` näitab Kohvik Kase lehte.

### Tavalised vead

| Sümptom | Tõenäoline põhjus |
| --- | --- |
| `502 Bad Gateway` | Rakendus ei tööta. Serveris vaata `systemctl --user status notes` ja logi `journalctl --user -u notes -n 30`. |
| `503 Service Unavailable` | Sinu porti pole serveris määratud. Pöördu õpetaja poole. |
| Leht avaneb, aga stiilid puuduvad | Lisasid lehele tee, mis algab kaldkriipsuga (`/style.css`). Rakenduses peavad teed olema suhtelised. |
| Tervisekontroll on punane, rakendus aga töötab | Teenuse failis on vale `PORT` või teenus on lubamata (`systemctl --user enable notes`). |
| Pärast deployd on vana leht | Teenus ei taaskäivitunud. Vaata Actionsi logist sammu „Taaskäivita rakendus“. |

### Lisaülesanded

- [ ] Rakendus salvestab sõnumid faili `notes.json`, nii et need jäävad alles ka pärast käsku `systemctl --user restart notes`.
- [ ] Rakendus näitab oma 404 lehte (`public/404.html`), mitte tavalist teksti.
- [ ] Menüü tuleb API-st: lisa `GET /api/menuu`, mis tagastab tooted JSON-ina, ja menüüleht loeb need sealt.

## WinSCP-ga: rakendus serverisse teenusena (3. kohtumise harjutus 2)

See juhend asendab Windowsis käsu `rsync`. Kasuta seda variandi A 1. sammus ja variandi B 3. sammus. Kaust `app/` kopeeritakse WinSCP-ga, käsud käivitatakse PuTTY-s, mille saad avada otse WinSCP-st.

**Vaja on:** WinSCP, PuTTY ja sinu SSH-võti `.ppk` kujul, mis on laaditud Pageanti. Need seadistasid 1. kohtumisel. Kui Pageant ei tööta, vali WinSCP sisselogimisaknas **Advanced → SSH → Authentication → Private key file** ja sinu `.ppk` fail.

### Samm 1. Logi WinSCP-ga serverisse

1. Ava WinSCP ja vali **New Site**.
2. Täida väljad: **File protocol** `SFTP`, **Host name** `193.40.160.3.sslip.io`, **Port** `22`, **User name** sinu kasutajanimi. Parooli väli jääb tühjaks.
3. Vajuta **Save**, seejärel **Login**. Esimesel korral küsib WinSCP serveri võtme kohta: vali **Accept**.
4. Vajuta **Ctrl+Alt+H**, et näha peidetud kaustu (nimi algab punktiga, nt `.config`).

**Kontroll:** paremal paneelil on avatud kaust `/home/<kasutaja>`.

### Samm 2. Leia oma port

Ava WinSCP-st PuTTY: **Commands → Open in PuTTY** (**Ctrl+P**). Avaneb terminal, mis on juba serverisse sisse logitud. Kirjuta:

```bash
echo $((2000 + $(id -u)))
```

Kirjuta number üles: see on sinu rakenduse port. Jäta PuTTY aken lahti.

### Samm 3. Kopeeri kaust `app/` serverisse

1. Vasakul paneelil ava oma repo kaust, kus on kaust `app/`.
2. Paremal paneelil peab olema avatud `/home/<kasutaja>`.
3. Lohista kaust `app` vasakult paremale (või vali see ja vajuta **F5** → **OK**).

**Kontroll:** paremal on kaust `/home/<kasutaja>/app/`, kus on `server.js` ja `notes.service` (variandis B ka kaust `public/`).

### Samm 4. Pane teenuse fail õigesse kohta

1. Paremal paneelil loo kaust `.config`, kui seda veel pole: **F7** → nimi `.config` → **OK**. Ava see.
2. Loo selle sisse samamoodi kaust `systemd` ja selle sisse kaust `user`. Tee peab olema `/home/<kasutaja>/.config/systemd/user`.
3. Kopeeri fail `notes.service` vasakult paneelilt (`app/notes.service`) sellesse kausta.
4. Vali paremal `notes.service` ja vajuta **F4**. Avaneb redaktor.
5. Muuda rida `Environment=PORT=3001` nii, et seal oleks sinu port sammust 2. Salvesta (**Ctrl+S**) ja sulge redaktor.

**Kontroll:** failis `/home/<kasutaja>/.config/systemd/user/notes.service` on sinu port.

### Samm 5. Käivita teenus PuTTY-s

Kirjuta PuTTY aknasse need käsud ükshaaval. Esimene rida eemaldab Windowsi reavahetused, mis võivad muidu rakenduse käivitamist segada.

```bash
sed -i 's/\r$//' ~/app/*.js ~/.config/systemd/user/notes.service
systemctl --user daemon-reload
systemctl --user enable --now notes
systemctl --user status notes --no-pager
curl http://127.0.0.1:<sinu-port>/api/health
```

**Kontroll:** `status` näitab rohelist `active (running)` ja `curl` vastab `{"status":"ok",…}`. Brauseris avaneb `http://<kasutaja>.193.40.160.3.sslip.io/api/health`.

### Hiljem: kuidas rakendust uuendada

1. WinSCP-s kopeeri muudetud failid uuesti kausta `/home/<kasutaja>/app/` ja vasta küsimusele **Overwrite** → **Yes**. Kogu kausta saab ühe korraga uuendada käsuga **Commands → Synchronize** (**Ctrl+S**), kus suund on **Remote**.
2. PuTTY-s käivita: `systemctl --user restart notes`

Kui sul on deploy workflow (variandi B 4. samm), teeb GitHub Actions selle ise ja WinSCP-d on edaspidi vaja ainult vigade otsimiseks.

### Tavalised vead

| Sümptom | Tõenäoline põhjus |
| --- | --- |
| WinSCP: `Server refused our key` või küsib parooli | Pageantis pole võtit või võti pole serveris. Ava Pageant ja lisa `.ppk` fail. |
| Kausta `.config` pole näha | Peidetud failid on peidus: vajuta **Ctrl+Alt+H**. |
| `Unit notes.service not found` | Fail on vales kaustas või vale nimega. Tee peab olema täpselt `~/.config/systemd/user/notes.service`. |
| `status` näitab `failed` | Vaata logi: `journalctl --user -u notes -n 30 --no-pager`. Sageli on port vale või `server.js` puudub kaustast `~/app/`. |
| `curl: Connection refused` | Rakendus ei kuula sinu pordil: kontrolli, et `notes.service` failis on sama port mis käsus. |

## Kui jääd hätta: küsi AI-lt ekraanipildiga

Esimene abiline on AI (Claude, Copilot, ChatGPT vms). Hea küsimus annab tavaliselt vastuse esimese korraga.

1. **Tee ekraanipilt.** Windowsis vajuta **Win+Shift+S** ja vali ala, kus on näha viga: Actionsi logi, brauseri leht või terminal. macOS-is vajuta **Cmd+Shift+4**.
2. **Kleebi pilt AI vestlusesse** (**Ctrl+V**).
3. **Lisa veateade tekstina**, kui see on terminalis või logis. Tekst on täpsem kui pilt.
4. **Kirjuta küsimus selle malli järgi:**

> **Mida teen:** panen staatilise veebilehe GitHub Actionsiga (rsync + SSH) Ubuntu serverisse Nginxi alla, kausta `/demo/`.  
> **Mida tegin:** [nt tegin merge'i, Deploy käivitus]  
> **Mida ootasin:** [nt leht avaneb stiilidega]  
> **Mis juhtus:** [nt leht on valge, ainult tekst]  
> **Veateade:** [kleebi siia]  
> Selgita, mis on põhjus, ja anna parandus samm-sammult.

5. **Proovi AI pakutud parandust ja kontrolli tulemust.** Kui see ei aita, saada AI-le uus ekraanipilt ja kirjuta, mis muutus.

**Ära kunagi jaga AI-ga, ekraanipildil ega Teamsis:** privaatvõtme faili (`tva4-26ms_deploy`, `id_ed25519`) sisu ega GitHubi Secrets'i väärtusi. Avaliku võtme (`.pub`) võib näidata. Kui privaatvõti on kogemata kuhugi kleebitud, tee uus deploy-võti ja ütle sellest õpetajale.

**Millal pöörduda õpetaja poole:** kui oled AI-ga 10 minutit proovinud ja edasi ei jõua, kui saad `503` või kui serveris ei pea su kasutaja õigused paika. Too kaasa ekraanipilt ja kirjelda, mida juba proovisid.

## Esitamine ja enesekontroll

Tunni lõpus esita õpetaja antud kohas (Teams või Moodle) **kaks linki**: oma lehe aadress (`/demo/` või `/app/`) ja GitHubi repo aadress. Lisa üks lause selle kohta, mis taseme tegid ja mis oli kõige keerulisem.

Enne esitamist täida see tabel. **Tase on tehtud, kui kõik selle taseme read on tõesed.**

| Tase | Kontrollin | Kuidas kontrollin |
| --- | --- | --- |
| 1 | Kohvik Kase leht avaneb aadressil `/demo/` ja kõik kolm lehte töötavad | Ava brauseris ja vajuta Ctrl+F5 |
| 1 | Jaluses on sinu nimi ja värvid on sinu valitud | Vaata lehte |
| 1 | Avalehelt on link Kohvik Kase lehele | Klõpsa lingil |
| 1 | Leht jõudis serverisse PR-i kaudu, mitte otse `main` harusse | Repo → Pull requests → Closed |
| 1 | Viimased CI ja Deploy on rohelised | Repo → Actions |
| 2 | Leht on telefonivaates loetav | F12 → Ctrl+Shift+M |
| 2 | Lighthouse ≥ 90 kolmes kategoorias, pilt on README-s | Ava repo avaleht GitHubis |
| 3 | A: kontaktivorm salvestab sõnumi. B: leht avaneb aadressil `/app/` ja vorm töötab | Saada vorm ja ava `/api/notes` |
| 4 | Vähemalt üks lisaülesanne on tehtud | Kirjelda see esitamisel ühe lausega |
