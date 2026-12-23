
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

  function setupContactForm() {
    const form = document.querySelector(".contact-form");
    if (!form) return;
    const status = form.querySelector(".contact-form__status");
    form.addEventListener("submit", event => {
      event.preventDefault();
      status.textContent = "Thanks for trying the form. Please use the email address to send your message.";
    });
    form.querySelector('button[type="submit"]').disabled = false;
  }

  function setupNewProductsCarousel() {
    const section = document.querySelector(".new-products");
    if (!section) return;
    const rail = section.querySelector(".new-products__rail");
    const controls = section.querySelector(".new-products__controls");
    const previous = controls.querySelector('[data-direction="previous"]');
    const next = controls.querySelector('[data-direction="next"]');
    const cards = rail.querySelectorAll(".product-card");
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    let requestedPosition = null;

    function updateControls() {
      const maximum = rail.scrollWidth - rail.clientWidth;
      if (requestedPosition !== null && Math.abs(rail.scrollLeft - requestedPosition) <= 1) requestedPosition = null;
      controls.hidden = maximum <= 1;
      previous.disabled = rail.scrollLeft <= 1;
      next.disabled = rail.scrollLeft >= maximum - 1;
    }

    function resetPosition() {
      requestedPosition = null;
      updateControls();
    }

    function move(direction) {
      const maximum = rail.scrollWidth - rail.clientWidth;
      const position = requestedPosition ?? rail.scrollLeft;
      const first = cards[0].getBoundingClientRect().left;
      const stops = Array.from(cards, card => Math.min(maximum, card.getBoundingClientRect().left - first));
      if (direction < 0) stops.reverse();
      requestedPosition = stops.find(stop => direction * (stop - position) > 1) ?? (direction > 0 ? maximum : 0);
      rail.scrollTo({ left: requestedPosition, behavior: reducedMotion.matches ? "auto" : "smooth" });
      updateControls();
    }

    previous.addEventListener("click", () => move(-1));
    next.addEventListener("click", () => move(1));
    rail.addEventListener("scroll", updateControls, { passive: true });
    rail.addEventListener("scrollend", resetPosition);
    rail.addEventListener("pointerdown", resetPosition, { passive: true });
    rail.addEventListener("wheel", resetPosition, { passive: true });
    rail.addEventListener("focusin", resetPosition);
    addEventListener("resize", resetPosition);
    updateControls();
  }


setupContactForm();
setupNewProductsCarousel();

