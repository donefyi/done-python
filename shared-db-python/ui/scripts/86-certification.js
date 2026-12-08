(() => {
  const journey = document.querySelector('[data-cert-journey]');
  if (!journey) return;

  const nodes = [...journey.querySelectorAll('.cg-node')];
  const panels = journey.querySelectorAll('[data-cert-detail]');
  const path = journey.querySelector('[data-cert-path]');
  const fill = journey.querySelector('[data-cert-fill]');
  const track = path.ownerSVGElement;

  function select(node) {
    for (const entry of nodes) entry.setAttribute('aria-pressed', String(entry === node));
    for (const panel of panels) panel.hidden = panel.id !== node.getAttribute('aria-controls');
  }

  function drawPath() {
    if (!track.clientWidth) return;
    const bounds = track.getBoundingClientRect();
    const points = nodes.map(node => {
      const circle = node.querySelector('.cg-node-circle').getBoundingClientRect();
      return { x: circle.left + circle.width / 2 - bounds.left, y: circle.top + circle.height / 2 - bounds.top };
    });
    let line = `M ${points[0].x} ${points[0].y}`;
    let completed = '';
    for (let index = 1; index < points.length; index++) {
      const previous = points[index - 1];
      const point = points[index];
      const middle = (previous.y + point.y) / 2;
      line += ` C ${previous.x} ${middle}, ${point.x} ${middle}, ${point.x} ${point.y}`;
      if (nodes.slice(0, index + 1).every(node => node.classList.contains('done'))) completed = line;
    }
    path.setAttribute('d', line);
    fill.setAttribute('d', completed);
  }

  for (const node of nodes) node.addEventListener('click', () => select(node));
  const current = nodes.find(node => !node.classList.contains('done')) || nodes.at(-1);
  if (!current.dataset.key) current.classList.replace('upcoming', 'current');
  select(current);
  new ResizeObserver(drawPath).observe(track);
})();
