/* The product panel and the projected hit areas share the same fixture ID. */
(() => {
  const $ = selector => document.querySelector(selector);
  const stage = $('.showroom');
  const choices = $('.choices');
  const dialog = $('dialog');
  const playback = $('.ambient');
  const data = [
    ['art','Mini Spot Light','BD2003','35'],
    ['table','Recessed Light','BD1007','65'],
    ['garden','Outdoor Spot Light','OD5001','54']
  ];
  const products = {};
  const arrow = '<span class="arrow" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 19L19 5M6 5h13v13"/></svg></span>';
  let current = 'dusk';
  const order = data.map(([key]) => key);
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let timer, paused = false;
  const hovered = new Set();
  function schedule() {
    clearTimeout(timer);
    if (paused || hovered.size || dialog.open || document.hidden || motion.matches ||
        stage.querySelector(':focus-visible')) return;
    timer = setTimeout(() => {
      if (!$('#search-overlay').hidden) return schedule();
      show(order[(order.indexOf(current) + 1) % order.length], true);
      schedule();
    }, 5500);
  }
  function hold(element) {
    element.addEventListener('pointerenter', e => {
      if (e.pointerType === 'touch') return;
      hovered.add(element);
      clearTimeout(timer);
    });
    element.addEventListener('pointerleave', () => {
      hovered.delete(element);
      schedule();
    });
  }
  hold($('.selection'));
  let hoverTimer;
  const fileMode = location.protocol === 'file:';
  if (fileMode) {
    // Sibling pages use server-root URLs. Keep their navigation useful when double-clicking this demo.
    const site = 'https://smarterteck.com/';
    document.querySelectorAll('.navbar a[href^="../"]').forEach(a => {
      a.href = new URL(a.getAttribute('href').slice(3),site).href;
    });
    window.SEARCH_INDEX.forEach(item => item.u = new URL(item.u,site).href);
  }
  for (const [key, name, series, size] of data) {
    const folder = key === 'garden' ? 'Outdoor Light' : 'Indoor Light';
    const type = name.toLowerCase().replaceAll(' ', '-');
    const spec = window.PRODUCT_DATA[type].specs[series][size];
    const aim = window.LIGHT_GEOMETRY[key];
    if (spec.code !== aim.model) throw new Error('Fixture mismatch for ' + key);
    const src = window.demoImages?.[spec.code] || '../light/' + folder + '/' + name + '/' + spec.image;
    const zone = $('[data-key="' + key + '"]');
    zone.style.left = (100 * aim.hit[0]) + '%';
    zone.style.top = (100 * aim.hit[1]) + '%';
    // The invisible second target is centred on the lens in the same 2:1 frame.
    // Use the room's uncropped width for both offsets, even on narrow devices.
    zone.style.setProperty('--lens-x', (100 * (aim.source[0] - aim.hit[0])) + 'cqw');
    zone.style.setProperty('--lens-y', (50 * (aim.source[1] - aim.hit[1])) + 'cqw');
    const selector = $('[data-scene="' + key + '"]');
    selector.addEventListener('click', () => pin(key));
    const card = document.createElement('button');
    card.type = 'button';
    card.className = 'product';
    card.setAttribute('aria-label', 'View ' + name + ' ' + spec.code + ' details');
    card.setAttribute('aria-haspopup', 'dialog');
    card.innerHTML = '<span class="photo ' + key + '-photo"><img alt="' + name + ' ' + spec.code + '" src="' + src + '"></span>' +
      '<span class="meta"><span class="name">' + name + '</span><span class="code">' + spec.code +
      '</span><span class="extra">' + spec.power + ' &nbsp;·&nbsp; ' + spec.voltage + '</span></span>' + arrow;
    choices.append(card);
    products[key] = {key, name, spec, zone, card, selector};

    // Allow a pass over another object on the way to the product card.
    function preview(e) {
      if (e.pointerType === 'touch' || dialog.open || key === current) return;
      clearTimeout(hoverTimer);
      const delay = current === 'dusk' ? 55 : 145;
      hoverTimer = setTimeout(() => show(key), delay);
    }
    hold(zone);
    zone.addEventListener('pointerenter', preview);
    zone.addEventListener('pointerleave', () => clearTimeout(hoverTimer));
    zone.addEventListener('focus', () => {
      if (zone.matches(':focus-visible') && !dialog.open) show(key);
    });
    zone.addEventListener('click', () => {
      clearTimeout(hoverTimer);
      pin(key);
    });
    card.addEventListener('click', () => details(key));
  }

  function show(key, automatic = false) {
    stage.classList.toggle('cycling', automatic);
    stage.classList.remove('preparing', 'opening');
    current = key;
    stage.dataset.light = key;
    for (const p of Object.values(products)) {
      p.selector.setAttribute('aria-pressed', String(p.key === key));
      p.zone.setAttribute('aria-pressed', String(p.key === key));
      p.card.classList.toggle('active', p.key === key);
    }
  }
  function pin(key) {
    show(key);
    schedule();
    $('.sr').textContent = products[key].name + ', ' + products[key].spec.code;
  }
  function details(key) {
    pin(key);
    const {card, spec, name} = products[key];
    const pic = card.querySelector('.photo').cloneNode(true);
    dialog.querySelector('.photo').replaceWith(pic);
    $('#model').textContent = spec.code;
    $('.info .eyebrow').textContent = name;
    const rows = [['Power',spec.power],['Voltage',spec.voltage],['Dimensions',spec.dimensions],
      ['Cutout',spec.cutout],['Beam angle',spec.angle]];
    $('.info dl').innerHTML = rows.filter(row => row[1]).map(([term,value]) =>
      '<div><dt>' + term + '</dt><dd>' + value + '</dd></div>').join('');
    clearTimeout(timer);
    dialog.showModal();
  }
  $('.close').onclick = () => dialog.close();
  dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });
  dialog.addEventListener('close', schedule);
  document.addEventListener('visibilitychange', schedule);
  motion.addEventListener('change', schedule);
  stage.addEventListener('focusin', schedule);
  stage.addEventListener('focusout', () => queueMicrotask(schedule));
  playback.addEventListener('click', () => {
    paused = !paused;
    playback.setAttribute('aria-label', paused ? 'Play automatic lighting' : 'Pause automatic lighting');
    playback.querySelector('path').setAttribute('d', paused ? 'M7 5l11 7-11 7z' : 'M8 5v14M16 5v14');
    if (!paused) playback.blur();
    schedule();
  });
  const url = new URL(location.href);
  const light = url.searchParams.get('light');
  const initial = Object.hasOwn(products, light) ? light : 'art';
  pin(initial);
  // On arrival, show the real change from ambient to lit once. Any interaction
  // takes priority, even while the two Blender renders are still decoding.
  if (!motion.matches) {
    const lit = $(initial === 'table' ? '.table-light' : '.frame.' + initial);
    stage.classList.add('preparing');
    Promise.allSettled([$('.frame').decode(), lit.decode()]).then(() => {
      requestAnimationFrame(() => requestAnimationFrame(() => {
        stage.classList.replace('preparing', 'opening');
      }));
    });
  }
})();
