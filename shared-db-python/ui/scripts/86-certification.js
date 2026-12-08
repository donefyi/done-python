(() => {
  const journey = document.querySelector('[data-cert-journey]');
  if (!journey) return;

  const nodes = [...journey.querySelectorAll('.cg-node')];
  const panels = journey.querySelectorAll('[data-cert-detail]');
  const path = journey.querySelector('[data-cert-path]');
  const fill = journey.querySelector('[data-cert-fill]');
  const track = path.ownerSVGElement;
  const detail = journey.querySelector('.cg-detail-col');
  const pathColumn = journey.querySelector('.cg-path-col');
  let selected;

  function alignDetail() {
    const panel = document.getElementById(selected.getAttribute('aria-controls'));
    const circle = selected.querySelector('.cg-node-circle').getBoundingClientRect();
    const bounds = pathColumn.getBoundingClientRect();
    const center = circle.top + circle.height / 2 - bounds.top;
    const offset = Math.min(center - panel.offsetHeight / 2, bounds.height - panel.offsetHeight);
    detail.style.setProperty('--cert-detail-offset', `${Math.max(0, offset)}px`);
  }

  function select(node) {
    selected = node;
    for (const entry of nodes) entry.setAttribute('aria-pressed', String(entry === node));
    for (const panel of panels) panel.hidden = panel.id !== node.getAttribute('aria-controls');
    alignDetail();
  }

  function drawPath() {
    if (!track.clientWidth) return;
    const bounds = track.getBoundingClientRect();
    const points = nodes.map(node => {
      const circle = node.querySelector('.cg-node-circle').getBoundingClientRect();
      return { x: circle.left + circle.width / 2 - bounds.left, y: circle.top + circle.height / 2 - bounds.top };
    });
    let line = `M ${points[0].x} ${points[0].y}`;
    for (const point of points.slice(1)) line += ` L ${point.x} ${point.y}`;
    path.setAttribute('d', line);
    fill.setAttribute('d', line);
    alignDetail();
  }

  nodes.forEach((node, index) => {
    const row = Math.floor(index / 3);
    const column = index % 3;
    node.parentElement.style.gridArea = `${row + 1} / ${row % 2 ? 3 - column : 1 + column}`;
    node.addEventListener('click', () => select(node));
  });
  const completed = nodes.filter(node => node.classList.contains('done')).length;
  fill.setAttribute('stroke-dasharray', `${100 * completed / nodes.length} 100`);
  if (!completed) fill.style.display = 'none';
  const current = nodes.find(node => !node.classList.contains('done')) || nodes.at(-1);
  if (!current.dataset.key) current.classList.replace('upcoming', 'current');
  select(current);
  new ResizeObserver(drawPath).observe(track);
})();
