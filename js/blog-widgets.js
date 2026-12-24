// Small calculators for blog posts. Each repeats the formula in its post with adjustable inputs.
(() => {
  const NS = 'http://www.w3.org/2000/svg';
  const el = (tag, attrs = {}, text) => {
    const n = document.createElement(tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text) n.textContent = text;
    return n;
  };
  const svg = (parts) => parts.map(([tag, attrs, text]) => {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text) n.textContent = text;
    return n;
  });
  const line = (x1, y1, x2, y2, color = 'var(--muted)', width = 2) => ['line', { x1, y1, x2, y2, stroke: color, 'stroke-width': width }];
  const dot = (cx, cy, color, r = 7) => ['circle', { cx, cy, r, fill: color }];
  const label = (x, y, t, anchor = 'middle') => ['text', { x, y, fill: 'var(--fg)', 'font-size': 22, 'text-anchor': anchor }, t];
  const clamp = (v) => Math.max(20, Math.min(580, v));
  const hours = (min) => min >= 60 ? `${(min / 60).toFixed(1)} hours` : `${min.toFixed(0)} minutes`;

  const widgets = {
    'capture-point': {
      height: 200,
      inputs: [['z', 'Centre of mass height (m)', .5, 1.2, .05, .8], ['v', 'Speed after the push (m/s)', .1, 1.2, .05, .6],
        ['p', 'Toe ahead of ankle (m)', .06, .2, .01, .12], ['t', 'Time until the step lands (s)', 0, .6, .05, .3]],
      draw({ z, v, p, t }) {
        const w = Math.sqrt(9.81 / z), start = v / w, later = p + (start - p) * Math.exp(w * t);
        const x = (m) => clamp(150 + m * 600);
        return {
          text: `Capture point now: ${start.toFixed(3)} m ahead of the ankle. ` + (start <= p
            ? 'It is inside the foot, so ankle action can handle it in this model.'
            : `It is past the toe. Pressing at the toe until ${t.toFixed(2)} s, the step must reach ${later.toFixed(3)} m.`),
          shapes: [line(20, 150, 580, 150), line(x(0), 150, x(p), 150, 'var(--accent)', 9), line(x(0), 150, x(0), 40),
            dot(x(0), 40, 'var(--fg)', 14), dot(x(start), 150, '#e0a030'), ...(start > p ? [dot(x(later), 150, '#e5484d')] : []),
            label(x(0), 180, 'ankle'), label(300, 20, 'orange: now    red: at step time (stops at the edge)')]
        };
      }
    },
    'pixel-depth': {
      height: 280,
      inputs: [['u', 'Pixel column u', 0, 640, 10, 620], ['Z', 'Depth along the optical axis Z (m)', .5, 5, .1, 2], ['f', 'Focal length fx (pixels)', 250, 700, 10, 400]],
      draw({ u, Z, f }) {
        const X = (u - 320) * Z / f, r = Math.hypot(X, Z), wrongZ = Z * Z / r;
        const x = 300 + X * 40, y = 250 - Z * 40;
        return {
          text: `X = ${X.toFixed(2)} m and Z = ${Z.toFixed(2)} m. Straight-line distance: ${r.toFixed(2)} m. ` +
            `Treating Z as that distance would give Z = ${wrongZ.toFixed(2)} m, an error of ${((Z - wrongZ) * 100).toFixed(0)} cm.`,
          shapes: [line(20, y, 580, y, 'var(--border-2)'), line(300, 250, 300, y), line(300, 250, clamp(x), y, 'var(--accent)', 3),
            dot(300, 250, 'var(--fg)', 10), dot(clamp(x), y, 'var(--accent)'), dot(clamp(300 + X * wrongZ / r * 40), 250 - wrongZ * wrongZ / r * 40, '#e5484d'),
            label(315, 268, 'camera (top view)', 'start'), label(300, 20, 'blue: true point    red: wrong point')]
        };
      }
    },
    'timing-error': {
      height: 165,
      inputs: [['s', 'Wrist speed (mm/s), negative is leftward', -500, 500, 25, 300], ['d', 'Gap between image time and pose time (ms)', 0, 200, 5, 80]],
      draw({ s, d }) {
        const e = s * d / 1000, x = (mm) => clamp(300 + mm * 2.6);
        return {
          text: `The planner puts the washer at ${(450 + e).toFixed(0)} mm; it is at 450 mm. ` +
            (e ? `Miss: ${Math.abs(e).toFixed(1)} mm to the ${e > 0 ? 'right' : 'left'}.` : 'No miss.'),
          shapes: [line(20, 100, 580, 100), line(x(0), 100, x(e), 100, '#e5484d', 6), dot(x(0), 100, 'var(--accent)', 11), dot(x(e), 100, '#e5484d'),
            label(x(0), 140, 'washer'), label(300, 40, 'red: where the planner aims')]
        };
      }
    },
    'fleet-trials': {
      height: 175,
      inputs: [['a', 'Current success rate (%)', 50, 95, 1, 80], ['g', 'Gain you want to detect (points)', 1, 10, 1, 5],
        ['m', 'Minutes per trial', .5, 10, .5, 2], ['n', 'Robots testing each policy', 1, 200, 1, 100]],
      draw({ a, g, m, n }) {
        const p = a / 100, q = Math.min(.999, (a + g) / 100), c = (p + q) / 2;
        const k = Math.ceil(((1.959964 * Math.sqrt(2 * c * (1 - c)) + .841621 * Math.sqrt(p * (1 - p) + q * (1 - q))) / (q - p)) ** 2);
        const min = k * m / n, one = k * m;
        return {
          text: `${k.toLocaleString('en')} trials per policy. ${n} robot${n > 1 ? 's' : ''} per policy: ${hours(min)}. One robot per policy: ${hours(one)}.`,
          shapes: [['rect', { x: 20, y: 40, width: 560, height: 34, fill: 'var(--border-2)' }], label(20, 30, 'one robot', 'start'),
            ['rect', { x: 20, y: 120, width: Math.max(3, 560 * min / one), height: 34, fill: 'var(--accent)' }], label(20, 110, `${n} robots`, 'start')]
        };
      }
    }
  };

  document.querySelectorAll('.blog-widget').forEach((box, i) => {
    const widget = widgets[box.dataset.widget];
    if (!widget) return;
    box.style.cssText = 'border:1px solid var(--border-2);border-radius:12px;background:var(--card);padding:1rem;margin:1.5rem 0';
    box.append(el('h3', { style: 'margin-top:0' }, 'Try it yourself'));
    const values = {}, controls = [];
    const chart = document.createElementNS(NS, 'svg');
    chart.setAttribute('viewBox', `0 0 600 ${widget.height}`);
    chart.setAttribute('style', 'width:100%;height:auto');
    chart.setAttribute('aria-hidden', 'true');
    const result = el('p', { 'aria-live': 'polite', style: 'font-weight:600' });
    const update = () => {
      controls.forEach(([key, input, out]) => { values[key] = Number(input.value); out.textContent = input.value; });
      const { text, shapes } = widget.draw(values);
      result.textContent = text;
      chart.replaceChildren(...svg(shapes));
    };
    for (const [key, name, min, max, step, value] of widget.inputs) {
      const id = `w${i}-${key}`, row = el('p', { style: 'margin:.5rem 0' }), out = el('output', { for: id });
      const input = el('input', { id, type: 'range', min, max, step, style: 'width:100%' });
      input.value = value;
      input.addEventListener('input', update);
      row.append(el('label', { for: id }, name + ': '), out, input);
      box.append(row);
      controls.push([key, input, out]);
    }
    const reset = el('button', { type: 'button', class: 'ghost' }, 'Reset');
    reset.addEventListener('click', () => { widget.inputs.forEach((d, j) => { controls[j][1].value = d[5]; }); update(); });
    box.append(chart, result, reset);
    update();
  });
})();
