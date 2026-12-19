/* Shared site JS: navigation, client-side search and copyright year. */

(function () {
  'use strict';

  /* ---------------- Copyright year ---------------- */
  function setCopyrightYear() {
    document.querySelectorAll('.copyright-year').forEach(function (el) {
      el.textContent = String(new Date().getFullYear());
    });
  }

  /* ---------------- Client-side search ---------------- */
  var overlay = document.getElementById('search-overlay');

  var toggle = document.getElementById('nav-toggle');

  function setSearchOpen(open) {
    overlay.hidden = !open;
    document.body.style.overflow = open ? 'hidden' : '';
    document.querySelectorAll('.page-header, main, .site-footer').forEach(function (el) {
      el.inert = open;
    });
  }

  function openSearch() {
    if (!overlay) return;
    if (toggle) toggle.checked = false;
    setSearchOpen(true);
    var input = document.getElementById('search-input');
    if (input) { input.value = ''; renderResults(''); input.focus(); }
  }

  function closeSearch() {
    if (!overlay) return;
    setSearchOpen(false);
    document.querySelector('.nav-search-btn').focus({preventScroll: true});
  }

  function renderResults(query) {
    var list = document.getElementById('search-results');
    if (!list) return;
    var index = window.SEARCH_INDEX || [];
    var q = query.trim().toLowerCase();
    var matches;

    if (!q) {
      matches = index.filter(function (item) { return item.c === 'Page'; });
    } else {
      matches = index.filter(function (item) {
        return (item.t + ' ' + item.c).toLowerCase().indexOf(q) !== -1;
      }).slice(0, 20);
    }

    list.innerHTML = '';
    if (!matches.length) {
      var li = document.createElement('li');
      li.className = 'search-empty';
      li.textContent = 'No results for "' + query + '"';
      list.appendChild(li);
      return;
    }
    matches.forEach(function (item) {
      var li = document.createElement('li');
      var a = document.createElement('a');
      a.href = item.u;
      var name = document.createElement('span');
      name.textContent = item.t;
      var cat = document.createElement('span');
      cat.className = 'result-cat';
      cat.textContent = item.c;
      a.appendChild(name);
      a.appendChild(cat);
      li.appendChild(a);
      list.appendChild(li);
    });
  }

  function initSearch() {
    if (!overlay) return;

    document.querySelectorAll('[data-search-toggle]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (overlay.hidden) openSearch(); else closeSearch();
      });
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && overlay && !overlay.hidden) closeSearch();
    });

    var input = document.getElementById('search-input');
    if (input) {
      input.addEventListener('input', function () { renderResults(input.value); });
      input.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          var first = document.querySelector('#search-results li a');
          if (first) window.location.href = first.href;
        }
      });
    }
  }

  function initMenu() {
    if (!toggle) return;
    document.addEventListener('click', function (e) {
      if (!e.target.closest('.nav-toggle-label, #nav-toggle')) toggle.checked = false;
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && toggle.checked) {
        toggle.checked = false;
        toggle.focus();
      }
    });
  }

  // Keep the category marker in sync with the anchored gallery sections.
  function initCategories() {
    var links = Array.from(document.querySelectorAll('.filter-sidebar a'));
    if (!links.length) return;
    var headings = links.map(function (a) { return document.getElementById(a.hash.slice(1)); });
    var current = -1;
    function update() {
      var next = 0;
      headings.forEach(function (heading, i) {
        if (heading.getBoundingClientRect().top <= Math.max(innerHeight * .27, 145)) next = i;
      });
      if (current === next) return;
      if (current >= 0) links[current].removeAttribute('aria-current');
      links[next].setAttribute('aria-current', 'location');
      current = next;
    }
    update();
    window.addEventListener('scroll', update, {passive: true});
    window.addEventListener('resize', update);
  }

  document.addEventListener('DOMContentLoaded', function () {
    setCopyrightYear();
    initSearch();
    initMenu();
    initCategories();
  });
})();
