/* Both series and individual model URLs use the same set of options.
   Use the full product code as the option value, including frameless suffixes. */
function initProductPage(cfg) {
  const category = window.PRODUCT_DATA[cfg.category];
  const series = Object.keys(category.specs)
    .filter(key => cfg.series.startsWith(key))
    .sort((a, b) => b.length - a.length)[0];
  if (!series) return;

  const select = document.getElementById('modelSelect');
  const image = document.getElementById('mainImage');
  const options = new Map();

  function add(spec, suffix, label) {
    const code = spec.code + suffix;
    const file = cfg.mode === 'grid' || suffix ? code + '.webp' : spec.image;
    options.set(code, {
      spec,
      file,
      dimensions: (suffix && spec.dimensionsA) || spec.dimensions,
      cutout: (suffix && spec.cutoutA) || spec.cutout
    });
    select.add(new Option(code + label, code));
  }

  for (const spec of Object.values(category.specs[series])) {
    if (cfg.mode === 'grid' || spec.hasFrameless) {
      add(spec, '', ' (With Frame)');
      add(spec, 'A', ' (Frameless)');
    } else {
      add(spec, '', '');
    }
  }

  function setSpec(key, text) {
    const el = document.getElementById('spec-' + key);
    if (el) el.textContent = text || '—';
  }

  function display() {
    const code = select.value;
    const {spec, file, dimensions, cutout} = options.get(code);
    image.src = cfg.dir + '/' + file;
    image.alt = code;
    setSpec('code', code);
    setSpec('voltage', spec.voltage);
    setSpec('power', spec.power);
    setSpec('dimensions', dimensions);
    setSpec('cutout', cutout);
    setSpec('angle', spec.angle);
    if (cfg.series !== series) {
      document.title = code + ' | SMARTER Lighting';
      document.querySelector('.product-title').textContent = code;
      document.querySelector('.breadcrumb span').textContent = code;
    }
  }

  if (options.has(cfg.series)) select.value = cfg.series;
  select.closest('.variant-selector').hidden = options.size < 2;
  select.addEventListener('change', display);
  display();
}
