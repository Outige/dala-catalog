(() => {
  "use strict";

  const rows = Array.isArray(window.DALA_SEARCH_INDEX) ? window.DALA_SEARCH_INDEX : [];
  const taxonomy = Array.isArray(window.DALA_CATEGORIES) ? window.DALA_CATEGORIES : [];
  const byId = new Map(rows.map((row, index) => [row.id, { ...row, index }]));
  const root = document.body.dataset.root || "";
  const productUrl = row => root + row.route;
  const productImageUrl = value => value && !/^https?:\/\//i.test(value) ? root + value : value;
  const normalize = value => String(value || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
  const searchUrl = query => root + "search/index.html?q=" + encodeURIComponent(query);
  const params = () => new URLSearchParams(location.search);

  function tryRemoteImage(image) {
    const remote = image.dataset.remoteSrc;
    if (!remote || image.src === remote) return false;
    image.removeAttribute("data-remote-src");
    image.src = remote;
    return true;
  }

  function watchCardImage(image) {
    const fail = () => {
      if (!image.isConnected) return;
      if (tryRemoteImage(image)) return;
      const missing = document.createElement("span");
      missing.className = "image-missing";
      missing.setAttribute("role", "img");
      missing.setAttribute("aria-label", "Image unavailable");
      missing.textContent = "Image unavailable";
      image.replaceWith(missing);
    };
    image.addEventListener("error", fail);
    if (image.complete && image.naturalWidth === 0) fail();
  }

  function setupImageFallbacks() {
    for (const logo of document.querySelectorAll(".brand img, .footer-brand img")) {
      const fail = () => {
        if (tryRemoteImage(logo)) return;
        logo.hidden = true;
        const word = logo.parentElement.querySelector(".brand-word");
        if (word) word.hidden = false;
      };
      logo.addEventListener("error", fail);
      if (logo.complete && logo.naturalWidth === 0) fail();
    }
    for (const image of document.querySelectorAll(".product-card__image img, .gallery-thumb img, .rich-content img")) watchCardImage(image);
  }

  function search(query) {
    const clean = normalize(query);
    if (!clean) return [];
    const tokens = clean.split(" ").filter(Boolean);
    const found = [];
    for (const row of rows) {
      const name = normalize(row.name);
      const codes = (row.codes || []).map(normalize);
      const cats = normalize((row.category_names || []).join(" "));
      const description = normalize(row.description);
      let score = 0;
      let matched = true;
      for (const token of tokens) {
        let part = Infinity;
        if (codes.includes(token) || name === token) part = 0;
        else if (name.startsWith(token) || codes.some(code => code.startsWith(token))) part = 1;
        else if (name.includes(token) || codes.some(code => code.includes(token))) part = 2;
        else if (cats.includes(token)) part = 3;
        else if (description.includes(token)) part = 4;
        if (!Number.isFinite(part)) { matched = false; break; }
        score += part;
      }
      if (matched) {
        if (codes.includes(clean) || name === clean) score -= 10;
        found.push({ row, score });
      }
    }
    found.sort((a, b) => a.score - b.score || a.row.index - b.row.index);
    return found.map(item => item.row);
  }

  function setQuery(values, push = true) {
    const next = new URL(location.href);
    for (const [key, value] of Object.entries(values)) {
      if (value === null || value === "" || value === undefined) next.searchParams.delete(key);
      else next.searchParams.set(key, String(value));
    }
    try {
      history[push ? "pushState" : "replaceState"]({ scrollY: window.scrollY }, "", next.href);
      window.dispatchEvent(new Event("dala:querychange"));
    } catch (_) {
      location.href = next.href;
    }
  }

  function setupNavigation() {
    const menu = document.querySelector(".menu-toggle");
    const nav = document.querySelector(".primary-nav");
    const category = document.querySelector(".category-toggle");
    const panel = document.querySelector(".category-menu");
    if (!menu || !nav || !category || !panel) return;
    const closeCategory = () => { panel.hidden = true; category.setAttribute("aria-expanded", "false"); };
    const closeMenu = () => { nav.classList.remove("is-open"); menu.setAttribute("aria-expanded", "false"); closeCategory(); };
    menu.addEventListener("click", () => {
      const opened = nav.classList.toggle("is-open");
      menu.setAttribute("aria-expanded", String(opened));
      if (!opened) closeCategory();
    });
    category.addEventListener("click", () => {
      panel.hidden = !panel.hidden;
      category.setAttribute("aria-expanded", String(!panel.hidden));
    });
    document.addEventListener("click", event => {
      if (!event.target.closest(".nav-category")) closeCategory();
      if (matchMedia("(max-width: 1050px)").matches && !event.target.closest(".site-header")) closeMenu();
    });
    document.addEventListener("keydown", event => {
      if (event.key === "Escape" && (!panel.hidden || nav.classList.contains("is-open"))) {
        closeMenu();
        if (category.getClientRects().length) category.focus();
        else menu.focus();
      }
    });
    addEventListener("resize", () => { if (innerWidth > 1050) nav.classList.remove("is-open"); });
  }

  function setupSearch() {
    const form = document.querySelector(".site-search");
    const input = document.querySelector("#site-search-input");
    const panel = document.querySelector("#search-suggestions");
    if (!form || !input || !panel) return;
    if (document.body.dataset.page === "search") input.value = params().get("q") || "";
    let active = -1;
    let timer;
    const options = () => [...panel.querySelectorAll("a")];
    const close = () => {
      panel.hidden = true;
      panel.replaceChildren();
      active = -1;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    };
    const select = index => {
      const links = options();
      active = Math.max(-1, Math.min(index, links.length - 1));
      links.forEach((link, i) => link.classList.toggle("is-active", i === active));
      if (active >= 0) {
        input.setAttribute("aria-activedescendant", links[active].id);
        links[active].scrollIntoView({ block: "nearest" });
      } else input.removeAttribute("aria-activedescendant");
    };
    const show = () => {
      const query = input.value.trim();
      close();
      if (!query) return;
      for (const row of search(query).slice(0, 7)) {
        const link = document.createElement("a");
        link.className = "suggestion";
        link.href = productUrl(row);
        link.id = "suggestion-" + panel.children.length;
        link.setAttribute("role", "option");
        if (row.image) {
          const img = document.createElement("img");
          img.src = productImageUrl(row.image);
          img.dataset.remoteSrc = row.remote_image || "";
          img.alt = "";
          img.loading = "lazy";
          link.append(img);
        } else {
          const placeholder = document.createElement("span");
          placeholder.className = "suggestion__placeholder";
          placeholder.textContent = "No image";
          link.append(placeholder);
        }
        const name = document.createElement("span");
        name.textContent = row.name;
        link.append(name);
        panel.append(link);
        const suggestionImage = link.querySelector("img");
        if (suggestionImage) watchCardImage(suggestionImage);
      }
      const all = document.createElement("a");
      all.className = "suggestion suggestion--all";
      all.id = "suggestion-" + panel.children.length;
      all.href = searchUrl(query);
      all.setAttribute("role", "option");
      all.textContent = "See all search results";
      panel.append(all);
      panel.hidden = false;
      input.setAttribute("aria-expanded", "true");
    };
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(show, 120); });
    input.addEventListener("focus", () => { if (input.value.trim()) show(); });
    input.addEventListener("keydown", event => {
      if (event.key === "Escape") { close(); return; }
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        if (panel.hidden) show();
        const links = options();
        if (links.length) {
          event.preventDefault();
          select(event.key === "ArrowDown" ? (active + 1) % links.length : (active - 1 + links.length) % links.length);
        }
      } else if (event.key === "Enter" && active >= 0 && !panel.hidden) {
        event.preventDefault();
        location.href = options()[active].href;
      }
    });
    form.addEventListener("submit", event => {
      event.preventDefault();
      const query = input.value.trim();
      close();
      location.href = searchUrl(query);
    });
    document.addEventListener("click", event => { if (!form.contains(event.target)) close(); });
    document.addEventListener("keydown", event => { if (event.key === "Escape") close(); });
  }

  function createCard(row) {
    const link = document.createElement("a");
    link.className = "product-card";
    link.href = productUrl(row);
    link.dataset.productId = row.id;
    const imageBox = document.createElement("span");
    imageBox.className = "product-card__image";
    if (row.image) {
      const image = document.createElement("img");
      image.src = productImageUrl(row.image);
      image.dataset.remoteSrc = row.remote_image || "";
      image.alt = row.name;
      image.loading = "lazy";
      image.decoding = "async";
      image.width = 360;
      image.height = 360;
      imageBox.append(image);
    } else {
      const missing = document.createElement("span");
      missing.className = "image-missing";
      missing.setAttribute("role", "img");
      missing.setAttribute("aria-label", "Image unavailable");
      missing.textContent = "Image unavailable";
      imageBox.append(missing);
    }
    const name = document.createElement("span");
    name.className = "product-card__name";
    name.textContent = row.name;
    link.append(imageBox, name);
    return link;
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
      const query = params();
      const category = page.dataset.activeCategory || query.get("cat") || "";
      const sub = page.dataset.activeCategory ? page.dataset.activeChild : query.get("sub") || "";
      const requested = category && sub && sub !== "all" ? category + "/" + sub : category;
      const next = nodes.has(requested) ? requested : nodes.has(category) ? category : "";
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

  function setupListing() {
    const page = document.querySelector(".listing-page");
    if (!page) return;
    const grid = document.querySelector("#product-grid");
    const count = document.querySelector("#matching-count");
    const sort = document.querySelector("#sort-select");
    const load = document.querySelector("#load-more");
    const empty = document.querySelector("#empty-listing");
    const searchMessage = document.querySelector("#search-message");
    const subFilters = document.querySelector("#subcategory-filters");
    const originalIds = JSON.parse(document.querySelector("#listing-ids").textContent);
    const kind = page.dataset.listingKind;
    const fixedCategory = page.dataset.activeCategory;
    const fixedChild = page.dataset.activeChild;
    let visible = 48;
    let current = [];

    function updateSubfilters(categoryId, selected) {
      if (!subFilters) return;
      subFilters.replaceChildren();
      const category = taxonomy.find(x => x.id === categoryId);
      if (!category || !category.children.length) { subFilters.hidden = true; return; }
      subFilters.hidden = false;
      const addGroup = name => {
        const group = document.createElement("div");
        group.className = "filter-group filter-group--sub";
        group.setAttribute("aria-label", "Subcategories of " + name);
        subFilters.append(group);
        return group;
      };
      const add = (group, label, id) => {
        const link = document.createElement("a");
        const active = selected === id || (id && selected.startsWith(id + "/"));
        link.className = "filter-chip" + (active ? " is-active" : "");
        const next = new URL(location.href);
        if (id) next.searchParams.set("sub", id);
        else next.searchParams.delete("sub");
        link.href = next.href;
        link.dataset.sub = id;
        link.textContent = label;
        if (selected === id) link.setAttribute("aria-current", "page");
        group.append(link);
      };
      const topGroup = addGroup(category.name);
      add(topGroup, "All " + category.name, "");
      for (const child of category.children) add(topGroup, child.name, child.id);
      let currentCategory = category;
      let path = "";
      for (const slug of selected.split("/").filter(Boolean)) {
        const child = currentCategory.children.find(item => item.id === slug);
        if (!child) break;
        path = path ? path + "/" + child.id : child.id;
        currentCategory = child;
        if (currentCategory.children.length) {
          const group = addGroup(currentCategory.name);
          for (const nested of currentCategory.children) add(group, nested.name, path + "/" + nested.id);
        }
      }
    }

    function render() {
      const query = params();
      const term = query.get("q") || "";
      const categoryId = fixedCategory || query.get("cat") || "";
      const childId = fixedCategory ? fixedChild : (query.get("sub") === "all" ? "" : query.get("sub") || "");
      const sortValue = ["default", "az", "za"].includes(query.get("sort")) ? query.get("sort") : "default";
      const requested = Number.parseInt(query.get("n") || "48", 10);
      visible = Number.isFinite(requested) ? Math.max(48, Math.min(9999, requested)) : 48;
      sort.value = sortValue;
      const initial = kind === "search" ? search(term) : originalIds.map(id => byId.get(id)).filter(Boolean);
      const childKey = categoryId && childId ? categoryId + "/" + childId : "";
      const filtered = initial.filter(row => (!categoryId || row.categories.includes(categoryId))
        && (!childKey || (row.subcategories || []).includes(childKey)));
      if (sortValue !== "default") {
        filtered.sort((a, b) => (sortValue === "az" ? 1 : -1) * a.name.localeCompare(b.name, undefined, { sensitivity: "base" }) || a.index - b.index);
      }
      current = filtered;
      count.textContent = String(filtered.length);
      grid.replaceChildren(...filtered.slice(0, visible).map(createCard));
      for (const image of grid.querySelectorAll(".product-card__image img")) watchCardImage(image);
      load.hidden = visible >= filtered.length;
      empty.hidden = Boolean(filtered.length) || (kind === "search" && !term.trim());
      if (kind === "search") {
        searchMessage.hidden = Boolean(term.trim());
        empty.textContent = term.trim() ? "No products match this search. Try a name, product code or category." : "";
        const field = document.querySelector("#site-search-input");
        if (field && document.activeElement !== field) field.value = term;
      } else if (kind !== "new") {
        empty.textContent = "No products match these filters. Choose another category.";
      }
      for (const chip of page.querySelectorAll("[data-category]")) chip.classList.toggle("is-active", chip.dataset.category === categoryId);
      for (const chip of page.querySelectorAll("[data-sub]")) chip.classList.toggle("is-active", chip.dataset.sub === childId);
      updateSubfilters(categoryId, childId);
    }

    page.addEventListener("click", event => {
      const link = event.target.closest("a[data-category], a[data-sub]");
      if (!link || !page.contains(link)) return;
      event.preventDefault();
      const values = { n: null };
      if (link.hasAttribute("data-category")) { values.cat = link.dataset.category; values.sub = null; }
      else values.sub = link.dataset.sub || (fixedChild ? "all" : null);
      setQuery(values);
    });
    sort.addEventListener("change", () => setQuery({ sort: sort.value === "default" ? null : sort.value, n: null }));
    load.addEventListener("click", () => setQuery({ n: Math.min(visible + 48, current.length) }, false));
    page.addEventListener("click", event => {
      if (!event.target.closest(".product-card")) return;
      try {
        sessionStorage.setItem("dala-return:" + location.pathname + location.search, String(window.scrollY));
        history.replaceState({ scrollY: window.scrollY }, "", location.href);
      } catch (_) { /* file browsing may deny storage */ }
    });
    addEventListener("dala:querychange", render);
    addEventListener("popstate", () => { render(); requestAnimationFrame(() => scrollTo(0, history.state?.scrollY || 0)); });
    render();
    let y = history.state?.scrollY;
    if (y == null) {
      try { y = Number(sessionStorage.getItem("dala-return:" + location.pathname + location.search)); } catch (_) { /* unavailable */ }
    }
    if (Number.isFinite(y) && y > 0) requestAnimationFrame(() => requestAnimationFrame(() => scrollTo(0, y)));
  }

  function setupGallery() {
    const main = document.querySelector("#gallery-main");
    if (!main) return;
    const missing = document.createElement("span");
    missing.className = "image-missing";
    missing.setAttribute("role", "img");
    missing.setAttribute("aria-label", "Image unavailable");
    missing.textContent = "Image unavailable";
    missing.hidden = true;
    main.parentElement.append(missing);
    const fail = () => {
      if (tryRemoteImage(main)) return;
      main.hidden = true;
      missing.hidden = false;
    };
    main.addEventListener("error", fail);
    if (main.complete && main.naturalWidth === 0) fail();
    for (const button of document.querySelectorAll(".gallery-thumb")) {
      button.addEventListener("click", () => {
        main.hidden = false;
        missing.hidden = true;
        main.dataset.remoteSrc = button.dataset.galleryRemote || "";
        main.src = button.dataset.gallerySrc;
        main.alt = button.dataset.galleryAlt;
        for (const thumb of document.querySelectorAll(".gallery-thumb")) {
          const active = thumb === button;
          thumb.classList.toggle("is-active", active);
          thumb.setAttribute("aria-pressed", String(active));
        }
      });
    }
  }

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

  setupNavigation();
  setupImageFallbacks();
  setupSearch();
  setupListing();
  setupCatalogueNavigation();
  setupGallery();
  setupContactForm();
  setupNewProductsCarousel();
})();
