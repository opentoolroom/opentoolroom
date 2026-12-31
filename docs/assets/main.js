// SPDX-License-Identifier: CC-BY-4.0
// Sample drawing: pick a value in the list or on the sheet to see its record.
const values = JSON.parse(document.getElementById('values').textContent);
const demo = document.getElementById('demo');
const parts = demo.querySelectorAll('[data-v]');

function show(id) {
  for (const el of parts) {
    const on = el.dataset.v === id;
    el.classList.toggle('on', on);
    if (el.tagName === 'BUTTON') {
      el.setAttribute('aria-pressed', on);
      if (on) document.getElementById('rt').textContent = el.querySelector('b').textContent;
    }
  }
  document.getElementById('rw').textContent = values[id].why;
  document.getElementById('rj').textContent = values[id].record;
}

demo.addEventListener('click', (event) => {
  const el = event.target.closest('[data-v]');
  if (el) show(el.dataset.v);
});

show('m8');
