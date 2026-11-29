(() => {
  const themes = ['blue','purple','black','white','pink','gold','green','teal','indigo','rose','amber','slate'];
  try { const theme = localStorage.getItem('atlas-theme'); if (themes.includes(theme)) document.documentElement.dataset.theme = theme; } catch {}
})();
