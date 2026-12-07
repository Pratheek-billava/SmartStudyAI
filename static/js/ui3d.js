/**
 * SmartStudy AI — Subtle Spatial 3D Tilt & Specular Light Interaction
 * Respects prefers-reduced-motion and coarse (touch) pointers.
 */
(function () {
  const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const coarsePointer = window.matchMedia('(pointer: coarse)').matches;

  if (prefersReduced || coarsePointer) return;

  const MAX_TILT = 5.5; // degrees — restrained minimalist 3D tilt

  document.querySelectorAll('.tilt-card').forEach((card) => {
    let rafId = null;

    card.addEventListener('mousemove', (e) => {
      if (rafId) cancelAnimationFrame(rafId);

      rafId = requestAnimationFrame(() => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;

        const px = x / rect.width;
        const py = y / rect.height;

        const rotateY = (px - 0.5) * (MAX_TILT * 2);
        const rotateX = (0.5 - py) * (MAX_TILT * 2);

        card.style.setProperty('--mx', `${(px * 100).toFixed(1)}%`);
        card.style.setProperty('--my', `${(py * 100).toFixed(1)}%`);
        card.style.setProperty('--glare', '1');
        card.style.transform = `rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) translateY(-4px)`;
      });
    });

    card.addEventListener('mouseleave', () => {
      if (rafId) cancelAnimationFrame(rafId);
      card.style.setProperty('--glare', '0');
      card.style.transform = 'rotateX(0deg) rotateY(0deg) translateY(0px)';
    });
  });
})();
