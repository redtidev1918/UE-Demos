(() => {
  const dialog = document.querySelector('#screen');
  const panels = [...dialog.querySelectorAll('.player')];
  const lines = dialog.querySelectorAll('.routes a');
  const close = dialog.querySelector('button');
  const buttons = document.querySelectorAll('[data-watch]');
  const qualityKey = 'portfolio.quality';
  const hls = 'application/x-mpegURL';
  let bundle;

  function read(key) {
    try { return localStorage.getItem(key); } catch { return null; }
  }

  function save(key, value) {
    try { localStorage.setItem(key, value); } catch { /* Private browsing */ }
  }

  // Fetch the locale in parallel but only execute it after Video.js has loaded.
  function warm() {
    if (bundle) return bundle;
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = 'vendor/videojs/video-js.min.css';
    document.head.append(css);
    bundle = new Promise(resolve => {
      const script = document.createElement('script');
      const locale = document.createElement('script');
      const preload = document.createElement('link');
      preload.rel = 'preload';
      preload.as = 'script';
      script.src = 'vendor/videojs/video.min.js';
      locale.src = 'vendor/videojs/zh-CN.js';
      preload.href = locale.src;
      script.onload = () => document.head.append(locale);
      script.onerror = () => resolve(null);
      locale.onload = locale.onerror = () => resolve(window.videojs);
      document.head.append(preload, script);
    });
    return bundle;
  }

  function initialBandwidth() {
    // VHS ignores its stored estimate when an explicit bandwidth is supplied.
    const entry = performance.getEntriesByType('resource').find(e => e.name.endsWith('/video.min.js'));
    const measured = entry?.transferSize > 30000
      ? 8000 * entry.encodedBodySize / Math.max(1, entry.responseEnd - entry.responseStart) : 0;
    if (measured) return Math.min(9000000, measured);
    try {
      if (JSON.parse(read('videojs-vhs'))?.bandwidth > 0) return undefined;
    } catch { /* Invalid history */ }
    return 8000000;
  }

  function addPreview(player, video, playlist, step) {
    const bar = player.el().querySelector('.vjs-progress-holder');
    const preview = document.createElement('span');
    preview.className = 'seek-preview';
    preview.hidden = true;
    bar.append(preview);
    bar.addEventListener('pointermove', event => {
      if (!Number.isFinite(video.duration)) return;
      const rect = bar.getBoundingClientRect();
      const x = Math.max(0, Math.min(rect.width, event.clientX - rect.left));
      const frame = Math.floor(Math.min(video.duration - .01, x / rect.width * video.duration) / step);
      if (!preview.style.backgroundImage) {
        preview.style.backgroundImage = 'url("' + playlist.replace('index.m3u8', 'preview.jpg') + '")';
      }
      preview.style.backgroundPosition = -(frame % 8) * 160 + 'px ' + -Math.floor(frame / 8) * 90 + 'px';
      preview.style.left = Math.max(80, Math.min(rect.width - 80, x)) + 'px';
      preview.hidden = false;
    });
    for (const event of ['pointerleave', 'pointercancel', 'pointerup']) {
      bar.addEventListener(event, () => preview.hidden = true);
    }
  }

  async function openFilm(index, start, paused = false) {
    if (dialog.open) return;
    const panel = panels[index];
    const video = panel.querySelector('video');
    const {playlist, mp4, step} = video.dataset;
    const key = 'portfolio.position.' + mp4;
    const lifecycle = new AbortController();
    let position = Number(start ?? panel.dataset.position ?? read(key)) || 0;
    let player, timer, closed = false, fallback = false, retry = false;
    let playing = !paused, pending = true, rate = 1;
    const status = document.createElement('div');
    status.className = 'play-status';
    status.setAttribute('role', 'status');
    status.textContent = '正在加载播放器…';
    panel.append(status);
    panel.hidden = false;
    dialog.querySelector('h2').textContent = panel.dataset.title;
    dialog.showModal();

    function updateLine() {
      for (const line of lines) {
        const url = new URL(line.href);
        url.search = '';
        url.hash = panel.dataset.project;
        url.searchParams.set('film', index);
        url.searchParams.set('t', position.toFixed(2));
        if (!playing) url.searchParams.set('paused', '1');
        line.href = url;
      }
    }
    updateLine();
    function remember() {
      if (!pending && video.readyState && !video.error) position = video.ended ? 0 : video.currentTime;
      panel.dataset.position = position;
      save(key, position);
      updateLine();
    }
    window.addEventListener('pagehide', remember);
    close.onclick = () => {
      lifecycle.abort();
      remember();
      closed = true;
      clearTimeout(timer);
      window.removeEventListener('pagehide', remember);
      dialog.onkeydown = null;
      status.remove();
      if (player) player.dispose();
      else {
        video.pause();
        video.removeAttribute('src');
        video.load();
        video.controls = false;
        video.preload = 'none';
      }
      panel.hidden = true;
      dialog.close();
    };

    const create = await Promise.race([warm(), new Promise(resolve => {
      timer = setTimeout(() => resolve(null), 12000);
    })]);
    clearTimeout(timer);
    if (closed) return;
    const nativeHls = video.canPlayType(hls) && (!create || create.browser.IS_SAFARI || create.browser.IS_IOS);
    const menu = document.createElement('select');
    menu.className = 'film-quality';
    menu.setAttribute('aria-label', '画质');
    for (const [value, label] of [['auto','自动'], ['720','高清 720p'], ['540','均衡 540p'], ['480','流畅 480p']]) {
      menu.add(new Option(label, value));
    }
    menu.value = read(qualityKey);
    if (!menu.value) menu.value = 'auto';
    if (create) {
      player = create(video, {
        restoreEl: true, controls: true, language: 'zh-CN', preload: 'auto',
        playbackRates: [.5, 1, 1.25, 1.5, 2], errorDisplay: false,
        html5: {vhs: {
          enableLowInitialPlaylist: false, bandwidth: initialBandwidth(),
          useBandwidthFromLocalStorage: true, useNetworkInformationApi: false,
          limitRenditionByPlayerDimensions: true, useDevicePixelRatio: true
        }}
      });
      player.el().append(status);
      const bar = player.controlBar.el();
      bar.insertBefore(menu, bar.querySelector('.vjs-fullscreen-control'));
      addPreview(player, video, playlist, Number(step));
    } else {
      video.controls = true;
      video.preload = 'auto';
      fallback = !nativeHls;
    }

    function play() {
      const promise = player ? player.play() : video.play();
      promise?.catch(error => {
        if (!closed && error.name === 'NotAllowedError') {
          playing = false;
          clearTimeout(timer);
          status.textContent = '请点击播放继续';
          updateLine();
        }
      });
    }

    function watchdog() {
      clearTimeout(timer);
      if (playing) timer = setTimeout(recover, 15000);
    }

    function recover() {
      if (closed) return;
      clearTimeout(timer);
      if (fallback) {
        status.textContent = '视频加载失败，请切换线路或重新打开';
        return;
      }
      if (retry) fallback = true;
      retry = true;
      load();
    }

    function load() {
      pending = true;
      menu.disabled = fallback;
      status.textContent = fallback ? '正在加载备用 MP4…' : retry ? '正在重试…' : '正在加载视频…';
      // Both native HLS and VHS can open a media playlist directly. This
      // also replaces already buffered frames when switching while paused.
      const manual = menu.value !== 'auto';
      const src = fallback ? mp4 : manual ? playlist.replace('index', menu.value) : playlist;
      if (player) {
        player.error(null);
        player.src({src, type: fallback ? 'video/mp4' : hls});
      } else video.src = src;
      // Let VHS finish its initial seek before playing a chapter. Otherwise
      // its start-of-stream handling can race the requested position.
      if (playing && (!position || nativeHls || fallback)) play();
      watchdog();
    }

    menu.onchange = () => {
      save(qualityKey, menu.value);
      remember();
      load();
    };

    function displayHeight() {
      if (video.videoHeight) {
        menu.options[0].textContent = (fallback ? 'MP4 ' : '自动 ') + video.videoHeight + 'p';
        if (fallback) menu.value = 'auto';
      }
    }
    const on = (event, handler) => {
      if (player) player.on(event, handler);
      else video.addEventListener(event, handler, {signal: lifecycle.signal});
    };
    on('error', recover);
    function beginVod() {
      // MSE may initially expose only the first buffered second and an
      // infinite duration. Seeking then clamps every chapter to that second.
      if (!pending || !video.readyState || !Number.isFinite(video.duration) || video.duration <= 0) return;
      pending = false;
      if (video.duration > 0 && position >= video.duration) position = 0;
      if (position) {
        if (player) player.currentTime(position);
        else video.currentTime = position;
      }
      if (playing && !nativeHls && !fallback && video.paused) play();
      video.playbackRate = rate;
      displayHeight();
    }
    on('loadedmetadata', beginVod);
    on('durationchange', beginVod);
    on('canplay', beginVod);
    on('resize', displayHeight);
    on('ratechange', () => { if (!pending) rate = video.playbackRate; });
    on('playing', () => {
      playing = true;
      clearTimeout(timer);
      status.textContent = '';
      displayHeight();
      updateLine();
    });
    on('waiting', () => {
      if (!playing) return;
      status.textContent = '正在缓冲…';
      watchdog();
    });
    on('canplay', () => { if (video.paused) status.textContent = ''; });
    on('pause', () => {
      if (pending || video.error) return;
      playing = false;
      clearTimeout(timer);
      status.textContent = '';
      remember();
    });
    on('ended', remember);
    on('timeupdate', () => {
      if (pending || video.seeking || !video.readyState) return;
      position = video.currentTime;
      updateLine();
    });
    dialog.onkeydown = event => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.target.closest('select,input,[role=slider]')) return;
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        if (video.duration) video.currentTime = Math.min(video.duration, Math.max(0, video.currentTime + (event.key === 'ArrowLeft' ? -5 : 5)));
      } else if (event.key === 'k' || (event.key === ' ' && !event.target.closest('button,a'))) {
        video.paused ? play() : video.pause();
      } else if (event.key === 'm') video.muted = !video.muted;
      else if (event.key === 'f' && player) player.isFullscreen() ? player.exitFullscreen() : player.requestFullscreen();
      else return;
      event.preventDefault();
    };
    load();
  }

  for (const button of buttons) {
    button.onclick = () => openFilm(Number(button.dataset.watch), button.dataset.start);
    for (const event of ['pointerenter', 'focus', 'touchstart']) {
      button.addEventListener(event, warm, {once: true, passive: true});
    }
  }
  // A desktop visitor can read the cards while the player downloads.
  // Keep media and metered/touch devices on demand.
  if (matchMedia('(min-width: 960px) and (pointer: fine)').matches &&
      !navigator.connection?.saveData && 'requestIdleCallback' in window) {
    window.addEventListener('load', () => requestIdleCallback(() => {
      if (!document.hidden) warm();
    }, {timeout: 1200}), {once:true});
  }
  const params = new URLSearchParams(location.search);
  const film = params.get('film');
  if (/^[0-3]$/.test(film) && location.hash === '#' + panels[film].dataset.project) {
    const time = Number(params.get('t'));
    openFilm(Number(film), Number.isFinite(time) ? Math.max(0, time) : 0, params.has('paused'));
    history.replaceState(null, '', location.pathname + location.hash);
  }
})();
