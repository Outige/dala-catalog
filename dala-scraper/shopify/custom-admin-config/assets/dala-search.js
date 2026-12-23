
const searchPage = document.querySelector('[data-dala-search]');
if (searchPage) {
  const input = document.querySelector('#site-search-input');
  const grid = document.querySelector('#product-grid');
  const status = searchPage.querySelector('.result-count');
  const message = searchPage.querySelector('.search-message');
  const subfilters = searchPage.querySelector('[data-search-children]');
  const sort = searchPage.querySelector('[data-search-sort]');
  const more = searchPage.querySelector('[data-search-more]');
  const pageSize = 48;
  const normal = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
  const taxonomy = dalaTaxonomy.filter(item => !item.parent).map(item => ({
    key: item.handle, title: item.title, url: dalaCategoryURL(item.key),
    children: dalaTaxonomy.filter(child => child.parent === item.key).map(child => ({key: child.handle, title: child.title, url: dalaCategoryURL(child.key)}))
  }));
  const filters = searchPage.querySelector('.filter-group');
  if (filters) {
    filters.replaceChildren(...[{key:'',title:'All'},...taxonomy].map(item => {
      const link = document.createElement('a');
      link.className = 'filter-chip';
      link.dataset.searchCategory = item.key;
      link.textContent = item.title;
      link.href = item.url || searchPage.dataset.dalaSearch;
      return link;
    }));
  }
  const catalogues = new Map();
  let refresh = 0;
  function readPage() {
    return new URLSearchParams(location.search);
  }
  function update(changes, replace = false) {
    const url = new URL(location.href);
    Object.entries(changes).forEach(([k, v]) => v ? url.searchParams.set(k, v) : url.searchParams.delete(k));
    history[replace ? 'replaceState' : 'pushState']({}, '', url);
    show();
  }
  async function readCatalogue(scope) {
    const start = dalaThemeUrl(scope.url);
    start.searchParams.set('view', 'dala-index');
    const get = async page => {
      const response = await fetch(page);
      if (!response.ok) throw new Error('Catalogue unavailable');
      return response.json();
    };
    const firstPage = await get(start);
    const remainingPages = await Promise.all(Array.from({length: firstPage.pages - 1}, (_, index) => {
      const page = new URL(start);
      page.searchParams.set(firstPage.param, index + 2);
      return get(page);
    }));
    return [firstPage, ...remainingPages].flatMap(page => page.rows).map(row => ({
      ...row, searchableName: normal(row.title), searchableCodes: (row.skus || []).filter(Boolean).map(normal),
      searchableTags: normal([...(row.tags || []), ...(row.categories || [])].join(' ')), searchableBody: normal(row.body),
    }));
  }
  function score(row, query, tokens) {
    const {searchableName: name, searchableCodes: codes, searchableTags: tags, searchableBody: body} = row;
    let sum = codes.includes(query) || name === query ? -10 : 0;
    for (const token of tokens) {
      if (codes.includes(token) || name === token) continue;
      if (name.startsWith(token) || codes.some(code => code.startsWith(token))) sum += 1;
      else if (name.includes(token) || codes.some(code => code.includes(token))) sum += 2;
      else if (tags.includes(token)) sum += 3;
      else if (body.includes(token)) sum += 4;
      else return Infinity;
    }
    return sum;
  }
  function card(row) {
    const link = document.createElement('a');
    link.className = 'product-card';
    link.href = row.url;
    const frame = document.createElement('span');
    frame.className = 'product-card__image';
    const thumb = document.createElement(row.image ? 'img' : 'span');
    if (row.image) {
      thumb.src = row.image;
      thumb.alt = '';
      thumb.width = 360;
      thumb.height = 360;
      thumb.loading = 'lazy';
    } else {
      thumb.className = 'image-missing';
      thumb.textContent = 'Image unavailable';
    }
    const name = document.createElement('span');
    name.className = 'product-card__name';
    name.textContent = row.title;
    frame.append(thumb);
    link.append(frame, name);
    return link;
  }
  function showChildren(category, selected, params) {
    subfilters.replaceChildren();
    subfilters.hidden = !category?.children.length;
    if (subfilters.hidden) return;
    [{key: '', title: 'All ' + category.title}, ...category.children].forEach(entry => {
      const link = document.createElement('a');
      link.className = 'filter-chip' + (entry.key === selected ? ' is-active' : '');
      link.dataset.searchChild = entry.key;
      const href = new URL(location.href);
      const next = new URLSearchParams(params);
      next.delete('n');
      if (entry.key) next.set('sub', entry.key);
      else next.delete('sub');
      href.search = next;
      link.href = href;
      link.textContent = entry.title;
      subfilters.append(link);
    });
  }
  async function show() {
    const version = ++refresh;
    const params = readPage();
    const term = params.get('q') || '';
    const category = taxonomy.find(entry => entry.key === params.get('cat'));
    const child = category?.children.find(entry => entry.key === params.get('sub'));
    const query = normal(term);
    const scope = child || category || {url: searchPage.dataset.dalaSearch};
    const order = params.get('sort') || '';
    const limit = Math.max(pageSize, Number(params.get('n')) || 0);
    if (input && document.activeElement !== input) input.value = term;
    try {
      if (query && !catalogues.has(scope.url)) catalogues.set(scope.url, readCatalogue(scope));
      const rows = query ? await catalogues.get(scope.url) : [];
      if (version !== refresh) return;
      let found = [];
      if (query) {
        const tokens = query.split(' ');
        found = rows.map(row => ({row, score: score(row, query, tokens)}))
          .filter(entry => Number.isFinite(entry.score));
        const byName = (a, b) => a.row.title.localeCompare(b.row.title, undefined, {sensitivity: 'base'});
        found.sort(order === 'az' ? byName : order === 'za' ? (a, b) => byName(b, a) : (a, b) => a.score - b.score);
      }
      searchPage.querySelectorAll('[data-search-category]').forEach(a => {
        a.classList.toggle('is-active', a.dataset.searchCategory === (category?.key || ''));
        const url = new URL(location.href);
        if (a.dataset.searchCategory) url.searchParams.set('cat', a.dataset.searchCategory);
        else url.searchParams.delete('cat');
        url.searchParams.delete('sub');
        url.searchParams.delete('n');
        a.href = url;
      });
      showChildren(category, child?.key || '', params);
      sort.value = order;
      status.textContent = found.length + (found.length === 1 ? ' product' : ' products');
      message.textContent = !query ? 'Enter a product name or code to search.' : (!found.length ? 'No products match this search. Try a name, product code or category.' : '');
      message.hidden = !message.textContent;
      grid.replaceChildren(...found.slice(0, limit).map(({row}) => card(row)));
      searchPage.querySelectorAll('[data-native-search]').forEach(node => { node.hidden = true; });
      more.hidden = limit >= found.length;
      searchPage.dataset.searchReady = 'true';
    } catch {
      catalogues.delete(scope.url);
    }
  }
  searchPage.addEventListener('click', event => {
    const link = event.target.closest('[data-search-category], [data-search-child], [data-search-more]');
    if (!link || searchPage.dataset.searchReady !== 'true' || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if ('searchCategory' in link.dataset) update({cat: link.dataset.searchCategory, sub: '', n: ''});
    else if ('searchChild' in link.dataset) update({sub: link.dataset.searchChild, n: ''});
    else update({n: Math.max(pageSize, Number(readPage().get('n')) || 0) + pageSize}, true);
  });
  sort.addEventListener('change', () => update({sort: sort.value, n: ''}));
  addEventListener('popstate', show);
  show();
}

