(() => {
  const listing = document.querySelector('[data-collection-listing]');
  if (!listing) return;

  const sort = listing.querySelector('#sort-select');
  const results = listing.querySelector('[data-catalogue-results]');
  const count = listing.querySelector('[data-catalogue-count]');
  const allProducts = listing.hasAttribute('data-catalogue-all');
  const subfilters = listing.querySelector('[data-catalogue-subfilters]');
  const categoryLinks = [...listing.querySelectorAll('[data-catalogue-category]')];
  const categories = new Map(categoryLinks.map(link => [link.dataset.catalogueCategory, link]));
  const children = new Map([...listing.querySelectorAll('[data-catalogue-children]')]
    .map(template => [template.dataset.catalogueChildren, template]));
  let request;

  async function fetchListing(url, signal) {
    const section = dalaThemeUrl(url);
    section.searchParams.set('section_id', listing.dataset.sectionId);
    for (const endpoint of [section, dalaThemeUrl(url)]) {
      const response = await fetch(endpoint, {signal});
      if (!response.ok) continue;
      const fragment = new DOMParser().parseFromString(await response.text(), 'text/html');
      const incoming = fragment.querySelector('[data-collection-listing]');
      if (incoming?.querySelector('#product-grid')) return incoming;
    }
    throw new Error('Collection markup missing');
  }

  function selection() {
    const params = new URLSearchParams(location.search);
    const key = categories.has(params.get('cat')) ? params.get('cat') : '';
    const child = [...(children.get(key)?.content.querySelectorAll('[data-catalogue-child]') ?? [])]
      .find(link => link.dataset.catalogueChild === params.get('sub'));
    const link = child || categories.get(key);
    const url = dalaThemeUrl(link.href);
    const order = [...sort.options].some(option => option.value === params.get('sort_by'))
      ? params.get('sort_by') : 'manual';
    if (order !== 'manual') url.searchParams.set('sort_by', order);
    return {key, child: child?.dataset.catalogueChild || '', url, order};
  }

  function setCurrent(link, current) {
    link.classList.toggle('is-active', current);
    if (current) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  }

  function markSelection(state) {
    categoryLinks.forEach(link => setCurrent(link, link.dataset.catalogueCategory === state.key));
    const template = children.get(state.key);
    subfilters.replaceChildren(...(template ? [template.content.cloneNode(true)] : []));
    subfilters.hidden = !template;
    subfilters.querySelectorAll('[data-catalogue-child]').forEach(link =>
      setCurrent(link, link.dataset.catalogueChild === state.child));
    sort.value = state.order;
  }

  async function applySelection(restore = false) {
    const state = selection();
    request?.abort();
    request = new AbortController();
    const current = request;
    listing.setAttribute('aria-busy', 'true');
    try {
      const incoming = await fetchListing(state.url, current.signal);
      if (current.signal.aborted) return;
      count.textContent = incoming.querySelector('[data-catalogue-count]').textContent;
      results.replaceChildren(...incoming.querySelector('[data-catalogue-results]').children);
      markSelection(state);
      const pages = restore ? history.state?.dalaPages || 1 : 1;
      for (let page = 1; page < pages && !current.signal.aborted; page++) {
        const button = results.querySelector('[data-load-more]');
        if (!button) break;
        await appendPage(button, current.signal);
      }
      if (restore && Number.isFinite(history.state?.dalaScroll)) window.scrollTo(0, history.state.dalaScroll);
    } catch (error) {
      if (error.name !== 'AbortError') location.assign(state.url);
    } finally {
      if (request === current) {
        request = undefined;
        listing.removeAttribute('aria-busy');
      }
    }
  }

  function changeSelection(changes) {
    const url = new URL(location.href);
    for (const [key, value] of Object.entries(changes)) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    url.searchParams.delete('page');
    history.pushState({dalaPages: 1}, '', url);
    applySelection();
  }

  async function appendPage(button, signal) {
    const next = await fetchListing(button.href, signal);
    if (signal?.aborted || !listing.contains(button)) return false;
    const cards = next.querySelector('#product-grid');
    results.querySelector('#product-grid').append(...cards.children);
    const nextLink = next.querySelector('[data-load-more]');
    if (nextLink) button.href = nextLink.href;
    else button.closest('[data-catalogue-pagination]').replaceChildren();
    return true;
  }

  sort.addEventListener('change', () => sort.form.requestSubmit());
  if (allProducts) {
    sort.form.addEventListener('submit', event => {
      event.preventDefault();
      changeSelection({sort_by: sort.value === 'manual' ? '' : sort.value});
    });
    addEventListener('popstate', () => applySelection(true));
    if (selection().key || history.state?.dalaPages > 1) applySelection(true);
  }

  listing.addEventListener('click', async event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const filter = event.target.closest('[data-catalogue-category], [data-catalogue-child]');
    if (allProducts && filter) {
      event.preventDefault();
      if ('catalogueCategory' in filter.dataset) {
        changeSelection({cat: filter.dataset.catalogueCategory, sub: ''});
      } else {
        changeSelection({sub: filter.dataset.catalogueChild});
      }
      return;
    }
    if (allProducts && event.target.closest('.product-card')) {
      history.replaceState({...history.state, dalaScroll: window.scrollY}, '');
    }
    const next = event.target.closest('[data-load-more]');
    if (!next || listing.hasAttribute('aria-busy') || next.hasAttribute('aria-busy')) return;
    event.preventDefault();
    next.setAttribute('aria-busy', 'true');
    try {
      const appended = await appendPage(next);
      if (allProducts && appended) history.replaceState({...history.state, dalaPages: (history.state?.dalaPages || 1) + 1}, '');
    } catch {
      location.assign(dalaThemeUrl(next.href));
    } finally {
      next.removeAttribute('aria-busy');
    }
  });
})();