function buildCategoryNavigation() {
  const createLink = (key, label, className) => {
    const link = document.createElement('a');
    link.href = dalaCategoryURL(key);
    link.textContent = label;
    if (className) link.className = className;
    return link;
  };
  const page = document.querySelector('.catalogue-layout');
  if (!page) return;
  const current = dalaCategoryByHandle.get(page.dataset.collectionHandle);
  const root = page.querySelector('.category-tree');
  function rows(parent, container) {
    const children = dalaTaxonomy.filter(item => item.parent === parent);
    for (const item of children) {
      const li = document.createElement('li');
      li.className = 'category-tree__item';
      li.dataset.categoryKey = item.key;
      const row = document.createElement('div');
      row.className = 'category-tree__row';
      row.append(createLink(item.key, item.title, 'category-tree__link'));
      li.append(row);
      if (dalaTaxonomy.some(child => child.parent === item.key)) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'category-tree__toggle';
        button.setAttribute('aria-label', 'Expand ' + item.title);
        button.setAttribute('aria-expanded', 'false');
        const nested = document.createElement('ul');
        nested.className = 'category-tree category-tree--nested';
        nested.id = 'category-children-' + item.handle;
        nested.hidden = true;
        nested.setAttribute('role', 'list');
        button.setAttribute('aria-controls', nested.id);
        const chevron = document.createElement('span');
        chevron.className = 'category-tree__chevron';
        chevron.setAttribute('aria-hidden','true');
        button.append(chevron);
        row.append(button);
        rows(item.key, nested);
        li.append(nested);
      }
      container.append(li);
    }
  }
  rows(null, root);
  if (current) {
    const breadcrumb = page.querySelector('.breadcrumbs');
    const ancestors = [];
    for (let parent = current.parent; parent; parent = dalaCategoryByKey.get(parent).parent) ancestors.unshift(dalaCategoryByKey.get(parent));
    function separator() {
      const slash = document.createElement('span');
      slash.setAttribute('aria-hidden','true');
      slash.textContent = '/';
      return slash;
    }
    const home = breadcrumb.firstElementChild;
    const categories = document.createElement('a');
    categories.href = '/collections';
    categories.textContent = 'Categories';
    const label = document.createElement('span');
    label.textContent = current.title;
    breadcrumb.replaceChildren(home, separator(), categories, separator());
    ancestors.forEach(ancestor => breadcrumb.append(createLink(ancestor.key, ancestor.title), separator()));
    breadcrumb.append(label);
  }
}
  function setupCatalogueNavigation() {
    const page = document.querySelector(".catalogue-layout");
    if (!page) return;
    const sidebar = page.querySelector(".catalogue-sidebar");
    const trigger = page.querySelector(".catalogue-drawer-toggle");
    const close = sidebar.querySelector(".catalogue-drawer-close");
    const backdrop = page.querySelector(".catalogue-drawer-backdrop");
    const mobile = matchMedia("(max-width: 1024px)");
    const storageKey = "dala:catalogue:expanded";
    const nodes = new Map();
    const manuallyExpanded = new Set();
    for (const item of sidebar.querySelectorAll(".category-tree__item")) {
      const row = item.firstElementChild;
      const link = row.querySelector(".category-tree__link");
      const button = row.querySelector(".category-tree__toggle");
      const group = button ? document.getElementById(button.getAttribute("aria-controls")) : null;
      nodes.set(item.dataset.categoryKey, { row, link, button, group });
    }

    function setExpanded(node, expanded) {
      if (!node.button) return;
      node.group.hidden = !expanded;
      node.button.setAttribute("aria-expanded", String(expanded));
      node.button.setAttribute("aria-label", (expanded ? "Collapse " : "Expand ") + node.link.textContent.trim());
    }

    function saveExpanded() {
      try { sessionStorage.setItem(storageKey, JSON.stringify([...manuallyExpanded])); } catch (_) { /* file browsing may deny storage */ }
    }

    try {
      const stored = JSON.parse(sessionStorage.getItem(storageKey) || "[]");
      if (Array.isArray(stored)) {
        for (const key of stored) {
          if (nodes.get(key)?.button) manuallyExpanded.add(key);
        }
      }
    } catch (_) { /* retain the default tree */ }

    let activeKey = null;

    function revealActive() {
      const row = nodes.get(activeKey)?.row;
      if (!row || !sidebar.getClientRects().length) return;
      const bounds = sidebar.getBoundingClientRect();
      const selected = row.getBoundingClientRect();
      if (selected.bottom > bounds.bottom) sidebar.scrollTop += selected.bottom - bounds.bottom + 12;
      else if (selected.top < bounds.top) sidebar.scrollTop -= bounds.top - selected.top + 12;
    }

    function updateActive() {
      const requested = dalaCategoryByHandle.get(page.dataset.collectionHandle)?.key || "";
      const next = nodes.has(requested) ? requested : "";
      if (next === activeKey) return;
      activeKey = next;
      for (const [key, node] of nodes) {
        const current = key === activeKey;
        const ancestor = Boolean(key && activeKey.startsWith(key + "/"));
        node.row.classList.toggle("is-active", current);
        node.row.classList.toggle("is-ancestor", ancestor);
        if (current) node.link.setAttribute("aria-current", "page");
        else node.link.removeAttribute("aria-current");
        setExpanded(node, current || ancestor || manuallyExpanded.has(key));
      }
      requestAnimationFrame(revealActive);
    }

    for (const [key, node] of nodes) {
      if (node.button) {
        node.button.addEventListener("click", () => {
          const expanded = node.group.hidden;
          setExpanded(node, expanded);
          if (expanded) {
            // Keep the deliberately opened branch reachable on other listings.
            for (const [parentKey, parent] of nodes) {
              if (parent.button && (parentKey === key || key.startsWith(parentKey + "/"))) {
                manuallyExpanded.add(parentKey);
              }
            }
          } else {
            manuallyExpanded.delete(key);
          }
          saveExpanded();
        });
      }
    }
    updateActive();
    addEventListener("dala:querychange", updateActive);
    addEventListener("popstate", updateActive);

    const background = [
      document.querySelector(".skip-link"),
      document.querySelector(".site-header"),
      page.querySelector(".catalogue-content"),
      document.querySelector(".site-footer"),
    ].filter(Boolean);
    let previousInert = [];
    let drawerOpen = false;

    function openDrawer() {
      if (!mobile.matches || drawerOpen) return;
      drawerOpen = true;
      sidebar.classList.add("is-open");
      sidebar.setAttribute("role", "dialog");
      sidebar.setAttribute("aria-modal", "true");
      trigger.setAttribute("aria-expanded", "true");
      backdrop.hidden = false;
      document.body.classList.add("catalogue-drawer-open");
      previousInert = background.map(element => element.inert);
      background.forEach(element => { element.inert = true; });
      close.focus();
      revealActive();
    }

    function closeDrawer(restoreFocus = true) {
      if (!drawerOpen) return;
      drawerOpen = false;
      const wasCloseFocused = document.activeElement === close;
      sidebar.classList.remove("is-open");
      sidebar.removeAttribute("role");
      sidebar.removeAttribute("aria-modal");
      trigger.setAttribute("aria-expanded", "false");
      backdrop.hidden = true;
      document.body.classList.remove("catalogue-drawer-open");
      background.forEach((element, index) => { element.inert = previousInert[index]; });
      if (restoreFocus) trigger.focus();
      else if (wasCloseFocused && !mobile.matches) nodes.get(activeKey)?.link.focus();
    }

    trigger.addEventListener("click", openDrawer);
    close.addEventListener("click", () => closeDrawer());
    backdrop.addEventListener("click", () => closeDrawer());
    sidebar.addEventListener("click", event => {
      if (event.target.closest(".category-tree__link")) {
        closeDrawer();
      }
    });
    mobile.addEventListener("change", event => {
      if (!event.matches) closeDrawer(false);
    });
    document.addEventListener("keydown", event => {
      if (!drawerOpen) return;
      if (event.key === "Escape") {
        event.preventDefault();
        closeDrawer();
      } else if (event.key === "Tab") {
        const focusable = [...sidebar.querySelectorAll("a[href], button:not([disabled])")]
          .filter(element => element.getClientRects().length);
        const first = focusable[0], last = focusable[focusable.length - 1];
        if (event.shiftKey && (document.activeElement === first || !sidebar.contains(document.activeElement))) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && (document.activeElement === last || !sidebar.contains(document.activeElement))) {
          event.preventDefault();
          first.focus();
        }
      }
    });
    page.classList.add("is-enhanced");
  }


buildCategoryNavigation();
setupCatalogueNavigation();

