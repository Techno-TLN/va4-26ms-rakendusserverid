// Veebileht + REST API ühes rakenduses. Sõltuvusi pole (ainult Node.js sisseehitatud moodulid).
// Käivitamine: node server.js   (port: keskkonnamuutuja PORT, vaikimisi 3000)
// Serveris avaneb Nginxi kaudu: http://<kasutaja>.193.40.160.3.sslip.io/app/
// public/ kaustas on Kohvik Kase näidisleht.
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const PORT = Number(process.env.PORT) || 3000;
// HOST: vaikimisi 127.0.0.1 (ainult Nginxi kaudu). Testimiseks otse pordilt: HOST=0.0.0.0
const HOST = process.env.HOST || '127.0.0.1';
const PUBLIC = path.join(__dirname, 'public');   // lehe failid

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
  '.svg': 'image/svg+xml', '.webp': 'image/webp', '.ico': 'image/x-icon',
  '.woff2': 'font/woff2', '.woff': 'font/woff',
};

// Andmed hoitakse mälus – taaskäivitusel kaovad (lisaülesanne: salvesta faili)
let notes = [{ id: 1, text: 'Tere, maailm!' }];
let nextId = 2;

function send(res, status, data) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(data));
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', (chunk) => { body += chunk; if (body.length > 1e5) req.destroy(); });
    req.on('end', () => {
      try { resolve(JSON.parse(body || '{}')); } catch (e) { reject(e); }
    });
  });
}

// Staatiline fail kaustast public/. Kontroll ei lase ../ abil kaustast välja minna.
function sendFile(res, pathname) {
  let file;
  try { file = path.join(PUBLIC, decodeURIComponent(pathname)); }
  catch { return send(res, 400, { error: 'vigane aadress' }); }
  if (file !== PUBLIC && !file.startsWith(PUBLIC + path.sep)) {
    return send(res, 403, { error: 'keelatud' });
  }
  fs.stat(file, (err, st) => {
    if (!err && st.isDirectory()) file = path.join(file, 'index.html');
    fs.readFile(file, (err2, data) => {
      if (err2) {
        res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
        return res.end('404 – faili ei leitud');
      }
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream' });
      res.end(data);
    });
  });
}

const server = http.createServer(async (req, res) => {
  const { pathname } = new URL(req.url, 'http://localhost');
  const idMatch = pathname.match(/^\/api\/notes\/(\d+)$/);
  console.log(`${new Date().toISOString()} ${req.method} ${pathname}`);

  // GET /api/health – tervisekontroll deploy jaoks
  if (pathname === '/api/health' && req.method === 'GET') {
    return send(res, 200, { status: 'ok', time: new Date().toISOString() });
  }

  // GET /api/notes – kõik kirjed
  if (pathname === '/api/notes' && req.method === 'GET') {
    return send(res, 200, notes);
  }

  // POST /api/notes – uus kirje  { "text": "..." }
  if (pathname === '/api/notes' && req.method === 'POST') {
    try {
      const { text } = await readJson(req);
      if (!text) return send(res, 400, { error: 'väli "text" puudub' });
      const note = { id: nextId++, text: String(text) };
      notes.push(note);
      return send(res, 201, note);
    } catch {
      return send(res, 400, { error: 'vigane JSON' });
    }
  }

  // DELETE /api/notes/:id – kustuta
  if (idMatch && req.method === 'DELETE') {
    const before = notes.length;
    notes = notes.filter((n) => n.id !== Number(idMatch[1]));
    if (notes.length === before) return send(res, 404, { error: 'ei leitud' });
    res.writeHead(204);
    return res.end();
  }

  if (pathname.startsWith('/api/')) return send(res, 404, { error: 'ei leitud' });

  // Kõik muu: lehe failid kaustast public/
  if (req.method === 'GET' || req.method === 'HEAD') return sendFile(res, pathname);
  send(res, 405, { error: 'meetod pole lubatud' });
});

// 127.0.0.1 = kättesaadav ainult samast masinast; internetti avab Nginx
// 0.0.0.0 = kuulab kõigil liidestel; väljast ligi ainult siis, kui tulemüür (ufw) pordi lubab
server.listen(PORT, HOST, () => {
  console.log(`Rakendus kuulab http://${HOST}:${PORT}`);
});
