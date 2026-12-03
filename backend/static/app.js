// TahiAN shared browser script. It only draws icons.
// Data, login and permissions are handled by the Flask server, not here.

// Each <i data-lucide="name"> placeholder is replaced with the matching Lucide SVG icon.
document.addEventListener('DOMContentLoaded', () => {
  if (!window.lucide) return;

  function drawIcon(icon) {
    // "bar-chart-3" -> "BarChart3" (the name Lucide uses internally)
    const name = icon.dataset.lucide
      .split('-')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join('');
    const definition = lucide.icons[name];
    if (!definition) return;

    const svg = lucide.createElement(definition);
    svg.setAttribute('aria-hidden', 'true');
    icon.replaceChildren(svg);
  }

  document.querySelectorAll('i[data-lucide]').forEach(drawIcon);

  // Alpine can show or add icons later (menus, modals), so watch for new ones.
  const observer = new MutationObserver((changes) => {
    for (const change of changes) {
      if (change.type === 'attributes') {
        drawIcon(change.target);
      } else {
        change.addedNodes.forEach((node) => {
          if (!(node instanceof HTMLElement)) return;
          if (node.matches('i[data-lucide]')) drawIcon(node);
          node.querySelectorAll('i[data-lucide]').forEach(drawIcon);
        });
      }
    }
  });
  observer.observe(document.body, { subtree: true, childList: true, attributeFilter: ['data-lucide'] });
});
