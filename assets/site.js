/* The Name on the Door — small progressive enhancements (no dependencies). */
(function () {
  'use strict';


  /* ---------- Lightbox (Photos page) ---------- */
  function initLightbox() {
    var items = Array.prototype.slice.call(document.querySelectorAll('[data-lightbox]'));
    if (!items.length) return;
    var box = document.createElement('div');
    box.className = 'lightbox';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-modal', 'true');
    box.innerHTML =
      '<div class="lb-stage"><img alt=""></div>' +
      '<div class="lb-bar">' +
        '<div class="lb-cap"></div>' +
        '<div class="lb-ctrl">' +
          '<button type="button" data-act="prev" aria-label="Previous picture">← Prev</button> ' +
          '<button type="button" data-act="zoom">Zoom</button> ' +
          '<button type="button" data-act="next" aria-label="Next picture">Next →</button> ' +
          '<button type="button" data-act="close" aria-label="Close">Close</button>' +
        '</div>' +
      '</div>';
    document.body.appendChild(box);
    var stage = box.querySelector('.lb-stage');
    var img = box.querySelector('.lb-stage img');
    var cap = box.querySelector('.lb-cap');
    var idx = 0;

    function render(i) {
      idx = (i + items.length) % items.length;
      var el = items[idx];
      var source = el.querySelector('img');
      img.src = el.getAttribute('data-full') || (source && source.currentSrc) || (source && source.src);
      img.alt = (source && source.alt) || '';
      cap.innerHTML = el.getAttribute('data-caption') || '';
      img.classList.remove('zoomed');
      stage.scrollTop = 0;
      stage.scrollLeft = 0;
    }
    function open(i) {
      render(i);
      box.classList.add('open');
      document.documentElement.style.overflow = 'hidden';
      box.querySelector('[data-act="close"]').focus();
    }
    function close() {
      box.classList.remove('open');
      document.documentElement.style.overflow = '';
      items[idx].focus();
    }
    items.forEach(function (el, i) {
      el.addEventListener('click', function (ev) {
        ev.preventDefault();
        open(i);
      });
      el.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); open(i); }
      });
    });
    box.addEventListener('click', function (ev) {
      var act = ev.target.getAttribute && ev.target.getAttribute('data-act');
      if (act === 'close') close();
      else if (act === 'prev') render(idx - 1);
      else if (act === 'next') render(idx + 1);
      else if (act === 'zoom') img.classList.toggle('zoomed');
      else if (ev.target === stage) close();
    });
    img.addEventListener('click', function (ev) { ev.stopPropagation(); img.classList.toggle('zoomed'); });
    document.addEventListener('keydown', function (ev) {
      if (!box.classList.contains('open')) return;
      if (ev.key === 'Escape') close();
      else if (ev.key === 'ArrowLeft') render(idx - 1);
      else if (ev.key === 'ArrowRight') render(idx + 1);
    });
  }

  /* ---------- Timeline filters ---------- */
  function initTimeline() {
    var list = document.getElementById('tl-list');
    if (!list) return;
    var items = Array.prototype.slice.call(list.querySelectorAll('.tl-item'));
    var branches = document.getElementById('f-branch');
    var people = document.getElementById('f-person');
    var place = document.getElementById('f-place');
    var search = document.getElementById('f-search');
    var count = document.getElementById('tl-count');
    var eras = Array.prototype.slice.call(list.querySelectorAll('.tl-era'));

    function apply() {
      var b = branches ? branches.value : '';
      var p = people ? people.value : '';
      var pl = place ? place.value : '';
      var q = search ? search.value.trim().toLowerCase() : '';
      var shown = 0;
      items.forEach(function (el) {
        var ok = true;
        var eb = el.getAttribute('data-branch') || '';
        var ep = (el.getAttribute('data-people') || '').split(',');
        var epl = el.getAttribute('data-place') || '';
        var txt = el.textContent.toLowerCase();
        if (b) {
          if (b === 'world') ok = el.getAttribute('data-kind') === 'world';
          else if (b === 'june') ok = eb.split('|').indexOf('June') > -1;
          else ok = eb.split('|').indexOf(b) > -1;
        }
        if (ok && p) ok = ep.indexOf(p) > -1;
        if (ok && pl) ok = epl === pl;
        if (ok && q) ok = txt.indexOf(q) > -1;
        el.classList.toggle('hidden', !ok);
        if (ok) shown++;
      });
      // Hide era headings whose events are all hidden.
      var current = null, any = false;
      eras.forEach(function (h, i) {
        // era heading owns events until next heading
        var node = h.nextElementSibling;
        var vis = false;
        while (node && !node.classList.contains('tl-era')) {
          if (node.classList.contains('tl-item') && !node.classList.contains('hidden')) { vis = true; break; }
          node = node.nextElementSibling;
        }
        h.style.display = vis ? '' : 'none';
      });
      if (count) count.textContent = shown + (shown === 1 ? ' event shown' : ' events shown');
    }
    [branches, people, place].forEach(function (el) { if (el) el.addEventListener('change', apply); });
    if (search) search.addEventListener('input', apply);
    var reset = document.getElementById('f-reset');
    if (reset) reset.addEventListener('click', function () {
      if (branches) branches.value = '';
      if (people) people.value = '';
      if (place) place.value = '';
      if (search) search.value = '';
      apply();
    });
    apply();
  }

  /* ---------- People index search ---------- */
  function initPeopleSearch() {
    var input = document.getElementById('people-search');
    if (!input) return;
    var tiles = Array.prototype.slice.call(document.querySelectorAll('.person-tile'));
    var labels = Array.prototype.slice.call(document.querySelectorAll('[data-generation-group]'));
    function apply() {
      var q = input.value.trim().toLowerCase();
      var hits = 0;
      tiles.forEach(function (t) {
        var ok = !q || (t.getAttribute('data-search') || '').indexOf(q) > -1;
        t.style.display = ok ? '' : 'none';
        if (ok) hits++;
      });
      labels.forEach(function (lab) {
        var grid = lab.nextElementSibling;
        var vis = grid ? Array.prototype.some.call(grid.querySelectorAll('.person-tile'), function (t) { return t.style.display !== 'none'; }) : false;
        lab.style.display = vis ? '' : 'none';
        if (grid) grid.style.display = vis ? '' : 'none';
      });
      var c = document.getElementById('people-count');
      if (c) c.textContent = hits + (hits === 1 ? ' person' : ' people');
    }
    input.addEventListener('input', apply);
    apply();
  }

  /* ---------- Places map ---------- */
  function initMap() {
    var el = document.getElementById('map');
    var dataEl = document.getElementById('places-data');
    if (!el || !dataEl || !window.L) return;
    var places = JSON.parse(dataEl.textContent);
    var map = L.map('map', { scrollWheelZoom: false }).setView([40, -40], 3);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18,
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map);
    var colors = {
      pyrenees: '#2e4a6b', alps: '#8a5a2b', azores: '#2f6b4f', italy: '#7a3d6b', california: '#9a6a22'
    };
    var homes = [];
    places.forEach(function (p) {
      if (typeof p.lat !== 'number' || typeof p.lon !== 'number') return;
      var c = colors[p.region] || '#2e4a6b';
      var m = L.circleMarker([p.lat, p.lon], {
        radius: p.region === 'california' ? 6 : 8,
        color: '#fff', weight: 1.5, fillColor: c, fillOpacity: .92
      }).addTo(map);
      m.bindPopup('<b>' + esc(p.name) + '</b><br>' + esc(p.where || '') +
        '<br><a href="#place-' + p.id + '">Read more</a>');
      if (p.region === 'california' && p.lon > -123) homes.push([p.lat, p.lon]);
    });
    // Draw arcs from the three old worlds to California.
    function arc(a, b) {
      var midLat = (a[0] + b[0]) / 2;
      var midLon = (a[1] + b[1]) / 2;
      var dLat = b[0] - a[0], dLon = b[1] - a[1];
      var len = Math.sqrt(dLat * dLat + dLon * dLon) || 1;
      // bend northwards
      var off = Math.min(22, len * 0.22);
      var ctrl = [midLat + Math.abs(dLon) * 0.22 + 4, midLon - off * 0.15];
      var pts = [];
      for (var t = 0; t <= 1.001; t += 0.04) {
        var lat = (1 - t) * (1 - t) * a[0] + 2 * (1 - t) * t * ctrl[0] + t * t * b[0];
        var lon = (1 - t) * (1 - t) * a[1] + 2 * (1 - t) * t * ctrl[1] + t * t * b[1];
        pts.push([lat, lon]);
      }
      return pts;
    }
    var destinations = {
      pyrenees: [43.1347, -0.4578],
      alps: [44.66, 6.65],
      azores: [38.45, -28.4],
      italy: [44.76, 8.79]
    };
    var target = [37.55, -122.15];
    Object.keys(destinations).forEach(function (k) {
      if (!colors[k]) return;
      L.polyline(arc(destinations[k], target), {
        color: colors[k], weight: 1.7, opacity: .55, dashArray: '5 7', interactive: false
      }).addTo(map);
    });
    var all = places.filter(function (p) { return typeof p.lat === 'number'; }).map(function (p) { return [p.lat, p.lon]; });
    if (all.length) map.fitBounds(all, { padding: [34, 34] });
    // Fix size after fonts/layout settle.
    setTimeout(function () { map.invalidateSize(); }, 300);
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c];
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initLightbox();
    initTimeline();
    initPeopleSearch();
    initMap();
  });
})();
