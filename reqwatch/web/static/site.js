// Two things: the tiles fold into place (flaps.js), and the slider answers "when would I hear?".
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
    clock(minutes).split(':').forEach((part, i) => {
      const tiles = time.children[i];
      if (tiles.textContent !== part) Flaps.fold(tiles, { text: part, from: tiles.textContent, flip: 60, spread: 0 });
    });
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

Flaps.foldInView(document.querySelectorAll('.flap'));
