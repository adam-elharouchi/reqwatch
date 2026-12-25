// Two things: the board flips into place once, and the slider answers "when would I hear?".
// The page is complete without this file.
const RUN_MINUTE = 33; // ingest.yml: "33 * * * *"
const EMAIL_RUNS = [9 * 60 + RUN_MINUTE, 16 * 60 + RUN_MINUTE]; // first runs after 09:30 and 16:30
const DAY = 24 * 60;

const clock = (minutes) => {
  const m = minutes % DAY;
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
};

const input = document.querySelector('#posted');
if (input) {
  const show = (id, text) => { document.getElementById(id).textContent = text; };
  const showTime = (id, minutes) => {
    const time = document.getElementById(id);
    time.dateTime = clock(minutes);
    clock(minutes).split(':').forEach((part, i) => { time.children[i].textContent = part; });
  };
  const update = () => {
    const posted = Number(input.value);
    const spotted = posted + ((RUN_MINUTE - posted % 60 + 60) % 60);
    const emailed = [...EMAIL_RUNS, ...EMAIL_RUNS.map((run) => run + DAY)].find((run) => run >= spotted);
    const wait = emailed - posted;
    showTime('t-posted', posted);
    showTime('t-spotted', spotted);
    showTime('t-emailed', emailed);
    show('n-emailed', emailed >= DAY ? 'the next day' : 'the same day');
    show('n-wait', `${Math.floor(wait / 60)} h ${wait % 60} min`);
    input.setAttribute('aria-valuetext', `Posted at ${clock(posted)}, emailed at ${clock(emailed)}`);
  };
  input.addEventListener('input', update);
  update();
}

const GLYPHS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
const rows = document.querySelectorAll('.board li a');
if (rows.length && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const start = performance.now();
  const cells = [...rows].flatMap((row, i) => [...row.querySelectorAll('.flap')].map((el) => ({ el, text: el.textContent, delay: i * 45 })));
  const frame = (now) => {
    let busy = false;
    for (const { el, text, delay } of cells) {
      const settled = Math.floor(((now - start - delay) / 450) * text.length);
      if (settled >= text.length) { el.textContent = text; continue; }
      busy = true;
      el.textContent = [...text].map((c, i) => (i < settled || c === ' ' ? c : GLYPHS[Math.floor(Math.random() * GLYPHS.length)])).join('');
    }
    if (busy) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}
