// Tagasisidevorm → sinu API (POST /api/notes).
// Tee '../api/notes' töötab nii kaustas /demo/ kui ka rakenduses /app/.
// Kui API veel ei tööta, näitab leht selle kohta teadet.
const API = '../api/notes';
const vorm = document.getElementById('vorm');
const teade = document.getElementById('teade');
const kirjed = document.getElementById('kirjed');

async function laeKirjed() {
  try {
    const vastus = await fetch(API);
    if (!vastus.ok) throw new Error(vastus.status);
    const andmed = await vastus.json();
    kirjed.innerHTML = '';
    for (const k of andmed.slice(-5).reverse()) {
      const li = document.createElement('li');
      li.textContent = k.text;
      kirjed.append(li);
    }
  } catch (e) {
    kirjed.innerHTML = '<li>API ei vasta veel (' + e.message + ').</li>';
  }
}

vorm.addEventListener('submit', async (e) => {
  e.preventDefault();
  const text = vorm.nimi.value + ': ' + vorm.sonum.value;
  try {
    const vastus = await fetch(API, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    });
    teade.textContent = vastus.ok ? 'Aitäh! Sõnum on saadetud.' : 'Viga: ' + vastus.status;
    if (vastus.ok) { vorm.reset(); laeKirjed(); }
  } catch {
    teade.textContent = 'Viga: API-ga ei saanud ühendust.';
  }
});

laeKirjed();
