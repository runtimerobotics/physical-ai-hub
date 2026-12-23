(() => {
  const controls = document.querySelector('.directory-controls');
  if (!controls) return;
  const input = document.getElementById('directory-query');
  const kind = document.getElementById('directory-kind');
  const cards = [...document.querySelectorAll('.directory-card:not(.related-resource)')];
  controls.hidden = false;
  const update = () => {
    const words = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    let visible = 0;
    for (const card of cards) {
      const text = card.textContent.toLowerCase();
      card.hidden = Boolean((kind.value && card.dataset.kind !== kind.value) || !words.every(word => text.includes(word)));
      if (!card.hidden) visible++;
    }
    document.getElementById('directory-count').textContent = visible + ' of ' + cards.length + (document.querySelector('.catalog-card') ? ' products' : ' resources');
    document.getElementById('directory-empty').hidden = visible !== 0;
  };
  input.addEventListener('input', update);
  kind.addEventListener('change', update);
})();
