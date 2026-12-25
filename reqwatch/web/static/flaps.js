// Split-flap tiles that fold like the real ones: the top half falls over the hinge and shows the next
// letter, and each tile steps through its drum in order until it reaches the right one.
// The text stays in the page for readers, search and copying. A canvas over it draws the folding,
// then goes away. Without this file, or with reduced motion, the text is simply there.
const Flaps = (() => {
  const DRUMS = ['ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz', '0123456789'];
  const FLIP = 80; // milliseconds for one flap to fall; the last one takes its time
  const LAST = 1.8;
  const TURNS = 7; // the most flaps one tile shows on its way
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const moving = new Map(); // element -> its board
  const tiles = new Map(); // style and letter -> a drawn tile

  // The flap after `now` on the way to `goal`. A long way round is shortened to the last few.
  const following = (now, goal, turns) => {
    const drum = DRUMS.find((letters) => letters.includes(goal));
    if (!drum) return goal;
    const [from, to] = [drum.indexOf(now), drum.indexOf(goal)];
    const away = (to - from + drum.length) % drum.length;
    const longest = drum.length === 10 ? 9 : turns; // digits never skip
    const back = from < 0 || away > longest ? turns - 1 : away - 1;
    return drum[(to - back + drum.length) % drum.length];
  };

  const measure = (el) => {
    const style = getComputedStyle(el);
    const scale = Math.min(2, Math.max(1, devicePixelRatio));
    const font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    const pen = document.createElement('canvas').getContext('2d');
    pen.font = font;
    const { width, fontBoundingBoxAscent: up, fontBoundingBoxDescent: down } = pen.measureText('0');
    const cell = width + parseFloat(style.letterSpacing);
    const height = el.clientHeight;
    return {
      font, scale, cell, height, color: style.color, clip: style.textOverflow === 'clip',
      count: Math.max(1, Math.round(el.clientWidth / cell)), baseline: (height - up - down) / 2 + up,
      inset: parseFloat(style.textIndent) || 0, flap: style.getPropertyValue('--color-flap'), gap: style.getPropertyValue('--color-ink'),
    };
  };

  const tile = (look, letter) => {
    const key = [look.font, look.color, look.cell, look.height, look.scale, letter].join('|');
    if (!tiles.has(key)) {
      const canvas = document.createElement('canvas');
      canvas.width = Math.ceil((look.cell - 2) * look.scale);
      canvas.height = Math.round(look.height * look.scale);
      const pen = canvas.getContext('2d');
      pen.fillStyle = look.flap;
      pen.fillRect(0, 0, canvas.width, canvas.height);
      pen.scale(look.scale, look.scale);
      pen.font = look.font;
      pen.fillStyle = look.color;
      pen.fillText(letter, look.inset, look.baseline);
      tiles.set(key, canvas);
    }
    return tiles.get(key);
  };

  // One tile, `fall` of the way from the old letter (0) to the new one (1).
  const draw = ({ pen, look }, index, old, next, fall) => {
    const [before, after] = [tile(look, old), tile(look, next)];
    const { width: w, height: h } = before;
    const x = Math.round(index * look.cell * look.scale);
    const mid = Math.round(h / 2);
    const turn = Math.cos(Math.PI * fall); // 1 is upright, 0 is edge-on, -1 has landed
    const shade = (y, height, dark) => { pen.fillStyle = `rgb(0 0 0 / ${dark})`; pen.fillRect(x, y, w, height); };
    pen.drawImage(after, 0, 0, w, mid, x, 0, w, mid);
    pen.drawImage(before, 0, mid, w, h - mid, x, mid, w, h - mid);
    const edge = Math.max(1, Math.round(look.scale));
    if (turn > 0) {
      const tall = mid * turn;
      shade(0, mid, 0.45 * turn); // still in the shadow of the flap leaving it
      pen.drawImage(before, 0, 0, w, mid, x, mid - tall, w, tall);
      shade(mid - tall, tall, 0.5 * (1 - turn));
      pen.fillStyle = 'rgb(255 255 255 / 0.22)';
      pen.fillRect(x, mid - tall, w, edge);
    } else {
      const tall = (h - mid) * -turn;
      shade(mid, h - mid, 0.4 * -turn);
      pen.drawImage(after, 0, mid, w, h - mid, x, mid, w, tall);
      shade(mid, tall, 0.35 * (1 + turn));
      pen.fillStyle = 'rgb(255 255 255 / 0.22)';
      if (fall < 1) pen.fillRect(x, mid + tall - edge, w, edge);
    }
    pen.fillStyle = look.gap;
    pen.fillRect(x, mid - Math.floor(edge / 2), w, edge);
  };

  const settle = (el) => {
    moving.get(el)?.canvas.remove();
    moving.delete(el);
    el.classList.remove('is-folding');
  };

  const frame = (now) => {
    for (const [el, board] of moving) {
      let busy = false;
      board.cells.forEach((cell, i) => {
        if (cell.now === cell.goal && !cell.next) return;
        busy = true;
        cell.start ??= now + cell.wait;
        if (now < cell.start) return;
        const time = () => board.flip * (cell.next === cell.goal ? LAST : 1);
        cell.next ??= following(cell.now, cell.goal, cell.turns);
        while (now - cell.start >= time()) {
          cell.start += time();
          cell.now = cell.next;
          cell.next = null;
          if (cell.now === cell.goal) break;
          cell.next = following(cell.now, cell.goal, cell.turns);
        }
        if (cell.now === cell.goal && !cell.next) { cell.start = null; cell.wait = 0; draw(board, i, cell.now, cell.now, 1); return; }
        draw(board, i, cell.now, cell.next, ((now - cell.start) / time()) ** 1.5); // falls, so it speeds up
      });
      if (!busy) settle(el);
    }
    if (moving.size) requestAnimationFrame(frame);
  };

  const lettersFor = (text, { count, clip }) => {
    const letters = [...text];
    const shown = letters.length > count ? (clip ? letters.slice(0, count) : [...letters.slice(0, count - 1), '…']) : letters;
    return [...shown, ...Array(count - shown.length).fill(' ')];
  };

  // Fold `el` to `text`: from blank tiles, or from `from`, or on from wherever its tiles are now.
  const fold = (el, { text = el.textContent, from = '', wait = 0, flip = FLIP, spread = 16 } = {}) => {
    if (still.matches || !el.clientWidth) { settle(el); el.textContent = text; return; }
    let board = moving.get(el);
    el.textContent = text;
    if (!board) {
      el.classList.remove('is-folding'); // read the real colour, not the hidden one
      const look = measure(el);
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(look.count * look.cell * look.scale);
      canvas.height = Math.round(look.height * look.scale);
      canvas.style.cssText = `width:${canvas.width / look.scale}px;height:${canvas.height / look.scale}px`;
      canvas.setAttribute('aria-hidden', 'true');
      board = { canvas, look, pen: canvas.getContext('2d') };
      board.cells = lettersFor(from, look).map((now, i) => ({ now, next: null, start: null, wait: wait + i * spread, turns: TURNS - ((i * 5 + wait) % 4) }));
      board.cells.forEach((cell, i) => draw(board, i, cell.now, cell.now, 1));
      if (!moving.size) requestAnimationFrame(frame);
      moving.set(el, board);
    }
    board.flip = flip;
    lettersFor(text, board.look).forEach((goal, i) => { board.cells[i].goal = goal; });
    el.append(board.canvas);
    el.classList.add('is-folding');
  };

  // Tiles go blank as they come into view. They fold once half of them shows, or after a moment anyway.
  const foldInView = (els) => {
    if (still.matches) return;
    const fonts = Promise.race([document.fonts.ready, new Promise((done) => { setTimeout(done, 1000); })]);
    const waiting = new Set(els);
    const start = (el) => {
      if (!waiting.delete(el)) return;
      watcher.unobserve(el);
      const row = el.closest('li');
      const line = row ? [...row.parentElement.children].indexOf(row) : 0;
      fonts.then(() => moving.has(el) || fold(el, { wait: line * 70 }));
    };
    const watcher = new IntersectionObserver((entries) => entries.forEach(({ target, isIntersecting, intersectionRatio }) => {
      if (!isIntersecting) return;
      if (moving.has(target)) { waiting.delete(target); watcher.unobserve(target); return; }
      target.classList.add('is-folding');
      if (intersectionRatio >= 0.5) start(target); else setTimeout(start, 500, target);
    }), { threshold: [0, 0.5] });
    els.forEach((el) => watcher.observe(el));
  };

  addEventListener('resize', () => [...moving.keys()].forEach(settle));
  return { fold, foldInView };
})();
