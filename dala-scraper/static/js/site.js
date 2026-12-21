document.addEventListener('error', event => {
  const image = event.target;
  if (image.tagName !== 'IMG') return;
  const backup = image.dataset.remoteSrc;
  if (backup && image.src !== backup) {
    image.removeAttribute('data-remote-src');
    image.src = backup;
  }
}, true);

document.querySelector('.nav-toggle')?.addEventListener('click', function () {
  const expanded = this.getAttribute('aria-expanded') === 'true';
  this.setAttribute('aria-expanded', String(!expanded));
  document.querySelector('#nav-links').classList.toggle('open', !expanded);
});

document.querySelectorAll('.tabs').forEach(tabs => {
  tabs.querySelectorAll('[data-tab]').forEach(button => button.addEventListener('click', () => {
    tabs.querySelectorAll('[data-tab]').forEach(tab => tab.setAttribute('aria-selected', String(tab === button)));
    tabs.parentElement.querySelectorAll('.tab-content').forEach(panel => panel.classList.toggle('current', panel.id === button.dataset.tab));
  }));
});

if (document.querySelector('#search-results')) {
  const query = new URLSearchParams(location.search).get('q')?.trim() || '';
  const results = document.querySelector('#search-results');
  const message = document.querySelector('#search-message');
  document.querySelector('#search-box_main').value = query;
  if (query) {
    try {
      const products = window.DALA_SEARCH_INDEX || [];
      const matches = products.filter(product => `${product.name} ${product.description}`.toLocaleLowerCase().includes(query.toLocaleLowerCase()));
      message.textContent = matches.length ? '' : 'No products found.';
      for (const product of matches) {
        const card = document.createElement('article');
        card.className = 'card';
        const image = product.image ? `<img src="${escapeHtml(product.image.remote_url)}" data-remote-src="${escapeHtml(product.image.fallback_url)}" alt="${escapeHtml(product.name)}" loading="lazy">` : '';
        card.innerHTML = `<a class="card-image" href="${escapeHtml(product.url)}">${image}</a><h6><a href="${escapeHtml(product.url)}">${escapeHtml(product.name)}</a></h6><div class="card-action"><a class="btn btn-listing" href="${escapeHtml(product.url)}">View</a></div>`;
        results.append(card);
      }
    } catch (error) { message.textContent = 'Search is unavailable.'; }
  }
}

function escapeHtml(value) {
  return String(value || '').replace(/[&<>"']/g, character => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[character]));
}
