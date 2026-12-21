
const mobileMenu = document.querySelector('.menu-toggle');
const nav = document.querySelector('.primary-nav');
const menus = [...document.querySelectorAll('.category-toggle')];
const mobileLayout = matchMedia('(max-width: 1050px)');
function dalaThemeUrl(value) {
  const url = new URL(value, location.origin);
  const theme = window.Shopify?.theme;
  const preview = new URLSearchParams(location.search).get('preview_theme_id')
    || (theme?.role && theme.role !== 'main' ? theme.id : null);
  if (preview && url.origin === location.origin) url.searchParams.set('preview_theme_id', preview);
  return url;
}
function toggle(button, panel, open) {
  button.setAttribute('aria-expanded', String(open));
  panel.hidden = !open;
}
function closeCategories() {
  menus.forEach(button => toggle(button, document.getElementById(button.getAttribute('aria-controls')), false));
}
function setMobileMenu(open) {
  mobileMenu?.setAttribute('aria-expanded', String(open));
  nav?.classList.toggle('is-open', open);
  if (!open) closeCategories();
}
menus.forEach(button => {
  const panel = document.getElementById(button.getAttribute('aria-controls'));
  button.addEventListener('click', () => toggle(button, panel, panel.hidden));
  document.addEventListener('click', event => {
    if (!button.parentElement.contains(event.target)) toggle(button, panel, false);
  });
});
mobileMenu?.addEventListener('click', () => {
  setMobileMenu(mobileMenu.getAttribute('aria-expanded') !== 'true');
});
document.addEventListener('click', event => {
  if (mobileLayout.matches && !event.target.closest('.site-header')) setMobileMenu(false);
});
mobileLayout.addEventListener('change', () => setMobileMenu(false));

const searchBox = document.querySelector('#site-search-input');
const suggestions = document.querySelector('#search-suggestions');
if (searchBox && suggestions && document.body.dataset.predictiveUrl) {
  let debounce;
  let controller;
  let active = -1;
  const close = () => {
    suggestions.hidden = true;
    searchBox.setAttribute('aria-expanded', 'false');
    searchBox.removeAttribute('aria-activedescendant');
    active = -1;
  };
  searchBox.addEventListener('input', () => {
    clearTimeout(debounce);
    controller?.abort();
    close();
    const term = searchBox.value.trim();
    if (term.length < 2) return;
    debounce = setTimeout(async () => {
      controller = new AbortController();
      const url = new URL(document.body.dataset.predictiveUrl + '.json', location.origin);
      url.search = new URLSearchParams({
        q: term, 'resources[type]': 'product', 'resources[limit]': '7',
        'resources[options][unavailable_products]': 'show',
        'resources[options][fields]': 'title,body,tag,variants.sku,variants.title',
      });
      try {
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) return;
        const result = await response.json();
        if (searchBox.value.trim() !== term || document.activeElement !== searchBox) return;
        suggestions.replaceChildren();
        result.resources.results.products.forEach((product, index) => {
          const option = document.createElement('a');
          option.id = 'dala-suggestion-' + index;
          option.className = 'suggestion';
          option.role = 'option';
          option.href = product.url;
          if (product.image) {
            const image = document.createElement('img');
            image.src = product.image;
            image.alt = '';
            option.append(image);
          }
          const title = document.createElement('span');
          title.textContent = product.title;
          option.append(title);
          suggestions.append(option);
        });
        const allResults = document.createElement('a');
        const searchUrl = new URL(searchBox.form.action);
        searchUrl.search = new URLSearchParams(new FormData(searchBox.form));
        allResults.id = 'dala-suggestion-all';
        allResults.className = 'suggestion suggestion--all';
        allResults.role = 'option';
        allResults.href = searchUrl;
        allResults.textContent = 'See all search results';
        suggestions.append(allResults);
        suggestions.hidden = !suggestions.children.length;
        searchBox.setAttribute('aria-expanded', String(!suggestions.hidden));
      } catch (error) {
        if (error.name !== 'AbortError') close();
      }
    }, 140);
  });
  searchBox.addEventListener('keydown', event => {
    if (suggestions.hidden) return;
    const entries = [...suggestions.children];
    if (event.key === 'Escape') close();
    if (event.key === 'Enter' && active >= 0) {
      event.preventDefault();
      location.href = entries[active].href;
    }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      active = (active + (event.key === 'ArrowUp' ? (active < 0 ? entries.length : -1) : 1) + entries.length) % entries.length;
      entries.forEach((entry, index) => entry.setAttribute('aria-selected', String(index === active)));
      searchBox.setAttribute('aria-activedescendant', entries[active].id);
    }
  });
  document.addEventListener('pointerdown', event => {
    if (!searchBox.form.contains(event.target)) close();
  });
}
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  if (mobileLayout.matches && nav?.classList.contains('is-open')) {
    setMobileMenu(false);
    mobileMenu?.focus();
    return;
  }
  menus.forEach(button => {
    const panel = document.getElementById(button.getAttribute('aria-controls'));
    if (!panel.hidden) {
      toggle(button, panel, false);
      if (panel.contains(document.activeElement)) button.focus();
    }
  });
});
document.querySelectorAll('.gallery-thumb').forEach(thumb => thumb.addEventListener('click', () => {
  const main = document.querySelector('#gallery-main');
  main.removeAttribute('srcset');
  main.src = thumb.dataset.gallerySrc;
  main.alt = thumb.dataset.galleryAlt;
  document.querySelectorAll('.gallery-thumb').forEach(button => {
    button.classList.toggle('is-active', button === thumb);
    button.setAttribute('aria-pressed', String(button === thumb));
  });
}));
document.querySelector('[data-native-search] #sort-select')?.addEventListener('change', event => event.target.form.requestSubmit());
document.querySelector('[data-variant]')?.addEventListener('change', event => {
  const variant = event.target.selectedOptions[0];
  const scope = event.target.closest('[data-purchase]');
  const button = scope.querySelector('[data-buy]');
  const available = variant.dataset.available === 'true';
  scope.querySelector('[data-variant-price]').textContent = variant.dataset.price;
  button.disabled = !available;
  button.textContent = available ? 'Add to cart' : 'Sold out';
});
document.addEventListener('click', async event => {
  const button = event.target.closest('[data-load-more]');
  if (!button || button.closest('[data-collection-listing]') || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  if (button.getAttribute('aria-busy') === 'true') return;
  button.setAttribute('aria-busy', 'true');
  try {
    const response = await fetch(button.href);
    if (!response.ok) throw new Error('Unable to load products');
    const next = new DOMParser().parseFromString(await response.text(), 'text/html');
    const items = next.querySelector('#product-grid');
    if (!items) throw new Error('Product grid absent');
    const grid = document.querySelector('#product-grid');
    grid.append(...items.children);
    const nextButton = next.querySelector('[data-load-more]');
    if (nextButton) button.href = nextButton.href;
    else button.parentElement.remove();
  } catch {
    location.href = button.href;
  } finally {
    button.removeAttribute('aria-busy');
  }
});
