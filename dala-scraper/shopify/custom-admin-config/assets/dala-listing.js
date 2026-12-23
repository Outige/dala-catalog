(() => {
  const listing = document.querySelector('[data-collection-listing]');
  if (!listing) return;
  const sort = listing.querySelector('#sort-select');
  sort.addEventListener('change', () => sort.form.requestSubmit());
  const results = listing.querySelector('[data-catalogue-results]');
  listing.addEventListener('click', async event => {
    const next = event.target.closest('[data-load-more]');
    if (!next || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (next.hasAttribute('aria-busy')) return;
    next.setAttribute('aria-busy','true');
    try {
      const response = await fetch(dalaThemeUrl(next.href));
      if (!response.ok) throw new Error('Catalogue unavailable');
      const markup = new DOMParser().parseFromString(await response.text(), 'text/html');
      const incoming = markup.querySelector('[data-collection-listing]');
      if (!incoming) throw new Error('Collection markup missing');
      results.querySelector('#product-grid').append(...incoming.querySelector('#product-grid').children);
      const nextLink = incoming.querySelector('[data-load-more]');
      if (nextLink) next.href = nextLink.href;
      else next.closest('[data-catalogue-pagination]').replaceChildren();
    } catch {
      location.assign(dalaThemeUrl(next.href));
    } finally {
      next.removeAttribute('aria-busy');
    }
  });
})();

