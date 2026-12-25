// Loaded in <head> without defer, so a saved theme applies before the first paint.
try {
  const theme = localStorage.getItem('physical-ai-hub-theme');
  if (theme === 'light' || theme === 'dark') document.documentElement.dataset.theme = theme;
} catch { /* storage blocked: follow the device setting */ }
