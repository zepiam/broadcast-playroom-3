/**
 * BROADCAST PLAYROOM 3.0 - IN-APP OVERLAY COMPOSER CANVAS STUDIO
 * Unified Canvas Studio & Full Widget Customizer with Real-Time Live Preview,
 * Interactive Demos, Context Menu Add, and Duplicate Prevention
 */

(function () {
  'use strict';

  let CANVAS_WIDTH = 1920;
  let CANVAS_HEIGHT = 1080;
  const STORAGE_KEY = 'bp_composer_studio_v3';

  // Application State
  const state = {
    pages: [
      {
        id: 'page-1',
        name: 'ฉากหลักสตรีม',
        widgets: [
          {
            id: 'w-chat-1',
            type: 'chat',
            title: 'กล่องแชทมาตรฐาน',
            chatMode: 'default',
            chatTheme: 'default',
            x: 60,
            y: 400,
            width: 440,
            height: 600,
            z: 1,
            opacity: 1,
            locked: false,
            hidden: false,
            fontSize: 15,
            fontColor: '#ffffff',
            bgColor: '#1e1f22',
            bgOpacity: 0.85,
            boxRadius: 8
          },
          {
            id: 'w-clock-1',
            type: 'clock',
            title: 'นาฬิกาสตรีม',
            clockTheme: 'cyberpunk',
            clockFormat: '24',
            showSeconds: true,
            x: 1560,
            y: 50,
            width: 280,
            height: 80,
            z: 2,
            opacity: 1,
            locked: false,
            hidden: false,
            fontSize: 26,
            fontColor: '#38bdf8'
          },
          {
            id: 'w-text-1',
            type: 'text',
            title: 'แถบข้อความประกาศ',
            text: 'ยินดีต้อนรับทุกคนเข้าสู่ไลฟ์สตรีมสดวันนี้ครับ! กดติดตามและพูดคุยในแชทได้เลย',
            textMode: 'ticker',
            x: 560,
            y: 1000,
            width: 800,
            height: 50,
            z: 3,
            opacity: 1,
            locked: false,
            hidden: false,
            fontSize: 18,
            fontColor: '#ffffff',
            bgColor: '#141923'
          }
        ]
      }
    ],
    activePageId: 'page-1',
    selectedWidgetId: null,
    zoom: 0.45,
    snapGuides: true,
    isDragging: false,
    isResizing: false,
    activeResizeHandle: null,
    dragStartMouseX: 0,
    dragStartMouseY: 0,
    dragStartWidgetX: 0,
    dragStartWidgetY: 0,
    dragStartWidgetW: 0,
    dragStartWidgetH: 0,
    customizerManuallyCollapsed: false,
    chatSubTab: 'standard',
    chatThemePage: 1
  };

  let clockInterval = null;

  // ========================================================
  // COMPOSER LIVE DEMO SIMULATION MANAGER
  // ========================================================
  
  // ── Vertical Ticker Helper for Viewer Widget ──
  const _VT_DIGITS = [];
  for (let loop = 0; loop < 3; loop++) {
    for (let d = 0; d <= 9; d++) {
      _VT_DIGITS.push(d);
    }
  }
  const _VT_TOTAL_ITEMS = _VT_DIGITS.length;
  const _VT_STEP_PCT = 100 / _VT_TOTAL_ITEMS;

  function createVtDigitColumn(initDigit) {
    const col = document.createElement('span');
    col.className = 'vt-col';
    col.dataset.digit = initDigit;
    col.dataset.idx = 10 + initDigit;

    const track = document.createElement('span');
    track.className = 'vt-track';
    for (let i = 0; i < _VT_TOTAL_ITEMS; i++) {
      const item = document.createElement('span');
      item.className = 'vt-num';
      item.textContent = _VT_DIGITS[i];
      track.appendChild(item);
    }

    const initIdx = 10 + initDigit;
    track.style.transform = `translateY(-${(initIdx * _VT_STEP_PCT).toFixed(4)}%)`;
    col.appendChild(track);

    track.addEventListener('transitionend', (e) => {
      if (e.propertyName !== 'transform') return;
      const curIdx = parseInt(col.dataset.idx, 10);
      const normDigit = ((curIdx % 10) + 10) % 10;
      const normIdx = 10 + normDigit;
      col.dataset.idx = normIdx;
      col.dataset.digit = normDigit;
      track.classList.remove('animated');
      track.style.transform = `translateY(-${(normIdx * _VT_STEP_PCT).toFixed(4)}%)`;
      void track.offsetHeight;
    });

    return col;
  }

  function createVtCharSpan(char) {
    const sp = document.createElement('span');
    sp.className = 'vt-char';
    sp.textContent = char;
    return sp;
  }

  function updateNumberTicker(tickerEl, targetNumber) {
    if (!tickerEl) return;
    const targetVal = targetNumber || 0;
    const formatted = targetVal.toLocaleString();
    const targetChars = formatted.split('');
    const prevVal = tickerEl._lastVal != null ? tickerEl._lastVal : null;
    const isIncrease = prevVal == null || targetVal >= prevVal;
    tickerEl._lastVal = targetVal;

    let curCols = Array.from(tickerEl.children);

    while (curCols.length < targetChars.length) {
      const c = targetChars[targetChars.length - curCols.length - 1];
      let newEl;
      if (c >= '0' && c <= '9') {
        newEl = createVtDigitColumn(parseInt(c, 10));
      } else {
        newEl = createVtCharSpan(c);
      }
      tickerEl.insertBefore(newEl, tickerEl.firstChild);
      curCols.unshift(newEl);
    }
    while (curCols.length > targetChars.length) {
      const rem = curCols.shift();
      if (rem) rem.remove();
    }

    targetChars.forEach((c, i) => {
      const el = curCols[i];
      if (c >= '0' && c <= '9') {
        if (!el.classList.contains('vt-col')) {
          const col = createVtDigitColumn(parseInt(c, 10));
          tickerEl.replaceChild(col, el);
          curCols[i] = col;
          return;
        }
        const targetDigit = parseInt(c, 10);
        const curDigit = parseInt(el.dataset.digit || 0, 10);
        let curIdx = parseInt(el.dataset.idx || 10, 10);

        if (curDigit === targetDigit && curIdx >= 10 && curIdx < 20) {
          return;
        }

        let nextIdx;
        if (isIncrease) {
          if (targetDigit >= curDigit) {
            nextIdx = curIdx + (targetDigit - curDigit);
          } else {
            nextIdx = curIdx + (10 + targetDigit - curDigit);
          }
        } else {
          if (targetDigit <= curDigit) {
            nextIdx = curIdx - (curDigit - targetDigit);
          } else {
            nextIdx = curIdx - (10 + curDigit - targetDigit);
          }
        }

        el.dataset.digit = targetDigit;
        el.dataset.idx = nextIdx;

        const track = el.querySelector('.vt-track');
        if (track) {
          track.classList.add('animated');
          track.style.transform = `translateY(-${(nextIdx * _VT_STEP_PCT).toFixed(4)}%)`;
        }
      } else {
        if (!el.classList.contains('vt-char')) {
          const sp = createVtCharSpan(c);
          tickerEl.replaceChild(sp, el);
          curCols[i] = sp;
        } else {
          el.textContent = c;
        }
      }
    });
  }

  const PEOPLE_ICON_SVG = `<svg viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:100%;">
    <path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/>
  </svg>`;
  function peopleIconSpan(iconSize = 20) {
    return `<span style="display:inline-flex;align-items:center;width:${iconSize}px;height:${iconSize}px;flex-shrink:0;">${PEOPLE_ICON_SVG}</span>`;
  }
  const PLATFORM_LOGOS = {"youtube": "data:image/png;base64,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", "twitch": "data:image/png;base64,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", "tiktok": "data:image/png;base64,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", "kick": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAADNElEQVR4nO2bS0hUYRTH//fM3Dv4HPNRaJGPTCfB1B60KrBFtIqKKKIgamVEhG3KkqigtLRCKALbGNQiDNsE1a5V7czIirFmTMUwlAy1prmPuTEjQqXfKDnPe/rBbOZxzzn/7/J95/4PIzmdThOMITCHwBwCcwjMITCHwBwCcwjMITCHwBwCcwjMITCHwBwCc+yRvFhNp4KcrbZZ7490GuitUxd8HUeBhA2PHUgplITfGWrX4W7QYLk7QMmTsP5R+OI/3zPgPrP44hNOAHmJhHVdClJLxcV/6TLwvl4FIuRjERIEewZQ81BBeoU4pdGnBnqPqjADkYtLSABsqUD1Awcyq8XpfH0ewJsjKkw9srEpspf7hwQcQNV9B7I2iVP59jKA1wf9CPijEB9xRJKBtR0KsreI05joCaBnvx+GLzo5EOKEZAMq2xXkbpt9bM4w9S6AV3tU6JPRy4MQByQCKm4qWLpDXPwPj4nu3Sq08eiOLQhxwNUqI3+vuHjfoInuXX6oo9Gf2RBiTNklGcsPiRtQ/0hw5f34ORybgRUhhqxqlLGyTly8Oja98r7+2E3rKFaBiuvtoVc4Pl7Q8L0vtqNKikWQ7FoKrf58FB6XQQqsJ4CSK+7tfyetTELRyfmFslQn+DdFJ+xIK1+YYJYUgBSgok0J9QoxiYc4MXhbhz4x94bn3EhYcTiiXk1iCeC9oqGvUYO3RfxoV3pODjlDlhPA26zBe3W68KE7uvDYs6UDrhbZWgJ4mv5cdVMD3A1irzBvuw3Ldopb5qQSwNOkob9Vn9PoGH1iCH9X3ixDzpKSW4CxZ8acxc/Qd1YTmh1Bk3T1RTm5BdAnwn/uGzAxcEssUMEBG7I3k7X7gE/XtbBPgK4bSsg+s6wAhg/4cF7s9acWSyg5JVtXgBnPf/yF2PMuPGZHRiVZV4Ag7tMaTMGhINmBNW1yyE+0rABTbwMYviveEDOrKKypkvQCBPFc1sOaoSUNctjZYdILoI2b8DSJ7wJbCuC6plhXgCDDHTome8UbYk4tIX/f4jcD6f//BZhDYA6BOQTmEJhDYA6BOQTmEJhDYA6BOQTmEJhDYA7FO4F48wvOIuBp+CZSdAAAAABJRU5ErkJggg==", "facebook": "data:image/png;base64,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", "soop": "data:image/png;base64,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", "obs_icon": "data:image/png;base64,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"};

  PLATFORM_LOGOS.mylive='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAACAAAAAgACAYAAACyp9MwAAEAAElEQVR4nOzdBZhd5bXG8Xfvo+Mad/dgwakApUVaKFKKF/fgUIq3hWLFpYW2QJGgxV1bCsVdQohPJhOZjMvxve+z9wQqtzKBJHvO+f6/PsOE3tuyus/ky8xZ77eWteX1z7gCAABAQXNdV67ryLZtdS6a43520/lOLpW0nXTS+uL/ZfXHF38PAAAAAAAAAOi7vng/94v3dB3vww64KAAAAKxPfhDg7x8AAAAAAAAAgMIRDroAAAAArHs9EdCeMKjrOJaTToXcbPpf/1+4/Q8AAAAAAAAA+eFf38/1L/8zAQAAAMAAPfP9e278ezf/nUzanwYAAAAAAAAAACgYNhMAAAAATAkAeGP/vV85Ocn11kEBAAAAAAAAAAoJEwAAAAAM4M/3d1cHAbwAAAAAAAAAAACg0LgEAAAAAExhubL8KQAAAAAAAAAAgAJEAAAAAMCsOQCSZfV8BgAAAAAAAAAUFIsJAAAAAMZwve4/AQAAAAAAAAAAKFAEAAAAAIxhyfVu/3+ZAWUSAAAAAAAAAAAUEgIAAAAAxrC8CIAs25LskGS5QRcEAAAAAAAAAFiLCAAAAAAYxAsA+EEA2/s2kAkAAAAAAAAAAFBICAAAAAAYxWv60/gHAAAAAAAAgEJEAAAAAMAwruvK+5f8DwAAAAAAAABAoSAAAAAAYBjLcmW5TAIAAAAAAAAAgEJDAAAAAMA4Fpf/AQAAAAAAAKAAEQAAAAAwkTcAAAAAAAAAAABQUAgAAAAAAAAAAAAAAABQAAgAAAAAAAAAAAAAAABQAAgAAAAAAAAAAAAAAABQAAgAAAAAAAAAAAAAAABQAAgAAAAAAAAAAAAAAABQAAgAAAAAAAAAAAAAAABQAAgAAAAAAAAAAAAAAABQAAgAAAAAAAAAAAAAAABQAAgAAAAAGMkNugAAAAAAAAAAwFpGAAAAAMBIBAAAAAAAAAAAoNAQAAAAAAAAAAAAAAAAoAAQAAAAADCSFXQBAAAAAAAAAIC1jAAAAAAAAAAAAAAAAAAFgAAAAACAkdygCwAAAAAAAAAArGUEAAAAAIzECgAAAAAAAAAAKDQEAAAAAEzEAAAAAAAAAAAAKDgEAAAAAAAAAAAAAAAAKAAEAAAAAAAAAAAAAAAAKAAEAAAAAEzECgAAAAAAAAAAKDgEAAAAAExkBV0AAAAAAAAAAGBtIwAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAAAAAAAAAAAAAEABIAAAAABgIjfoAgAAAAAAAAAAaxsBAAAAABNZQRcAAAAAAAAAAFjbCAAAAAAAAAAAAAAAAFAACAAAAAAAAAAAAAAAAFAACAAAAACYiBUAAAAAAAAAAFBwCAAAAAAYyQ26AAAAAAAAAADAWkYAAAAAwEiMAAAAAAAAAACAQkMAAAAAAAAAAAAAAACAAkAAAAAAwEisAAAAAAAAAACAQkMAAAAAAAAAAAAAAACAAkAAAAAAwEhW0AUAAAAAAAAAANYyAgAAAABGIgAAAAAAAAAAAIWGAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAAAAAAAAAAAAAAWAAAAAAICR3KALAAAAAAAAAACsZQQAAAAAjEQAAAAAAAAAAAAKDQEAAAAAAAAAAAAAAAAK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AAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAgOPbl0/nWlxePu775XLv/QAAAAAAAAAAf+AYY4y1+PkCAAAAAAAAAB6QKwAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAgAABAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAACAAAEAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAAAAAECAAAAAAAAAAAIEAAAAAAAAAAAQIAAAAAAAAAAAAACBAAAAAAAAAAAECAAAAAAAAAAAIAAAQAAAAAAAAAABAgAAAAAAAAAACBAAAAAAAAAAAAAAQIAAAAAAAAAAAgQAAAAAAAAAABAgAAAAAAAAAAAAAIEAAAAAAAAAAAQcMw5b4v1HvfeDQAAAAAAAADwW9a8fz3HGPutABj7bv4PAAAAAAAAAA9m7Pu2Zv/H/vR8G/yPYf4PAAAAAAAAAI9mzfvX7P8Yl8PkHwAAAAAAAAAe2Jr9H/75DwAAAAAAAACPbc3+j++vn8/14fL8Yd/Gfu89AQAAAAB/yZzrLtDh+s//3DzPbc7pewAAUDbP7f3r9TzO6+v569fAcB0AAAAAAETMec7L08sYx8vYttv53723xL+yznvXs+/rIHjO830O578AAFvWnPN8u54/AOICzjr4Yf9GAAAAAElFTkSuQmCC';

  function getPlatformLogoSrc(plat) {
    const p = (plat || '').toLowerCase().trim();
    return PLATFORM_LOGOS[p] || `assets/platforms/${p}.png`;
  }

  function getPlatformIconHtml(plat, size = 20, extraStyle = '') {
    const p = (plat || '').toLowerCase().trim();
    const src = getPlatformLogoSrc(p);
    return `<img src="${src}" class="plat-icon plat-icon-${p}" alt="${p}" style="width:${size}px; height:${size}px; object-fit:contain; vertical-align:middle; display:inline-block; flex-shrink:0; pointer-events:none; ${extraStyle}" onerror="this.src='assets/platforms/${p}.png'; this.onerror=function(){this.style.display='none';};">`;
  }

  const MUSIC_LOGOS = {
    spotify: `<svg viewBox="0 0 24 24" fill="#1ED760" style="width:14px;height:14px;vertical-align:middle;display:inline-block;flex-shrink:0;"><path d="M12 0C5.4 0 0 5.4 0 12s5.4 12 12 12 12-5.4 12-12S18.66 0 12 0zm5.521 17.34c-.24.359-.66.48-1.021.24-2.82-1.74-6.36-2.101-10.561-1.141-.418.122-.779-.179-.899-.539-.12-.421.18-.78.54-.9 4.56-1.021 8.52-.6 11.64 1.32.42.18.479.659.301 1.02zm1.44-3.3c-.301.42-.841.6-1.262.3-3.239-1.98-8.159-2.58-11.939-1.38-.479.12-1.02-.12-1.14-.6-.12-.48.12-1.021.6-1.141C9.6 9.9 15 10.561 18.72 12.84c.361.181.54.78.241 1.2zm.12-3.36C15.24 8.4 8.82 8.16 5.16 9.301c-.6.179-1.2-.181-1.38-.721-.18-.601.18-1.2.72-1.381 4.26-1.26 11.28-1.02 15.721 1.621.539.3.719 1.02.419 1.56-.299.421-1.02.599-1.559.3z"/></svg>`,
    ytmusic: `<svg viewBox="0 0 24 24" style="width:14px;height:14px;vertical-align:middle;display:inline-block;flex-shrink:0;"><circle cx="12" cy="12" r="12" fill="#FF0000"/><circle cx="12" cy="12" r="7" fill="none" stroke="#FFFFFF" stroke-width="2"/><polygon points="10,8 16,12 10,16" fill="#FFFFFF"/></svg>`,
    desktop_player: `<svg viewBox="0 0 24 24" fill="#60A5FA" style="width:14px;height:14px;vertical-align:middle;display:inline-block;flex-shrink:0;"><path d="M12 3v10.55c-.59-.34-1.27-.55-2-.55-2.21 0-4 1.79-4 4s1.79 4 4 4 4-1.79 4-4V7h4V3h-6z"/></svg>`
  };

  function updateAllViewerTickers(container, w) {
    if (!container || !w) return;
    if(window.BP3ViewerPreview && !window.BP3ViewerPreview.active(w)){window.BP3ViewerPreview.render(container,w);return;}
    const count = window.BP3ViewerPreview?.count(w) ?? 0;
    const totalTicker = container.querySelector('.viewer-total .viewer-ticker');
    if (totalTicker) {
      updateNumberTicker(totalTicker, count);
    }
    const platWeights = {
      youtube: 0.45,
      twitch: 0.30,
      tiktok: 0.15,
      kick: 0.10,
      facebook: 0.08,
      soop: 0.05
    };
    const activePlats = ['youtube','twitch','tiktok','kick','soop','mylive'];
    let sumWeight = 0;
    activePlats.forEach(p => { sumWeight += (platWeights[p] || 0.1); });
    if (sumWeight <= 0) sumWeight = 1;

    activePlats.forEach(p => {
      const chipTicker = container.querySelector(`.viewer-chip[data-platform="${p}"] .viewer-ticker`);
      if (chipTicker) {
        const platShare = Math.round(count * ((platWeights[p] || 0.1) / sumWeight));
        updateNumberTicker(chipTicker, platShare);
      }
    });
  }


  const ComposerDemoManager = {
    timers: {},
    chatMockPool: [
      { user: 'Krit_Live', text: 'สวัสดีทุกคนในไลฟ์สตรีม ภาพคมชัดมากครับ! 🎮', platform: 'youtube', color: '#ef4444' },
      { user: 'Zack_Twitch', text: 'สตรีมภาพสวย 60fps ลื่นไหลดีมากครับ 🔥', platform: 'twitch', color: '#a855f7' },
      { user: 'น้องมุก_ยิ้มสดใส', text: 'ส่งดาว 100 ดวง เป็นกำลังใจให้สตรีมเมอร์นะคะ ⭐', platform: 'facebook', color: '#3b82f6' },
      { user: 'Boy_Gamer', text: 'วันนี้เล่นเกมเนื้อเรื่องสนุกสุดๆ เลยครับ 🚀', platform: 'kick', color: '#22c55e' },
      { user: 'Aom_Channel', text: 'ยินดีต้อนรับเพื่อนๆ ทุกคนที่แวะเข้ามาพูดคุยกันน้า 💖', platform: 'tiktok', color: '#ec4899' },
      { user: 'Captain_Soop', text: 'ภาพแสงและสีในเกมวันนี้ปรับได้สวยงามมากครับ ✨', platform: 'soop', color: '#06b6d4' }
    ],
    charMockPool: [
      'สวัสดีครับทุกคน! วันนี้ยินดีต้อนรับสู่ไลฟ์สตรีมนะครับ 🎮',
      'ขอบคุณทุกคนที่เข้ามาร่วมพูดคุยและส่งกำลังใจให้กันนะครับ ✨',
      'ขอให้ทุกคนมีความสุขและสนุกกับการรับชมสตรีมวันนี้น้า 💖',
      'อย่าลืมกดแชร์และคอมเมนต์พูดคุยกันได้ตลอดเลยนะครับ! 🚀'
    ],
    danmakuPool: [
      '🚀 สตรีมเมอร์สู้ๆ นะครับ!',
      '🎮 ภาพคมชัด 60fps ลื่นมาก',
      '💖 สวัสดีรอบห้องสตรีมจ้า',
      '🔥 คอมเมนต์ด่วน ดันมากุวิ่งบนจอสด',
      '⭐ ยินดีต้อนรับเพื่อนๆ ทุกคนครับ',
      '🎉 สตรีมสนุกมากครับวันนี้'
    ],

    // Default Chat Simulation with full scoped theme & box style support
    sendChatMsg(w, customText = null) {
      const feed = document.getElementById(`widget-chat-feed-${w.id}`);
      if (!feed) return;
      const msg = customText ? { user: 'สตรีมเมอร์', text: customText, platform: 'youtube', color: '#38bdf8' } : this.chatMockPool[Math.floor(Math.random() * this.chatMockPool.length)];
      
      const theme = w.chatTheme || 'default';
      const isTheme = w.chatMode === 'theme';
      const fFam = w.fontFamily || 'Kanit';
      const fSz = w.fontSize || 15;
      const fClr = w.fontColor || '#ffffff';
      const fWeight = w.fontWeight || '600';
      const uClr = w.usernameColor || '#38bdf8';
      const hex = w.bgColor || '#1e1f22';
      const r = parseInt(hex.slice(1, 3), 16) || 30;
      const g = parseInt(hex.slice(3, 5), 16) || 31;
      const b = parseInt(hex.slice(5, 7), 16) || 34;
      const bgOp = w.bgOpacity ?? 0.85;
      const radius = w.boxRadius ?? 8;
      const pad = w.boxPadding ?? 6;
      const boxEnabled = w.boxEnabled !== false;

      let boxStyle = '';
      if (isTheme) {
        boxStyle = 'background:transparent;';
      } else if (boxEnabled) {
        boxStyle = `background:rgba(${r}, ${g}, ${b}, ${bgOp}); border-radius:${radius}px; padding:${pad}px 12px;`;
        if (w.boxWidth === 'full') boxStyle += ' width:100%;';
        if (w.boxBorder) boxStyle += ` border:${w.boxBorderWidth || 2}px solid ${w.boxBorderColor || 'rgba(255,255,255,0.2)'};`;
        if (w.boxGlow) boxStyle += ` box-shadow:0 0 12px ${w.boxGlowColor || '#a855f7'};`;
        else if (w.boxShadow) boxStyle += ' box-shadow:0 4px 12px rgba(0,0,0,0.3);';
      } else {
        boxStyle = 'background:transparent; padding:2px 0;';
      }

      const strokeCss = w.textStroke ? `-webkit-text-stroke:${w.textStrokeWidth || 1.5}px ${w.strokeColor || '#000000'}; paint-order:stroke fill;` : '';
      const shadowCss = w.textShadow ? `text-shadow:0 1px ${w.textShadowBlur ?? 3}px ${w.textShadowColor || '#000000'};` : '';
      const alignCss = w.align === 'center' ? 'center' : (w.align === 'right' ? 'flex-end' : 'flex-start');

      const item = document.createElement('div');
      item.className = `cwc-msg-item msg chat-line theme-${theme}`;
      item.style.cssText = `align-self:${alignCss}; ${boxStyle} animation:cwc-item-pop 0.25s ease-out; margin-bottom:4px;`;
      item.innerHTML = `
        <div class="msg-bg"></div>
        ${getPlatformIconHtml(msg.platform, 16, 'margin-right:6px;')}
        <span class="author" style="color:${uClr}; font-weight:700; margin-right:6px;">${msg.user}:</span>
        <span class="text" style="font-family:'${fFam}',sans-serif; font-size:${fSz}px; font-weight:${fWeight}; color:${fClr}; ${strokeCss} ${shadowCss}">${msg.text}</span>
      `;
      feed.appendChild(item);
      feed.scrollTop = feed.scrollHeight;

      while (feed.children.length > 12) {
        feed.removeChild(feed.children[0]);
      }
    },

    toggleChatLoop(w, btn) {
      if (this.timers[w.id]) {
        clearInterval(this.timers[w.id]);
        delete this.timers[w.id];
        if (btn) {
          btn.innerHTML = '▶ เล่นจำลองแชทสด';
          btn.classList.remove('active');
        }
      } else {
        this.sendChatMsg(w);
        this.timers[w.id] = setInterval(() => this.sendChatMsg(w), 1600);
        if (btn) {
          btn.innerHTML = '⏹ หยุดจำลองแชท';
          btn.classList.add('active');
        }
      }
    },

    // Danmaku Simulation
    sendDanmakuMsg(w, customText = null) {
      const feed = document.getElementById(`widget-danmaku-feed-${w.id}`);
      if (!feed) return;
      const txt = customText || this.danmakuPool[Math.floor(Math.random() * this.danmakuPool.length)];
      const bullet = document.createElement('div');
      bullet.className = 'danmaku-bullet-item';

      const zone = w.slider_zone || 'middle';
      let minY = 0.05, maxY = 0.90;
      if (zone === 'top' || zone === 'top50') { minY = 0.05; maxY = 0.45; }
      else if (zone === 'middle') { minY = 0.25; maxY = 0.70; }
      else if (zone === 'bottom' || zone === 'bottom50') { minY = 0.55; maxY = 0.92; }

      const topPct = (minY + Math.random() * (maxY - minY)) * 100;
      const fsz = w.fontSize || 24;
      const clr = w.fontColor || '#ffffff';
      const stroke = w.textStroke === true ? `-webkit-text-stroke:${w.textStrokeWidth || 1.5}px ${w.strokeColor || '#000000'}; paint-order:stroke fill;` : '';
      const shadow = w.textShadow !== false ? `filter:drop-shadow(0 2px 4px ${w.textShadowColor || 'rgba(0,0,0,0.6)'});` : '';
      const dur = w.speed || 6;

      bullet.style.cssText = `top:${topPct}%; left:0; font-size:${fsz}px; color:${clr}; opacity:${w.opacity ?? 1}; ${stroke} ${shadow} animation:danmakuBulletRun ${dur}s linear forwards;`;
      bullet.textContent = txt;
      feed.appendChild(bullet);

      setTimeout(() => bullet.remove(), dur * 1000 + 500);
    },

    toggleDanmakuLoop(w, btn) {
      if (this.timers[w.id]) {
        clearInterval(this.timers[w.id]);
        delete this.timers[w.id];
        if (btn) {
          btn.innerHTML = '▶ เล่นกระสุนดันมากุสด';
          btn.classList.remove('active');
        }
      } else {
        this.sendDanmakuMsg(w);
        this.timers[w.id] = setInterval(() => this.sendDanmakuMsg(w), 1200);
        if (btn) {
          btn.innerHTML = '⏹ หยุดกระสุนดันมากุ';
          btn.classList.add('active');
        }
      }
    },

    // Balloon Simulation
    sendBalloonMsg(w) {
      const feed = document.getElementById(`widget-balloon-feed-${w.id}`);
      if (!feed) return;
      const msg = this.chatMockPool[Math.floor(Math.random() * this.chatMockPool.length)];
      const bubble = document.createElement('div');
      const bg = w.balloonBg || '#ffffff';
      const clr = w.balloonTextColor || '#0f172a';
      const radius = w.balloonRadius ?? 14;
      const fsz = w.fontSize || 15;
      const op = w.balloonOpacity ?? 0.95;

      bubble.style.cssText = `background:${bg}; color:${clr}; padding:10px 16px; border-radius:${radius}px; font-weight:600; font-size:${fsz}px; box-shadow:0 6px 18px rgba(0,0,0,0.35); position:relative; margin-bottom:12px; max-width:90%; opacity:${op}; animation:cwc-item-pop 0.25s ease-out;`;
      bubble.innerHTML = `
        <div style="font-weight:700; font-size:12px; color:${msg.color}; margin-bottom:3px;">${msg.user}:</div>
        <div>${msg.text}</div>
        <svg style="position:absolute; bottom:-11px; left:22px; width:18px; height:12px; fill:${bg};" viewBox="0 0 18 12">
          <path d="M0 0 L18 0 L6 12 Z"/>
        </svg>
      `;
      feed.appendChild(bubble);
      feed.scrollTop = feed.scrollHeight;
      while (feed.children.length > 8) {
        feed.removeChild(feed.children[0]);
      }
    },

    // Character Speech Simulation
    triggerCharacterTalk(w) {
      const textEl = document.getElementById(`widget-char-text-${w.id}`);
      const avatarEl = document.getElementById(`widget-char-avatar-${w.id}`);
      if (!textEl) return;
      const txt = this.charMockPool[Math.floor(Math.random() * this.charMockPool.length)];
      textEl.textContent = txt;
      if (avatarEl) {
        avatarEl.style.transform = 'scale(1.08) translateY(-4px)';
        setTimeout(() => avatarEl.style.transform = 'none', 300);
      }
    },

    // Goal Simulation
    triggerGoalPlus(w) {
      w.goalCurrent = (w.goalCurrent || 0) + 50;
      renderCanvasWidgets();
      saveState();
      renderWidgetCustomizerPanel(w.id);
      if (window.showToast) window.showToast(`🎉 เป้าหมายยอดเพิ่มขึ้นเป็น ${w.goalCurrent} แล้ว`);
    },

    triggerGoalReset(w) {
      w.goalCurrent = 0;
      renderCanvasWidgets();
      saveState();
      renderWidgetCustomizerPanel(w.id);
    },

    // Viewer Simulation with Smooth Column Rolling Ticker
    triggerViewerRandom(w) {
      window.BP3ViewerPreview?.begin(w);
      const target = Math.floor(800 + Math.random() * 3200);
      window.BP3ViewerPreview?.set(w,target);
      const el = document.getElementById(`widget-${w.id}`);
      if (el) {
        updateAllViewerTickers(el, w);
      }
      renderLayersList();
    },

    triggerViewerAdd(w, delta = 50) {
      window.BP3ViewerPreview?.begin(w);
      const current = window.BP3ViewerPreview?.count(w) ?? 0;
      const target = current + delta;
      window.BP3ViewerPreview?.set(w,target);
      const el = document.getElementById(`widget-${w.id}`);
      if (el) {
        updateAllViewerTickers(el, w);
      }
      renderLayersList();
    },

    triggerViewerSub(w, delta = 30) {
      window.BP3ViewerPreview?.begin(w);
      const current = window.BP3ViewerPreview?.count(w) ?? 0;
      const target = Math.max(0, current - delta);
      window.BP3ViewerPreview?.set(w,target);
      const el = document.getElementById(`widget-${w.id}`);
      if (el) {
        updateAllViewerTickers(el, w);
      }
      renderLayersList();
    },

    // Temporary preview events do not change live poll or participant state.
    triggerAskVote(w) {
      if (window._liveAskState?.active) { window.alert('กำลังมีโพลจริงอยู่ กรุณาปิดโพลก่อนทดสอบ'); return; }
      clearTimeout(this.askDemoTimer);
      window.BP3_BUS?.emit('ASK_UPDATE',{demo:true,active:true,phase:'voting',question:'[DEMO] ตัวอย่างโพล',choices:[{label:'A',text:'ตัวเลือกที่ 1',votes:3,pct:60},{label:'B',text:'ตัวเลือกที่ 2',votes:2,pct:40}],totalVotes:5,remainingSec:10});
      this.askDemoTimer=setTimeout(()=>{if(!window._liveAskState?.active)window.BP3_BUS?.emit('ASK_UPDATE',{demo:true,active:false,phase:'idle'});},10000);
    },
    triggerGiveawayDraw(w) {
      if (window._liveGwState?.active) { window.alert('กำลังมีกิจกรรมจริงอยู่ กรุณาปิดกิจกรรมก่อนทดสอบ'); return; }
      clearTimeout(this.giveawayDemoTimer);
      window.BP3_BUS?.emit('GIVEAWAY_UPDATE',{demo:true,active:true,phase:'winner',winner:'[DEMO] ตัวอย่างผู้ชม',candidates:['[DEMO] ตัวอย่างผู้ชม','[DEMO] ผู้ชม 2'],style:'gachapon',drawId:'demo-'+Date.now(),holdDuration:5});
      this.giveawayDemoTimer=setTimeout(()=>{if(!window._liveGwState?.active)window.BP3_BUS?.emit('GIVEAWAY_UPDATE',{demo:true,active:false});},12000);
    },

    // Emote Party Simulation
    triggerEmoteParty(w) {
      const container = document.getElementById(`widget-emote-party-${w.id}`) || document.getElementById(`widget-${w.id}`);
      if (!container) return;
      const emotes = ['🔥', '🎉', '💖', '⭐', '🚀', '👑', '🎮', '✨', '👏', '🥳', '😎', '💯'];
      const maxEmotes = w.epMaxEmotes || 15;
      const anim = w.epAnimation || 'float';
      const dur = w.epDuration || 4;
      const size = w.epEmoteSize || 48;

      for (let i = 0; i < maxEmotes; i++) {
        setTimeout(() => {
          const em = document.createElement('div');
          const emo = emotes[Math.floor(Math.random() * emotes.length)];
          const left = Math.random() * 85 + 5;
          em.style.cssText = `position: absolute; left: ${left}%; bottom: 0; font-size: ${size}px; pointer-events: none; user-select: none; animation: emoteFloatUp ${dur}s ease-out forwards; z-index: 100;`;
          em.textContent = emo;
          container.appendChild(em);
          setTimeout(() => em.remove(), dur * 1000 + 200);
        }, i * 120);
      }
    },

    // Refresh the actual Windows media session instead of fabricating a song.
    triggerNowPlayingNext(w) {
      window.BP3Live?.refreshNowPlaying?.();
    }

  };

  Object.assign(ComposerDemoManager,{
    sendChatMsg(w,text=null){window.sendSingleSimulatedChat?.(text);},
    sendDanmakuMsg(w,text=null){window.sendSingleSimulatedChat?.(text);},
    sendBalloonMsg(w){window.sendSingleSimulatedChat?.();},
    triggerCharacterTalk(w){window.sendSingleSimulatedChat?.();},
    toggleChatLoop(w,btn){window.toggleSimulateLiveChats?.();if(btn)btn.textContent=window.BP3IsSimulatingChats?.()?'⏹ หยุดแชทต่อเนื่อง':'▶ เล่นแชทต่อเนื่อง';},
    toggleDanmakuLoop(w,btn){this.toggleChatLoop(w,btn);}
  });

  // ═══ V2/V3 Universal Schema Migration & Dual-Key Normalizer ═══
  // Helper to identify widgets that are forced to cover the full canvas (1920x1080)
  function isFullscreenWidget(w) {
    if (!w) return false;
    return !!(
      w.isDanmaku ||
      w.chatMode === 'danmaku' ||
      w.isFullScreen ||
      w.is_fullscreen ||
      w.type === 'ask' ||
      w.type === 'giveaway' ||
      w.type === 'replie' ||
      w.type === 'emote_party' ||
      w.type === 'randomizer'
    );
  }

  function normalizeWidget(w) {
    if (!w || typeof w !== 'object') return w;
    if (w.type === 'chat' && Object.prototype.hasOwnProperty.call(w, 'appearance_mode')) {
      w.chatMode ??= ({slider:'danmaku',theme2:'theme'})[w.appearance_mode] || w.appearance_mode;
      w.chatTheme ??= w.theme || 'default';
      w.appearance_mode = w.chatMode === 'danmaku' ? 'slider' : w.chatMode;
      w.theme = w.chatTheme;
    }
    if(w.type==='character'){w.type='replie';w.title='Replie';}
    // Standalone character is the legacy full-canvas Replie layer.
    w.opacity = Number(w.opacity ?? w.alpha ?? 1);
    w.hidden = w.hidden ?? (w.enabled === false);

    // Geometry
    if (isFullscreenWidget(w)) {
      w.x = 0;
      w.y = 0;
      w.width = CANVAS_WIDTH;
      w.w = CANVAS_WIDTH;
      w.height = CANVAS_HEIGHT;
      w.h = CANVAS_HEIGHT;
      w.noDrag = true;
      w.noResize = true;
      w.isFullScreen = true;
    } else {
      w.x = parseInt(w.x ?? 0, 10);
      w.y = parseInt(w.y ?? 0, 10);
      const widthVal = w.width ?? w.w ?? 300;
      const heightVal = w.height ?? w.h ?? 180;
      w.width = parseInt(widthVal, 10);
      w.w = w.width;
      w.height = parseInt(heightVal, 10);
      w.h = w.height;
    }

    // Typography & Styling (Dual-Key for V2/V3 compatibility)
    w.fontSize = parseInt(w.fontSize ?? w.font_size ?? 16, 10);
    w.font_size = w.fontSize;
    w.fontColor = w.fontColor || w.font_color || '#ffffff';
    w.font_color = w.fontColor;
    w.fontWeight = w.fontWeight || w.font_weight || '600';
    w.font_weight = w.fontWeight;
    w.fontFamily = w.fontFamily || w.font_family || 'Kanit';
    w.font_family = w.fontFamily;

    // Stroke & Shadow
    w.textStroke = w.textStroke ?? w.text_stroke ?? false;
    w.text_stroke = w.textStroke;
    w.textStrokeWidth = parseInt(w.textStrokeWidth ?? w.text_stroke_width ?? 2, 10);
    w.text_stroke_width = w.textStrokeWidth;
    w.textStrokeColor = w.textStrokeColor || w.text_stroke_color || w.strokeColor || '#000000';
    w.text_stroke_color = w.textStrokeColor;
    w.strokeColor = w.textStrokeColor;
    w.textShadow = w.textShadow ?? w.text_shadow ?? true;
    w.text_shadow = w.textShadow;
    w.textShadowBlur = parseInt(w.textShadowBlur ?? w.text_shadow_blur ?? 3, 10);
    w.text_shadow_blur = w.textShadowBlur;
    w.textShadowColor = w.textShadowColor || w.text_shadow_color || '#000000';
    w.text_shadow_color = w.textShadowColor;

    // Background
    w.bgColor = w.bgColor || w.bg_color || '#1e1f22';
    w.bg_color = w.bgColor;
    w.bgOpacity = parseFloat(w.bgOpacity ?? w.bg_opacity ?? 0.85);
    w.bg_opacity = w.bgOpacity;
    w.boxRadius = parseInt(w.boxRadius ?? w.box_radius ?? 8, 10);
    w.box_radius = w.boxRadius;

    if(w.type==='viewer')w.showIcon=w.showIcon ?? w.viewer_show_icon ?? true;
    // Viewer Widget
    w.viewerTheme = w.viewerTheme || w.viewer_theme || 'default';
    w.viewer_theme = w.viewerTheme;
    w.viewerMode = w.viewerMode || w.viewer_mode || 'both';
    w.viewer_mode = w.viewerMode;
    w.viewerDirection = w.viewerDirection || w.viewer_direction || 'horizontal';
    w.viewer_direction = w.viewerDirection;
    w.viewerAlign = w.viewerAlign || w.viewer_align || 'left';
    w.viewer_align = w.viewerAlign;
    w.iconSize = parseInt(w.iconSize ?? w.viewer_icon_size ?? 20, 10);
    w.viewer_icon_size = w.iconSize;
    w.viewerPlatforms = w.viewerPlatforms || w.viewer_platforms || ['youtube', 'twitch', 'tiktok', 'kick'];
    w.viewer_platforms = w.viewerPlatforms;

    // Chat Widget
    w.chatTheme = w.chatTheme || w.chat_theme || 'default';
    w.chat_theme = w.chatTheme;
    w.chatMode = w.chatMode || w.chat_mode || 'default';
    w.chat_mode = w.chatMode;

    // Chat Animation & Auto-Hide
    w.animation = w.animation || w.anim_in || w.animIn || 'slide';
    w.anim_in = w.animation;
    w.animIn = w.animation;
    w.exitAnimation = w.exitAnimation || w.exit_animation || w.anim_out || w.animOut || 'auto';
    w.exit_animation = w.exitAnimation;
    w.anim_out = w.exitAnimation;
    w.animOut = w.exitAnimation;
    w.autoHide = w.autoHide ?? w.auto_hide ?? false;
    w.auto_hide = w.autoHide;
    w.hideAfter = parseFloat(w.hideAfter ?? w.hide_after ?? 8);
    w.hide_after = w.hideAfter;

    // Chat Container Background Box (Default false: completely transparent, only message boxes visible)
    w.containerBgEnabled = w.containerBgEnabled ?? w.container_bg_enabled ?? false;
    w.container_bg_enabled = w.containerBgEnabled;
    w.containerBgColor = w.containerBgColor || w.container_bg_color || '#0a0e1a';
    w.container_bg_color = w.containerBgColor;
    w.containerBgOpacity = parseFloat(w.containerBgOpacity ?? w.container_bg_opacity ?? 0.75);
    w.container_bg_opacity = w.containerBgOpacity;
    w.containerRadius = parseInt(w.containerRadius ?? w.container_radius ?? 8, 10);
    w.container_radius = w.containerRadius;
    w.containerBorder = w.containerBorder ?? w.container_border ?? false;
    w.container_border = w.containerBorder;
    w.containerBorderWidth = parseInt(w.containerBorderWidth ?? w.container_border_width ?? 1, 10);
    w.container_border_width = w.containerBorderWidth;
    w.containerBorderColor = w.containerBorderColor || w.container_border_color || '#38bdf8';
    w.container_border_color = w.containerBorderColor;

    // Now Playing Widget
    w.npTheme = w.npTheme || w.np_theme || 'custom';
    w.np_theme = w.npTheme;
    w.npStyle = w.npStyle || w.np_style || 'flat';
    w.np_style = w.npStyle;
    w.npSource = w.npSource || w.np_source || 'auto';
    w.np_source = w.npSource;
    w.npSyncMode = w.npSyncMode || w.np_sync_mode || 'browser';w.np_sync_mode=w.npSyncMode;
    w.npShowArt = w.npShowArt ?? w.np_show_art ?? true;
    w.np_show_art = w.npShowArt;
    w.npShowProgress = w.npShowProgress ?? w.np_show_progress ?? true;
    w.np_show_progress = w.npShowProgress;
    w.npScrollTitle = w.npScrollTitle ?? w.np_scroll_title ?? true;
    w.np_scroll_title = w.npScrollTitle;
    w.npBgColor = w.npBgColor || w.np_bg_color || '#1a1a2e';
    w.np_bg_color = w.npBgColor;
    w.npBgOpacity = parseFloat(w.npBgOpacity ?? w.np_bg_opacity ?? 0.85);
    w.np_bg_opacity = w.npBgOpacity;
    w.npRadius = parseInt(w.npRadius ?? w.np_radius ?? 8, 10);
    w.np_radius = w.npRadius;
    w.npArtRadius = parseInt(w.npArtRadius ?? w.np_art_radius ?? 6, 10);
    w.np_art_radius = w.npArtRadius;
    w.npArtSize = parseInt(w.npArtSize ?? w.np_art_size ?? 48, 10);
    w.np_art_size = w.npArtSize;
    w.npAccentColor = w.npAccentColor || w.np_accent_color || '#1db954';
    w.np_accent_color = w.npAccentColor;
    w.npTextColor = w.npTextColor || w.np_text_color || '#ffffff';
    w.np_text_color = w.npTextColor;
    w.npFontSize = parseInt(w.npFontSize ?? w.np_font_size ?? 14, 10);
    w.np_font_size = w.npFontSize;
    w.npArtistFontSize = parseInt(w.npArtistFontSize ?? w.np_artist_font_size ?? 12, 10);
    w.np_artist_font_size = w.npArtistFontSize;
    w.npTimeFontSize = parseInt(w.npTimeFontSize ?? w.np_time_font_size ?? 10, 10);
    w.np_time_font_size = w.npTimeFontSize;

    // Webcam Widget
    w.webcamRatio = w.webcamRatio || w.webcam_ratio || '16:9';
    w.webcam_ratio = w.webcamRatio;
    w.webcamTheme = w.webcamTheme || w.webcam_theme || 'simple-white';
    w.webcam_theme = w.webcamTheme;
    w.borderWidth = parseInt(w.borderWidth ?? w.webcam_border_width ?? 4, 10);
    w.webcam_border_width = w.borderWidth;
    w.borderColor = w.borderColor || w.webcam_border_color || '#6366f1';
    w.webcam_border_color = w.borderColor;

    // Clock Widget
    w.clockMode = w.clockMode || w.clock_mode || (w.clock_style && w.clock_style !== 'none' ? 'style' : 'theme');
    w.clock_mode = w.clockMode;
    w.clockTheme = w.clockTheme || w.clock_theme || 'default';
    w.clock_theme = w.clockTheme;
    w.clockStyle = w.clockStyle || w.clock_style || 'none';
    w.clock_style = w.clockStyle;
    w.clockFormat = w.clockFormat || w.clock_format || 'HH:MM';
    w.clock_format = w.clockFormat;
    w.showDate = w.showDate ?? w.show_date ?? false;
    w.show_date = w.showDate;
    w.dateLang = w.dateLang || w.date_lang || 'th';
    w.date_lang = w.dateLang;
    w.dateFormat = w.dateFormat || w.date_format || 'short';
    w.date_format = w.dateFormat;
    w.dateFontSize = parseInt(w.dateFontSize ?? w.date_font_size ?? 14, 10);
    w.date_font_size = w.dateFontSize;
    w.dateColor = w.dateColor || w.date_color || '#cccccc';
    w.date_color = w.dateColor;
    w.timeColor = w.timeColor || w.time_color || '#ffffff';
    w.time_color = w.timeColor;
    w.themeOpacity = parseFloat(w.themeOpacity ?? w.theme_opacity ?? 1.0);
    w.theme_opacity = w.themeOpacity;
    w.styleOpacity = parseFloat(w.styleOpacity ?? w.style_opacity ?? 1.0);
    w.style_opacity = w.styleOpacity;

    // Media & Browser Source
    w.imageUrl = w.imageUrl || w.image_url || '';
    w.image_url = w.imageUrl;
    w.videoUrl = w.videoUrl || w.video_url || '';
    w.video_url = w.videoUrl;
    w.fitMode = w.fitMode || w.fit_mode || 'cover';
    w.fit_mode = w.fitMode;
    w.url = w.url || '';

    return w;
  }

  // Built-in overlay tools (ask/replie/randomizer) no longer live as widgets: strip any legacy ones
  const BUILTIN_TOOL_TYPES = ['ask', 'replie', 'randomizer'];
  function stripBuiltinToolWidgets(pages, store) {
    let removed = 0;
    (pages || []).forEach(p => {
      if (!p || !Array.isArray(p.widgets)) return;
      const keep = [];
      p.widgets.forEach(w => {
        if (w && BUILTIN_TOOL_TYPES.includes(w.type)) {
          removed++;
          if (w.type === 'ask' && store && !store.ask) store.ask = JSON.parse(JSON.stringify(w));
        } else keep.push(w);
      });
      p.widgets = keep;
    });
    return removed;
  }

  // Load saved state from localStorage (with full V2 fallback & migration)
  function loadSavedState() {
    try {
      let saved = localStorage.getItem(STORAGE_KEY);
      if (!saved) {
        saved = localStorage.getItem('composer_pages') || localStorage.getItem('composer_layout');
      }
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          if (parsed[0].widgets) {
            state.pages = parsed.map(p => {
              p.widgets = (p.widgets || []).map(normalizeWidget);
              return p;
            });
            state.activePageId = state.pages[0].id;
          } else {
            state.pages = [{
              id: 'page-1',
              name: 'หน้า 1',
              widgets: parsed.map(normalizeWidget)
            }];
            state.activePageId = 'page-1';
          }
        }
      }
    } catch (e) {
      console.warn('Failed to load composer state:', e);
    }
  }

  // Save current layout to localStorage & sync to OBS Server
  let layoutWrites=Promise.resolve();
  function enqueueLayoutSave(payload){
    const body=JSON.stringify(payload);
    const keepalive=new TextEncoder().encode(body).length<60000;
    const request=layoutWrites.catch(()=>{}).then(()=>fetch('/api/composer/layout',{method:'POST',headers:{'Content-Type':'application/json'},body,keepalive}));
    layoutWrites=request;return request;
  }
  async function saveState(silent) {
    try {
      const payload = {
        pages: state.pages,
        activePageId: state.activePageId,
        canvasWidth: CANVAS_WIDTH,
        canvasHeight: CANVAS_HEIGHT,
        legacyPlayroomTriggers: state.legacyPlayroomTriggers || [],
        legacyTools: state.legacyTools || {}, legacyChat: state.legacyChat || {},
        builtinTools: state.builtinTools || {},
        widgetMemory: state.widgetMemory || {},
        updatedAt: Date.now()
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.pages));
      localStorage.setItem(STORAGE_KEY + '_full', JSON.stringify(payload));

      // Push to backend server API for OBS Studio Browser Source
      const savedResponse = await enqueueLayoutSave(payload);
      const savedResult = await savedResponse.json();
      if (!savedResponse.ok || savedResult.saved !== true) throw new Error('Layout save failed');

      window.BP3_BUS?.emit('CANVAS_LAYOUT_SAVED',payload);
      // Broadcast to any open windows
      try {
        if ('BroadcastChannel' in window) {
          const bus = new BroadcastChannel('bp3_system_channel');
          bus.postMessage({ event: 'CANVAS_LAYOUT_SAVED', payload });
        }
      } catch (e) {}

      if (!silent && window.showToast) {
        window.showToast('บันทึกเลย์เอาต์หน้าจอและส่งไปยัง OBS เรียบร้อยแล้ว');
      }
      return true;
    } catch (e) {
      if(window.showToast) window.showToast('บันทึกลงเซิร์ฟเวอร์ไม่สำเร็จ กรุณาตรวจว่าโปรแกรมยังเปิดอยู่');
      console.error('Failed to save composer state:', e);
      return false;
    }
  }

  // Save button: visible "saving → saved" feedback on the button itself plus the toast.
  let saveBtnTimer = 0;
  // Composer's own small notice at the bottom of the window (the app-wide toast is switched off). It slides in once,
  // stays about 2.4 s, then fades out and is removed: nothing keeps moving.
  function compToast(msg, sub = '', kind = 'ok') {
    document.querySelectorAll('.comp-toast').forEach(t => t.remove());
    const t = document.createElement('div');
    t.className = `comp-toast comp-toast-${kind}`;
    t.setAttribute('role', 'status');
    t.innerHTML = `<div class="comp-toast-main"></div>${sub ? '<div class="comp-toast-sub" data-i18n-skip></div>' : ''}`;
    t.querySelector('.comp-toast-main').textContent = msg;
    if (sub) t.querySelector('.comp-toast-sub').textContent = sub;
    document.body.appendChild(t);
    setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 300); }, 2400);
  }
  // a button that was pressed gives one short bounce and shows its result for a moment
  function compBtnDone(btn, html, ms = 1600) {
    if (!btn) return;
    if (!btn.dataset.origHtml) btn.dataset.origHtml = btn.innerHTML;
    btn.classList.remove('comp-btn-pop'); void btn.offsetWidth; btn.classList.add('comp-btn-pop');
    if (html) { btn.innerHTML = html; clearTimeout(btn._doneT); btn._doneT = setTimeout(() => { btn.innerHTML = btn.dataset.origHtml; }, ms); }
  }
  async function saveFromButton() {
    const btn = document.getElementById('btnCompSave');
    if (!btn) return saveState(false);
    if (btn.dataset.saving === '1') return;
    if (!btn.dataset.origHtml) btn.dataset.origHtml = btn.innerHTML;
    clearTimeout(saveBtnTimer);
    btn.dataset.saving = '1';
    btn.disabled = true;
    btn.innerHTML = '⏳ กำลังบันทึก...';
    const ok = await saveState(false);
    btn.dataset.saving = '';
    btn.disabled = false;
    btn.innerHTML = ok ? '✅ บันทึกแล้ว' : '⚠️ บันทึกไม่สำเร็จ';
    btn.classList.remove('comp-btn-pop'); void btn.offsetWidth; btn.classList.add('comp-btn-pop');
    saveBtnTimer = setTimeout(() => { btn.innerHTML = btn.dataset.origHtml; }, ok ? 2000 : 3000);
    return ok;
  }

  // Get active page
  function getActivePage() {
    let p = state.pages.find(p => p.id === state.activePageId);
    if (!p && state.pages.length > 0) {
      p = state.pages[0];
      state.activePageId = p.id;
    }
    return p;
  }

  // Get selected widget
  function getSelectedWidget() {
    const page = getActivePage();
    if (!page) return null;
    return page.widgets.find(w => w.id === state.selectedWidgetId) || null;
  }

  // Initialize Composer Studio
  let composerInitialized = false;
  async function initComposerStudio() {
    if(composerInitialized || !document.getElementById('composerCanvasStage'))return;
    composerInitialized=true;
    loadSavedState();
    try {
      const response=await fetch('/api/composer/layout', {cache:'no-store'});
      if(response.ok){
        const layout=await response.json();
        CANVAS_WIDTH=layout.canvasWidth || 1920;CANVAS_HEIGHT=layout.canvasHeight || 1080;
        state.pages=layout.pages.map(page=>({...page,widgets:page.widgets.map(normalizeWidget)}));
        state.activePageId=layout.activePageId || state.pages[0].id;
        state.legacyPlayroomTriggers=layout.legacyPlayroomTriggers || [];
        state.legacyTools=layout.legacyTools || {}; state.legacyChat=layout.legacyChat || {}; state.builtinTools=layout.builtinTools || {}; state.widgetMemory=layout.widgetMemory || state.widgetMemory || {};
        if(window.applyLegacyToolData)window.applyLegacyToolData(layout);
      }
    }catch(_){}

    // Auto-remove legacy ask/replie/randomizer widgets (keep ASK look in builtinTools.ask)
    try{
      state.builtinTools = state.builtinTools || {};
      const removedLegacy = stripBuiltinToolWidgets(state.pages, state.builtinTools);
      if(removedLegacy>0){
        state.selectedWidgetId = null;
        saveState(true);
      }
    }catch(e){console.warn('builtin cleanup failed',e);}

    renderPageTabs();
    setupCanvasEvents();
    setupToolbarEvents();
    renderCanvasWidgets();
    renderLayersList();
    updateTransformInspector();

    // Auto-fit zoom when window is opened
    window.addEventListener('resize', autoFitCanvas);
    // Popout windows (?popout=composer) never got an initial fit: the label showed the default 45% while the
    // canvas rendered at 100%. Fit as soon as the viewport has a real size, and again when it changes size.
    try{
      const vpEl = document.getElementById('composerViewport');
      if (vpEl && window.ResizeObserver) {
        let fitRaf = 0, lastW = 0, lastH = 0;
        new ResizeObserver(() => {
          const w = vpEl.clientWidth, h = vpEl.clientHeight;
          if (w === lastW && h === lastH) return;
          lastW = w; lastH = h;
          cancelAnimationFrame(fitRaf);
          fitRaf = requestAnimationFrame(() => { autoFitCanvas(); activateWaitingLegacyChats(); });
        }).observe(vpEl);
      }
    }catch(_){}
    requestAnimationFrame(autoFitCanvas);

    // Live clock updater
    if (!clockInterval) {
      clockInterval = setInterval(() => {
        const now = new Date();
        document.querySelectorAll('.composer-widget.type-clock').forEach(el => {
          const wid = el.dataset.id;
          const page = getActivePage();
          const w = page ? page.widgets.find(x => x.id === wid) : null;
          if (!w) return;
          updateClockWidget(el,w,now);
        });
      }, 1000);
    }

    // Keyboard shortcuts
    window.addEventListener('keydown', handleKeyDown);

    // Layers List Expand/Collapse Button Listener
    const btnToggleLayers = document.getElementById('btnToggleLayersExpand');
    const layersList = document.getElementById('composerLayersList');
    if (btnToggleLayers && layersList) {
      btnToggleLayers.addEventListener('click', () => {
        const isExpanded = layersList.classList.toggle('expanded');
        btnToggleLayers.textContent = isExpanded ? '🗗 ย่อขนาด' : '⛶ ขยายดูทั้งหมด';
        btnToggleLayers.style.background = isExpanded ? 'rgba(88, 101, 242, 0.25)' : 'rgba(255,255,255,0.06)';
        btnToggleLayers.style.borderColor = isExpanded ? 'var(--dc-blurple)' : 'rgba(255,255,255,0.15)';
        btnToggleLayers.style.color = isExpanded ? '#ffffff' : '#cbd5e1';
      });
    }

    // Layer list height: drag the bar under the list to show more or fewer layers (remembered); double-click resets
    if (layersList && !document.getElementById('composerLayersResizer')) {
      const grip = document.createElement('div');
      grip.id = 'composerLayersResizer';
      grip.className = 'composer-layers-resizer';
      grip.title = 'ลากเพื่อปรับความสูงรายการเลเยอร์ ดับเบิลคลิกเพื่อคืนค่า';
      grip.setAttribute('role', 'separator');
      grip.setAttribute('aria-orientation', 'horizontal');
      layersList.after(grip);
      const KEY = 'bp3_composer_layers_h';
      const view = layersList.ownerDocument.defaultView || window;
      const apply = (h) => {
        h = Math.max(100, Math.min(Math.round(h), Math.round((view.innerHeight || 900) * 0.85)));
        layersList.style.height = h + 'px';
        layersList.style.maxHeight = 'none';
        layersList.style.flexShrink = '0';   // keep the chosen height; the side panel scrolls instead of squeezing it
        return h;
      };
      try { const saved = Number(localStorage.getItem(KEY)); if (saved > 0) apply(saved); } catch (_) {}
      let drag = null;
      grip.addEventListener('pointerdown', (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        if (layersList.classList.contains('expanded')) btnToggleLayers?.click();   // a set height replaces "show all"
        drag = { y: e.clientY, h: layersList.getBoundingClientRect().height };
        grip.classList.add('dragging');
        try { grip.setPointerCapture(e.pointerId); } catch (_) {}
      });
      grip.addEventListener('pointermove', (e) => { if (drag) apply(drag.h + (e.clientY - drag.y)); });
      const end = () => {
        if (!drag) return;
        drag = null; grip.classList.remove('dragging');
        try { localStorage.setItem(KEY, String(Math.round(layersList.getBoundingClientRect().height))); } catch (_) {}
      };
      grip.addEventListener('pointerup', end);
      grip.addEventListener('pointercancel', end);
      grip.addEventListener('dblclick', () => {
        layersList.style.height = ''; layersList.style.maxHeight = ''; layersList.style.flexShrink = '';
        try { localStorage.removeItem(KEY); } catch (_) {}
      });
    }

        // Right Sidebar Collapsible Sections (Quick Align & Props)
    document.querySelectorAll('.composer-collapsible-header').forEach(header => {
      header.addEventListener('click', () => {
        const targetId = header.dataset.target;
        if (!targetId) return;
        const targetEl = document.getElementById(targetId);
        const toggleIcon = header.querySelector('.composer-section-toggle');
        if (!targetEl) return;
        const isHidden = targetEl.style.display === 'none';
        targetEl.style.display = isHidden ? '' : 'none';
        if (toggleIcon) toggleIcon.textContent = isHidden ? '▼' : '▶';
      });
    });

    // Left Drawer Expand Button Listener
    const btnExpand = document.getElementById('btnExpandCustPanel');
    if (btnExpand) {
      btnExpand.addEventListener('click', () => {
        state.customizerManuallyCollapsed = false;
        const leftPanel = document.getElementById('composerSidebarLeft');
        if (leftPanel) leftPanel.classList.remove('collapsed');
        btnExpand.classList.remove('visible');
      });
    }

    // Left Drawer Collapse Button Listener
    const btnCollapse = document.getElementById('btnCollapseCustPanel');
    if (btnCollapse) {
      btnCollapse.addEventListener('click', () => {
        state.customizerManuallyCollapsed = true;
        const leftPanel = document.getElementById('composerSidebarLeft');
        if (leftPanel) leftPanel.classList.add('collapsed');
        if (btnExpand) btnExpand.classList.add('visible');
      });
    }
  }

  // Auto-fit canvas into viewport
  function autoFitCanvas() {
    const viewport = document.getElementById('composerViewport');
    const stage = document.getElementById('composerCanvasStage');
    const outer = document.getElementById('composerCanvasOuter');
    if (!viewport || !stage || !outer) return;

    const vpW = viewport.clientWidth - 80;
    const vpH = viewport.clientHeight - 80;
    if (vpW <= 100 || vpH <= 100) return;

    const scaleX = vpW / CANVAS_WIDTH;
    const scaleY = vpH / CANVAS_HEIGHT;
    const fitScale = Math.min(scaleX, scaleY, 0.95);

    setZoom(fitScale);
  }

  // Set zoom level
  function setZoom(factor) {
    state.zoom = Math.max(0.15, Math.min(factor, 1.5));
    const stage = document.getElementById('composerCanvasStage');
    const outer = document.getElementById('composerCanvasOuter');
    const zoomVal = document.getElementById('composerZoomVal');

    if (stage) {
      stage.style.transform = `scale(${state.zoom})`;
      stage.style.setProperty('--composer-guide-width', (1 / state.zoom) + 'px');
    }
    if (outer) {
      outer.style.width = `${CANVAS_WIDTH * state.zoom}px`;
      outer.style.height = `${CANVAS_HEIGHT * state.zoom}px`;
    }
    if (zoomVal) {
      zoomVal.textContent = `${Math.round(state.zoom * 100)}%`;
    }
  }

  // Render Page Tabs & Multi-Page Bar
  function renderPageTabs() {
    const container = document.getElementById('composerPageTabs');
    if (!container) return;
    container.innerHTML = '';

    const pageBar = document.createElement('div');
    pageBar.className = 'composer-page-bar';

    const tabsList = document.createElement('div');
    tabsList.className = 'composer-page-tabs-list';

    state.pages.forEach((page, idx) => {
      const isActive = page.id === state.activePageId;
      const tab = document.createElement('button');
      tab.type = 'button';
      tab.className = `composer-page-tab ${isActive ? 'active' : ''}`;
      tab.title = `สลับไปยัง ${page.name}`;
      const count = page.widgets ? page.widgets.length : 0;
      tab.innerHTML = `<span>📄 ${page.name} <small style="opacity:0.75;">(${count})</small></span>`;
      tab.addEventListener('click', () => switchPage(page.id));
      tabsList.appendChild(tab);
    });

    pageBar.appendChild(tabsList);

    // Action Buttons for current active page
    const actions = document.createElement('div');
    actions.className = 'composer-page-actions';
    actions.innerHTML = `
      <button type="button" class="composer-btn-page-action" id="btnPageNew" title="สร้างหน้าเลย์เอาต์ใหม่">➕ เพิ่มหน้า</button>
      <button type="button" class="composer-btn-page-action" id="btnPageReorder" title="สลับเรียงลำดับหน้าใหม่">🔀 เรียงหน้าใหม่</button>
      <button type="button" class="composer-btn-page-action" id="btnPageDup" title="ทำสำเนาหน้านี้พร้อมวิดเจ็ตทั้งหมด">📋 สำเนา</button>
      <button type="button" class="composer-btn-page-action" id="btnPageRename" title="เปลี่ยนชื่อหน้านี้">✎ เปลี่ยนชื่อ</button>
      ${state.pages.length > 1 ? `<button type="button" class="composer-btn-page-action btn-danger" id="btnPageDel" title="ลบหน้านี้">🗑 ลบ</button>` : ''}
    `;

    const btnNew = actions.querySelector('#btnPageNew');
    if (btnNew) btnNew.addEventListener('click', addNewPage);
    const btnReorder = actions.querySelector('#btnPageReorder');
    if (btnReorder) btnReorder.addEventListener('click', reorderPages);
    const btnDup = actions.querySelector('#btnPageDup');
    if (btnDup) btnDup.addEventListener('click', duplicateCurrentPage);
    const btnRename = actions.querySelector('#btnPageRename');
    if (btnRename) btnRename.addEventListener('click', renameCurrentPage);
    const btnDel = actions.querySelector('#btnPageDel');
    if (btnDel) btnDel.addEventListener('click', () => deletePage(state.activePageId));

    pageBar.appendChild(actions);
    container.appendChild(pageBar);
  }

  function reorderPages() {
    if (state.pages.length <= 1) {
      if (window.showToast) window.showToast('ℹ️ มีหน้าเลย์เอาต์เพียง 1 หน้า กรุณากด "➕ เพิ่มหน้า" ก่อนครับ');
      return;
    }
    const curIdx = state.pages.findIndex(p => p.id === state.activePageId);
    if (curIdx !== -1) {
      const nextIdx = (curIdx + 1) % state.pages.length;
      const [moved] = state.pages.splice(curIdx, 1);
      state.pages.splice(nextIdx, 0, moved);
      renderPageTabs();
      saveState();
      if (window.showToast) window.showToast(`🔀 ย้ายหน้า "${moved.name}" ไปยังลำดับที่ ${nextIdx + 1} แล้ว`);
    }
  }

  // Switch Active Page
  function switchPage(pageId) {
    if (!pageId) return;
    state.activePageId = pageId;
    state.selectedWidgetId = null;
    renderPageTabs();
    renderCanvasWidgets();
    renderLayersList();
    updateTransformInspector();
    renderWidgetCustomizerPanel(null);
    saveState();
  }

  // Add New Page
  function addNewPage() {
    const pageNum = state.pages.length + 1;
    const newPage = {
      id: `page-${Date.now()}`,
      name: `หน้า ${pageNum}`,
      widgets: []
    };
    state.pages.push(newPage);
    switchPage(newPage.id);
    if (window.showToast) {
      window.showToast(`สร้าง ${newPage.name} เรียบร้อยแล้ว`);
    }
  }

  // Duplicate Current Page
  function duplicateCurrentPage() {
    const curPage = getActivePage();
    if (!curPage) return;
    const clonedWidgets = JSON.parse(JSON.stringify(curPage.widgets || [])).map(w => {
      w.id = `w-${w.type}-${Date.now()}-${Math.random().toString(36).substr(2, 4)}`;
      return w;
    });
    const newPage = {
      id: `page-${Date.now()}`,
      name: `${curPage.name} (สำเนา)`,
      widgets: clonedWidgets
    };
    state.pages.push(newPage);
    switchPage(newPage.id);
    if (window.showToast) {
      window.showToast(`ทำสำเนา ${newPage.name} สำเร็จ`);
    }
  }

  // Rename Current Page
  function renameCurrentPage() {
    const curPage = getActivePage();
    if (!curPage) return;
    const newName = prompt('ระบุชื่อหน้าใหม่:', curPage.name);
    if (newName && newName.trim() && newName.trim() !== curPage.name) {
      curPage.name = newName.trim();
      renderPageTabs();
      saveState();
      if (window.showToast) window.showToast(`เปลี่ยนชื่อเป็น "${curPage.name}" สำเร็จ`);
    }
  }

  // Delete Page
  function deletePage(pageId) {
    if (state.pages.length <= 1) {
      if (window.showToast) window.showToast('ต้องมีเลย์เอาต์อย่างน้อย 1 หน้า');
      return;
    }
    const page = state.pages.find(p => p.id === pageId);
    if (!page) return;
    if (confirm(`คุณต้องการลบหน้า "${page.name}" หรือไม่? วิดเจ็ตทั้งหมดในหน้านี้จะหายไปด้วย`)) {
      const idx = state.pages.findIndex(p => p.id === pageId);
      if (idx !== -1) {
        state.pages.splice(idx, 1);
        if (state.activePageId === pageId) {
          state.activePageId = state.pages[0].id;
        }
        switchPage(state.activePageId);
        if (window.showToast) window.showToast('ลบหน้าเรียบร้อยแล้ว');
      }
    }
  }

  // Render Canvas Widgets
  function renderCanvasWidgets() {
    const canvasElement=document.getElementById('composerCanvasStage');
    if(canvasElement){canvasElement.style.width=CANVAS_WIDTH+'px';canvasElement.style.height=CANVAS_HEIGHT+'px';}
    ensureChatThemesStyleSheet();
    const stage = document.getElementById('composerCanvasStage');
    if (!stage) return;

    const previous=new Map([...stage.querySelectorAll(':scope > .composer-widget')].map(el=>[el.dataset.id,el]));

    const page = getActivePage();
    if (!page) return;

    page.widgets.forEach(w => {
      if (w.hidden) return;

      const isFull = isFullscreenWidget(w);
      if (isFull) {
        w.x = 0;
        w.y = 0;
        w.width = CANVAS_WIDTH;
        w.height = CANVAS_HEIGHT;
        w.noDrag = true;
        w.noResize = true;
        w.isFullScreen = true;
      }
      const old=previous.get(String(w.id));previous.delete(String(w.id));
      const signature=JSON.stringify(w);
      if(old && w.type==='chat'){
        Object.assign(old.style,{left:w.x+'px',top:w.y+'px',width:w.width+'px',height:w.height+'px',zIndex:w.z || 1,opacity:w.opacity ?? 1});
        old.classList.toggle('selected',w.id===state.selectedWidgetId);
        if(old._bpSignature!==signature)old.querySelector('iframe')?.contentWindow?.postMessage({type:'bp3-chat-widget',widget:w},location.origin);
        old._bpSignature=signature;return;
      }
      if(old && old._bpSignature===signature){old.classList.toggle('selected',w.id===state.selectedWidgetId);return;}
      const isDanmaku = isFull;
      const el = document.createElement('div');
      const classes = ['composer-widget', 'widget', `type-${w.type}`];
      if (w.id === state.selectedWidgetId) classes.push('selected');
      if (w.locked) classes.push('locked');
      if (isFull) classes.push('widget-fullscreen-fixed', 'widget-danmaku-full');

      if (w.type === 'clock') {
        // Clock decoration belongs to the actual clock content only.
        if (w.clockMode === 'style' && w.clockStyle && w.clockStyle !== 'none') {
          classes.push('clock-style-set', 'clock-style-' + w.clockStyle);
        }
      }
      if (w.type === 'viewer') {
        classes.push('viewer-theme-' + (w.viewerTheme || 'default'));
        classes.push('viewer-align-' + (w.viewerAlign || 'left'));
        classes.push('viewer-direction-' + (w.viewerDirection || 'horizontal'));
      }
      if (w.type === 'webcam') {
        classes.push('webcam-theme-' + (w.webcamTheme || 'simple-white'));
        classes.push('ratio-' + (w.ratio || '16:9').replace(':', '-'));
        el.style.setProperty('--wc-border-width', (w.borderWidth || 4) + 'px');
      }
      if (w.type === 'chat') {
        classes.push('theme-' + (w.chatTheme || 'default'));
      }
      if (w.type === 'text') {
        classes.push('text-' + (w.textMode || 'ticker'));
        el.style.setProperty('--marquee-duration', (w.marqueeSpeed || 15) + 's');
      }

      el.className = classes.join(' ');
      el.id = `widget-${w.id}`;
      el.dataset.id = w.id;
      el.style.left = `${w.x}px`;
      el.style.top = `${w.y}px`;
      el.style.width = `${w.width}px`;
      el.style.height = `${w.height}px`;
      el.style.zIndex = w.z || 1;
      el.style.opacity = w.opacity ?? 1;

      // Badge - Move beneath widget frame if at the very top of canvas
      const isAtTop = (!isFull && w.y < 26);
      if (isAtTop) {
        el.classList.add('badge-at-bottom');
      }
      const badge = document.createElement('div');
      badge.className = `composer-widget-badge${isAtTop ? ' badge-bottom' : ''}`;
      badge.innerHTML = `<span>${getWidgetIcon(w.type)}</span> <span>${w.title}</span> <span style="opacity:0.75; font-size:10px;">${isFull ? 'เต็มจอ 1920×1080' : `${w.width}×${w.height}`}</span> <button type="button" class="btn-widget-gear" title="ตั้งค่าวิดเจ็ต" style="background:transparent; border:none; cursor:pointer; font-size:12px; margin-left:6px; padding:0 2px; color:#ffffff;">⚙️</button>`;
      
      const btnGear = badge.querySelector('.btn-widget-gear');
      if (btnGear) {
        btnGear.addEventListener('mousedown', (e) => e.stopPropagation());
        btnGear.addEventListener('click', (e) => {
          e.stopPropagation();
          openWidgetSettings(w.id);
        });
      }
      el.appendChild(badge);

      // Inner Content
      const inner = document.createElement('div');
      inner.className = 'composer-widget-inner widget-inner';
      if(w.type==='chat' && old?.querySelector('iframe[data-legacy-chat]'))inner.append(old.querySelector('iframe[data-legacy-chat]'));else {const cs = contentScaleOf(w); inner.innerHTML = renderWidgetInnerHtml(cs === 1 ? w : {...w, width: w.width / cs, height: w.height / cs});
        if (cs !== 1) {inner.style.width = (w.width / cs) + 'px'; inner.style.height = (w.height / cs) + 'px'; inner.style.transformOrigin = '0 0'; inner.style.transform = 'scale(' + cs + ')';}}
      const frame=inner.querySelector('iframe[data-legacy-chat]');
      if(frame){const sync=()=>frame.contentWindow?.postMessage({type:'bp3-chat-widget',widget:w},location.origin);frame.addEventListener('load',sync,{once:true});sync();}
      el.appendChild(inner);

      // 8 Resize Handles - Do NOT add handles if noResize or Danmaku
      if (!w.noResize && !isDanmaku) {
        const handles = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'];
        handles.forEach(h => {
          const handle = document.createElement('div');
          handle.className = `composer-resize-handle handle-${h}`;
          handle.dataset.handle = h;
          el.appendChild(handle);
        });
      }

      // Selection & Drag listeners
      el.addEventListener('mousedown', (e) => {
        if (e.target.closest('.btn-widget-gear')) return;
        if (e.target.classList.contains('composer-resize-handle')) {
          startResize(e, w, e.target.dataset.handle);
        } else {
          startDrag(e, w);
        }
      });
      el.addEventListener('click', (e) => {
        if (e.target.closest('.btn-widget-gear')) return;
        selectWidget(w.id);
      });

      el._bpSignature=signature;
      if(old)window.BP3PatchWidget(old,el);else stage.appendChild(el);
      if(old)old._bpSignature=signature;

      // Initialize Number Ticker for viewer widget
      if (w.type === 'viewer') {
        updateAllViewerTickers(el, w);
      }
    });
    for(const el of previous.values())el.remove();
    window.BP3LegacyVideos?.mount();
    window.BP3LegacyAvatar?.mount();
    window.BP3LegacyGoals?.mount();
    window.BP3ViewerPreview?.mount();
    window.BP3Music?.mount();
    if(window._liveGwState)window.BP3LegacyGiveaway?.render(window._liveGwState);
  }

  // Get Widget Icon
  function getWidgetIcon(type) {
    const icons = {
      chat: '💬',
      clock: '🕒',
      text: '🔤',
      character: '🎭',
      replie: '💬',
      avatar: '😊',
      webcam: '📹',
      goal: '🎯',
      donate_goal: '🎯',
      viewer: '👥',
      image: '🖼️',
      video: '🎬',
      alert: '🌐',
      browser: '🌐',
      now_playing: '🎵',
      popup_info: '📢',
      event_list: '📋',
      mask: '🎭',
      goal_bar: '🎯',
      input_display: '⌨️',
      emote_party: '🎉',
      event_alert: '🔔',
      ask: '🗳️',
      giveaway: '🎁',
      playroom: '🎮',
      randomizer: '🎲'
    };
    return icons[type] || '📦';
  }


  // === Takayu & Mooncape Clock Constants & Data ===
  const CC_COLOR_SCHEMES = {
    1: ['#FF5D5D', '#FFC3C3'],  // ดำ/แดง
    2: ['#1363DF', '#DFF6FF'],  // ฟ้า/เหลือง
    3: ['#07D01D', '#E0F3D2'],  // เขียว
    4: ['#F77E21', '#FEF9A7'],  // ส้ม/ชมพู
    5: ['#8D8DAA', '#F7F5F2'],  // ม่วง/ฟ้า
  };
  const CC_DAY_NAMES = ['Sun.', 'Mon.', 'Tue.', 'Wed.', 'Thu.', 'Fri.', 'Sat.'];

  const FPS_SVGS = {
    2: '<svg viewBox="0 0 300 50" preserveAspectRatio="none"><g class="fps-bg"><path d="M645.64,0H360.36L356,7.45,379.93,50H626.07L650,7.45Z" transform="translate(-353)"/></g><g class="fps-frame"><path d="M360.36,0h-3L353,7.45,376.93,50h3L356,7.45ZM648.64,0h-3L650,7.45,626.07,50h3L653,7.45Z" transform="translate(-353)"/></g></svg>',
    3: '<svg viewBox="0 0 244 50" preserveAspectRatio="none"><g class="fps-bg"><path d="M355.53-102.22h-220l-10-10v-26l10-10h220l10,10v26Z" transform="translate(-123.53 150.22)"/></g><g class="fps-frame"><path d="M128.53-150.22h68l2,2h-63l-10,10v26l-2-2v-31Zm237,12v26l-10,10h-63l2,2h68l5-5v-31Z" transform="translate(-123.53 150.22)"/></g></svg>',
    4: '<svg viewBox="0 0 300 50" preserveAspectRatio="none"><g class="fps-bg"><polygon points="5.44 49 1.18 42.19 26.92 1 294.56 1 298.82 7.81 273.08 49 5.44 49"/></g><g class="fps-frame"><path d="M1914-64.15l3.63,5.82-25.12,40.18H1626L1622.36-24l25.12-40.19H1914m1.11-2H1646.37L1620-24l4.88,7.81h268.75L1920-58.33l-4.88-7.82Z" transform="translate(-1620 66.15)"/></g></svg>',
  };

  const THAI_MONTHS_SHORT = ['ม.ค.', 'ก.พ.', 'มี.ค.', 'เม.ย.', 'พ.ค.', 'มิ.ย.', 'ก.ค.', 'ส.ค.', 'ก.ย.', 'ต.ค.', 'พ.ย.', 'ธ.ค.'];
  const THAI_MONTHS_LONG = ['มกราคม', 'กุมภาพันธ์', 'มีนาคม', 'เมษายน', 'พฤษภาคม', 'มิถุนายน', 'กรกฎาคม', 'สิงหาคม', 'กันยายน', 'ตุลาคม', 'พฤศจิกายน', 'ธันวาคม'];
  const THAI_DAYS_SHORT = ['อา.', 'จ.', 'อ.', 'พ.', 'พฤ.', 'ศ.', 'ส.'];
  const THAI_DAYS_LONG = ['วันอาทิตย์', 'วันจันทร์', 'วันอังคาร', 'วันพุธ', 'วันพฤหัสบดี', 'วันศุกร์', 'วันเสาร์'];
  const EN_MONTHS_SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const EN_MONTHS_LONG = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const EN_DAYS_SHORT = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const EN_DAYS_LONG = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

  // ── Clock designs added in v3.124 (style ids nx-*). Each is drawn in em units at its own natural size [w, h];
  // the root font-size scales it to fit the widget box, in the Composer and on the OBS page alike. Updated once a second. ──
  const NX_CLOCK_SIZES = {
    'nx-analog': [10, 10], 'nx-flip': [17, 8], 'nx-calendar': [9, 10.5], 'nx-dayline': [20, 6.4], 'nx-binary': [13, 9.4],
    'nx-rings': [10, 10], 'nx-sky': [16, 9.5], 'nx-terminal': [21, 7.8], 'nx-note': [13, 10], 'nx-stack': [11, 9],
    'nx-neonsign': [14, 6], 'nx-pill': [16, 5], 'nx-polaroid': [11, 12], 'nx-lcdwatch': [16, 8], 'nx-wood': [15, 7],
    'nx-glasscard': [14, 8], 'nx-ticket': [17, 7], 'nx-line': [20, 4], 'nx-dial': [10, 10], 'nx-progress': [16, 8],
    'nx-pixel': [16, 7], 'nx-chalk': [14, 9], 'nx-badge': [10, 10], 'nx-tv': [14, 11], 'nx-split': [14, 7],
    'nx-bubble': [14, 8], 'nx-gold': [16, 7], 'nx-thai': [15, 7], 'nx-ampm': [14, 6], 'nx-scoreboard': [18, 5.4],
    'nx-digital': [4, 1.3]   // its real size follows its options: dgSize()
  };
  let nxAnalogTicks = '';
  function nxClockData(now, lang) {
    const p2 = (n) => String(n).padStart(2, '0');
    const H = now.getHours(), M = now.getMinutes(), S = now.getSeconds();
    const en = lang === 'en';
    const mo = now.getMonth(), dw = now.getDay(), d = now.getDate(), y = now.getFullYear();
    const dayMin = H * 60 + M + S / 60;
    const isDay = H >= 6 && H < 18;
    const t = isDay ? (dayMin - 360) / 720 : (((dayMin - 1080) % 1440) + 1440) % 1440 / 720;
    return {
      h: p2(H), m: p2(M), s: p2(S), cs: ':' + p2(S), hm: `${p2(H)}:${p2(M)}`,
      h12: String(H % 12 || 12), ap: H < 12 ? 'AM' : 'PM', thai: `${p2(H)}:${p2(M)}`.replace(/\d/g, (c) => '๐๑๒๓๔๕๖๗๘๙'[c]),
      dnum: String(d),
      mon: en ? EN_MONTHS_SHORT[mo] : THAI_MONTHS_SHORT[mo],
      monLong: en ? EN_MONTHS_LONG[mo] : THAI_MONTHS_LONG[mo],
      dayLong: en ? EN_DAYS_LONG[dw] : THAI_DAYS_LONG[dw],
      dayName: en ? EN_DAYS_SHORT[dw] : THAI_DAYS_LONG[dw].replace(/^วัน/, ''),
      dateShort: formatClockDate(now, 'weekday', lang),
      term: `${EN_DAYS_SHORT[dw]} ${EN_MONTHS_SHORT[mo]} ${String(d).padStart(2, ' ')} ${p2(H)}:${p2(M)}:${p2(S)} ${y}`,
      handH: ((H % 12) + M / 60) * 30, handM: (M + S / 60) * 6, handS: S * 6,
      ringH: (H + M / 60) / 24 * 100, ringM: (M + S / 60) / 60 * 100, ringS: S / 60 * 100,
      dayPct: dayMin / 1440 * 100,
      isDay, orbX: 8 + 84 * t, orbY: 78 - 62 * Math.sin(Math.PI * t),
      digits: { h1: Math.floor(H / 10), h2: H % 10, m1: Math.floor(M / 10), m2: M % 10, s1: Math.floor(S / 10), s2: S % 10 }
    };
  }
  function nxClockFontPx(style, boxW, boxH, w) {
    const [dw, dh] = style === 'nx-digital' ? dgSize(dgOpts(w)) : (NX_CLOCK_SIZES[style] || [10, 10]);
    const px = Math.min((Number(boxW) || 0) / dw, (Number(boxH) || 0) / dh) * 0.96;
    return Math.max(2, Math.round(px * 100) / 100);
  }
  function renderNxClock(w, now, op) {
    const style = w.clockStyle;
    const D = nxClockData(now, w.dateLang || w.date_lang || 'th');
    ['Kanit', 'Bebas Neue', 'Itim', 'Chakra Petch'].forEach(ensureWebFont);
    const ck = (k, tag = 'span', cls = '') => `<${tag}${cls ? ` class="${cls}"` : ''} data-ck="${k}">${D[k]}</${tag}>`;
    let body = '';
    if (style === 'nx-digital') {
      body = dgMarkup(dgOpts(w), now, dgGradientId(w));
    } else if (style === 'nx-analog') {
      if (!nxAnalogTicks) {
        for (let i = 0; i < 60; i++) {
          const big = i % 5 === 0, a = i * Math.PI / 30, r1 = big ? 39 : 43, r2 = 46;
          const f = (r, c) => (50 + r * c).toFixed(2);
          nxAnalogTicks += `<line class="nx-a-tick${big ? ' big' : ''}" x1="${f(r1, Math.sin(a))}" y1="${f(-r1, Math.cos(a))}" x2="${f(r2, Math.sin(a))}" y2="${f(-r2, Math.cos(a))}"/>`;
        }
      }
      const hand = (k, cls, y1, y2) => `<line class="${cls}" data-hand="${k}" x1="50" y1="${y1}" x2="50" y2="${y2}" transform="rotate(${D['hand' + k].toFixed(2)} 50 50)"/>`;
      body = `<svg viewBox="0 0 100 100"><circle class="nx-a-face" cx="50" cy="50" r="48"/>${nxAnalogTicks}
        <rect class="nx-a-win" x="62" y="45" width="15" height="10" rx="1.5"/><text class="nx-a-wint" x="69.5" y="52.6" data-ck="dnum">${D.dnum}</text>
        ${hand('H', 'nx-a-h', 56, 27)}${hand('M', 'nx-a-m', 58, 12)}${hand('S', 'nx-a-s', 62, 9)}<circle class="nx-a-pin" cx="50" cy="50" r="2.6"/></svg>`;
    } else if (style === 'nx-flip') {
      body = `<div class="nx-cards"><div class="nx-card">${ck('h')}</div><div class="nx-card">${ck('m')}</div></div>${ck('dateShort', 'div', 'nx-flip-date')}`;
    } else if (style === 'nx-calendar') {
      body = `<div class="nx-page">${ck('monLong', 'div', 'nx-cal-head')}${ck('dnum', 'div', 'nx-cal-day')}${ck('dayLong', 'div', 'nx-cal-wd')}${ck('hm', 'div', 'nx-cal-time')}</div>`;
    } else if (style === 'nx-dayline') {
      body = `<div class="nx-dl-top"><div class="nx-dl-time">${ck('hm')}${ck('cs', 'small')}</div>${ck('dateShort', 'div', 'nx-dl-date')}</div>
        <div class="nx-dl-track"><div class="nx-dl-rest" data-dayrest style="left:${D.dayPct.toFixed(2)}%"></div><div class="nx-dl-dot" data-daydot style="left:${D.dayPct.toFixed(2)}%"></div></div>
        <div class="nx-dl-scale"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>`;
    } else if (style === 'nx-binary') {
      const col = (k, bits) => `<div class="nx-col">${[8, 4, 2, 1].map(b => b > bits ? '<i class="nx-bit none"></i>' : `<i class="nx-bit${D.digits[k] & b ? ' on' : ''}" data-bin="${k}" data-bit="${b}"></i>`).join('')}</div>`;
      const grp = (a, b, maxA, k) => `<div class="nx-grp nx-grp-${k}"><div class="nx-cols">${col(a, maxA)}${col(b, 8)}</div>${ck(k, 'div', 'nx-bd')}</div>`;
      body = grp('h1', 'h2', 2, 'h') + grp('m1', 'm2', 4, 'm') + grp('s1', 's2', 4, 's');
    } else if (style === 'nx-rings') {
      const ring = (k, r) => `<circle class="nx-r-track nx-r-${k}" cx="50" cy="50" r="${r}"/><circle class="nx-r-arc nx-r-${k}" data-ring="${k}" cx="50" cy="50" r="${r}" pathLength="100" stroke-dasharray="100 100" stroke-dashoffset="${(100 - D['ring' + k]).toFixed(2)}" transform="rotate(-90 50 50)"/>`;
      body = `<svg viewBox="0 0 100 100"><circle class="nx-r-bg" cx="50" cy="50" r="49"/>${ring('H', 41)}${ring('M', 32)}${ring('S', 23)}</svg>
        <div class="nx-r-center">${ck('hm', 'div', 'nx-r-hm')}${ck('s', 'div', 'nx-r-s')}</div>`;
    } else if (style === 'nx-sky') {
      body = `<svg class="nx-sky-arc" viewBox="0 0 100 100" preserveAspectRatio="none"><path d="M8 78 A42 62 0 0 1 92 78"/></svg>
        <div class="nx-orb ${D.isDay ? 'sun' : 'moon'}" data-orb style="left:${D.orbX.toFixed(2)}%;top:${D.orbY.toFixed(2)}%"></div>
        <div class="nx-ground"></div>${ck('dateShort', 'div', 'nx-sky-date')}${ck('hm', 'div', 'nx-sky-time')}`;
    } else if (style === 'nx-terminal') {
      const prompt = '<span class="nx-t-user">live@stream</span>:<span class="nx-t-path">~</span>$ ';
      body = `<div class="nx-t-bar"><i></i><i></i><i></i><span>clock — bash</span></div>
        <div class="nx-t-body"><div>${prompt}date</div>${ck('term', 'div', 'nx-t-out')}<div>${prompt}<span class="nx-t-cur"></span></div></div>`;
    } else if (style === 'nx-note') {
      body = `<div class="nx-paper">${ck('dayLong', 'div', 'nx-n-day')}${ck('hm', 'div', 'nx-n-time')}${ck('dateShort', 'div', 'nx-n-date')}</div>`;
    } else if (style === 'nx-stack') {
      body = `<div class="nx-s-big">${ck('h', 'span', 'nx-s-h')}${ck('m', 'span', 'nx-s-m')}</div>
        <div class="nx-s-side">${ck('dayName', 'div', 'nx-s-wd')}${ck('dnum', 'div', 'nx-s-dn')}${ck('mon', 'div', 'nx-s-mo')}${ck('cs', 'div', 'nx-s-sec')}</div>`;
    } else if (style === 'nx-neonsign') {
      body = `<div class="nx-ns-box">${ck('hm', 'div', 'nx-ns-time')}${ck('dayLong', 'div', 'nx-ns-day')}</div>`;
    } else if (style === 'nx-pill') {
      body = `${ck('hm', 'div', 'nx-p-time')}<div class="nx-p-side">${ck('dayName', 'div', 'nx-p-wd')}${ck('dateShort', 'div', 'nx-p-date')}</div>`;
    } else if (style === 'nx-polaroid') {
      body = `<div class="nx-po-photo">${ck('hm', 'div', 'nx-po-time')}${ck('cs', 'div', 'nx-po-sec')}</div>${ck('dateShort', 'div', 'nx-po-cap')}`;
    } else if (style === 'nx-lcdwatch') {
      body = `<div class="nx-lw-brand">LIVE · ALARM CHRONO</div><div class="nx-lw-lcd"><div class="nx-lw-top">${ck('dayName', 'span', 'nx-lw-wd')}${ck('dnum', 'span', 'nx-lw-dn')}</div><div class="nx-lw-row">${ck('hm', 'span', 'nx-lw-hm')}${ck('s', 'span', 'nx-lw-s')}</div></div>`;
    } else if (style === 'nx-wood') {
      body = `<div class="nx-wd-plank">${ck('hm', 'div', 'nx-wd-time')}${ck('dateShort', 'div', 'nx-wd-date')}</div>`;
    } else if (style === 'nx-glasscard') {
      body = `${ck('dayLong', 'div', 'nx-gc-day')}${ck('hm', 'div', 'nx-gc-time')}${ck('dateShort', 'div', 'nx-gc-date')}`;
    } else if (style === 'nx-ticket') {
      body = `<div class="nx-tk-main">${ck('hm', 'div', 'nx-tk-time')}${ck('dateShort', 'div', 'nx-tk-date')}</div><div class="nx-tk-stub"><span>LIVE</span>${ck('dnum', 'b')}${ck('mon', 'span')}</div>`;
    } else if (style === 'nx-line') {
      body = `${ck('hm', 'div', 'nx-ln-time')}<div class="nx-ln-bar"></div>${ck('dateShort', 'div', 'nx-ln-date')}`;
    } else if (style === 'nx-dial') {
      const hand = (k, cls, len) => `<line class="${cls}" data-hand="${k}" x1="50" y1="50" x2="50" y2="${50 - len}" transform="rotate(${D['hand' + k].toFixed(2)} 50 50)"/>`;
      const nums = [[12, 50, 17], [3, 84, 51.5], [6, 50, 86], [9, 16, 51.5]].map(([n, x, y]) => `<text class="nx-dl2-n" x="${x}" y="${y}">${n}</text>`).join('');
      const dots = Array.from({ length: 12 }, (_, i) => i % 3 ? `<circle class="nx-dl2-dot" cx="${(50 + 38 * Math.sin(i * Math.PI / 6)).toFixed(2)}" cy="${(50 - 38 * Math.cos(i * Math.PI / 6)).toFixed(2)}" r="1.6"/>` : '').join('');
      body = `<svg viewBox="0 0 100 100"><circle class="nx-dl2-face" cx="50" cy="50" r="47"/>${nums}${dots}${hand('H', 'nx-dl2-h', 22)}${hand('M', 'nx-dl2-m', 33)}${hand('S', 'nx-dl2-s', 38)}<circle class="nx-dl2-pin" cx="50" cy="50" r="3"/></svg>`;
    } else if (style === 'nx-progress') {
      const bar = (k, lab, y) => `<text class="nx-pg-lab" x="0" y="${y + 3.2}">${lab}</text><line class="nx-pg-track" x1="22" y1="${y}" x2="100" y2="${y}"/><line class="nx-pg-fill nx-pg-${k}" data-ring="${k}" x1="22" y1="${y}" x2="100" y2="${y}" pathLength="100" stroke-dasharray="100 100" stroke-dashoffset="${(100 - D['ring' + k]).toFixed(2)}"/>`;
      body = `<div class="nx-pg-head">${ck('hm', 'span', 'nx-pg-time')}${ck('dateShort', 'span', 'nx-pg-date')}</div><svg viewBox="0 0 100 34">${bar('H', 'DAY', 6)}${bar('M', 'HOUR', 17)}${bar('S', 'MIN', 28)}</svg>`;
    } else if (style === 'nx-pixel') {
      body = `<div class="nx-px-box">${ck('hm', 'div', 'nx-px-time')}<div class="nx-px-row">${ck('dayName', 'span')}${ck('cs', 'span', 'nx-px-sec')}</div></div>`;
    } else if (style === 'nx-chalk') {
      body = `<div class="nx-ch-board">${ck('dayLong', 'div', 'nx-ch-day')}${ck('hm', 'div', 'nx-ch-time')}${ck('dateShort', 'div', 'nx-ch-date')}</div>`;
    } else if (style === 'nx-badge') {
      body = `<div class="nx-bd-ring">${ck('dayName', 'div', 'nx-bd-wd')}${ck('hm', 'div', 'nx-bd-time')}${ck('dateShort', 'div', 'nx-bd-date')}</div>`;
    } else if (style === 'nx-tv') {
      body = `<div class="nx-tv-body"><div class="nx-tv-screen">${ck('hm', 'div', 'nx-tv-time')}${ck('dateShort', 'div', 'nx-tv-date')}</div><div class="nx-tv-knobs"><i></i><i></i></div></div><div class="nx-tv-legs"><i></i><i></i></div>`;
    } else if (style === 'nx-split') {
      body = `<div class="nx-sp-a">${ck('h')}</div><div class="nx-sp-b">${ck('m')}</div><div class="nx-sp-foot">${ck('dateShort')}</div>`;
    } else if (style === 'nx-bubble') {
      body = `<div class="nx-bb-cloud"><div class="nx-bb-say">${ck('dayLong', 'span')}</div>${ck('hm', 'div', 'nx-bb-time')}</div>`;
    } else if (style === 'nx-gold') {
      body = `<div class="nx-gd-frame">${ck('hm', 'div', 'nx-gd-time')}<div class="nx-gd-rule"></div>${ck('dateShort', 'div', 'nx-gd-date')}</div>`;
    } else if (style === 'nx-thai') {
      body = `<div class="nx-th-box">${ck('thai', 'div', 'nx-th-time')}${ck('dateShort', 'div', 'nx-th-date')}</div>`;
    } else if (style === 'nx-ampm') {
      body = `${ck('h12', 'div', 'nx-ap-h')}<div class="nx-ap-col"><div class="nx-ap-m">${ck('m', 'span')}</div>${ck('ap', 'div', 'nx-ap-ap')}</div>`;
    } else if (style === 'nx-scoreboard') {
      body = `<div class="nx-sb-head"><span>HOME</span><span>TIME</span><span>LIVE</span></div><div class="nx-sb-row">${ck('h', 'div', 'nx-sb-cell')}<div class="nx-sb-colon">:</div>${ck('m', 'div', 'nx-sb-cell')}<div class="nx-sb-colon">:</div>${ck('s', 'div', 'nx-sb-cell nx-sb-s')}</div>`;
    }
    const fpx = nxClockFontPx(style, w.width, w.height, w);
    return `
        <div class="composer-widget-inner widget-type-clock clock-style-set clock-style-${style}" style="opacity:${op}; justify-content:center; align-items:center;">
          <div class="nxc nxc-${style.slice(3)}${D.isDay ? '' : ' night'}" style="font-size:${fpx}px">${body}</div>
        </div>
      `;
  }
  function updateNxClock(el, w, now) {
    const root = el.querySelector('.nxc');
    if (!root) return;
    const D = nxClockData(now, w.dateLang || w.date_lang || 'th');
    if (el.clientWidth && el.clientHeight) {
      const fpx = nxClockFontPx(w.clockStyle, el.clientWidth, el.clientHeight, w) + 'px';
      if (root.style.fontSize !== fpx) root.style.fontSize = fpx;
    }
    if (w.clockStyle === 'nx-digital') { updateDigitalClock(root, w, now); return; }
    root.querySelectorAll('[data-ck]').forEach(n => { const v = String(D[n.dataset.ck] ?? ''); if (n.textContent !== v) n.textContent = v; });
    root.querySelectorAll('[data-hand]').forEach(n => n.setAttribute('transform', `rotate(${D['hand' + n.dataset.hand].toFixed(2)} 50 50)`));
    root.querySelectorAll('[data-ring]').forEach(n => n.setAttribute('stroke-dashoffset', (100 - D['ring' + n.dataset.ring]).toFixed(2)));
    root.querySelectorAll('[data-bin]').forEach(n => n.classList.toggle('on', !!(D.digits[n.dataset.bin] & Number(n.dataset.bit))));
    const pct = D.dayPct.toFixed(2) + '%';
    root.querySelectorAll('[data-dayrest],[data-daydot]').forEach(n => { n.style.left = pct; });
    const orb = root.querySelector('[data-orb]');
    if (orb) { orb.style.left = D.orbX.toFixed(2) + '%'; orb.style.top = D.orbY.toFixed(2) + '%'; orb.className = 'nx-orb ' + (D.isDay ? 'sun' : 'moon'); }
    root.classList.toggle('night', !D.isDay);
  }

  // ── Digital clock (nx-digital, v3.124): plain seven-segment digits drawn as SVG, with its own colour, glow, shadow,
  // outline, faint unlit segments, thickness, slant, seconds, 12-hour, blinking colon and an optional box. ──
  const NX_SEG = { 0: 'abcdef', 1: 'bc', 2: 'abdeg', 3: 'abcdg', 4: 'bcfg', 5: 'acdfg', 6: 'acdefg', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg' };
  const DG_DEFAULTS = { dgColor: '#ffffff', dgColor2: '#38bdf8', dgGradient: false, dgGlow: 0, dgGlowColor: '#38bdf8', dgShadow: 35,
    dgOutline: 0, dgOutlineColor: '#000000', dgGhost: 0, dgThick: 10, dgSkew: 0, dgSeconds: false, dgHour12: false, dgBlink: false,
    dgBg: false, dgBgColor: '#0b1220', dgBgOpacity: 70, dgRadius: 12, dgBorder: 0, dgBorderColor: '#38bdf8' };
  const DG_LOOK_BASE = { dgGradient: false, dgGlow: 0, dgShadow: 0, dgOutline: 0, dgGhost: 0, dgThick: 10, dgSkew: 0, dgBg: false, dgBorder: 0 };
  const DG_PRESETS = [
    { name: 'ขาวเรียบ', set: { dgColor: '#ffffff', dgShadow: 40 } },
    { name: 'นีออนฟ้า', set: { dgColor: '#a5f3fc', dgGlow: 75, dgGlowColor: '#22d3ee', dgGhost: 8, dgBg: true, dgBgColor: '#020617', dgBgOpacity: 55, dgRadius: 14, dgBorder: 2, dgBorderColor: '#22d3ee' } },
    { name: 'นีออนชมพู', set: { dgColor: '#fbcfe8', dgGlow: 75, dgGlowColor: '#ec4899', dgGhost: 8 } },
    { name: 'จอ LED ส้ม', set: { dgColor: '#fb923c', dgGlow: 45, dgGlowColor: '#f97316', dgGhost: 14, dgBg: true, dgBgColor: '#0c0a09', dgBgOpacity: 92, dgRadius: 8 } },
    { name: 'นาฬิกาปลุกแดง', set: { dgColor: '#f87171', dgGlow: 55, dgGlowColor: '#ef4444', dgGhost: 12, dgBg: true, dgBgColor: '#000000', dgBgOpacity: 95, dgRadius: 18, dgBorder: 3, dgBorderColor: '#3f3f46' } },
    { name: 'เขียวเทอร์มินัล', set: { dgColor: '#4ade80', dgGlow: 40, dgGlowColor: '#22c55e', dgGhost: 10, dgThick: 8, dgBg: true, dgBgColor: '#052e16', dgBgOpacity: 85, dgRadius: 6 } },
    { name: 'จอ LCD', set: { dgColor: '#1f2937', dgGhost: 10, dgSkew: 6, dgBg: true, dgBgColor: '#a3b18a', dgBgOpacity: 100, dgRadius: 10, dgBorder: 3, dgBorderColor: '#4b5563' } },
    { name: 'ทองหรู', set: { dgGradient: true, dgColor: '#fef3c7', dgColor2: '#d97706', dgShadow: 50, dgOutline: 1, dgOutlineColor: '#78350f' } },
    { name: 'ป๊อปการ์ตูน', set: { dgColor: '#facc15', dgOutline: 4, dgOutlineColor: '#1f2937', dgShadow: 60, dgThick: 12 } },
    { name: 'พาสเทลไล่สี', set: { dgGradient: true, dgColor: '#c4b5fd', dgColor2: '#f0abfc', dgGlow: 30, dgGlowColor: '#a78bfa' } },
    { name: 'ไซเบอร์เอียง', set: { dgColor: '#e0f2fe', dgGlow: 60, dgGlowColor: '#8b5cf6', dgSkew: 12, dgThick: 8, dgBg: true, dgBgColor: '#1e1b4b', dgBgOpacity: 60, dgRadius: 4, dgBorder: 2, dgBorderColor: '#8b5cf6' } },
    { name: 'ขาวเส้นดำ', set: { dgColor: '#ffffff', dgOutline: 3, dgOutlineColor: '#000000', dgShadow: 30 } }
  ];
  function dgOpts(w) {
    const o = { ...DG_DEFAULTS };
    Object.keys(DG_DEFAULTS).forEach(k => { if (w && w[k] !== undefined && w[k] !== null && w[k] !== '') o[k] = w[k]; });
    ['dgGlow', 'dgShadow', 'dgOutline', 'dgGhost', 'dgThick', 'dgSkew', 'dgBgOpacity', 'dgRadius', 'dgBorder'].forEach(k => { o[k] = Number(o[k]) || 0; });
    o.dgThick = Math.min(14, Math.max(6, o.dgThick || 10));
    ['dgGradient', 'dgSeconds', 'dgHour12', 'dgBlink', 'dgBg'].forEach(k => { o[k] = o[k] === true || o[k] === 'true'; });
    return o;
  }
  const dgSafeColor = (c, fb) => /^#[0-9a-f]{3,8}$/i.test(String(c || '')) ? c : fb;
  const dgRgba = (hex, a) => {
    let h = String(hex).replace('#', ''); if (h.length === 3) h = h.split('').map(x => x + x).join('');
    const n = parseInt(h.slice(0, 6), 16) || 0; return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`;
  };
  function dgSegPaths(t) {
    const h = t / 2, vx1 = 1 + h, vx2 = 61 - h, yt = 2 + h, ym = 50, yb = 98 - h;
    const hz = (y) => { const x1 = vx1 + h + 1, x2 = vx2 - h - 1; return `M${x1} ${y}L${x1 + h} ${y - h}L${x2 - h} ${y - h}L${x2} ${y}L${x2 - h} ${y + h}L${x1 + h} ${y + h}Z`; };
    const vt = (x, y1, y2) => `M${x} ${y1}L${x + h} ${y1 + h}L${x + h} ${y2 - h}L${x} ${y2}L${x - h} ${y2 - h}L${x - h} ${y1 + h}Z`;
    return { a: hz(yt), b: vt(vx2, yt + h + 1, ym - h - 1), c: vt(vx2, ym + h + 1, yb - h - 1), d: hz(yb), e: vt(vx1, ym + h + 1, yb - h - 1), f: vt(vx1, yt + h + 1, ym - h - 1), g: hz(ym) };
  }
  function dgCells(o, now) {
    const H = now.getHours(), p2 = (n) => String(n).padStart(2, '0');
    let hh = p2(H);
    if (o.dgHour12) { const h12 = H % 12 || 12; hh = h12 < 10 ? ' ' + h12 : String(h12); }
    const parts = [hh, p2(now.getMinutes())];
    if (o.dgSeconds) parts.push(p2(now.getSeconds()));
    return { digits: parts.join('').split(''), groups: parts.length, ampm: o.dgHour12 ? (H >= 12 ? 'PM' : 'AM') : '', dim: o.dgBlink && now.getSeconds() % 2 === 1 };
  }
  // natural size in em (1em = digit height)
  function dgSize(o) {
    const groups = o.dgSeconds ? 3 : 2, digits = groups * 2, colons = groups - 1;
    const padX = o.dgBg ? 0.32 : 0.14, padY = o.dgBg ? 0.22 : 0.14;
    const w = digits * 0.62 + colons * 0.22 + (digits + colons - 1) * 0.07 + (o.dgHour12 ? 0.5 : 0) + Math.tan(o.dgSkew * Math.PI / 180) + padX * 2;
    return [w, 1 + padY * 2];
  }
  function dgMarkup(o, now, gid) {
    const cells = dgCells(o, now), P = dgSegPaths(o.dgThick);
    const c1 = dgSafeColor(o.dgColor, '#ffffff'), c2 = dgSafeColor(o.dgColor2, '#38bdf8');
    const fill = o.dgGradient ? `url(#${gid})` : c1;
    const filters = [];
    if (o.dgShadow > 0) filters.push(`drop-shadow(${(o.dgShadow * 0.0008).toFixed(3)}em ${(o.dgShadow * 0.0012).toFixed(3)}em ${(o.dgShadow * 0.001).toFixed(3)}em rgba(0,0,0,${(0.25 + o.dgShadow * 0.006).toFixed(2)}))`);
    if (o.dgGlow > 0) {
      const gc = dgSafeColor(o.dgGlowColor, c1);
      filters.push(`drop-shadow(0 0 ${(o.dgGlow * 0.0006).toFixed(3)}em ${gc})`, `drop-shadow(0 0 ${(o.dgGlow * 0.0022).toFixed(3)}em ${dgRgba(gc, 0.85)})`);
    }
    const segs = (ch) => 'abcdefg'.split('').map(s => `<path data-s="${s}" class="${(NX_SEG[ch] || '').includes(s) ? 'on' : 'off'}" d="${P[s]}"/>`).join('');
    let row = '', di = 0;
    for (let g = 0; g < cells.groups; g++) {
      if (g) row += `<svg class="nx-dg-col${cells.dim ? ' dim' : ''}" viewBox="0 0 22 100"><rect x="6" y="26" width="10" height="10"/><rect x="6" y="64" width="10" height="10"/></svg>`;
      for (let k = 0; k < 2; k++, di++) row += `<svg class="nx-dg-d" data-dg="${di}" viewBox="0 0 62 100">${segs(cells.digits[di])}</svg>`;
    }
    const pad = o.dgBg ? '0.22em 0.32em' : '0.14em';
    const box = o.dgBg
      ? `background:${dgRgba(dgSafeColor(o.dgBgColor, '#0b1220'), Math.min(100, Math.max(0, o.dgBgOpacity)) / 100)};border-radius:${(o.dgRadius / 100).toFixed(2)}em;${o.dgBorder > 0 ? `border:${(o.dgBorder * 0.012).toFixed(3)}em solid ${dgSafeColor(o.dgBorderColor, '#38bdf8')};` : ''}`
      : 'background:transparent;';
    const vars = `--dg-fill:${fill};--dg-c:${c1};--dg-ghost:${(Math.min(40, o.dgGhost) / 100).toFixed(2)};--dg-stroke:${dgSafeColor(o.dgOutlineColor, '#000000')};--dg-sw:${(o.dgOutline * 2.2).toFixed(1)}`;
    return `<svg class="nx-dg-defs" width="0" height="0" aria-hidden="true"><defs><linearGradient id="${gid}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="100"><stop offset="0" stop-color="${c1}"/><stop offset="1" stop-color="${c2}"/></linearGradient></defs></svg>
      <div class="nx-dg-box" style="padding:${pad};${box}${vars}"><div class="nx-dg-row" style="${o.dgSkew ? `transform:skewX(-${o.dgSkew}deg);` : ''}${filters.length ? `filter:${filters.join(' ')};` : ''}">${row}</div>${cells.ampm ? `<span class="nx-dg-ampm" style="color:${c1}">${cells.ampm}</span>` : ''}</div>`;
  }
  function dgGradientId(w) { return 'nxdg-' + String((w && w.id) || 'w').replace(/[^a-z0-9_-]/gi, ''); }
  function updateDigitalClock(root, w, now) {
    const o = dgOpts(w), cells = dgCells(o, now);
    root.querySelectorAll('svg[data-dg]').forEach(sv => {
      const on = NX_SEG[cells.digits[Number(sv.dataset.dg)]] || '';
      sv.querySelectorAll('path[data-s]').forEach(p => { const want = on.includes(p.dataset.s) ? 'on' : 'off'; if (p.getAttribute('class') !== want) p.setAttribute('class', want); });
    });
    root.querySelectorAll('.nx-dg-col').forEach(c => c.classList.toggle('dim', cells.dim));
    const ap = root.querySelector('.nx-dg-ampm'); if (ap && ap.textContent !== cells.ampm) ap.textContent = cells.ampm;
  }
  // Composer settings block for the digital clock
  function dgSettingsHtml(w) {
    const o = dgOpts(w), now = new Date(2026, 0, 1, 12, 34, 56);
    const col = (id, label, v) => `<div class="comp-field-row"><span class="comp-field-label">${label}</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="${id}" value="${v}"></div></div>`;
    const sl = (id, label, v, min, max, suf) => `<div class="comp-field-row"><span class="comp-field-label">${label}</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="${id}" min="${min}" max="${max}" value="${v}"><span class="cwc-slider-val" id="${id}Val">${v}${suf}</span></div></div>`;
    const sw = (id, label, v) => `<div class="comp-field-row"><span class="comp-field-label">${label}</span><label class="cwc-switch"><input type="checkbox" id="${id}" ${v ? 'checked' : ''}><span class="cwc-switch-slider"></span></label></div>`;
    const presets = DG_PRESETS.map((p, i) => {
      const po = dgOpts({ ...DG_DEFAULTS, ...DG_LOOK_BASE, ...p.set });
      return `<button type="button" class="nx-dg-preset" data-dg-preset="${i}" title="${p.name}"><span class="nxc nxc-digital" style="font-size:22px">${dgMarkup(po, now, 'nxdgp-' + i)}</span><span class="nx-dg-preset-name">${p.name}</span></button>`;
    }).join('');
    return `
          <div class="comp-card-section" id="compClockDigitalBox" style="margin-top:10px;${(w.clockStyle || '') === 'nx-digital' ? '' : 'display:none;'}">
            <div class="comp-card-header"><span class="comp-card-title">🔢 ปรับแต่งตัวเลขดิจิทัล</span></div>
            <div class="comp-card-body">
              <div class="comp-field-label" style="margin-bottom:6px;">ชุดสำเร็จรูป</div>
              <div class="nx-dg-presets">${presets}</div>
              ${col('compDgColor', 'สีตัวเลข', dgSafeColor(o.dgColor, '#ffffff'))}
              ${sw('compDgGradient', 'ไล่สี', o.dgGradient)}
              ${col('compDgColor2', 'สีที่สอง', dgSafeColor(o.dgColor2, '#38bdf8'))}
              ${sl('compDgGlow', 'แสงเรือง', o.dgGlow, 0, 100, '%')}
              ${col('compDgGlowColor', 'สีแสง', dgSafeColor(o.dgGlowColor, '#38bdf8'))}
              ${sl('compDgShadow', 'เงา', o.dgShadow, 0, 100, '%')}
              ${sl('compDgOutline', 'เส้นขอบตัวเลข', o.dgOutline, 0, 6, 'px')}
              ${col('compDgOutlineColor', 'สีเส้นขอบ', dgSafeColor(o.dgOutlineColor, '#000000'))}
              ${sl('compDgGhost', 'ขีดจางที่ไม่ติด', o.dgGhost, 0, 40, '%')}
              ${sl('compDgThick', 'ความหนาขีด', o.dgThick, 6, 14, '')}
              ${sl('compDgSkew', 'ความเอียง', o.dgSkew, 0, 15, '°')}
              ${sw('compDgSeconds', 'แสดงวินาที', o.dgSeconds)}
              ${sw('compDgHour12', 'แบบ 12 ชั่วโมง', o.dgHour12)}
              ${sw('compDgBlink', 'โคลอนกะพริบ', o.dgBlink)}
              ${sw('compDgBg', 'กรอบพื้นหลัง', o.dgBg)}
              ${col('compDgBgColor', 'สีพื้นหลัง', dgSafeColor(o.dgBgColor, '#0b1220'))}
              ${sl('compDgBgOpacity', 'ความทึบพื้นหลัง', o.dgBgOpacity, 0, 100, '%')}
              ${sl('compDgRadius', 'ความโค้งมุม', o.dgRadius, 0, 40, '')}
              ${sl('compDgBorder', 'เส้นกรอบ', o.dgBorder, 0, 6, 'px')}
              ${col('compDgBorderColor', 'สีเส้นกรอบ', dgSafeColor(o.dgBorderColor, '#38bdf8'))}
            </div>
          </div>`;
  }

  // ══ Popup Info (type popup_info, v3.124) ══
  // A bar that pops up on the overlay, as long as its text. Several messages, each shown every N minutes; a front label
  // (text, date, time or both); an optional clock at the right; 30 styles; in/out animations. A text wider than the box
  // shows its start first, then scrolls in a loop until the shown time ends. Every animation here has an end.
  // The editor (index.html Composer) shows a still preview; OBS pages run the schedule.
  const PI_STYLES = [
    ['news', 'ข่าวด่วน'], ['breaking', 'ประกาศด่วน'], ['variety', 'วาไรตี้'], ['neonhud', 'นีออน HUD'], ['minimal', 'มินิมอลขาว'],
    ['mono', 'ขาวดำ'], ['pop', 'ป๊อปพาสเทล'], ['dreamy', 'ฝันหวาน'], ['gothic', 'ชมพูดำ'], ['chrome', 'โครเมียม'],
    ['washi', 'กระดาษสา'], ['retro', 'หน้าต่างย้อนยุค'], ['glass', 'กระจกใส'], ['pixel', 'เกมพิกเซล'], ['terminal', 'เทอร์มินัล'],
    ['sport', 'สปอร์ต'], ['gold', 'หรูหราทอง'], ['candy', 'ลูกกวาด'], ['ocean', 'ทะเล'], ['sunset', 'พระอาทิตย์ตก'],
    ['forest', 'ป่าไม้'], ['comic', 'การ์ตูนช่อง'], ['chalk', 'กระดานดำ'], ['cyber', 'ไซเบอร์'], ['tape', 'เทปกาว'],
    ['ticket', 'ตั๋ว'], ['bubble', 'ฟองสบู่'], ['kraft', 'กระดาษคราฟท์'], ['ledsign', 'ป้ายไฟ LED'], ['royal', 'รอยัล']
  ];
  const PI_ANIMS = [['slide-up', 'เลื่อนขึ้น'], ['slide-down', 'เลื่อนลง'], ['slide-left', 'เลื่อนไปทางซ้าย'], ['slide-right', 'เลื่อนไปทางขวา'],
    ['fade', 'เฟด'], ['zoom', 'ซูม'], ['pop', 'เด้ง'], ['flip', 'พลิก'], ['wipe', 'ปาด'], ['blur', 'เบลอ']];
  const PI_DEFAULT_MESSAGES = () => [
    { id: 'm1', label: 'ประกาศ', text: 'ยินดีต้อนรับสู่ไลฟ์ครับ ฝากกดติดตามด้วยนะ!', every: 10, on: true },
    { id: 'm2', label: 'ตารางไลฟ์', text: 'ไลฟ์ทุกวัน 2 ทุ่ม', every: 15, on: true }
  ];
  const PI_REG = new Map();
  const PI_STATE = new Map();
  const PI_LIVE = new Map();   // Composer hold / demo per widget (OBS pages)
  const piEsc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  function piOpts(w) {
    const msgs = Array.isArray(w.piMessages) ? w.piMessages : PI_DEFAULT_MESSAGES();
    const num = (v, d, lo, hi) => { const n = Number(v); return Number.isFinite(n) ? Math.min(hi, Math.max(lo, n)) : d; };
    const anim = (v, d) => PI_ANIMS.some(a => a[0] === v) ? v : d;
    return {
      messages: msgs.map((m, i) => ({ id: String(m.id || 'm' + (i + 1)), label: String(m.label ?? ''), text: String(m.text ?? ''), every: num(m.every, 10, 1, 1440), on: m.on !== false })),
      style: PI_STYLES.some(s => s[0] === w.piStyle) ? w.piStyle : 'pop',
      labelMode: ['text', 'time', 'date', 'datetime', 'none'].includes(w.piLabelMode) ? w.piLabelMode : 'text',
      clock: ['none', 'time', 'datetime'].includes(w.piClock) ? w.piClock : 'time',
      lang: w.piLang === 'en' ? 'en' : 'th',
      duration: num(w.piDuration, 15, 3, 300),
      animIn: anim(w.piAnimIn, 'slide-up'), animOut: anim(w.piAnimOut, 'slide-down'),
      align: ['left', 'center', 'right'].includes(w.piAlign) ? w.piAlign : 'left',
      font: BP3_WEB_FONTS.includes(w.piFont) ? w.piFont : 'Kanit',
      speed: num(w.piSpeed, 90, 20, 400),
      startAll: w.piStartAll !== false,
      progress: w.piProgress === true,
      progressPx: [1, 2, 3, 4].includes(Number(w.piProgressPx)) ? Number(w.piProgressPx) : 3,
      progressLook: ['white', 'color', 'glow', 'rainbow', 'gaming'].includes(w.piProgressLook) ? w.piProgressLook : 'white',
      progressColor: dgSafeColor(w.piProgressColor, '#38bdf8'),
      countdown: ['number', 'ring'].includes(w.piCountdown) ? w.piCountdown : 'none'
    };
  }
  function piTimeText(kind, now, lang) {
    const p2 = (n) => String(n).padStart(2, '0');
    const time = `${p2(now.getHours())}:${p2(now.getMinutes())}`;
    const en = lang === 'en';
    const date = en ? `${EN_DAYS_SHORT[now.getDay()]} ${now.getDate()} ${EN_MONTHS_SHORT[now.getMonth()]}` : `${THAI_DAYS_SHORT[now.getDay()]} ${now.getDate()} ${THAI_MONTHS_SHORT[now.getMonth()]}`;
    return kind === 'time' ? time : kind === 'date' ? date : `${date} ${time}`;
  }
  const piCountText = (ms) => { const s = Math.max(0, Math.ceil(ms / 1000)); return s >= 60 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : String(s); };
  // one bar; fontPx sets the scale (everything inside is in em)
  function piBarHtml(o, msg, now, fontPx, extraClass = '') {
    const label = o.labelMode === 'none' ? '' : o.labelMode === 'text' ? (msg.label || '') : piTimeText(o.labelMode, now, o.lang);
    ensureWebFont(o.font);
    return `<div class="pi-bar pi-s-${o.style}${extraClass}" style="font-size:${fontPx}px;font-family:'${o.font}',sans-serif">`
      + (label ? `<div class="pi-label"><span data-pi-time="${o.labelMode === 'text' ? '' : o.labelMode}">${piEsc(label)}</span></div>` : '')
      + `<div class="pi-text"><div class="pi-track"><span class="pi-msg">${piEsc(msg.text)}</span></div></div>`
      + (o.clock !== 'none' ? `<div class="pi-clock" data-pi-time="${o.clock}">${piTimeText(o.clock, now, o.lang)}</div>` : '')
      + `</div>`;
  }
  // whole-widget size: 100% = the default 64 px high; width and height scale together
  const piScalePct = (w) => Math.max(50, Math.min(250, Math.round((Number(w.height) || 64) / 64 * 100)));
  const piFontPx = (w) => Math.max(8, Math.round((Number(w.height) || 64) * 0.84 * 0.42));
  function renderPopupInfo(w) {
    PI_REG.set(String(w.id), w);
    const o = piOpts(w);
    const editor = !!document.getElementById('composerCanvasStage');
    const first = o.messages.find(m => m.on && m.text.trim()) || { label: 'ประกาศ', text: 'ข้อความประกาศ' };
    const justify = o.align === 'center' ? 'center' : o.align === 'right' ? 'flex-end' : 'flex-start';
    // OBS pages get an empty host: the schedule puts the bar in it only while a message is up.
    // A held or demo bar is put back at once after a redraw (no flicker while the owner edits).
    if (!editor && PI_LIVE.has(String(w.id))) setTimeout(piTick, 0);
    return `<div class="composer-widget-inner widget-type-popup-info pi-host" data-pi="${piEsc(w.id)}" style="justify-content:${justify}">`
      + (editor ? `<div class="pi-static">${piBarHtml(o, first, new Date(), piFontPx(w))}</div>` : '') + `</div>`;
  }
  const PI_KF = {
    'slide-up': [{ transform: 'translateY(130%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    'slide-down': [{ transform: 'translateY(-130%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    'slide-left': [{ transform: 'translateX(60%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    'slide-right': [{ transform: 'translateX(-60%)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    fade: [{ opacity: 0 }, { opacity: 1 }],
    zoom: [{ transform: 'scale(.6)', opacity: 0 }, { transform: 'none', opacity: 1 }],
    pop: [{ transform: 'scale(.3)', opacity: 0 }, { transform: 'scale(1.06)', opacity: 1, offset: .7 }, { transform: 'none', opacity: 1 }],
    flip: [{ transform: 'perspective(600px) rotateX(90deg)', opacity: 0 }, { transform: 'perspective(600px) rotateX(0)', opacity: 1 }],
    wipe: [{ clipPath: 'inset(-30% 100% -80% 0)' }, { clipPath: 'inset(-30% -10% -80% -10%)' }],   // loose edges keep shadows and the countdown line
    blur: [{ filter: 'blur(14px)', opacity: 0 }, { filter: 'blur(0)', opacity: 1 }]
  };
  // a slide is named by the way it moves: "up" comes in from below and goes out over the top
  const PI_OPPOSITE = { 'slide-up': 'slide-down', 'slide-down': 'slide-up', 'slide-left': 'slide-right', 'slide-right': 'slide-left' };
  function piAnimate(el, kind, dir) {
    const kf = PI_KF[dir === 'out' && PI_OPPOSITE[kind] ? PI_OPPOSITE[kind] : kind] || PI_KF.fade;
    return el.animate(kf, { duration: dir === 'in' ? 550 : 450, easing: dir === 'in' ? 'cubic-bezier(.2,.8,.2,1)' : 'cubic-bezier(.5,0,.8,.2)', direction: dir === 'in' ? 'normal' : 'reverse', fill: 'both' });
  }
  // a text wider than its space: start shown first, then a seamless loop until `until` (finite number of rounds)
  function piStartMarquee(bar, o, until) {
    const box = bar.querySelector('.pi-text'), track = bar.querySelector('.pi-track'), msg = bar.querySelector('.pi-msg');
    if (!box || !track || !msg || track.dataset.marquee) return;
    const bcs = getComputedStyle(box);
    const over = msg.scrollWidth - (box.clientWidth - parseFloat(bcs.paddingLeft) - parseFloat(bcs.paddingRight));
    if (over <= 2) return;
    track.dataset.marquee = '1';
    const gap = Math.round(parseFloat(getComputedStyle(bar).fontSize) * 3);
    const copy = msg.cloneNode(true); copy.classList.add('pi-copy'); copy.style.marginLeft = gap + 'px'; track.appendChild(copy);
    const dist = msg.scrollWidth + gap, period = dist / o.speed * 1000, hold = 2000;
    const left = until - Date.now() - hold;
    if (left <= 300) return;
    const rounds = Math.max(1, Math.ceil(left / period));
    track.animate([{ transform: 'translateX(0)' }, { transform: `translateX(-${dist}px)` }], { duration: period, delay: hold, iterations: rounds, easing: 'linear' });
  }
  function piShow(host, w, o, msg, until, animateIn, total) {
    let bar = host.querySelector('.pi-live');
    if (bar) bar.remove();
    // .pi-live holds the bar and, when switched on, the countdown line under it; both come and go together
    total = total || o.duration * 1000;   // the whole show time; the line and ring measure against it
    const fp = piFontPx(w), left = until - Date.now(), from = Math.max(0, Math.min(1, left / total));
    host.insertAdjacentHTML('beforeend', `<div class="pi-live" style="font-size:${fp}px">${piBarHtml(o, msg, new Date(), fp)}</div>`);
    bar = host.querySelector('.pi-live');
    bar.dataset.mid = msg.id;
    bar.dataset.until = String(until);
    bar.dataset.total = String(total);
    const inner = bar.querySelector('.pi-bar');
    // countdown at the far right (after the clock), as seconds or a ring
    if (o.countdown === 'ring') inner.insertAdjacentHTML('beforeend', '<div class="pi-clock pi-count pi-count-ring"><svg viewBox="0 0 36 36"><circle class="pi-ring-bg" cx="18" cy="18" r="14" pathLength="100"/><circle class="pi-ring-arc" cx="18" cy="18" r="14" pathLength="100" transform="rotate(-90 18 18)"/></svg></div>');
    else if (o.countdown === 'number') inner.insertAdjacentHTML('beforeend', `<div class="pi-clock pi-count" data-pi-count>${piCountText(left)}</div>`);
    // thin line along the bottom edge of the bar
    if (o.progress) inner.insertAdjacentHTML('beforeend', `<div class="pi-progress pi-pl-${o.progressLook}" style="height:${o.progressPx}px;--pi-pc:${o.progressColor}"><i></i></div>`);   // grows upward, stays inside the bar
    if (animateIn) piAnimate(bar, o.animIn, 'in');
    if (left > 0) {   // both shrink to nothing exactly when the show time ends (finite)
      const line = bar.querySelector('.pi-progress > i'), arc = bar.querySelector('.pi-ring-arc');
      // cut from the right (not squeezed), so rainbow colours stay in place while it shrinks
      if (line) line.animate([{ clipPath: `inset(0 ${(100 - from * 100).toFixed(2)}% 0 0)` }, { clipPath: 'inset(0 100% 0 0)' }], { duration: left, easing: 'linear', fill: 'forwards' });
      if (line && o.progressLook === 'gaming') {   // colours run along the line only while the bar is up (finite rounds)
        const gw = Math.max(60, Math.round(line.parentElement.offsetWidth / 2)), per = 1600;
        line.style.backgroundSize = `${gw}px 100%`;
        line.animate([{ backgroundPosition: '0 0' }, { backgroundPosition: `${gw}px 0` }], { duration: per, iterations: Math.max(1, Math.ceil(left / per)), easing: 'linear' });
      }
      if (arc) arc.animate([{ strokeDashoffset: String(100 - from * 100) }, { strokeDashoffset: '100' }], { duration: left, easing: 'linear', fill: 'forwards' });
    }
    requestAnimationFrame(() => piStartMarquee(bar, o, until));
    return bar;
  }
  function piHide(bar, o, done) {
    if (!bar || bar.dataset.leaving) return;
    bar.dataset.leaving = '1';
    bar.querySelectorAll('.pi-track').forEach(t => t.getAnimations().forEach(a => a.pause()));
    const a = piAnimate(bar, o.animOut, 'out');
    a.onfinish = () => { bar.remove(); if (done) done(); };
  }
  function piTickTimes(root, o, now) {
    root.querySelectorAll('[data-pi-count]').forEach(n => { const l = n.closest('.pi-live'); if (!l) return; const v = piCountText(Number(l.dataset.until) - Date.now()); if (n.textContent !== v) n.textContent = v; });
    root.querySelectorAll('[data-pi-time]').forEach(n => { const k = n.dataset.piTime; if (!k) return; const v = piTimeText(k, now, o.lang); if (n.textContent !== v) n.textContent = v; });
  }
  // Composer -> OBS straight over the overlay relay (about 0.25 s, no layout save in between):
  //  hold: while the settings are open, OBS shows the bar standing still with the newest settings (expires by itself);
  //  demo: the bar pops in on OBS for 10 s, then leaves.
  const PI_DEMO_MS = 10000, PI_HOLD_MS = 10000;
  function piSend(w, kind, extra = {}) {
    const p = { kind, id: String(w.id), w: JSON.parse(JSON.stringify(w)), ...extra };
    try { if (window.BP3Transport) window.BP3Transport.publish('POPUP_INFO', p); else if (window.BP3_BUS) window.BP3_BUS.emit('POPUP_INFO', p); } catch (e) { /* OBS page not reachable */ }
  }
  // the messages typed last are kept in the layout (widgetMemory), so a Popup Info deleted and added again keeps them
  function piRemember(w) {
    if (!w || !Array.isArray(w.piMessages)) return;
    state.widgetMemory = state.widgetMemory || {};
    state.widgetMemory.popup_info = { piMessages: JSON.parse(JSON.stringify(w.piMessages)) };
  }
  function piRemembered() {
    const m = state.widgetMemory && state.widgetMemory.popup_info;
    return m && Array.isArray(m.piMessages) && m.piMessages.length ? JSON.parse(JSON.stringify(m.piMessages)) : null;
  }
  let piHoldTimer = 0, piHoldW = null;
  function piHoldPing(w) {
    piHoldW = w;
    piSend(w, 'hold', { until: Date.now() + PI_HOLD_MS });
    if (piHoldTimer) return;
    piHoldTimer = setInterval(() => {   // keep it up while this widget's settings stay open; stop as soon as they close
      const open = piHoldW && document.querySelector(`#piMsgList[data-pi-id="${CSS.escape(String(piHoldW.id))}"]`);
      if (open) { piSend(piHoldW, 'hold', { until: Date.now() + PI_HOLD_MS }); return; }
      if (piHoldW) piSend(piHoldW, 'hold', { until: 0 });
      clearInterval(piHoldTimer); piHoldTimer = 0; piHoldW = null;
    }, 3000);
  }
  // editor: play one message in the canvas preview (does not touch the OBS schedule)
  function piPreview(wid, mid, ms) {
    const w = PI_REG.get(String(wid)); if (!w) return;
    const host = document.querySelector(`#composerCanvasStage .pi-host[data-pi="${CSS.escape(String(wid))}"]`); if (!host) return;
    const o = piOpts(w), msg = o.messages.find(m => m.id === mid) || o.messages.find(m => m.on) || o.messages[0]; if (!msg) return;
    clearTimeout(host._piTimer);
    host.classList.add('pi-previewing');
    const total = ms || Math.min(o.duration, 12) * 1000, until = Date.now() + total;
    const bar = piShow(host, w, o, msg, until, true, total);
    host._piTimer = setTimeout(() => { const now = host.querySelector('.pi-live') || bar; piHide(now, piOpts(PI_REG.get(String(wid)) || w), () => host.classList.remove('pi-previewing')); }, until - Date.now());
  }
  // editor: a bar that is up takes the new settings at once; its countdown carries on from where it was
  function piRestyle(w) {
    const host = document.querySelector(`#composerCanvasStage .pi-host[data-pi="${CSS.escape(String(w.id))}"]`); if (!host) return;
    const bar = host.querySelector('.pi-live'); if (!bar || bar.dataset.leaving) return;
    const until = Number(bar.dataset.until) || 0; if (until <= Date.now()) return;
    const o = piOpts(w), msg = o.messages.find(m => m.id === bar.dataset.mid) || o.messages.find(m => m.on) || o.messages[0]; if (!msg) return;
    piShow(host, w, o, msg, until, false, Number(bar.dataset.total) || 0);
  }
  window.BP3PopupInfoPreview = piPreview;
  // what the Composer sent (hold / demo), per widget; old or far-future times are ignored
  window.addEventListener('bp3:remote-event', (e) => {
    const it = e.detail; if (!it || it.event !== 'POPUP_INFO' || document.getElementById('composerCanvasStage')) return;
    const p = it.payload || {}, id = String(p.id || ''), now = Date.now();
    if (!id || !p.w || typeof p.w !== 'object') return;
    const lv = PI_LIVE.get(id) || {};
    if (p.kind === 'hold') {
      // v3.145: OBS no longer shows a still bar while the settings are open (the owner: it must stay hidden);
      // the ping only brings new settings to a Demo / test bar that is up
      lv.hold = null;
      if (lv.demo && lv.demo.started && !lv.demo.leaving && JSON.stringify(lv.demo.w) !== JSON.stringify(p.w)) { lv.demo.w = p.w; lv.demo.restyle = true; }
    } else if (p.kind === 'demo') {
      const until = Math.min(Number(p.until) || 0, now + PI_DEMO_MS + 2000);
      if (until > now) lv.demo = { w: p.w, mid: String(p.mid || ''), until, total: PI_DEMO_MS };
    } else return;
    PI_LIVE.set(id, lv);
    piTick();
  });
  // OBS: hold and demo come first; the schedule waits while either is up. Returns true when it handled the host.
  function piLiveTick(host, id, now, d) {
    const lv = PI_LIVE.get(id); if (!lv) return false;
    const pause = () => { const st = PI_STATE.get(id); if (st) { st.showing = null; st.nextFree = now + 1500; } };
    const first = (o, mid) => o.messages.find(m => m.id === mid && m.text.trim()) || o.messages.find(m => m.on && m.text.trim()) || o.messages.find(m => m.text.trim());
    const dm = lv.demo;
    if (dm) {
      const o = piOpts(dm.w);
      if (!dm.started) {   // pop in now; whatever was on screen goes
        dm.started = true;
        host.querySelectorAll('.pi-live').forEach(n => n.remove());
        const msg = first(o, dm.mid);
        if (!msg) { lv.demo = null; return false; }
        dm.msg = msg; piShow(host, dm.w, o, msg, dm.until, true, dm.total);
      }
      if (dm.restyle && now < dm.until) {   // new settings while it is up: same message, same end time, no entrance
        dm.restyle = false;
        dm.msg = o.messages.find(m => m.id === dm.msg.id) || dm.msg;
        piShow(host, dm.w, o, dm.msg, dm.until, false, dm.total);
      }
      const bar = host.querySelector('.pi-live:not(.pi-hold)');
      if (now < dm.until) {
        if (!bar) piShow(host, dm.w, o, dm.msg, dm.until, false, dm.total); else piTickTimes(bar, o, d);
      } else if (!dm.leaving) {
        dm.leaving = true;
        const done = () => { if (lv.demo === dm) lv.demo = null; lv.gap = Date.now() + 1200; };
        if (bar) piHide(bar, o, done); else done();
      }
      pause(); return true;
    }
    const hd = lv.hold;
    if (hd && now < hd.until) {
      if (lv.gap && now < lv.gap) { pause(); return true; }   // a short pause after a demo leaves
      const o = piOpts(hd.w), msg = first(o, '');
      const key = JSON.stringify([hd.w.piMessages, hd.w.piStyle, hd.w.piLabelMode, hd.w.piClock, hd.w.piLang, hd.w.piAlign, hd.w.piFont, hd.w.height, hd.w.width]);
      let el = host.querySelector('.pi-hold');
      host.querySelectorAll('.pi-live:not(.pi-hold)').forEach(n => n.remove());
      if (!msg) { if (el) el.remove(); pause(); return true; }
      if (!el || el.dataset.key !== key) {
        if (el) el.remove();
        const fp = piFontPx(hd.w);
        host.style.justifyContent = o.align === 'center' ? 'center' : o.align === 'right' ? 'flex-end' : 'flex-start';
        host.insertAdjacentHTML('beforeend', `<div class="pi-live pi-hold" style="font-size:${fp}px">${piBarHtml(o, msg, d, fp)}</div>`);
        el = host.querySelector('.pi-hold'); el.dataset.key = key;
      } else piTickTimes(el, o, d);
      pause(); return true;
    }
    host.querySelectorAll('.pi-hold').forEach(n => n.remove());
    if (hd) lv.hold = null;
    if (!lv.hold && !lv.demo) PI_LIVE.delete(id);
    return false;
  }
  // OBS pages: the schedule, one state per widget, checked twice a second
  function piTick() {
    const now = Date.now(), d = new Date(now);
    if (document.getElementById('composerCanvasStage')) {   // editor: keep the preview clock right
      document.querySelectorAll('#composerCanvasStage .pi-host').forEach(h => { const w = PI_REG.get(h.dataset.pi); if (w) piTickTimes(h, piOpts(w), d); });
      return;
    }
    document.querySelectorAll('.pi-host[data-pi]').forEach(host => {
      const id = host.dataset.pi, w = PI_REG.get(id); if (!w) return;
      if (piLiveTick(host, id, now, d)) return;
      const o = piOpts(w);
      let st = PI_STATE.get(id);
      if (!st) {
        st = { last: {}, queue: [], showing: null, nextFree: now + 1500, testAt: Number(w.piTest && w.piTest.at) || 0 };
        o.messages.forEach(m => { st.last[m.id] = now; if (o.startAll && m.on && m.text.trim()) st.queue.push(m.id); });
        PI_STATE.set(id, st);
      }
      const live = o.messages.filter(m => m.on && m.text.trim());
      live.forEach(m => {
        if (st.last[m.id] === undefined) st.last[m.id] = now;
        const waiting = st.queue.includes(m.id) || (st.showing && st.showing.mid === m.id);
        if (!waiting && now - st.last[m.id] >= m.every * 60000) st.queue.push(m.id);
      });
      const t = w.piTest;
      if (t && Number(t.at) > st.testAt && now - Number(t.at) < 60000) {
        st.testAt = Number(t.at);
        st.queue = [String(t.id), ...st.queue.filter(x => x !== String(t.id))];
        if (st.showing) st.showing.until = Math.min(st.showing.until, now);
        st.nextFree = 0;
      }
      if (st.showing) {
        const bar = host.querySelector('.pi-live');
        if (!bar && !st.showing.leaving) {   // the host was redrawn: put the bar back without playing the entrance again
          const msg = o.messages.find(m => m.id === st.showing.mid);
          if (msg) piShow(host, w, o, msg, st.showing.until, false);
        }
        if (bar) piTickTimes(bar, o, d);
        if (now >= st.showing.until && !st.showing.leaving) {
          st.showing.leaving = true;
          const done = () => { st.showing = null; st.nextFree = Date.now() + 1500; };
          if (bar) piHide(bar, o, done); else done();
        }
        return;
      }
      if (now < st.nextFree || !st.queue.length) return;
      const mid = st.queue.shift(), msg = o.messages.find(m => m.id === mid);
      if (!msg || !msg.text.trim()) return;
      st.last[mid] = now;
      st.showing = { mid, until: now + o.duration * 1000 };
      piShow(host, w, o, msg, st.showing.until, true);
    });
  }
  setInterval(piTick, 500);
  // settings tile previews and the panel
  function piSettingsHtml(w) {
    const o = piOpts(w), now = new Date();
    const page = Math.max(0, Math.min(2, Math.floor(PI_STYLES.findIndex(s => s[0] === o.style) / 10)));
    const opt = (list, cur) => list.map(([v, n]) => `<option value="${v}" ${cur === v ? 'selected' : ''}>${n}</option>`).join('');
    const msgs = o.messages.map((m, i) => `
            <div class="pi-msg-card${m.on ? '' : ' off'}" data-pi-row="${i}">
              <div class="pi-msg-top">
                <label class="cwc-switch" title="เปิดใช้ข้อความนี้"><input type="checkbox" data-pi-f="on" ${m.on ? 'checked' : ''}><span class="cwc-switch-slider"></span></label>
                <input type="text" class="cwc-input pi-in-label" data-pi-f="label" value="${piEsc(m.label)}" placeholder="ป้าย" maxlength="24">
                <span class="pi-every">ทุก <input type="number" class="cwc-input pi-in-every" data-pi-f="every" value="${m.every}" min="1" max="1440"> นาที</span>
                <button type="button" class="pi-btn" data-pi-act="test" title="ขึ้นจอทดสอบ">▶</button>
                <button type="button" class="pi-btn danger" data-pi-act="del" title="ลบข้อความนี้">🗑</button>
              </div>
              <textarea class="cwc-input pi-in-text" data-pi-f="text" rows="2" placeholder="พิมพ์ข้อความประกาศ">${piEsc(m.text)}</textarea>
            </div>`).join('');
    const tiles = PI_STYLES.map(([id, name], i) => `
              <button type="button" class="pi-style-tile${o.style === id ? ' active' : ''}" data-pi-style="${id}" data-pi-page="${Math.floor(i / 10)}" style="${Math.floor(i / 10) === page ? '' : 'display:none'}">
                <span class="pi-tile-stage">${piBarHtml({ ...o, style: id, clock: 'time' }, { label: 'ประกาศ', text: 'ไลฟ์คืนนี้ 2 ทุ่ม!' }, now, 11)}</span>
                <span class="pi-tile-name">${name}</span>
              </button>`).join('');
    return `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">📝 ข้อความประกาศ</span></div>
          <div class="comp-card-body">
            <div class="pi-demo-row"><button type="button" class="pi-demo-btn" id="piDemo" title="เด้งขึ้นจอ OBS 10 วินาทีแล้วหายไป">▶ Demo</button>
              <span class="pi-hint">ระหว่างตั้งค่า แถบจะแสดงนิ่งๆ บนจอ OBS ให้เห็นทุกการเปลี่ยนแปลง</span></div>
            <div class="pi-hint">แต่ละข้อความขึ้นเองตามเวลาที่ตั้ง กด ▶ เพื่อขึ้นจอทดสอบทันที</div>
            <div id="piMsgList" data-pi-id="${piEsc(w.id)}">${msgs}</div>
            <button type="button" class="pi-add" id="piAddMsg">➕ เพิ่มข้อความ</button>
          </div>
        </div>
        <div class="comp-card-section" style="margin-top:10px;">
          <div class="comp-card-header"><span class="comp-card-title">🎨 สไตล์แถบ</span></div>
          <div class="comp-card-body">
            <div class="pi-style-grid" id="piStyleGrid">${tiles}</div>
            <div class="pi-pager" id="piPager">${[0, 1, 2].map(p => `<button type="button" class="pi-page-btn${p === page ? ' active' : ''}" data-pi-goto="${p}">${p + 1}</button>`).join('')}</div>
          </div>
        </div>
        <div class="comp-card-section" style="margin-top:10px;">
          <div class="comp-card-header"><span class="comp-card-title">🏷 ป้ายด้านหน้าและนาฬิกา</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row"><span class="comp-field-label">ป้ายด้านหน้า</span><select class="cwc-select" id="piLabelMode">${opt([['text', 'ข้อความป้าย'], ['time', 'เวลา'], ['date', 'วันที่'], ['datetime', 'วันที่และเวลา'], ['none', 'ไม่แสดง']], o.labelMode)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">นาฬิกาด้านขวา</span><select class="cwc-select" id="piClock">${opt([['time', 'เวลา'], ['datetime', 'วันที่และเวลา'], ['none', 'ไม่แสดง']], o.clock)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">นับถอยหลังด้านขวา</span><select class="cwc-select" id="piCountdown">${opt([['none', 'ไม่แสดง'], ['number', 'ตัวเลข'], ['ring', 'วงกลม']], o.countdown)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">ภาษาวันที่</span><select class="cwc-select" id="piLang">${opt([['th', 'ไทย'], ['en', 'English']], o.lang)}</select></div>
          </div>
        </div>
        <div class="comp-card-section" style="margin-top:10px;">
          <div class="comp-card-header"><span class="comp-card-title">✨ การแสดงผล</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row"><span class="comp-field-label">ท่าเข้า</span><select class="cwc-select" id="piAnimIn">${opt(PI_ANIMS, o.animIn)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">ท่าออก</span><select class="cwc-select" id="piAnimOut">${opt(PI_ANIMS, o.animOut)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">แสดงนาน</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="piDuration" min="3" max="120" value="${o.duration}"><span class="cwc-slider-val" id="piDurationVal">${o.duration} วิ</span></div></div>
            <div class="comp-field-row"><span class="comp-field-label">ความเร็วตัววิ่ง</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="piSpeed" min="20" max="400" value="${o.speed}"><span class="cwc-slider-val" id="piSpeedVal">${o.speed}</span></div></div>
            <div class="comp-field-row"><span class="comp-field-label">ขนาดทั้งอัน</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="piScale" min="50" max="250" step="5" value="${piScalePct(w)}"><span class="cwc-slider-val" id="piScaleVal">${piScalePct(w)}%</span></div></div>
            <div class="comp-field-row"><span class="comp-field-label">ตำแหน่งแถบ</span><select class="cwc-select" id="piAlign">${opt([['left', 'ชิดซ้าย'], ['center', 'กึ่งกลาง'], ['right', 'ชิดขวา']], o.align)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">ฟอนต์</span><select class="cwc-select" id="piFont">${BP3_WEB_FONTS.map(f => `<option value="${f}" ${o.font === f ? 'selected' : ''}>${f}</option>`).join('')}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">หลอดนับถอยหลังใต้แถบ</span><label class="cwc-switch"><input type="checkbox" id="piProgress" ${o.progress ? 'checked' : ''}><span class="cwc-switch-slider"></span></label></div>
            <div id="piProgressBox" style="${o.progress ? '' : 'display:none'}">
              <div class="comp-field-row"><span class="comp-field-label">ความหนาเส้น</span><select class="cwc-select" id="piProgressPx">${opt([['1', '1px'], ['2', '2px'], ['3', '3px'], ['4', '4px']], String(o.progressPx))}</select></div>
              <div class="comp-field-row"><span class="comp-field-label">ลักษณะเส้น</span><select class="cwc-select" id="piProgressLook">${opt([['white', 'ขาว'], ['color', 'สีที่เลือก'], ['glow', 'เรืองแสง'], ['rainbow', 'สายรุ้ง'], ['gaming', 'เกมมิ่ง']], o.progressLook)}</select></div>
              <div class="comp-field-row" id="piProgressColorRow" style="${['color', 'glow'].includes(o.progressLook) ? '' : 'display:none'}"><span class="comp-field-label">สีเส้น</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="piProgressColor" value="${o.progressColor}"></div></div>
            </div>
            <div class="comp-field-row"><span class="comp-field-label">เปิดจอแล้วแสดงทุกข้อความหนึ่งรอบ</span><label class="cwc-switch"><input type="checkbox" id="piStartAll" ${o.startAll ? 'checked' : ''}><span class="cwc-switch-slider"></span></label></div>
            <div class="pi-hint">ความสูงของวิดเจ็ตกำหนดขนาดแถบ ความกว้างคือความยาวสูงสุด ข้อความที่ยาวกว่านั้นจะวิ่งวนจนหมดเวลา</div>
          </div>
        </div>`;
  }
  function piBindSettings(w, redraw, save) {
    const commit = (panel) => { redraw(); piRemember(w); save(); piRestyle(w); piHoldPing(w); if (panel) renderWidgetCustomizerPanel(w.id); };
    piHoldPing(w);   // settings open: OBS shows the bar standing still
    [700, 1600].forEach(ms => setTimeout(() => { if (document.querySelector(`#piMsgList[data-pi-id="${CSS.escape(String(w.id))}"]`)) piHoldPing(w); }, ms));   // again soon, in case an OBS page missed the first one
    const demo = (mid) => {
      piSend(w, 'demo', { mid: mid || '', until: Date.now() + PI_DEMO_MS });
      setTimeout(() => piPreview(w.id, mid, PI_DEMO_MS), 60);
    };
    document.getElementById('piDemo')?.addEventListener('click', (e) => { compBtnDone(e.currentTarget, '✅ ส่งขึ้นจอแล้ว'); demo(''); });
    const msgs = () => { if (!Array.isArray(w.piMessages)) w.piMessages = PI_DEFAULT_MESSAGES(); return w.piMessages; };
    document.querySelectorAll('#piMsgList [data-pi-row]').forEach(row => {
      const i = Number(row.dataset.piRow);
      row.querySelectorAll('[data-pi-f]').forEach(inp => {
        const f = inp.dataset.piF;
        const apply = () => {
          const m = msgs()[i]; if (!m) return;
          if (f === 'on') { m.on = inp.checked; row.classList.toggle('off', !inp.checked); }
          else if (f === 'every') { const n = Math.round(Number(inp.value)); if (!(n >= 1)) return; m.every = Math.min(1440, n); }
          else m[f] = inp.value;
          commit(false);
        };
        inp.addEventListener(f === 'on' ? 'change' : 'input', apply);
      });
      row.querySelector('[data-pi-act="del"]')?.addEventListener('click', () => { msgs().splice(i, 1); commit(true); });
      row.querySelector('[data-pi-act="test"]')?.addEventListener('click', () => {
        const m = msgs()[i]; if (!m || !String(m.text || '').trim()) return;
        demo(String(m.id));   // straight to OBS, no layout save in between
      });
    });
    document.getElementById('piAddMsg')?.addEventListener('click', () => {
      const list = msgs(); let n = list.length + 1; while (list.some(m => m.id === 'm' + n)) n++;
      list.push({ id: 'm' + n, label: 'ประกาศ', text: '', every: 10, on: true });
      commit(true);
      setTimeout(() => { const all = document.querySelectorAll('#piMsgList .pi-in-text'); all[all.length - 1]?.focus(); }, 50);
    });
    document.querySelectorAll('#piStyleGrid [data-pi-style]').forEach(b => b.addEventListener('click', () => {
      w.piStyle = b.dataset.piStyle;
      document.querySelectorAll('#piStyleGrid .pi-style-tile').forEach(x => x.classList.toggle('active', x === b));
      commit(false);
    }));
    document.querySelectorAll('#piPager [data-pi-goto]').forEach(b => b.addEventListener('click', () => {
      const p = b.dataset.piGoto;
      document.querySelectorAll('#piStyleGrid .pi-style-tile').forEach(t => { t.style.display = t.dataset.piPage === p ? '' : 'none'; });
      document.querySelectorAll('#piPager .pi-page-btn').forEach(x => x.classList.toggle('active', x === b));
    }));
    const sel = (id, key) => document.getElementById(id)?.addEventListener('change', (e) => { w[key] = e.target.value; commit(false); });
    sel('piLabelMode', 'piLabelMode'); sel('piClock', 'piClock'); sel('piLang', 'piLang'); sel('piAnimIn', 'piAnimIn'); sel('piAnimOut', 'piAnimOut'); sel('piAlign', 'piAlign'); sel('piFont', 'piFont'); sel('piCountdown', 'piCountdown');
    document.getElementById('piCountdown')?.addEventListener('change', () => setTimeout(() => piPreview(w.id), 60));
    document.getElementById('piAnimIn')?.addEventListener('change', () => piPreview(w.id));
    const rng = (id, key, suf) => document.getElementById(id)?.addEventListener('input', (e) => { w[key] = Number(e.target.value); const l = document.getElementById(id + 'Val'); if (l) l.textContent = e.target.value + suf; commit(false); });
    rng('piDuration', 'piDuration', ' วิ'); rng('piSpeed', 'piSpeed', '');
    document.getElementById('piScale')?.addEventListener('input', (e) => {   // the bar keeps its bottom line and the side it is aligned to
      const pct = Number(e.target.value), oh = Number(w.height) || 64, ow = Number(w.width) || 1100;
      const nh = Math.round(64 * pct / 100), nw = Math.min(CANVAS_WIDTH, Math.max(80, Math.round(ow * nh / oh)));
      if (nh === oh) return;
      const al = w.piAlign || 'left', x = Number(w.x) || 0, y = Number(w.y) || 0;
      const nx = Math.round(al === 'center' ? x + (ow - nw) / 2 : al === 'right' ? x + ow - nw : x);
      w.x = Math.max(0, Math.min(CANVAS_WIDTH - nw, nx));   // never pushed off the screen
      w.y = Math.max(0, Math.min(CANVAS_HEIGHT - nh, Math.round(y + oh - nh)));
      w.width = w.w = nw; w.height = w.h = nh;
      const l = document.getElementById('piScaleVal'); if (l) l.textContent = pct + '%';
      commit(false);
    });
    document.getElementById('piStartAll')?.addEventListener('change', (e) => { w.piStartAll = e.target.checked; commit(false); });
    document.getElementById('piProgress')?.addEventListener('change', (e) => { w.piProgress = e.target.checked; const r = document.getElementById('piProgressBox'); if (r) r.style.display = e.target.checked ? '' : 'none'; commit(false); setTimeout(() => piPreview(w.id), 60); });
    document.getElementById('piProgressPx')?.addEventListener('change', (e) => { w.piProgressPx = Number(e.target.value); commit(false); setTimeout(() => piPreview(w.id), 60); });
    document.getElementById('piProgressLook')?.addEventListener('change', (e) => {
      w.piProgressLook = e.target.value;
      const r = document.getElementById('piProgressColorRow'); if (r) r.style.display = ['color', 'glow'].includes(e.target.value) ? '' : 'none';
      commit(false); setTimeout(() => piPreview(w.id), 60);
    });
    document.getElementById('piProgressColor')?.addEventListener('input', (e) => { w.piProgressColor = e.target.value; commit(false); });
    document.getElementById('piProgressColor')?.addEventListener('change', () => piPreview(w.id));
  }

  // ══ Event List (type event_list, v3.124) ══
  // Supporters on screen: the latest events (newest first) or the top supporters by a running total.
  // Names come from the app's own saved list (/api/event-list, event_list.json), kept apart from the home page's
  // activity list. Shown all the time, or in rounds like Popup Info. Every animation is finite; nothing shows when empty.
  const EL_STYLES = [
    ['plain', 'เพลน'], ['glass', 'กระจกใส'], ['dark', 'ดำเรียบ'], ['neon', 'นีออน'], ['pastel', 'พาสเทล'], ['gold', 'หรูหราทอง'],
    ['cyber', 'ไซเบอร์'], ['paper', 'กระดาษ'], ['candy', 'ลูกกวาด'], ['ocean', 'ทะเล'], ['sunset', 'พระอาทิตย์ตก'], ['terminal', 'เทอร์มินัล'],
    ['comic', 'การ์ตูน'], ['royal', 'รอยัล'], ['minimal', 'มินิมอลขาว'], ['sport', 'สปอร์ต']
  ];
  const EL_TYPES = [['donation', 'โดเนท'], ['superchat', 'Super Chat'], ['sub', 'ซับ / สมาชิก'], ['giftsub', 'ซับของขวัญ'], ['bits', 'Bits / KICKs'],
    ['balloon', 'บอลลูน'], ['raid', 'Raid'], ['follow', 'ผู้ติดตามใหม่']];
  const EL_FIELDS = [['icon', 'ไอคอน'], ['type', 'ชนิดอีเวนต์'], ['amount', 'ยอด / จำนวน'], ['platform', 'แพลตฟอร์ม'], ['message', 'ข้อความ'], ['time', 'เวลาที่ผ่านมา'], ['rank', 'อันดับ']];
  const EL_TOPS = [['donate', 'ยอดโดเนทรวม'], ['gift', 'ซับของขวัญรวม'], ['subs', 'จำนวนครั้งที่ซับ'], ['bits', 'Bits / KICKs รวม'], ['balloon', 'บอลลูนรวม'], ['times', 'สนับสนุนบ่อยที่สุด']];
  const EL_DEFAULT_FIELDS = { icon: true, type: true, amount: true, platform: false, message: false, time: false, rank: true };
  const elEn = () => !!(window.BP3I18N && window.BP3I18N.lang === 'en');
  const elW = (th, en) => elEn() ? en : th;
  const elFmt = (n) => Number(n || 0).toLocaleString('en-US', { maximumFractionDigits: 2 });
  function elOpts(w) {
    const num = (v, d, lo, hi) => { const n = Number(v); return Number.isFinite(n) ? Math.min(hi, Math.max(lo, Math.round(n))) : d; };
    const anim = (v, d) => PI_ANIMS.some(a => a[0] === v) ? v : d;
    const types = {}; EL_TYPES.forEach(([k]) => { types[k] = !(w.elTypes && w.elTypes[k] === false); });
    const fields = {}; EL_FIELDS.forEach(([k]) => { fields[k] = w.elFields && typeof w.elFields[k] === 'boolean' ? w.elFields[k] : EL_DEFAULT_FIELDS[k]; });
    return {
      mode: w.elMode === 'top' ? 'top' : 'recent',
      topBy: EL_TOPS.some(t => t[0] === w.elTopBy) ? w.elTopBy : 'donate',
      count: num(w.elCount, 5, 1, 10), types, fields,
      layout: w.elLayout === 'horizontal' ? 'horizontal' : 'vertical',
      style: EL_STYLES.some(s => s[0] === w.elStyle) ? w.elStyle : 'glass',
      titleOn: w.elTitleOn !== false, title: String(w.elTitle ?? 'ขอบคุณผู้สนับสนุน').slice(0, 60),
      align: ['left', 'center', 'right'].includes(w.elAlign) ? w.elAlign : 'left',
      font: BP3_WEB_FONTS.includes(w.elFont) ? w.elFont : 'Kanit',
      size: num(w.elSize, 22, 10, 60),
      nameColor: dgSafeColor(w.elNameColor, '#ffffff'), textColor: dgSafeColor(w.elTextColor, '#e2e8f0'), shadow: w.elShadow !== false,
      show: w.elShow === 'timed' ? 'timed' : 'always',
      every: num(w.elEvery, 5, 1, 240), duration: num(w.elDuration, 15, 3, 300), onNew: w.elOnNew !== false,
      animIn: anim(w.elAnimIn, 'slide-right'), animOut: anim(w.elAnimOut, 'fade'),
      progress: w.elProgress === true,
      progressPx: [1, 2, 3, 4].includes(Number(w.elProgressPx)) ? Number(w.elProgressPx) : 3,
      progressLook: ['white', 'color', 'glow', 'rainbow', 'gaming'].includes(w.elProgressLook) ? w.elProgressLook : 'white',
      progressColor: dgSafeColor(w.elProgressColor, '#38bdf8')
    };
  }
  const EL_DATA = { recent: [], totals: [], ver: 0, loaded: false };
  let elFetching = null;
  function elFetch() {
    if (elFetching) return elFetching;
    elFetching = fetch('/api/event-list', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(d => {
      if (d && Array.isArray(d.recent)) { EL_DATA.recent = d.recent; EL_DATA.totals = Array.isArray(d.totals) ? d.totals : []; EL_DATA.ver++; EL_DATA.loaded = true; }
    }).catch(() => {}).finally(() => { elFetching = null; });
    return elFetching;
  }
  window.addEventListener('bp3:remote-event', (e) => {
    const ev = e.detail && e.detail.event;
    if (ev === 'EVENT_ALERT' || ev === 'EVENT_LIST_UPDATE') setTimeout(elFetch, 250);   // the server saved it before passing it on
  });
  const EL_PLAT = { twitch: 'Twitch', youtube: 'YouTube', kick: 'Kick', soop: 'SOOP', easydonate: 'EasyDonate' };
  function elEventWords(it) {
    const k = it.event, kick = it.platform === 'kick', yt = it.platform === 'youtube';
    const map = {
      donation: ['💰', elW('โดเนท', 'Donation')], superchat: ['💬', 'Super Chat'], sub: ['⭐', yt ? elW('สมาชิก', 'Member') : elW('ซับ', 'Sub')],
      giftsub: ['🎁', elW('ซับของขวัญ', 'Gift sub')], bits: [kick ? '💚' : '💎', kick ? 'KICKs' : 'Bits'], balloon: ['🎈', elW('บอลลูน', 'Balloon')],
      adballoon: ['🎈', elW('แอดบอลลูน', 'Ad balloon')], raid: ['🚀', 'Raid'], follow: ['❤️', elW('ติดตาม', 'Follow')]
    };
    const [icon, label] = map[k] || ['✨', k];
    let amount = '';
    if (k === 'donation') amount = it.amountText || ('฿' + elFmt(it.amount));
    else if (k === 'superchat') amount = it.amountText || elFmt(it.amount);
    else if (k === 'giftsub') amount = `${Math.max(1, it.count || 1)} ${elW('ซับ', 'subs')}`;
    else if (k === 'bits') amount = elFmt(it.amount);
    else if (k === 'sub' && it.months > 1) amount = `${it.months} ${elW('เดือน', 'months')}`;
    else if (k === 'balloon' || k === 'adballoon') amount = `${Math.max(1, it.count || 1)} ${elW('ลูก', '')}`.trim();
    else if (k === 'raid' && it.viewers) amount = `${it.viewers} ${elW('คน', 'viewers')}`;
    const plat = it.platform === 'easydonate' ? (it.source === 'hiwdo' ? 'Hiwdo' : 'EasyDonate') : (EL_PLAT[it.platform] || it.platform || '');
    return { icon, label, amount, plat };
  }
  function elAgo(t) {
    const s = Math.max(0, Date.now() / 1000 - Number(t || 0));
    if (s < 60) return elW('เมื่อครู่', 'just now');
    if (s < 3600) return `${Math.floor(s / 60)} ${elW('นาทีที่แล้ว', 'min ago')}`;
    if (s < 86400) return `${Math.floor(s / 3600)} ${elW('ชม.ที่แล้ว', 'h ago')}`;
    return `${Math.floor(s / 86400)} ${elW('วันที่แล้ว', 'd ago')}`;
  }
  function elTopValue(t, by) {
    const v = Number(t[by] || 0);
    if (by === 'donate') return '฿' + elFmt(v);
    if (by === 'gift') return `${v} ${elW('ซับ', 'subs')}`;
    if (by === 'subs' || by === 'times') return `${v} ${elW('ครั้ง', 'times')}`;
    if (by === 'balloon') return `${v} ${elW('ลูก', 'balloons')}`;
    return elFmt(v);
  }
  // samples: only the editor preview and the style tiles (never the OBS page)
  function elSampleData() {
    const now = Date.now() / 1000;
    const recent = [
      { id: 's1', event: 'donation', platform: 'easydonate', username: 'พี่ใจดี', amount: 1000, text: 'ไลฟ์สนุกมากครับ', time: now - 40 },
      { id: 's2', event: 'superchat', platform: 'youtube', username: 'คุณมะลิ', amount: 300, amountText: '฿300.00', text: 'เป็นกำลังใจให้ครับ', time: now - 300 },
      { id: 's3', event: 'giftsub', platform: 'twitch', username: 'สายเปย์', count: 5, time: now - 900 },
      { id: 's4', event: 'sub', platform: 'youtube', username: 'แฟนคลับ', months: 6, time: now - 1800 },
      { id: 's5', event: 'bits', platform: 'twitch', username: 'สายเชียร์', amount: 500, time: now - 3600 },
      { id: 's6', event: 'follow', platform: 'twitch', username: 'ผู้ชมใหม่', time: now - 5000 },
      { id: 's7', event: 'raid', platform: 'twitch', username: 'สตรีมเมอร์เพื่อน', viewers: 42, time: now - 7000 },
      { id: 's8', event: 'balloon', platform: 'soop', username: 'บอลลูนแมน', count: 100, time: now - 9000 },
      { id: 's9', event: 'donation', platform: 'easydonate', source: 'hiwdo', username: 'คนใจบุญ', amount: 200, time: now - 12000 },
      { id: 's10', event: 'sub', platform: 'twitch', username: 'ซับคนแรก', months: 1, time: now - 15000 }
    ];
    const totals = [
      { name: 'พี่ใจดี', platform: 'easydonate', donate: 2500, gift: 0, subs: 0, bits: 0, balloon: 0, times: 4 },
      { name: 'คุณมะลิ', platform: 'youtube', donate: 1300, gift: 0, subs: 2, bits: 0, balloon: 0, times: 5 },
      { name: 'สายเปย์', platform: 'twitch', donate: 0, gift: 25, subs: 1, bits: 0, balloon: 0, times: 6 },
      { name: 'สายเชียร์', platform: 'twitch', donate: 0, gift: 3, subs: 3, bits: 4200, balloon: 0, times: 7 },
      { name: 'บอลลูนแมน', platform: 'soop', donate: 0, gift: 0, subs: 0, bits: 0, balloon: 500, times: 3 },
      { name: 'แฟนคลับ', platform: 'youtube', donate: 500, gift: 1, subs: 6, bits: 0, balloon: 0, times: 8 },
      { name: 'คนใจบุญ', platform: 'easydonate', donate: 800, gift: 0, subs: 0, bits: 0, balloon: 0, times: 2 },
      { name: 'ซับคนแรก', platform: 'twitch', donate: 0, gift: 10, subs: 4, bits: 300, balloon: 0, times: 5 }
    ];
    return { recent, totals };
  }
  // the rows to show, newest first (or highest total first)
  function elItems(o, data) {
    if (o.mode === 'top') {
      return data.totals.filter(t => Number(t[o.topBy] || 0) > 0)
        .sort((a, b) => (Number(b[o.topBy]) - Number(a[o.topBy])) || (Number(b.last || 0) - Number(a.last || 0))).slice(0, o.count);
    }
    return data.recent.filter(it => o.types[it.event === 'adballoon' ? 'balloon' : it.event]).slice(0, o.count);
  }
  function elRowsHtml(o, items) {
    const f = o.fields, E = piEsc;
    if (o.mode === 'top') {
      return items.map((t, i) => {
        const medal = ['🥇', '🥈', '🥉'][i] || '';
        const plat = t.platform === 'easydonate' ? 'EasyDonate' : (EL_PLAT[t.platform] || t.platform || '');
        return `<div class="el-row el-top${i < 3 ? ' el-top' + (i + 1) : ''}" data-key="${E(t.platform + '|' + t.name)}">`
          + (f.rank ? `<span class="el-rank">${i + 1}</span>` : '') + (f.icon && medal && !f.rank ? `<span class="el-ic">${medal}</span>` : '')
          + `<span class="el-name">${E(t.name)}</span>` + (f.amount ? `<span class="el-amt">${E(elTopValue(t, o.topBy))}</span>` : '')
          + (f.platform && plat ? `<span class="el-plat">${E(plat)}</span>` : '') + `</div>`;
      }).join('');
    }
    return items.map(it => {
      const d = elEventWords(it);
      return `<div class="el-row" data-id="${E(it.id)}">` + (f.icon ? `<span class="el-ic">${d.icon}</span>` : '')
        + `<span class="el-name">${E(it.username)}</span>` + (f.type ? `<span class="el-what">${E(d.label)}</span>` : '')
        + (f.amount && d.amount ? `<span class="el-amt">${E(d.amount)}</span>` : '') + (f.platform && d.plat ? `<span class="el-plat">${E(d.plat)}</span>` : '')
        + (f.time ? `<span class="el-time" data-el-t="${Number(it.time) || 0}">${E(elAgo(it.time))}</span>` : '')
        + (f.message && it.text ? `<span class="el-msg">${E(it.text)}</span>` : '') + `</div>`;
    }).join('');
  }
  function elInnerHtml(o, items) {
    return (o.titleOn && o.title.trim() ? `<div class="el-title">${piEsc(o.title)}</div>` : '') + `<div class="el-rows">${elRowsHtml(o, items)}</div>`;
  }
  const elBoxClass = (o) => `el-box el-s-${o.style} el-${o.layout === 'horizontal' ? 'h' : 'v'}${o.shadow ? '' : ' el-noshadow'}`;
  const elBoxStyle = (o, px) => `font-size:${px}px;font-family:'${o.font}',sans-serif;--el-name:${o.nameColor};--el-text:${o.textColor}`;
  function renderEventList(w) {
    elRegister(w);
    const o = elOpts(w);
    ensureWebFont(o.font);
    const editor = !!document.getElementById('composerCanvasStage');
    if (!EL_DATA.loaded && !renderEventList.asked) {   // first draw: fetch the names, then redraw the editor once
      renderEventList.asked = true;
      elFetch().then(elRefreshEditor);
    }
    const justify = o.align === 'center' ? 'center' : o.align === 'right' ? 'flex-end' : 'flex-start';
    if (!editor) {   // OBS pages: the tick fills it (and keeps it empty while there is nothing to show)
      return `<div class="composer-widget-inner widget-type-event-list el-host" data-el="${piEsc(w.id)}" style="justify-content:${justify}"></div>`;
    }
    const data = (EL_DATA.recent.length || EL_DATA.totals.length) ? EL_DATA : elSampleData();
    let items = elItems(o, data);
    const sample = data !== EL_DATA || !items.length;
    if (!items.length) items = elItems(o, elSampleData());
    // the names here are only an example: OBS shows nothing until a real event comes in (or this mode has none)
    return `<div class="composer-widget-inner widget-type-event-list el-host" data-el="${piEsc(w.id)}" style="justify-content:${justify}">`
      + (sample && EL_DATA.loaded ? `<div class="el-sample-note">ตัวอย่าง · บนจอ OBS จะขึ้นเมื่อมีอีเวนต์จริง</div>` : '')
      + `<div class="${elBoxClass(o)}" style="${elBoxStyle(o, o.size)}"><div class="el-inner">${elInnerHtml(o, items)}</div></div></div>`;
  }
  // OBS pages: content and the show / hide rounds, checked twice a second
  const EL_REG = new Map(), EL_STATE = new Map();
  function elRegister(w) { EL_REG.set(String(w.id), w); }
  // editor: the canvas only redraws a widget when its settings change, so new names are drawn here
  function elRefreshEditor() {
    if (!document.getElementById('composerCanvasStage')) return;
    document.querySelectorAll('#composerCanvasStage .el-host[data-el]').forEach(h => {
      const w = EL_REG.get(h.dataset.el); if (!w) return;
      const t = document.createElement('div'); t.innerHTML = renderEventList(w);
      if (t.firstElementChild) h.replaceWith(t.firstElementChild);
    });
    elRefreshEditor.ver = EL_DATA.ver;
  }
  function elTick() {
    if (document.getElementById('composerCanvasStage')) {   // editor: look for new names now and then
      const now = Date.now();
      if (document.querySelector('#composerCanvasStage .el-host') && now - (elTick.lastFetch || 0) > 30000) { elTick.lastFetch = now; elFetch().then(() => { if (elRefreshEditor.ver !== EL_DATA.ver) elRefreshEditor(); }); }
      return;
    }
    const hosts = document.querySelectorAll('.el-host[data-el]');
    if (!hosts.length) return;
    const now = Date.now();
    if (!EL_DATA.loaded || now - (elTick.lastFetch || 0) > 60000) { elTick.lastFetch = now; elFetch(); }
    hosts.forEach(host => {
      const id = host.dataset.el, w = EL_REG.get(id); if (!w) return;
      const o = elOpts(w), items = elItems(o, EL_DATA);
      let st = EL_STATE.get(id);
      if (!st) { st = { shown: false, until: 0, nextAt: now + 1500, top: null, testAt: Number(w.elTest && w.elTest.at) || 0 }; EL_STATE.set(id, st); }
      let box = host.querySelector(':scope > .el-box');
      const cls = elBoxClass(o), sty = elBoxStyle(o, o.size);
      if (!box) { host.insertAdjacentHTML('beforeend', `<div class="${cls} el-off" style="${sty}"><div class="el-inner"></div></div>`); box = host.lastElementChild; st.shown = false; st.sig = ''; }
      const justify = o.align === 'center' ? 'center' : o.align === 'right' ? 'flex-end' : 'flex-start';
      if (host.style.justifyContent !== justify) host.style.justifyContent = justify;
      const off = box.classList.contains('el-off');
      if (box.className !== cls + (off ? ' el-off' : '')) box.className = cls + (off ? ' el-off' : '');
      if (box.getAttribute('style') !== sty) box.setAttribute('style', sty);
      // content: rebuilt only when something changed (time-ago labels are refreshed in place)
      const firstKey = items[0] ? (items[0].id || (items[0].platform + '|' + items[0].name + '|' + items[0][o.topBy])) : '';
      const sig = JSON.stringify([o.mode, o.topBy, o.count, o.types, o.fields, o.titleOn, o.title, EL_DATA.ver, elEn()]);
      const inner = box.querySelector('.el-inner');
      const isNew = st.top !== null && firstKey && firstKey !== st.top;
      if (sig !== st.sig) {
        st.sig = sig;
        inner.innerHTML = elInnerHtml(o, items);
        if (isNew && o.mode === 'recent' && !box.classList.contains('el-off')) {
          inner.querySelector('.el-row')?.animate([{ opacity: 0, transform: 'translateX(-1.2em)' }, { opacity: 1, transform: 'none' }], { duration: 500, easing: 'cubic-bezier(.2,.8,.2,1)' });
        }
      } else {
        inner.querySelectorAll('[data-el-t]').forEach(n => { const v = elAgo(n.dataset.elT); if (n.textContent !== v) n.textContent = v; });
      }
      if (firstKey) st.top = firstKey;
      // ▶ from the settings: show now
      const t = w.elTest;
      if (t && Number(t.at) > st.testAt && now - Number(t.at) < 60000) { st.testAt = Number(t.at); st.nextAt = 0; if (st.shown) st.until = now + o.duration * 1000, elLine(box, o, st.until, true); }
      if (o.show === 'always') {
        const want = items.length > 0;
        if (want && box.classList.contains('el-off')) { box.classList.remove('el-off'); piAnimate(box, o.animIn, 'in'); }
        else if (!want && !box.classList.contains('el-off')) box.classList.add('el-off');
        box.querySelector('.pi-progress')?.remove();
        st.shown = want;
        return;
      }
      // in rounds
      if (isNew && o.onNew) { if (st.shown && !st.leaving) { st.until = now + o.duration * 1000; elLine(box, o, st.until, true); } else st.nextAt = 0; }
      if (!st.shown && !st.leaving && now >= st.nextAt && items.length) {
        st.shown = true; st.until = now + o.duration * 1000;
        box.classList.remove('el-off');
        piAnimate(box, o.animIn, 'in');
        elLine(box, o, st.until, false);
      } else if (st.shown && !st.leaving && (now >= st.until || !items.length)) {
        st.leaving = true;
        const a = piAnimate(box, o.animOut, 'out');
        a.onfinish = () => { box.classList.add('el-off'); a.cancel(); box.querySelector('.pi-progress')?.remove(); st.shown = false; st.leaving = false; st.nextAt = Date.now() + o.every * 60000; };
      }
    });
  }
  // the countdown line along the bottom of the box (same looks as Popup Info)
  function elLine(box, o, until, restart) {
    let line = box.querySelector(':scope > .pi-progress');
    if (!o.progress) { line?.remove(); return; }
    if (line && restart) { line.remove(); line = null; }
    if (line) return;
    box.insertAdjacentHTML('beforeend', `<div class="pi-progress pi-pl-${o.progressLook}" style="height:${o.progressPx}px;--pi-pc:${o.progressColor}"><i></i></div>`);
    const i = box.querySelector(':scope > .pi-progress > i'), left = until - Date.now();
    if (left <= 0) return;
    i.animate([{ clipPath: 'inset(0 0% 0 0)' }, { clipPath: 'inset(0 100% 0 0)' }], { duration: left, easing: 'linear', fill: 'forwards' });
    if (o.progressLook === 'gaming') {
      const gw = Math.max(60, Math.round(box.offsetWidth / 2)), per = 1600;
      i.style.backgroundSize = `${gw}px 100%`;
      i.animate([{ backgroundPosition: '0 0' }, { backgroundPosition: `${gw}px 0` }], { duration: per, iterations: Math.max(1, Math.ceil(left / per)), easing: 'linear' });
    }
  }
  setInterval(elTick, 500);
  // settings
  function elSettingsHtml(w) {
    const o = elOpts(w);
    const opt = (list, cur) => list.map(([v, n]) => `<option value="${v}" ${cur === v ? 'selected' : ''}>${n}</option>`).join('');
    const chk = (group, list, cur) => list.map(([k, n]) => `<label class="el-chip"><input type="checkbox" data-el-${group}="${k}" ${cur[k] ? 'checked' : ''}><span>${n}</span></label>`).join('');
    const page = Math.max(0, Math.floor(EL_STYLES.findIndex(s => s[0] === o.style) / 8));
    const sample = elSampleData();
    const tiles = EL_STYLES.map(([id, name], i) => {
      const to = { ...o, style: id, layout: 'vertical', titleOn: true, title: 'ขอบคุณผู้สนับสนุน', mode: 'recent', count: 2, fields: { ...EL_DEFAULT_FIELDS, amount: true, type: true, icon: true } };
      return `
              <button type="button" class="pi-style-tile el-style-tile${o.style === id ? ' active' : ''}" data-el-style="${id}" data-el-page="${Math.floor(i / 8)}" style="${Math.floor(i / 8) === page ? '' : 'display:none'}">
                <span class="pi-tile-stage el-tile-stage"><span class="${elBoxClass(to)}" style="${elBoxStyle(to, 10)}"><span class="el-inner">${elInnerHtml(to, elItems(to, sample))}</span></span></span>
                <span class="pi-tile-name">${name}</span>
              </button>`;
    }).join('');
    const real = EL_DATA.recent.filter(r => !r.sample).length, samples = EL_DATA.recent.filter(r => r.sample).length;
    const sw = (id, on) => `<label class="cwc-switch"><input type="checkbox" id="${id}" ${on ? 'checked' : ''}><span class="cwc-switch-slider"></span></label>`;
    const rng = (id, label, min, max, v, suf) => `<div class="comp-field-row"><span class="comp-field-label">${label}</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="${id}" min="${min}" max="${max}" value="${v}"><span class="cwc-slider-val" id="${id}Val">${v}${suf}</span></div></div>`;
    const timed = o.show === 'timed';
    const empty = EL_DATA.loaded && !EL_DATA.recent.length;
    return `
        ${empty ? `<div class="el-empty-note" id="elEmptyNote">ยังไม่มีอีเวนต์ widget นี้จะยังไม่ขึ้นบนจอ OBS จนกว่าจะมีโดเนท ซับ ฟอลโลว์ หรืออีเวนต์จริงเข้ามา อยากเห็นหน้าตาก่อน กด ➕ ใส่รายชื่อตัวอย่าง ด้านล่าง</div>` : ''}
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">📋 ข้อมูลที่แสดง</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row"><span class="comp-field-label">แสดงแบบ</span><select class="cwc-select" id="elMode">${opt([['recent', 'รายชื่อล่าสุด'], ['top', 'Top Supporters']], o.mode)}</select></div>
            <div class="comp-field-row" id="elTopByRow" style="${o.mode === 'top' ? '' : 'display:none'}"><span class="comp-field-label">จัดอันดับจาก</span><select class="cwc-select" id="elTopBy">${opt(EL_TOPS, o.topBy)}</select></div>
            ${rng('elCount', 'จำนวนชื่อ', 1, 10, o.count, ' ชื่อ')}
            <div id="elTypesBox" style="${o.mode === 'top' ? 'display:none' : ''}">
              <div class="el-sub">อีเวนต์ที่นำมาแสดง</div>
              <div class="el-chips">${chk('type', EL_TYPES, o.types)}</div>
            </div>
            <div class="el-sub">ข้อมูลในแต่ละแถว</div>
            <div class="el-chips">${chk('field', EL_FIELDS, o.fields)}</div>
            <div class="comp-field-row"><span class="comp-field-label">หัวข้อด้านบน</span>${sw('elTitleOn', o.titleOn)}</div>
            <div class="comp-field-row" id="elTitleRow" style="${o.titleOn ? '' : 'display:none'}"><input type="text" class="cwc-input" id="elTitle" maxlength="60" value="${piEsc(o.title)}" placeholder="ขอบคุณผู้สนับสนุน"></div>
            <div class="el-data">
              <div class="el-data-count" id="elDataCount">เก็บไว้ ${real} รายการ${samples ? ` · ตัวอย่าง ${samples}` : ''}</div>
              <div class="el-data-btns">
                <button type="button" class="pi-btn el-data-btn" id="elAddSamples">➕ ใส่รายชื่อตัวอย่าง</button>
                <button type="button" class="pi-btn el-data-btn" id="elClearSamples">🧹 ลบรายชื่อตัวอย่าง</button>
                <button type="button" class="pi-btn danger el-data-btn" id="elClearAll">🗑 ล้างรายชื่อทั้งหมด</button>
              </div>
              <div class="pi-hint">รายชื่อเก็บจากอีเวนต์จริงที่เข้ามา แยกจากรายการบนหน้าแรก ล้างหน้าแรกแล้วรายชื่อที่นี่ยังอยู่ ตัวอย่างใช้ลองดูบนจอ OBS</div>
            </div>
          </div>
        </div>
        <div class="comp-card-section" style="margin-top:10px;">
          <div class="comp-card-header"><span class="comp-card-title">🎨 สไตล์กล่อง</span></div>
          <div class="comp-card-body">
            <div class="pi-style-grid" id="elStyleGrid">${tiles}</div>
            <div class="pi-pager" id="elPager">${[0, 1].map(p => `<button type="button" class="pi-page-btn${p === page ? ' active' : ''}" data-el-goto="${p}">${p + 1}</button>`).join('')}</div>
            <div id="elPlainBox" style="${o.style === 'plain' ? '' : 'display:none'}">
              <div class="comp-field-row"><span class="comp-field-label">สีชื่อ</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="elNameColor" value="${o.nameColor}"></div></div>
              <div class="comp-field-row"><span class="comp-field-label">สีข้อความ</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="elTextColor" value="${o.textColor}"></div></div>
              <div class="comp-field-row"><span class="comp-field-label">เงาตัวอักษร</span>${sw('elShadow', o.shadow)}</div>
            </div>
          </div>
        </div>
        <div class="comp-card-section" style="margin-top:10px;">
          <div class="comp-card-header"><span class="comp-card-title">📐 การจัดวาง</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row"><span class="comp-field-label">ทิศทาง</span><select class="cwc-select" id="elLayout">${opt([['vertical', 'แนวตั้ง'], ['horizontal', 'แนวนอน']], o.layout)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">ตำแหน่ง</span><select class="cwc-select" id="elAlign">${opt([['left', 'ชิดซ้าย'], ['center', 'กึ่งกลาง'], ['right', 'ชิดขวา']], o.align)}</select></div>
            ${rng('elSize', 'ขนาดตัวอักษร', 10, 60, o.size, 'px')}
            <div class="comp-field-row"><span class="comp-field-label">ฟอนต์</span><select class="cwc-select" id="elFont">${BP3_WEB_FONTS.map(f => `<option value="${f}" ${o.font === f ? 'selected' : ''}>${f}</option>`).join('')}</select></div>
          </div>
        </div>
        <div class="comp-card-section" style="margin-top:10px;">
          <div class="comp-card-header"><span class="comp-card-title">⏱ การแสดงผล</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row"><span class="comp-field-label">แสดง</span><select class="cwc-select" id="elShow">${opt([['always', 'ค้างไว้ตลอด'], ['timed', 'ขึ้นเป็นรอบ']], o.show)}</select></div>
            <div class="comp-field-row"><span class="comp-field-label">ท่าเข้า</span><select class="cwc-select" id="elAnimIn">${opt(PI_ANIMS, o.animIn)}</select></div>
            <div id="elTimedBox" style="${timed ? '' : 'display:none'}">
              <div class="comp-field-row"><span class="comp-field-label">ท่าออก</span><select class="cwc-select" id="elAnimOut">${opt(PI_ANIMS, o.animOut)}</select></div>
              <div class="comp-field-row"><span class="comp-field-label">ขึ้นทุก</span><span class="pi-every"><input type="number" class="cwc-input pi-in-every" id="elEvery" value="${o.every}" min="1" max="240"> นาที</span></div>
              ${rng('elDuration', 'แสดงนาน', 3, 120, o.duration, ' วิ')}
              <div class="comp-field-row"><span class="comp-field-label">มีอีเวนต์ใหม่ให้ขึ้นทันที</span>${sw('elOnNew', o.onNew)}</div>
              <div class="comp-field-row"><span class="comp-field-label">หลอดนับถอยหลังใต้กล่อง</span>${sw('elProgress', o.progress)}</div>
              <div id="elProgressBox" style="${o.progress ? '' : 'display:none'}">
                <div class="comp-field-row"><span class="comp-field-label">ความหนาเส้น</span><select class="cwc-select" id="elProgressPx">${opt([['1', '1px'], ['2', '2px'], ['3', '3px'], ['4', '4px']], String(o.progressPx))}</select></div>
                <div class="comp-field-row"><span class="comp-field-label">ลักษณะเส้น</span><select class="cwc-select" id="elProgressLook">${opt([['white', 'ขาว'], ['color', 'สีที่เลือก'], ['glow', 'เรืองแสง'], ['rainbow', 'สายรุ้ง'], ['gaming', 'เกมมิ่ง']], o.progressLook)}</select></div>
                <div class="comp-field-row" id="elProgressColorRow" style="${['color', 'glow'].includes(o.progressLook) ? '' : 'display:none'}"><span class="comp-field-label">สีเส้น</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="elProgressColor" value="${o.progressColor}"></div></div>
              </div>
              <button type="button" class="pi-add" id="elShowNow">▶ ขึ้นจอ OBS ตอนนี้</button>
            </div>
          </div>
        </div>`;
  }
  function elBindSettings(w, redraw, save) {
    const commit = (panel) => { redraw(); save(); if (panel) renderWidgetCustomizerPanel(w.id); };
    const $ = (id) => document.getElementById(id);
    const showIf = (id, on) => { const n = $(id); if (n) n.style.display = on ? '' : 'none'; };
    const sel = (id, key, after) => $(id)?.addEventListener('change', (e) => { w[key] = e.target.value; if (after) after(e.target.value); commit(false); });
    sel('elMode', 'elMode', v => { showIf('elTopByRow', v === 'top'); showIf('elTypesBox', v !== 'top'); });
    sel('elTopBy', 'elTopBy'); sel('elLayout', 'elLayout'); sel('elAlign', 'elAlign'); sel('elFont', 'elFont'); sel('elAnimIn', 'elAnimIn'); sel('elAnimOut', 'elAnimOut');
    sel('elShow', 'elShow', v => showIf('elTimedBox', v === 'timed'));
    sel('elProgressPx', 'elProgressPx'); sel('elProgressLook', 'elProgressLook', v => showIf('elProgressColorRow', ['color', 'glow'].includes(v)));
    const rng = (id, key, suf) => $(id)?.addEventListener('input', (e) => { w[key] = Number(e.target.value); const l = $(id + 'Val'); if (l) l.textContent = e.target.value + suf; commit(false); });
    rng('elCount', 'elCount', ' ชื่อ'); rng('elSize', 'elSize', 'px'); rng('elDuration', 'elDuration', ' วิ');
    const sw = (id, key, after) => $(id)?.addEventListener('change', (e) => { w[key] = e.target.checked; if (after) after(e.target.checked); commit(false); });
    sw('elTitleOn', 'elTitleOn', v => showIf('elTitleRow', v)); sw('elShadow', 'elShadow'); sw('elOnNew', 'elOnNew'); sw('elProgress', 'elProgress', v => showIf('elProgressBox', v));
    $('elTitle')?.addEventListener('input', (e) => { w.elTitle = e.target.value; commit(false); });
    $('elEvery')?.addEventListener('input', (e) => { const n = Math.round(Number(e.target.value)); if (n >= 1) { w.elEvery = Math.min(240, n); commit(false); } });
    ['elNameColor', 'elTextColor', 'elProgressColor'].forEach(id => $(id)?.addEventListener('input', (e) => { w[id] = e.target.value; commit(false); }));
    document.querySelectorAll('[data-el-type]').forEach(c => c.addEventListener('change', () => { w.elTypes = { ...(w.elTypes || {}), [c.dataset.elType]: c.checked }; commit(false); }));
    document.querySelectorAll('[data-el-field]').forEach(c => c.addEventListener('change', () => { w.elFields = { ...elOpts(w).fields, [c.dataset.elField]: c.checked }; commit(false); }));
    document.querySelectorAll('#elStyleGrid [data-el-style]').forEach(b => b.addEventListener('click', () => {
      w.elStyle = b.dataset.elStyle;
      document.querySelectorAll('#elStyleGrid .el-style-tile').forEach(x => x.classList.toggle('active', x === b));
      showIf('elPlainBox', w.elStyle === 'plain');
      commit(false);
    }));
    document.querySelectorAll('#elPager [data-el-goto]').forEach(b => b.addEventListener('click', () => {
      document.querySelectorAll('#elStyleGrid .el-style-tile').forEach(t => { t.style.display = t.dataset.elPage === b.dataset.elGoto ? '' : 'none'; });
      document.querySelectorAll('#elPager .pi-page-btn').forEach(x => x.classList.toggle('active', x === b));
    }));
    $('elShowNow')?.addEventListener('click', () => { w.elTest = { at: Date.now() }; commit(false); if (window.showToast) window.showToast('ส่งรายชื่อขึ้นจอ OBS แล้ว'); });
    const act = (action) => fetch('/api/event-list', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action }) })
      .then(r => r.ok ? r.json() : null).then(d => { if (d) { EL_DATA.recent = d.recent; EL_DATA.totals = d.totals; EL_DATA.ver++; EL_DATA.loaded = true; } commit(true); elRefreshEditor(); }).catch(() => {});
    $('elAddSamples')?.addEventListener('click', () => act('samples'));
    $('elClearSamples')?.addEventListener('click', () => act('clear-samples'));
    const clr = $('elClearAll');
    clr?.addEventListener('click', () => {   // two presses: the first only asks
      if (clr.dataset.armed) { act('clear'); return; }
      clr.dataset.armed = '1'; const t = clr.textContent; clr.textContent = 'กดอีกครั้งเพื่อยืนยัน';
      setTimeout(() => { if (clr.isConnected) { delete clr.dataset.armed; clr.textContent = t; } }, 3000);
    });
  }
  // ══ MASK (type mask, v3.124) ══
  // A stream frame drawn over the whole screen with see-through holes: the game screen (16:9 or 4:3) and the webcam
  // (1:1, 4:3, 16:9) in a side panel (left or right) that has room for chat or other widgets. One SVG, drawn once:
  // no animation, nothing to redraw, so it costs nothing while it shows. Labels for the spaces show only in the editor.
  const MK_STYLES = [
    ['techwhite', 'เทคขาว'], ['neon', 'นีออนกลางคืน'], ['pastel', 'พาสเทลฝันหวาน'], ['hud', 'ไซเบอร์ HUD'], ['glass', 'กระจกใส'],
    ['pixel', 'เรโทรพิกเซล'], ['minimal', 'มินิมอลเส้นบาง'], ['washi', 'กระดาษญี่ปุ่น'], ['comic', 'การ์ตูนป๊อป'], ['royal', 'รอยัลทอง'],
    ['techwear', 'เทคแวร์นีออน'], ['rpg', 'เกม RPG ย้อนยุค'], ['sakura', 'ซากุระ'], ['candy', 'ลูกกวาด'], ['cyberpunk', 'ไซเบอร์พังก์'],
    ['galaxy', 'กาแล็กซี่'], ['cafe', 'คาเฟ่ไม้'], ['carbon', 'คาร์บอนแข่งรถ'], ['vaporwave', 'เวเปอร์เวฟ'], ['idol', 'ไอดอลวิบวับ'],
    ['sumi', 'หมึกพู่กัน'], ['esports', 'อีสปอร์ต'], ['frost', 'เกล็ดน้ำแข็ง'], ['blueprint', 'พิมพ์เขียว'],
    ['aurora', 'แสงเหนือ'], ['deepsea', 'ใต้ทะเลลึก'], ['lava', 'ลาวาภูเขาไฟ'], ['circuit', 'แผงวงจร'], ['terminal', 'จอเทอร์มินัล'], ['handheld', 'จอเกมพกพาสีเขียว'], ['arcade', 'ตู้เกมอาเขต'], ['chalk', 'กระดานดำ'], ['notebook', 'สมุดเส้นบรรทัด'], ['cork', 'บอร์ดไม้ก๊อก'], ['denim', 'ผ้ายีนส์'], ['leather', 'หนังเย็บมือ'], ['marble', 'หินอ่อนทอง'], ['tropical', 'ทรอปิคอลฤดูร้อน'], ['spooky', 'ฮาโลวีน'], ['xmas', 'คริสต์มาส'], ['fireworks', 'ดอกไม้ไฟ'], ['songkran', 'สงกรานต์'], ['thaigold', 'ลายไทยทอง'], ['lunar', 'ตรุษจีนมงคล'],
    ['pharaoh', 'อียิปต์โบราณ'], ['steampunk', 'สตีมพังก์'], ['station', 'สถานีอวกาศ'], ['hazard', 'โซนอันตราย'], ['camo', 'ลายพรางแทคติคอล'], ['graffiti', 'สตรีทกราฟฟิตี้'], ['watercolor', 'สีน้ำ'], ['origami', 'โอริงามิ'], ['lowpoly', 'โลว์โพลี'], ['memphis', 'เมมฟิสยุค 80'], ['bauhaus', 'เบาเฮาส์'], ['artdeco', 'อาร์ตเดโค'], ['stained', 'กระจกสี'], ['honeycomb', 'รังผึ้ง'], ['digirain', 'ฝนดิจิทัล'], ['glitch', 'กลิตช์'], ['hologram', 'โฮโลแกรม'], ['amethyst', 'คริสตัลอเมทิสต์'], ['cloudy', 'ปุยเมฆ'], ['nightcity', 'เมืองยามค่ำ'],
    ['moonlight', 'คืนพระจันทร์'], ['rainy', 'ฝนพรำ'], ['autumn', 'ใบไม้ร่วง'], ['knit', 'ไหมพรมถัก'], ['gingham', 'ผ้าปิกนิก'], ['seventies', 'เรโทรยุค 70'], ['millennium', 'Y2K โครเมียม'], ['retroos', 'หน้าต่างคอมยุคเก่า'], ['manga', 'มังงะขาวดำ'], ['studio', 'สตูดิโอดนตรี'], ['ninja', 'นินจาเงา'], ['arcane', 'วงเวทมนตร์'], ['biolab', 'ห้องแล็บชีวภาพ'], ['papercut', 'กระดาษตัดซ้อนชั้น'], ['scrapbook', 'สมุดสแครปบุ๊ก'], ['botanical', 'สวนพฤกษา'], ['mecha', 'หุ่นยนต์เมคา'], ['gothic', 'โกธิค'], ['zen', 'สวนเซน'], ['radar', 'จอเรดาร์'],
    ['vinyl', 'แผ่นเสียง'], ['film', 'ฟิล์มภาพยนตร์'], ['desert', 'ทะเลทราย'], ['safari', 'ซาฟารีลายเสือ'], ['chess', 'กระดานหมากรุก'], ['beach', 'ชายหาด'],
    ['alpine', 'ภูเขาหิมะ'], ['ricefield', 'ทุ่งนา'], ['treasure', 'แผนที่สมบัติ'], ['western', 'คาวบอยตะวันตก'], ['castle', 'ปราสาทหิน'], ['newspaper', 'หนังสือพิมพ์'],
    ['cassette', 'เทปคาสเซ็ท'], ['pitch', 'สนามฟุตบอล'], ['dusk', 'ท้องฟ้ายามเย็น'], ['moroccan', 'กระเบื้องโมร็อกโก'], ['tartan', 'ลายสก๊อต'], ['bubbletea', 'ชานมไข่มุก'],
    ['circus', 'ละครสัตว์'], ['loykrathong', 'ลอยกระทง']
  ];
  const MK_PER_PAGE = 6;
  // decoration icons the owner can tick on: drawn in-house on a 24×24 grid. [key, name, path, group, 1 = drawn as an outline]
  const MK_ICON_TABS = [['live', 'สตรีม'], ['promo', 'โปรโมต'], ['sns', 'โซเชียล'], ['deco', 'ตกแต่ง']];
  const MK_ICONS = [
    ['live', 'ไลฟ์สด', 'M12 12m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M7.8 7.8a6 6 0 0 0 0 8.4M16.2 7.8a6 6 0 0 1 0 8.4M4.9 4.9a10 10 0 0 0 0 14.2M19.1 4.9a10 10 0 0 1 0 14.2', 'live', 1],
    ['chat', 'คอมเมนต์', 'M4 3h16a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2h-9l-5 4v-4H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM6.5 10.5a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0zM10.5 10.5a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0zM14.5 10.5a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0z', 'live'],
    ['game', 'จอยเกม', 'M7 6h10c3.2 0 5 3 5.6 7.4.4 3-.9 5.6-3 5.6-1.5 0-2.4-1.3-3.4-3H7.8c-1 1.7-1.9 3-3.4 3-2.1 0-3.4-2.6-3-5.6C2 9 3.8 6 7 6zM7 10v1.5H5.5v2H7V15h2v-1.5h1.5v-2H9V10zM15 11.5a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0-2.4 0zM17.4 14a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0-2.4 0z', 'live'],
    ['mic', 'ไมค์', 'M12 2a3.5 3.5 0 0 1 3.5 3.5v6a3.5 3.5 0 0 1-7 0v-6A3.5 3.5 0 0 1 12 2zM5 11h2a5 5 0 0 0 10 0h2a7 7 0 0 1-6 6.9V20h3v2H8v-2h3v-2.1A7 7 0 0 1 5 11z', 'live'],
    ['webcam', 'เว็บแคม', 'M12 10m-6.5 0a6.5 6.5 0 1 0 13 0a6.5 6.5 0 1 0-13 0M12 10m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M7 21h10M12 16.5V21', 'live', 1],
    ['headset', 'หูฟัง', 'M4 15v-3a8 8 0 0 1 16 0v3M4 14a2 2 0 0 1 2-2h1v6H6a2 2 0 0 1-2-2zM20 14a2 2 0 0 0-2-2h-1v6h1a2 2 0 0 0 2-2zM18 18v.5a2.5 2.5 0 0 1-2.5 2.5H13', 'live', 1],
    ['keyboard', 'คีย์บอร์ด', 'M3 6h18v12H3zM7 10h0M11 10h0M15 10h0M19 10h0M7 14h10', 'live', 1],
    ['mouse', 'เมาส์', 'M12 3a6 6 0 0 1 6 6v6a6 6 0 0 1-12 0V9a6 6 0 0 1 6-6zM12 7v4', 'live', 1],
    ['monitor', 'จอคอม', 'M3 4h18v12H3zM8 21h8M12 16v5', 'live', 1],
    ['eye', 'ผู้ชม', 'M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 12m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0', 'live', 1],
    ['users', 'ผู้ติดตาม', 'M9 11a4 4 0 1 0 0-8a4 4 0 1 0 0 8zM2 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v1M16 3.5a4 4 0 0 1 0 7.5M22 21v-1a6 6 0 0 0-4-5.6', 'live', 1],
    ['bell', 'กระดิ่ง', 'M12 2a1.8 1.8 0 0 1 1.8 1.8v.5A6.5 6.5 0 0 1 18.5 10.5V15l2 2.5V19h-17v-1.5l2-2.5v-4.5a6.5 6.5 0 0 1 4.7-6.2v-.5A1.8 1.8 0 0 1 12 2zM9.5 20.2h5a2.5 2.5 0 0 1-5 0z', 'live'],
    ['clock', 'นาฬิกา', 'M12 2a10 10 0 1 1 0 20a10 10 0 1 1 0-20zM12 4.2a7.8 7.8 0 1 0 0 15.6a7.8 7.8 0 1 0 0-15.6zM11 6.5h2v5.1l3.4 3.4-1.4 1.4-4-4z', 'live'],
    ['calendar', 'ตารางไลฟ์', 'M3 5h18v16H3zM3 10h18M8 3v4M16 3v4M7 14h2M11 14h2M15 14h2M7 17.5h2M11 17.5h2', 'live', 1],
    ['play', 'เล่น', 'M7 4v16l13-8z', 'live'],
    ['power', 'เปิดไลฟ์', 'M12 2v9M6.3 6.3a8 8 0 1 0 11.4 0', 'live', 1],
    ['gift', 'ของขวัญ', 'M3 8h18v4H3zM5 12v9h14v-9M12 8v13M12 8S10 3 7.5 3.8C5.5 4.5 6.5 8 12 8zM12 8s2-5 4.5-4.2C18.5 4.5 17.5 8 12 8z', 'promo', 1],
    ['coin', 'โดเนท', 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M15 9.5c-.6-1-1.7-1.5-3-1.5-1.7 0-3 .9-3 2s1.3 1.7 3 2 3 .9 3 2-1.3 2-3 2c-1.3 0-2.4-.5-3-1.5M12 6.5V8M12 16v1.5', 'promo', 1],
    ['shop', 'ร้านค้า', 'M5 7h14l-1 14H6zM9 7V5a3 3 0 0 1 6 0v2', 'promo', 1],
    ['coffee', 'เลี้ยงกาแฟ', 'M4 8h13v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 9h1.5a2.5 2.5 0 0 1 0 5H17M8 2.5v3M12 2.5v3', 'promo', 1],
    ['link', 'ลิงก์', 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1', 'promo', 1],
    ['globe', 'เว็บไซต์', 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18', 'promo', 1],
    ['mail', 'อีเมล', 'M3 5h18v14H3zM3 6l9 7 9-7', 'promo', 1],
    ['at', 'แอดชื่อ', 'M12 12m-4 0a4 4 0 1 0 8 0a4 4 0 1 0-8 0M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8', 'promo', 1],
    ['hashtag', 'แฮชแท็ก', 'M5 9h15M4 15h15M10 3 8 21M16 3l-2 18', 'promo', 1],
    ['idcard', 'ID', 'M3 5h18v14H3zM7 9v6M11 9v6h2a3 3 0 0 0 0-6z', 'promo', 1],
    ['pin', 'ปักหมุด', 'M12 22s7-6.5 7-12a7 7 0 0 0-14 0c0 5.5 7 12 7 12zM12 10m-2.5 0a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0', 'promo', 1],
    ['like', 'ถูกใจ', 'M7 10v11H3V10zM7 10l4-8c1.5 0 3 1 3 3v4h5.5a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 18 21H7', 'promo', 1],
    ['share', 'แชร์', 'M18 5m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0M6 12m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0M18 19m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0M8.6 13.5l6.8 4M15.4 6.5l-6.8 4', 'promo', 1],
    ['trophy', 'ถ้วยรางวัล', 'M7 4h10v5a5 5 0 0 1-10 0zM7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4M12 14v4M8 21h8M9 18h6', 'promo', 1],
    ['crown', 'มงกุฎ', 'M3 7l4.5 4L12 4l4.5 7L21 7l-2 12H5z', 'promo'],
    ['flag', 'ธง', 'M5 21V4M5 4h12l-2 4 2 4H5', 'promo', 1],
    ['youtube', 'YouTube', 'M2 8a4 4 0 0 1 4-4h12a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4zM10 8.5v7l6-3.5z', 'sns'],
    ['twitch', 'Twitch', 'M5 2h16v12l-5 5h-4l-3 3H7v-3H3V6zM11 7v5h2V7zM15.5 7v5h2V7z', 'sns'],
    ['tiktok', 'TikTok', 'M14 2h3a5 5 0 0 0 4 4v3a8 8 0 0 1-4-1.2V15a6.5 6.5 0 1 1-6.5-6.5h.5v3.2a3.3 3.3 0 1 0 3 3.3z', 'sns'],
    ['facebook', 'Facebook', 'M12 2a10 10 0 1 1 0 20a10 10 0 1 1 0-20zM13.6 21.9V15h2.4l.4-3h-2.8v-1.8c0-.9.3-1.5 1.5-1.5h1.4V6.1a19 19 0 0 0-2.1-.1c-2.1 0-3.5 1.3-3.5 3.6V12H8.4v3h2.5v6.9z', 'sns'],
    ['instagram', 'Instagram', 'M8 3h8a5 5 0 0 1 5 5v8a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5V8a5 5 0 0 1 5-5zM12 12m-4 0a4 4 0 1 0 8 0a4 4 0 1 0-8 0M17.5 6.5h0', 'sns', 1],
    ['x', 'X', 'M3 3h5.2l12.8 18h-5.2zM16.8 3h3L7.2 21h-3z', 'sns'],
    ['discord', 'Discord', 'M19.5 5.5A17 17 0 0 0 15.3 4l-.5 1a15 15 0 0 0-5.6 0l-.5-1a17 17 0 0 0-4.2 1.5C1.9 9.6 1.2 13.6 1.5 17.5A17 17 0 0 0 6.7 20l1.1-1.7a11 11 0 0 1-1.7-.8l.4-.3a12 12 0 0 0 11 0l.4.3a11 11 0 0 1-1.7.8l1.1 1.7a17 17 0 0 0 5.2-2.5c.4-4.6-.7-8.6-3-12zM8.7 15.2c-1 0-1.9-1-1.9-2.1s.8-2.1 1.9-2.1 1.9 1 1.9 2.1-.8 2.1-1.9 2.1zM15.3 15.2c-1 0-1.9-1-1.9-2.1s.8-2.1 1.9-2.1 1.9 1 1.9 2.1-.8 2.1-1.9 2.1z', 'sns'],
    ['kick', 'Kick', 'M3 3h6v5h2V5h2V3h6v6h-2v2h-2v2h2v2h2v6h-6v-2h-2v-3H9v5H3z', 'sns'],
    ['line', 'LINE', 'M12 3C6.5 3 2 6.6 2 11c0 4 3.6 7.3 8.4 7.9.4.1.9.3 1 .6.1.3 0 .8 0 1.1l-.2.9c0 .3-.2 1 .9.6 1.1-.5 6-3.6 8.2-6.1C21.7 14.4 22 12.8 22 11c0-4.4-4.5-8-10-8zM5.2 8.5h1.3v3.8h2v1.2H5.2zM9.1 8.5h1.3v5H9.1zM11.2 8.5h1.2l2 3v-3h1.2v5h-1.2l-2-3v3h-1.2zM16.4 8.5H19v1.1h-1.4v.9H19v1.1h-1.4v.8H19v1.1h-2.6z', 'sns'],
    ['bluesky', 'Bluesky', 'M6 4c2.5 1.9 5.2 5.6 6 7.6.8-2 3.5-5.7 6-7.6 1.8-1.3 4.7-2.4 4.7.9 0 .7-.4 5.5-.6 6.3-.8 2.8-3.6 3.5-6.1 3 4.4.8 5.5 3.2 3.1 5.7-4.6 4.7-6.6-1.2-7.1-2.7-.5 1.5-2.5 7.4-7.1 2.7-2.4-2.5-1.3-4.9 3.1-5.7-2.5.4-5.3-.2-6.1-3-.2-.8-.6-5.6-.6-6.3 0-3.3 2.9-2.2 4.7-.9z', 'sns'],
    ['telegram', 'Telegram', 'M22 3L2 11l6 2.2L18 6l-8.2 8.6.2 6.4 3.3-4.2L18 20z', 'sns'],
    ['patreon', 'Patreon', 'M15 3a6.5 6.5 0 1 1 0 13a6.5 6.5 0 1 1 0-13zM3 3h3.5v18H3z', 'sns'],
    ['steam', 'Steam', 'M12 2a10 10 0 1 1-9.6 12.8l3.9 1.6a2.9 2.9 0 0 0 5.6-.8l3.4-2.5a3.8 3.8 0 1 0-3.8-3.8L9 12.8a2.9 2.9 0 0 0-1.8.4L2.1 11A10 10 0 0 1 12 2zM15.3 7.2a2.4 2.4 0 1 0 0 4.8a2.4 2.4 0 1 0 0-4.8z', 'sns'],
    ['heart', 'หัวใจ', 'M12 21.3l-1.5-1.3C5.1 15.2 2 12.4 2 8.6 2 5.5 4.4 3 7.5 3c1.7 0 3.4.8 4.5 2.1C13.1 3.8 14.8 3 16.5 3 19.6 3 22 5.5 22 8.6c0 3.8-3.1 6.6-8.5 11.4z', 'deco'],
    ['star', 'ดาว', 'M12 2l3 6.6 7.2.8-5.4 4.9 1.5 7.1L12 17.8l-6.3 3.6 1.5-7.1-5.4-4.9L9 8.6z', 'deco'],
    ['sparkle', 'ประกาย', 'M10 2l1.8 5.2L17 9l-5.2 1.8L10 16l-1.8-5.2L3 9l5.2-1.8zM18 13l.9 2.1L21 16l-2.1.9L18 19l-.9-2.1L15 16l2.1-.9z', 'deco'],
    ['fire', 'ไฟลุก', 'M12 2c1 4 6 6 6 12a6 6 0 0 1-12 0c0-3 1.5-4.5 3-6 0 2 1 3 2 3 0-3-1-6 1-9z', 'deco'],
    ['bolt', 'สายฟ้า', 'M13 2L4 14h7l-1 8 9-12h-7z', 'deco'],
    ['music', 'โน้ตเพลง', 'M9 4.5l11-2.5v13.6a3 3 0 1 1-2-2.8V6.6l-7 1.6v9.4a3 3 0 1 1-2-2.8z', 'deco'],
    ['cat', 'แมวพิกเซล', 'M3 4h3v2h2v2h8V6h2V4h3v16H3zM7.5 11h2v3h-2zM14.5 11h2v3h-2zM11 15h2v1.5h-2z', 'deco'],
    ['dice', 'ลูกเต๋า', 'M4 4h16v16H4zM8.5 8.5h0M15.5 8.5h0M12 12h0M8.5 15.5h0M15.5 15.5h0', 'deco', 1],
    ['rocket', 'จรวด', 'M12 15l-3-3c1.5-4.5 5-8 10-9-1 5-4.5 8.5-7 12zM9 12H5l2.5-4H12M12 15v4l4-2.5V12M6.5 16.5C5 17.5 4.5 20 4.5 20s2.5-.5 3.5-2', 'deco', 1],
    ['shield', 'โล่', 'M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5z', 'deco']
  ];
  function mkIconPath(ic, color) {
    return ic[4] ? `<path d="${ic[2]}" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>` : `<path d="${ic[2]}" fill="${color}" fill-rule="evenodd"/>`;
  }
  const mkIconSvg = (ic, size, color = 'currentColor') => `<svg viewBox="0 0 24 24" width="${size}" height="${size}">${mkIconPath(ic, color)}</svg>`;
  // what the settings panel remembers between redraws: the open card, the icon group, the icon being moved
  const MK_UI = { open: 'style', tab: 'live', edit: '', txt: false, itxt: false };
  function mkIconList(v) {
    const out = {};
    if (v && typeof v === 'object') MK_ICONS.forEach(([k]) => { const q = v[k]; if (q && typeof q === 'object') {
      out[k] = { x: Math.max(0, Math.min(1000, Number(q.x) || 0)), y: Math.max(0, Math.min(1000, Number(q.y) || 0)) };
      if (q.text) out[k].text = String(q.text).slice(0, 40);
      if (MK_TEXT_POS.some(([v]) => v === q.pos)) out[k].pos = q.pos;
      if (dgSafeColor(q.color, '')) out[k].color = dgSafeColor(q.color, '');   // this icon's own colour (else the shared icon colour)
      if (q.tOwn) {   // this icon's own caption look (font, colour, stroke, shadow, size); else the shared caption look
        out[k].tOwn = true;
        if (typeof q.tFont === 'string' && q.tFont) out[k].tFont = q.tFont.slice(0, 60);
        ['tColor', 'tStrokeC', 'tShadowC'].forEach(f => { if (dgSafeColor(q[f], '')) out[k][f] = dgSafeColor(q[f], ''); });
        ['tStroke', 'tShadow'].forEach(f => { if (q[f] != null) out[k][f] = !!q[f]; });
        ['tStrokeW', 'tShadowB', 'tSize'].forEach(f => { if (Number.isFinite(Number(q[f])) && q[f] !== '' && q[f] != null) out[k][f] = Number(q[f]); });
      }
    } });
    return out;
  }
  // where an icon's caption sits: beside, above or below the icon
  const MK_TEXT_POS = [['left', 'ซ้าย'], ['right', 'ขวา'], ['top', 'บน'], ['bottom', 'ล่าง']];
  // owner's text look: font, colour, stroke, shadow (keys = prefix + Font / Color / Stroke / StrokeW / StrokeC / Shadow / ShadowB / ShadowC)
  function mkTextStyle(w, P, defFont, defColor) {
    const n = (v, lo, hi, d) => { const x = Number(v); return Number.isFinite(x) && v !== '' && v != null ? Math.max(lo, Math.min(hi, x)) : d; };
    return {
      font: BP3_WEB_FONTS.includes(w[P + 'Font']) ? w[P + 'Font'] : defFont, color: dgSafeColor(w[P + 'Color'], defColor), ownColor: !!dgSafeColor(w[P + 'Color'], ''),
      stroke: !!w[P + 'Stroke'], sw: n(w[P + 'StrokeW'], 1, 8, 2), sc: dgSafeColor(w[P + 'StrokeC'], '#000000'),
      shadow: !!w[P + 'Shadow'], sb: n(w[P + 'ShadowB'], 0, 20, 4), shc: dgSafeColor(w[P + 'ShadowC'], '#000000')
    };
  }
  // the SVG attributes for that look (+ the shadow filter for <defs>)
  function mkTextFx(ts, s, fid) {
    let a = '', def = '';
    if (ts.font) a += ` font-family="'${ts.font}', Kanit, 'Segoe UI', sans-serif"`;
    if (ts.color) a += ` fill="${ts.color}"`;
    if (ts.stroke) a += ` stroke="${ts.sc}" stroke-width="${mkR(ts.sw * 2 * s)}" stroke-linejoin="round" paint-order="stroke"`;
    if (ts.shadow) {
      def = `<filter id="${fid}" x="-30%" y="-60%" width="160%" height="220%"><feDropShadow dx="0" dy="${mkR(2 * s)}" stdDeviation="${mkR(Math.max(0.01, ts.sb * s))}" flood-color="${ts.shc}"/></filter>`;
      a += ` filter="url(#${fid})"`;
    }
    return { a, def };
  }
  // one icon's own caption look: its t* keys, each falling back to the shared caption look
  function mkIconTextStyle(o, q) {
    const sh = o.its, n = (v, lo, hi, d) => { const x = Number(v); return Number.isFinite(x) && v !== '' && v != null ? Math.max(lo, Math.min(hi, x)) : d; };
    return {
      font: BP3_WEB_FONTS.includes(q.tFont) ? q.tFont : sh.font, color: dgSafeColor(q.tColor, sh.color), ownColor: !!dgSafeColor(q.tColor, ''),
      stroke: q.tStroke != null ? !!q.tStroke : sh.stroke, sw: n(q.tStrokeW, 1, 8, sh.sw), sc: dgSafeColor(q.tStrokeC, sh.sc),
      shadow: q.tShadow != null ? !!q.tShadow : sh.shadow, sb: n(q.tShadowB, 0, 20, sh.sb), shc: dgSafeColor(q.tShadowC, sh.shc),
      size: n(q.tSize, 10, 120, sh.size)
    };
  }
  function mkIconsSvg(o, W, H, s, fx, fid = 'mk') {
    const z = o.iconSize * s, fs = o.its.size * s, gap = 8 * s;
    return MK_ICONS.filter(([k]) => o.icons[k]).map((ic) => {
      const q = o.icons[ic[0]], t = String(q.text || '').trim(), col = q.color || o.iconColor;
      let cap = '';
      if (t) {   // the caption moves with its icon
        const own = q.tOwn ? mkIconTextStyle(o, q) : null;
        const fs = (own ? own.size : o.its.size) * s, ofx = own ? mkTextFx(own, s, fid + 'ti' + ic[0]) : null;
        const pos = q.pos || 'right';
        const x = pos === 'left' ? -z / 2 - gap : pos === 'right' ? z / 2 + gap : 0;
        const y = pos === 'top' ? -z / 2 - gap - fs / 2 : pos === 'bottom' ? z / 2 + gap + fs / 2 : 0;
        cap = `<text class="mk-icon-text" data-i18n-skip x="${mkR(x)}" y="${mkR(y)}" font-size="${mkR(fs)}" text-anchor="${pos === 'left' ? 'end' : pos === 'right' ? 'start' : 'middle'}" dominant-baseline="central"${ofx ? ofx.a : fx.a}>${piEsc(t)}</text>`;
        if (ofx && ofx.def) cap = `<defs>${ofx.def}</defs>` + cap;
      }
      return `<g class="mk-icon" data-mk-icon="${ic[0]}" transform="translate(${mkR(q.x / 1000 * W)} ${mkR(q.y / 1000 * H)})"><g transform="translate(${mkR(-z / 2)} ${mkR(-z / 2)}) scale(${mkR(z / 24 * 100) / 100})">${mkIconPath(ic, col)}</g>${cap}</g>`;
    }).join('');
  }
  // each style's own label, used when the owner leaves the label text empty
  const MK_BADGE_TEXT = {
    techwhite: 'LIVE', neon: 'ON AIR', pastel: 'ON AIR ♡', hud: 'SYS.ONLINE // REC', glass: 'LIVE', pixel: 'PLAYER 1', minimal: 'LIVE STREAM', washi: 'LIVE',
    comic: 'LIVE!', royal: 'ROYAL STREAM', techwear: '▶ LIVE', rpg: '▶ LIVE', sakura: 'LIVE', candy: 'LIVE ♥', cyberpunk: 'ONLINE_', galaxy: 'LIVE',
    cafe: 'NOW LIVE', carbon: 'LIVE', vaporwave: 'LIVE', idol: 'LIVE ♡', sumi: 'LIVE', esports: 'LIVE', frost: 'LIVE', blueprint: 'REC LIVE',
    aurora: 'LIVE', deepsea: 'LIVE', lava: 'LIVE', circuit: 'ONLINE', terminal: '> LIVE_', handheld: 'PRESS START', arcade: 'INSERT COIN', chalk: 'LIVE', notebook: 'LIVE', cork: 'LIVE', denim: 'LIVE', leather: 'LIVE', marble: 'LIVE', tropical: 'SUMMER LIVE', spooky: 'SPOOKY LIVE', xmas: 'MERRY LIVE', fireworks: 'LIVE', songkran: 'LIVE', thaigold: 'LIVE', lunar: 'LUCKY LIVE',
    pharaoh: 'LIVE', steampunk: 'LIVE', station: 'LIVE', hazard: 'CAUTION LIVE', camo: 'ON MISSION', graffiti: 'LIVE', watercolor: 'LIVE', origami: 'LIVE', lowpoly: 'LIVE', memphis: 'LIVE', bauhaus: 'LIVE', artdeco: 'LIVE', stained: 'LIVE', honeycomb: 'LIVE', digirain: 'SYSTEM LIVE', glitch: 'LIVE', hologram: 'LIVE', amethyst: 'LIVE', cloudy: 'LIVE', nightcity: 'LIVE',
    moonlight: 'NIGHT LIVE', rainy: 'LIVE', autumn: 'LIVE', knit: 'LIVE', gingham: 'LIVE', seventies: 'LIVE', millennium: 'LIVE', retroos: 'LIVE.EXE', manga: 'LIVE!!', studio: 'ON AIR', ninja: 'LIVE', arcane: 'LIVE', biolab: 'LIVE', papercut: 'LIVE', scrapbook: 'LIVE', botanical: 'LIVE', mecha: 'LIVE', gothic: 'LIVE', zen: 'LIVE', radar: 'SCANNING',
    vinyl: 'NOW PLAYING', film: 'NOW SHOWING', desert: 'LIVE', safari: 'WILD LIVE', chess: 'CHECKMATE', beach: 'BEACH LIVE', alpine: 'LIVE', ricefield: 'LIVE',
    treasure: 'LIVE', western: 'WANTED', castle: 'LIVE', newspaper: 'BREAKING LIVE', cassette: 'SIDE A', pitch: 'KICK OFF', dusk: 'LIVE', moroccan: 'LIVE',
    tartan: 'LIVE', bubbletea: 'LIVE', circus: 'SHOWTIME', loykrathong: 'LIVE'
  };
  // other words some styles draw on the frame: [key, field name, the style's own word]. The owner can change each one; empty hides it.
  const MK_WORDS = {
    pixel: [['pixHearts', 'ใต้ป้าย', '♥♥♥']],
    techwear: [['twTop', 'หัวแผง', 'CURRENT'], ['twNum', 'มุมขวาแผง', '// 0303'], ['twStrip', 'แถบล่าง', '#0303 // STREAM']],
    rpg: [['rpgChat', 'หัวช่องแชท', 'COMMENT']],
    sumi: [['sumiSeal', 'ตราประทับ', 'ON AIR']],
    blueprint: [['bpScreen', 'ป้ายจอเกม', 'SCREEN']]
  };
  // each style's own colours: a1 / a2 = accent colours, base = the frame
  const MK_DEFAULT_TONE = {
    techwhite: ['#22d3ee', '#e040fb', '#f3f5fa'], neon: ['#22d3ee', '#f472b6', '#0b0d1a'], pastel: ['#f9a8d4', '#a5b4fc', '#fdf2f8'],
    hud: ['#22d3ee', '#facc15', '#0d1117'], glass: ['#7dd3fc', '#c4b5fd', '#94a3b8'], pixel: ['#f472b6', '#38bdf8', '#1b1033'],
    minimal: ['#111827', '#9ca3af', '#f7f7f5'], washi: ['#c2410c', '#0f766e', '#f5efe2'], comic: ['#111111', '#ef4444', '#fde047'], royal: ['#f5c542', '#b8860b', '#121735'],
    techwear: ['#c6ff1a', '#ffffff', '#151515'], rpg: ['#ffffff', '#ffffff', '#000000'], sakura: ['#f472b6', '#fbcfe8', '#fff1f5'],
    candy: ['#fb7185', '#60a5fa', '#fefce8'], cyberpunk: ['#fde047', '#ec4899', '#0d0d12'], galaxy: ['#a78bfa', '#22d3ee', '#0b0820'],
    cafe: ['#f5deb3', '#c08457', '#4a2f1e'], carbon: ['#ef4444', '#f8fafc', '#18181b'], vaporwave: ['#f472b6', '#22d3ee', '#2e1065'],
    idol: ['#f472b6', '#60a5fa', '#ffffff'], sumi: ['#111111', '#dc2626', '#f5f0e6'], esports: ['#38bdf8', '#f43f5e', '#0f172a'],
    frost: ['#38bdf8', '#ffffff', '#e0f2fe'], blueprint: ['#ffffff', '#93c5fd', '#1e3a8a'],
    aurora: ['#34d399', '#a78bfa', '#06141f'], deepsea: ['#38bdf8', '#5eead4', '#062a4a'], lava: ['#f97316', '#facc15', '#1c0f0a'], circuit: ['#4ade80', '#facc15', '#052e16'], terminal: ['#22c55e', '#86efac', '#030712'], handheld: ['#0f380f', '#306230', '#9bbc0f'], arcade: ['#facc15', '#ef4444', '#0a0a0f'], chalk: ['#f8fafc', '#fde68a', '#1f3b2d'], notebook: ['#ef4444', '#60a5fa', '#fdfdf8'], cork: ['#ef4444', '#facc15', '#b98a5a'], denim: ['#f59e0b', '#fde68a', '#1e3a5f'], leather: ['#fbbf24', '#fde68a', '#5b3a29'], marble: ['#c9a227', '#9ca3af', '#f8f7f4'], tropical: ['#f97316', '#14b8a6', '#fff7ed'], spooky: ['#f97316', '#a855f7', '#1a0b2e'], xmas: ['#ef4444', '#22c55e', '#0f2a1d'], fireworks: ['#f472b6', '#facc15', '#0b1026'], songkran: ['#0ea5e9', '#f472b6', '#e0f7ff'], thaigold: ['#d4a017', '#f5d77a', '#5a0f12'], lunar: ['#facc15', '#fde68a', '#9f1d1d'],
    pharaoh: ['#d4a017', '#0e7490', '#d6b98c'], steampunk: ['#d4a017', '#b45309', '#2b1d14'], station: ['#f97316', '#e5e7eb', '#2a2f38'], hazard: ['#facc15', '#111111', '#1a1a1a'], camo: ['#a3e635', '#d6d3d1', '#3f4a2f'], graffiti: ['#ec4899', '#22d3ee', '#3a2a2a'], watercolor: ['#f472b6', '#60a5fa', '#fbf8f3'], origami: ['#f43f5e', '#f59e0b', '#fdf6ec'], lowpoly: ['#6366f1', '#06b6d4', '#1e1b4b'], memphis: ['#f472b6', '#22d3ee', '#fffbeb'], bauhaus: ['#dc2626', '#2563eb', '#f5f0e1'], artdeco: ['#d4af37', '#f5e6b8', '#0d0d0d'], stained: ['#f59e0b', '#3b82f6', '#111111'], honeycomb: ['#facc15', '#f59e0b', '#1f1405'], digirain: ['#22c55e', '#bbf7d0', '#020a04'], glitch: ['#22d3ee', '#f43f5e', '#0a0a0a'], hologram: ['#67e8f9', '#c084fc', '#0c1222'], amethyst: ['#c084fc', '#f0abfc', '#1e0b33'], cloudy: ['#60a5fa', '#ffffff', '#dbeafe'], nightcity: ['#fbbf24', '#a78bfa', '#0b1020'],
    moonlight: ['#fde68a', '#93c5fd', '#0f172a'], rainy: ['#93c5fd', '#cbd5e1', '#1e293b'], autumn: ['#ea580c', '#facc15', '#fff7ed'], knit: ['#fef3c7', '#fca5a5', '#9f1239'], gingham: ['#ef4444', '#ffffff', '#fff5f5'], seventies: ['#ea580c', '#facc15', '#3b2416'], millennium: ['#c0c0d0', '#f0abfc', '#e9e7f5'], retroos: ['#000080', '#1084d0', '#c0c0c0'], manga: ['#111111', '#111111', '#ffffff'], studio: ['#f472b6', '#22d3ee', '#111827'], ninja: ['#dc2626', '#f5f5f4', '#0c0a09'], arcane: ['#a78bfa', '#fde68a', '#120a24'], biolab: ['#84cc16', '#22d3ee', '#071a12'], papercut: ['#0ea5e9', '#14b8a6', '#ecfeff'], scrapbook: ['#f472b6', '#fbbf24', '#f7f1e3'], botanical: ['#166534', '#d97706', '#fbfaf5'], mecha: ['#f97316', '#e5e7eb', '#374151'], gothic: ['#a855f7', '#e5e7eb', '#140b1f'], zen: ['#78716c', '#65a30d', '#e7e2d6'], radar: ['#4ade80', '#bbf7d0', '#03140a'],
    vinyl: ['#ef4444', '#f5f5f5', '#141414'], film: ['#fbbf24', '#f5f5f5', '#1a1a1a'], desert: ['#d97706', '#92400e', '#fde7c2'], safari: ['#1c1917', '#fef3c7', '#f59e0b'],
    chess: ['#111827', '#92400e', '#f5e6c8'], beach: ['#0ea5e9', '#f97316', '#fef3c7'], alpine: ['#1e3a8a', '#93c5fd', '#e0f2fe'], ricefield: ['#65a30d', '#facc15', '#ecfccb'],
    treasure: ['#7c2d12', '#b91c1c', '#f3e3bf'], western: ['#3b1d0b', '#fde68a', '#c2834a'], castle: ['#374151', '#b91c1c', '#9ca3af'], newspaper: ['#111111', '#6b7280', '#f5f5f0'],
    cassette: ['#f97316', '#facc15', '#27272a'], pitch: ['#ffffff', '#86efac', '#15803d'], dusk: ['#fb923c', '#fde68a', '#1e1b4b'], moroccan: ['#fbbf24', '#f8fafc', '#0f766e'],
    tartan: ['#14532d', '#facc15', '#7f1d1d'], bubbletea: ['#7c4a2d', '#f9a8d4', '#fdf4e3'], circus: ['#dc2626', '#facc15', '#fff7ed'], loykrathong: ['#facc15', '#f472b6', '#0c1445']
  };
  const MK_TONES = [['#22d3ee', '#e040fb'], ['#3b82f6', '#06b6d4'], ['#22c55e', '#a3e635'], ['#fb923c', '#f43f5e'], ['#8b5cf6', '#ec4899'],
    ['#f5c542', '#d97706'], ['#ef4444', '#f97316'], ['#f9a8d4', '#a5b4fc'], ['#14b8a6', '#0ea5e9'], ['#e5e7eb', '#9ca3af']];
  // the owner's own background picture: only a file imported into the app (/playroom-media/<sha256>.<ext>)
  function mkBgOpts(w) {
    const url = /^\/playroom-media\/[a-f0-9]{64}\.[a-z0-9]+$/.test(String(w.maskBgImg || '')) ? w.maskBgImg : '';
    const num = (v, lo, hi, d) => { const n = Number(v); return v === '' || v == null || !Number.isFinite(n) ? d : Math.max(lo, Math.min(hi, n)); };
    return { url, iw: num(w.maskBgW, 0, 100000, 0), ih: num(w.maskBgH, 0, 100000, 0), zoom: num(w.maskBgZoom, 100, 400, 100), x: num(w.maskBgX, 0, 1000, 500), y: num(w.maskBgY, 0, 1000, 500) };
  }
  function mkOpts(w) {
    const style = MK_STYLES.some(s => s[0] === w.maskStyle) ? w.maskStyle : 'techwhite';
    const d = MK_DEFAULT_TONE[style];
    return {
      style, side: w.maskSide === 'left' ? 'left' : 'right', game: w.maskGame === '4:3' ? '4:3' : '16:9',
      cam: ['1:1', '4:3', '16:9'].includes(w.maskCam) ? w.maskCam : '1:1', camOn: w.maskCamOn !== false,
      badgeOn: w.maskBadgeOn !== false, btext: String(w.maskBadgeText || '').trim().slice(0, 80), marquee: w.maskBadgeMarquee !== false,
      // the owner emptied the label on purpose: an empty plate, no style word (older layouts: empty text = the style's word)
      bblank: w.maskBadgeBlank === true && !String(w.maskBadgeText || '').trim(),
      // chat area: height as % of the room it has, and where it sits in that room (0 = top, 1000 = bottom)
      chatH: Math.max(15, Math.min(100, Number(w.maskChatH) || 100)), chatY: Math.max(0, Math.min(1000, Number(w.maskChatY) || 0)),
      wts: mkTextStyle(w, 'maskWord', '', ''),
      words: w.maskWords && typeof w.maskWords === 'object' ? w.maskWords : {},
      bx: Number.isFinite(Number(w.maskBadgeX)) && w.maskBadgeX !== '' && w.maskBadgeX != null ? Math.max(0, Math.min(1000, Number(w.maskBadgeX))) : null,
      by: Number.isFinite(Number(w.maskBadgeY)) && w.maskBadgeY !== '' && w.maskBadgeY != null ? Math.max(0, Math.min(1000, Number(w.maskBadgeY))) : null,
      icons: mkIconList(w.maskIcons), iconSize: Math.max(16, Math.min(160, Number(w.maskIconSize) || 44)),
      a1: dgSafeColor(w.maskA1, d[0]), a2: dgSafeColor(w.maskA2, d[1]), base: dgSafeColor(w.maskBase, d[2]),
      iconColor: dgSafeColor(w.maskIconColor, dgSafeColor(w.maskA1, d[0])),
      bts: mkTextStyle(w, 'maskBadge', '', ''),
      bg: mkBgOpts(w),
      its: { ...mkTextStyle(w, 'maskIT', 'Kanit', dgSafeColor(w.maskIconColor, dgSafeColor(w.maskA1, d[0]))), size: Math.max(10, Math.min(120, Number(w.maskITSize) || 28)) }
    };
  }
  const mkLum = (hex) => { const h = hex.replace('#', ''); const f = h.length === 3 ? h.split('').map(c => c + c).join('') : h.slice(0, 6); const n = parseInt(f, 16); return ((n >> 16 & 255) * 299 + (n >> 8 & 255) * 587 + (n & 255) * 114) / 255000; };
  // the spaces, for a panel on the right; a left panel mirrors every x
  function mkGeo(o, W, H) {
    const s = Math.max(0.05, H / 1080), m = Math.round(28 * s), pad = Math.round(18 * s);
    const ga = o.game === '4:3' ? 4 / 3 : 16 / 9, ca = { '1:1': 1, '4:3': 4 / 3, '16:9': 16 / 9 }[o.cam];
    let gh = o.game === '4:3' ? H - 2 * m : Math.round(H * 0.75), gw = Math.round(gh * ga);
    const minP = Math.round(300 * s);
    if (W - gw - 3 * m < minP) { gw = Math.max(20, W - 3 * m - minP); gh = Math.round(gw / ga); }
    const game = { x: m, y: m, w: gw, h: gh };
    const panel = { x: 2 * m + gw, y: m, w: Math.max(20, W - 3 * m - gw), h: H - 2 * m };
    let cw = panel.w - 2 * pad, ch = Math.round(cw / ca);
    if (ch > panel.h * 0.55) { ch = Math.round(panel.h * 0.55); cw = Math.round(ch * ca); }
    // no webcam: no camera slot, the chat area runs down to the bottom of the panel
    const cam = o.camOn ? { x: panel.x + Math.round((panel.w - cw) / 2), y: panel.y + panel.h - pad - ch, w: cw, h: ch } : null;
    const head = Math.round(118 * s), chatEnd = cam ? cam.y - pad : panel.y + panel.h - pad;
    const room = Math.max(0, chatEnd - panel.y - head), chH = Math.round(room * (o.chatH || 100) / 100);
    const chat = { x: panel.x + pad, y: panel.y + head + Math.round((room - chH) * (o.chatY || 0) / 1000), w: panel.w - 2 * pad, h: chH };
    const stripY = game.y + game.h + m, stripH = H - m - stripY;
    const strip = stripH > 50 * s ? { x: m, y: stripY, w: gw, h: stripH } : null;
    const g = { W, H, s, m, pad, game, panel, cam, chat, strip, left: o.side === 'left' };
    if (g.left) [game, panel, cam, chat, strip].forEach(r => { if (r) r.x = W - r.x - r.w; });
    return g;
  }
  const mkR = (n) => Math.round(n * 10) / 10;
  function mkRound(r, rad) {
    const { x, y, w, h } = r, k = Math.max(0, Math.min(rad, w / 2, h / 2));
    return `M${mkR(x + k)} ${mkR(y)}H${mkR(x + w - k)}A${mkR(k)} ${mkR(k)} 0 0 1 ${mkR(x + w)} ${mkR(y + k)}V${mkR(y + h - k)}A${mkR(k)} ${mkR(k)} 0 0 1 ${mkR(x + w - k)} ${mkR(y + h)}H${mkR(x + k)}A${mkR(k)} ${mkR(k)} 0 0 1 ${mkR(x)} ${mkR(y + h - k)}V${mkR(y + k)}A${mkR(k)} ${mkR(k)} 0 0 1 ${mkR(x + k)} ${mkR(y)}Z`;
  }
  function mkChamfer(r, c) {
    const { x, y, w, h } = r; c = Math.min(c, w / 3, h / 3);
    return `M${mkR(x + c)} ${mkR(y)}H${mkR(x + w)}V${mkR(y + h - c)}L${mkR(x + w - c)} ${mkR(y + h)}H${mkR(x)}V${mkR(y + c)}Z`;
  }
  function mkPixel(r, p) {
    const { x, y, w, h } = r; p = Math.min(p, w / 6, h / 6);
    const a = (pts) => 'M' + pts.map(q => mkR(q[0]) + ' ' + mkR(q[1])).join('L') + 'Z';
    return a([[x + 2 * p, y], [x + w - 2 * p, y], [x + w - 2 * p, y + p], [x + w - p, y + p], [x + w - p, y + 2 * p], [x + w, y + 2 * p], [x + w, y + h - 2 * p], [x + w - p, y + h - 2 * p], [x + w - p, y + h - p],
      [x + w - 2 * p, y + h - p], [x + w - 2 * p, y + h], [x + 2 * p, y + h], [x + 2 * p, y + h - p], [x + p, y + h - p], [x + p, y + h - 2 * p], [x, y + h - 2 * p], [x, y + 2 * p], [x + p, y + 2 * p], [x + p, y + p], [x + 2 * p, y + p]]);
  }
  // per-corner radii [top-left, top-right, bottom-right, bottom-left]: arch (round top) and leaf (two opposite round corners)
  function mkCorners(r, ks) {
    const { x, y, w, h } = r, m = Math.min(w / 2, h / 2), [a, b, c, d] = ks.map(k => Math.max(0, Math.min(k, m)));
    return `M${mkR(x + a)} ${mkR(y)}H${mkR(x + w - b)}A${mkR(b)} ${mkR(b)} 0 0 1 ${mkR(x + w)} ${mkR(y + b)}V${mkR(y + h - c)}A${mkR(c)} ${mkR(c)} 0 0 1 ${mkR(x + w - c)} ${mkR(y + h)}H${mkR(x + d)}A${mkR(d)} ${mkR(d)} 0 0 1 ${mkR(x)} ${mkR(y + h - d)}V${mkR(y + a)}A${mkR(a)} ${mkR(a)} 0 0 1 ${mkR(x + a)} ${mkR(y)}Z`;
  }
  // corners cut inward as quarter circles (ticket / marquee look)
  function mkNotch(r, k) {
    const { x, y, w, h } = r; k = Math.max(0, Math.min(k, w / 4, h / 4));
    return `M${mkR(x + k)} ${mkR(y)}H${mkR(x + w - k)}A${mkR(k)} ${mkR(k)} 0 0 0 ${mkR(x + w)} ${mkR(y + k)}V${mkR(y + h - k)}A${mkR(k)} ${mkR(k)} 0 0 0 ${mkR(x + w - k)} ${mkR(y + h)}H${mkR(x + k)}A${mkR(k)} ${mkR(k)} 0 0 0 ${mkR(x)} ${mkR(y + h - k)}V${mkR(y + k)}A${mkR(k)} ${mkR(k)} 0 0 0 ${mkR(x + k)} ${mkR(y)}Z`;
  }
  // all four corners cut straight (eight sides)
  function mkOcta(r, c) {
    const { x, y, w, h } = r; c = Math.max(0, Math.min(c, w / 3, h / 3));
    return `M${mkR(x + c)} ${mkR(y)}H${mkR(x + w - c)}L${mkR(x + w)} ${mkR(y + c)}V${mkR(y + h - c)}L${mkR(x + w - c)} ${mkR(y + h)}H${mkR(x + c)}L${mkR(x)} ${mkR(y + h - c)}V${mkR(y + c)}Z`;
  }
  const mkGrow = (r, d) => ({ x: r.x - d, y: r.y - d, w: r.w + 2 * d, h: r.h + 2 * d });
  // one style = how the holes are cut, the frame fill, decorations (clipped to the frame) and the hole outlines
  function mkStyleParts(st, o, g, id) {
    const s = g.s, S = (n) => mkR(n * s), A1 = o.a1, A2 = o.a2, B = o.base, dark = mkLum(B) < 0.45;
    const ink = dark ? '#ffffff' : '#141a26', soft = dark ? 'rgba(255,255,255,.08)' : 'rgba(20,26,38,.07)';
    const P = g.panel, G = g.game, C = g.cam;
    const grad = `<linearGradient id="${id}a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${A1}"/><stop offset="1" stop-color="${A2}"/></linearGradient>`;
    const glow = (n) => `<filter id="${id}g" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="${S(n)}" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>`;
    const dots = (gap, r, color) => `<pattern id="${id}d" width="${S(gap)}" height="${S(gap)}" patternUnits="userSpaceOnUse"><circle cx="${S(gap / 2)}" cy="${S(gap / 2)}" r="${S(r)}" fill="${color}"/></pattern>`;
    const star = (cx, cy, r, fill) => `<path d="M${mkR(cx)} ${mkR(cy - r)}Q${mkR(cx + r * .15)} ${mkR(cy - r * .15)} ${mkR(cx + r)} ${mkR(cy)}Q${mkR(cx + r * .15)} ${mkR(cy + r * .15)} ${mkR(cx)} ${mkR(cy + r)}Q${mkR(cx - r * .15)} ${mkR(cy + r * .15)} ${mkR(cx - r)} ${mkR(cy)}Q${mkR(cx - r * .15)} ${mkR(cy - r * .15)} ${mkR(cx)} ${mkR(cy - r)}Z" fill="${fill}"/>`;
    const T = o.bblank ? '' : (o.btext || MK_BADGE_TEXT[st] || 'LIVE');   // the label's words ('' = the owner's empty plate)
    const twRaw = (t, size, ls = 0) => { let n = 0, c = 0; for (const ch of String(t)) { c++; n += /[\u2E80-\u9FFF\uF900-\uFAFF\uFF00-\uFFEF]/.test(ch) ? 1 : /[A-Z0-9@#%&]/.test(ch) ? 0.72 : /[\u0E00-\u0E7F]/.test(ch) ? 0.5 : 0.58; } return (n * size + c * ls) * s; };
    // the label's frame never grows wider than this; longer words slide or shrink inside it. Styles whose label has
    // extra pieces beside the words (seal, stripes, sun) set a smaller room so the whole label stays inside the panel.
    let maxT = Math.max(S(120), P.w - S(150));
    const roomFor = (extra) => { maxT = Math.max(S(80), P.w - extra); };
    const tw = (t, size, ls = 0) => t === T ? Math.min(twRaw(t, size, ls), maxT) : twRaw(t, size, ls);
    const W_ = (k, def) => { const v = o.words[k]; return v == null ? def : String(v).slice(0, 30); };   // a style word, or the owner's own (empty = hidden)
    // the owner's own words are never translated (data-i18n-skip)
    const textEl = (x, y, t, size, fill, extra) => `<text${/data-mkw/.test(extra) ? ' data-i18n-skip' : ''} x="${mkR(x)}" y="${mkR(y)}" font-size="${mkR(size)}" fill="${fill}" ${/font-family=/.test(extra) ? '' : `font-family="Kanit, 'Segoe UI', sans-serif"`} ${extra}>${piEsc(t)}</text>`;
    let clipN = 0;
    const text = (x, y, t, size, fill, extra = '') => {
      if (t !== T || /data-mkw/.test(extra)) return textEl(x, y, t, S(size), fill, extra);
      const ls = Number((extra.match(/letter-spacing="([\d.]+)"/) || [])[1]) || 0;
      const est = twRaw(T, size, ls);
      extra += ` data-mkfit="${mkR(maxT)}"`;   // mkFitLabels checks the real width once it is on the page
      if (est <= maxT + 0.5) return textEl(x, y, t, S(size), fill, extra);
      const anc = (extra.match(/text-anchor="(\w+)"/) || [])[1] || 'start';
      const left = anc === 'middle' ? x - maxT / 2 : anc === 'end' ? x - maxT : x;
      const cid = `${id}bc${clipN++}`, hgt = S(size) * 1.7;
      const clip = `<defs><clipPath id="${cid}"><rect x="${mkR(left - S(2))}" y="${mkR(y - hgt)}" width="${mkR(maxT + S(4))}" height="${mkR(hgt * 2)}"/></clipPath></defs>`;
      if (!o.marquee) return clip + `<g clip-path="url(#${cid})">` + textEl(x, y, t, S(size) * maxT / est, fill, extra) + `</g>`;   // shrink to fit
      // slide slowly from the right edge of the window until the last letter has gone past the left edge, then again
      const ex = extra.replace(/\s*text-anchor="\w+"/, '') + ' text-anchor="start"', dist = maxT + est * 1.12 + S(24);
      return clip + `<g clip-path="url(#${cid})"><g class="mk-marq" data-mkanc="${anc}" data-mkgap="${S(24)}" data-mkspd="${S(55)}" style="--mf:${mkR(maxT)}px;--mt:${mkR(-est * 1.12 - S(24))}px;animation-duration:${(dist / S(55)).toFixed(1)}s">`
        + textEl(left, y, t, S(size), fill, ex) + `</g></g>`;
    };
    const anchor = g.left ? 'start' : 'end';
    const hx = P.x + P.w / 2, hy = P.y + S(58);   // centre of the panel's top area, where the LIVE / ON AIR badge sits
    const mid = `text-anchor="middle" dominant-baseline="central"`;
    const rnd = (i) => { const v = Math.sin(i * 12.9898 + 4.1) * 43758.5453; return v - Math.floor(v); };   // fixed scatter, same every time
    const mono = `font-family="Consolas, 'Courier New', monospace"`;
    let badge = '';
    const rr = (x, y, w, h, extra) => `<rect x="${mkR(x)}" y="${mkR(y)}" width="${mkR(w)}" height="${mkR(h)}" ${extra}/>`;
    let shape = 'round', rad = 22, fill = B, defs = grad, deco = '', lines = '';
    const holeD = (r, k) => shape === 'chamfer' ? mkChamfer(r, S(k)) : shape === 'pixel' ? mkPixel(r, S(k)) : shape === 'notch' ? mkNotch(r, S(k)) : shape === 'octa' ? mkOcta(r, S(k))
      : shape === 'arch' ? mkCorners(r, [S(k), S(k), S(k * .12), S(k * .12)]) : shape === 'leaf' ? mkCorners(r, [S(k), S(k * .15), S(k), S(k * .15)]) : mkRound(r, S(k));
    const both = (fn) => fn(G, 'g') + (C ? fn(C, 'c') : '');
    // ── helpers for the newer styles ──
    // a slowly moving pattern: drawn in its own small layer over a box that holds no hole (the chat area or the strip
    // under the game), so it only slides / turns / fades (transform or opacity) and nothing has to be redrawn
    const anims = [];
    const moving = (r, kind, dur, body, delay = 0, fade = '') => { if (r && r.w > S(40) && r.h > S(40)) anims.push({ r, kind, dur, body, delay, fade }); };   // fade 'x' / 'y': soft edges
    const chatR = g.chat && g.chat.h > S(80) ? g.chat : null, stripR = g.strip;
    const pat = (pid, w, h, body, extra = '') => `<pattern id="${id}x${pid}" width="${mkR(w)}" height="${mkR(h)}" patternUnits="userSpaceOnUse" ${extra}>${body}</pattern>`;
    const full = (pid, op = 1) => `<rect width="${g.W}" height="${g.H}" fill="url(#${id}x${pid})" opacity="${op}"/>`;   // pattern ids carry an x so they never clash with the frame's own ids
    const circ = (cx, cy, r, attrs = '') => `<circle cx="${mkR(cx)}" cy="${mkR(cy)}" r="${mkR(r)}" ${attrs}/>`;
    const pill = (cx, cy, w, h, attrs = '') => rr(cx - w / 2, cy - h / 2, w, h, `rx="${mkR(h / 2)}" ${attrs}`);
    const scatter = (n, seed, w, h, fn) => { let x = ''; for (let i = 0; i < n; i++) x += fn(rnd(seed + i) * w, rnd(seed + 500 + i) * h, rnd(seed + 1000 + i), i); return x; };
    const ring = (r, d, k, attrs) => `<path d="${holeD(mkGrow(r, S(d)), rad + k)}" fill="none" ${attrs}/>`;
    // the label plate's width: the words plus `pad`; the words get room for that plate with 24 px to spare each side of the panel
    const lab = (size, ls, pad) => { roomFor(S(pad + 48)); return tw(T, size, S(ls)) + S(pad); };
    // frame pieces for the v3.151 styles: a line `d` px out from a hole that follows its shape (cut-in corners shrink as they
    // grow), and something drawn at each of its four corners (sx / sy point away from the hole)
    const band = (r, d, attrs) => `<path d="${holeD(mkGrow(r, S(d)), shape === 'notch' ? Math.max(0, rad - d) : rad + d)}" fill="none" ${attrs}/>`;
    const corners = (r, d, fn) => { const q = mkGrow(r, S(d)); return [[q.x, q.y, -1, -1], [q.x + q.w, q.y, 1, -1], [q.x + q.w, q.y + q.h, 1, 1], [q.x, q.y + q.h, -1, 1]].map(([x, y, sx, sy], i) => fn(x, y, sx, sy, i)).join(''); };
    const star5 = (cx, cy, R, fill, attrs = '') => `<path d="M${Array.from({ length: 10 }, (_, i) => { const a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? R * .45 : R; return mkR(cx + q * Math.cos(a)) + ' ' + mkR(cy + q * Math.sin(a)); }).join('L')}Z" fill="${fill}" ${attrs}/>`;
    const word = (size, fill, extra = '', ls = 0, dx = 0, dy = 0) => text(hx + dx, hy + dy, T, size, fill, `${mid} letter-spacing="${S(ls)}" ${extra}`);
    if (st === 'techwhite') {
      rad = 26;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="${dark ? B : '#e6e9f2'}"/></linearGradient>` + glow(6) + dots(26, 1.8, soft);
      fill = `url(#${id}b)`;
      deco += `<rect x="${mkR(P.x)}" y="${mkR(P.y + S(130))}" width="${mkR(P.w)}" height="${mkR(P.h)}" fill="url(#${id}d)"/>`
        + `<rect x="0" y="0" width="${g.W}" height="${S(8)}" fill="url(#${id}a)"/>`;
      const pw = Math.max(S(200), tw(T, 30, S(5)) + S(110)), px = hx - pw / 2;
      badge = rr(px, hy - S(32), pw, S(64), `rx="${S(32)}" fill="#141a26" stroke="url(#${id}a)" stroke-width="${S(3)}"`)
        + `<circle cx="${mkR(px + S(56))}" cy="${mkR(hy)}" r="${S(17)}" fill="none" stroke="${A1}" stroke-opacity=".45" stroke-width="${S(3)}"/>`
        + `<circle cx="${mkR(px + S(56))}" cy="${mkR(hy)}" r="${S(9)}" fill="${A1}"/>`
        + text(px + S(83), hy, T, 30, '#fff', `dominant-baseline="central" font-weight="700" letter-spacing="${S(5)}"`);
      if (g.strip) deco += `<pattern id="${id}k" width="${S(16)}" height="${S(16)}" patternUnits="userSpaceOnUse"><rect width="${S(8)}" height="${S(8)}" fill="#141a26"/><rect x="${S(8)}" y="${S(8)}" width="${S(8)}" height="${S(8)}" fill="#141a26"/></pattern>`
        + `<rect x="${mkR(g.strip.x + S(80))}" y="${mkR(g.H - S(24))}" width="${mkR(g.strip.w * 0.55)}" height="${S(16)}" fill="url(#${id}k)"/>`;
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(4)), rad + 4)}" fill="none" stroke="url(#${id}a)" stroke-width="${S(7)}" filter="url(#${id}g)"/>`);
    } else if (st === 'neon') {
      rad = 18; defs += glow(10);
      deco += `<pattern id="${id}l" width="${S(48)}" height="${S(48)}" patternUnits="userSpaceOnUse"><path d="M${S(48)} 0H0V${S(48)}" fill="none" stroke="${A1}" stroke-opacity=".08" stroke-width="${S(1.5)}"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}l)"/>`;
      const nw = Math.max(S(244), tw(T, 38, S(6)) + S(64));
      badge = rr(hx - nw / 2, hy - S(36), nw, S(72), `rx="${S(14)}" fill="${A2}" fill-opacity=".08" stroke="${A2}" stroke-width="${S(4)}" filter="url(#${id}g)"`)
        + text(hx + S(3), hy, T, 38, A2, `${mid} font-weight="800" letter-spacing="${S(6)}" filter="url(#${id}g)"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(6)), rad + 6)}" fill="none" stroke="${A1}" stroke-width="${S(5)}" filter="url(#${id}g)"/><path d="${holeD(mkGrow(r, S(15)), rad + 15)}" fill="none" stroke="${A2}" stroke-width="${S(2)}" stroke-opacity=".8"/>`);
    } else if (st === 'pastel') {
      rad = 44;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="${A2}" stop-opacity=".55"/></linearGradient>` + dots(34, 3, 'rgba(255,255,255,.75)');
      fill = `url(#${id}b)`;
      deco += `<rect width="${g.W}" height="${g.H}" fill="url(#${id}d)"/>`;
      [[0.18, 0.06, 26], [0.6, 0.93, 20], [0.92, 0.2, 30], [0.08, 0.95, 18], [0.85, 0.65, 16], [0.4, 0.04, 14]].forEach(([fx, fy, r], i) => { deco += star(g.W * fx, g.H * fy, S(r), i % 2 ? A1 : '#ffffff'); });
      const qw = Math.max(S(210), tw(T, 30, S(3)) + S(60));
      badge = rr(hx - qw / 2, hy - S(30), qw, S(60), `rx="${S(30)}" fill="#ffffff" stroke="${A1}" stroke-width="${S(3)}"`) + text(hx + S(1), hy, T, 30, A1, `${mid} font-weight="700" letter-spacing="${S(3)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(7)), rad + 7)}" fill="none" stroke="#ffffff" stroke-width="${S(12)}"/><path d="${holeD(mkGrow(r, S(15)), rad + 15)}" fill="none" stroke="${A1}" stroke-width="${S(4)}" stroke-dasharray="${S(2)} ${S(12)}" stroke-linecap="round"/>`);
    } else if (st === 'hud') {
      shape = 'chamfer'; rad = 46;
      deco += `<pattern id="${id}s" width="${S(22)}" height="${S(22)}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="${S(4)}" height="${S(22)}" fill="${A1}" fill-opacity=".06"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}s)"/>`;
      const hw2 = Math.max(S(160), tw(T, 20, S(2)));
      badge = text(hx + S(1), hy - S(12), T, 20, A1, `${mid} font-family="Consolas, monospace" letter-spacing="${S(2)}"`) + rr(hx - hw2 / 2, hy + S(8), hw2, S(8), `fill="${A2}"`);
      const brk = (r) => { const L = S(46), t = S(6), q = mkGrow(r, S(14)); return `<path d="M${mkR(q.x)} ${mkR(q.y + L)}V${mkR(q.y)}H${mkR(q.x + L)}M${mkR(q.x + q.w - L)} ${mkR(q.y + q.h)}H${mkR(q.x + q.w)}V${mkR(q.y + q.h - L)}" fill="none" stroke="${A2}" stroke-width="${t}"/>`; };
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(4)), rad + 2)}" fill="none" stroke="${A1}" stroke-width="${S(4)}"/>` + brk(r));
    } else if (st === 'glass') {
      rad = 30;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity=".55"/><stop offset=".5" stop-color="${B}" stop-opacity=".45"/><stop offset="1" stop-color="${A2}" stop-opacity=".5"/></linearGradient>`;
      fill = `url(#${id}b)`;
      deco += `<path d="M0 0H${mkR(g.W * 0.45)}L${mkR(g.W * 0.3)} ${g.H}H0Z" fill="#ffffff" fill-opacity=".10"/>`;
      const gw2 = Math.max(S(190), tw(T, 30, S(5)) + S(64));
      badge = rr(hx - gw2 / 2, hy - S(30), gw2, S(60), `rx="${S(30)}" fill="#ffffff" fill-opacity=".3" stroke="#ffffff" stroke-opacity=".85" stroke-width="${S(2)}"`) + text(hx + S(2), hy, T, 30, '#ffffff', `${mid} font-weight="700" letter-spacing="${S(5)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(3)), rad + 3)}" fill="none" stroke="#ffffff" stroke-opacity=".85" stroke-width="${S(3)}"/><path d="${holeD(mkGrow(r, S(9)), rad + 9)}" fill="none" stroke="url(#${id}a)" stroke-width="${S(3)}"/>`);
    } else if (st === 'pixel') {
      shape = 'pixel'; rad = 10;
      deco += `<pattern id="${id}s" width="4" height="${S(8)}" patternUnits="userSpaceOnUse"><rect width="4" height="${S(3)}" fill="#000" fill-opacity=".22"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}s)"/>`;
      badge = text(hx, hy - S(14), T, 36, A1, `${mid} font-family="Consolas, monospace" font-weight="900"`) + text(hx, hy + S(24), W_('pixHearts', '♥♥♥'), 28, A2, `${mid} data-mkw`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(14)), rad)}" transform="translate(${S(8)} ${S(8)})" fill="none" stroke="${A2}" stroke-width="${S(10)}"/><path d="${holeD(mkGrow(r, S(8)), rad)}" fill="none" stroke="${A1}" stroke-width="${S(10)}"/>`);
    } else if (st === 'minimal') {
      rad = 10;
      badge = text(hx + S(4), hy - S(8), T, 22, A1, `${mid} letter-spacing="${S(8)}" font-weight="300"`)
        + `<rect x="${mkR(hx - S(30))}" y="${mkR(hy + S(16))}" width="${S(60)}" height="${S(2)}" fill="${A2}"/>`;
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(12)), rad + 12)}" fill="none" stroke="${A1}" stroke-width="${S(2)}"/>`);
    } else if (st === 'washi') {
      rad = 6;
      deco += `<pattern id="${id}f" width="${S(90)}" height="${S(30)}" patternUnits="userSpaceOnUse"><path d="M0 ${S(8)}Q${S(30)} ${S(4)} ${S(60)} ${S(12)}M${S(20)} ${S(24)}Q${S(50)} ${S(20)} ${S(88)} ${S(26)}" stroke="#8a6a43" stroke-opacity=".12" stroke-width="${S(1.2)}" fill="none"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}f)"/>`;
      const wr = Math.max(S(42), tw(T, 34) / 2 + S(16));
      badge = `<circle cx="${mkR(hx)}" cy="${mkR(hy)}" r="${mkR(wr)}" fill="none" stroke="${A1}" stroke-width="${S(5)}"/>` + text(hx, hy, T, 34, A1, `${mid} font-weight="700"`);
      const tape = (x, y, rot) => `<rect x="${mkR(x - S(55))}" y="${mkR(y - S(16))}" width="${S(110)}" height="${S(32)}" fill="${A2}" fill-opacity=".55" transform="rotate(${rot} ${mkR(x)} ${mkR(y)})"/>`;
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(5)), rad + 5)}" fill="none" stroke="#3b2a1a" stroke-width="${S(3)}"/>` + tape(r.x, r.y, -35) + tape(r.x + r.w, r.y + r.h, -35));
    } else if (st === 'comic') {
      rad = 14;
      deco += `<pattern id="${id}h" width="${S(18)}" height="${S(18)}" patternUnits="userSpaceOnUse"><circle cx="${S(9)}" cy="${S(9)}" r="${S(3.2)}" fill="${A2}" fill-opacity=".35"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}h)"/>`;
      const brx = Math.max(S(104), (tw(T, 34) / 2 + S(14)) / 0.7);
      const burst = Array.from({ length: 20 }, (_, i) => { const a = i * Math.PI / 10, k = i % 2 ? 0.7 : 1; return `${mkR(hx + Math.cos(a) * brx * k)} ${mkR(hy + Math.sin(a) * S(54) * k)}`; }).join('L');
      badge = `<g transform="rotate(-6 ${mkR(hx)} ${mkR(hy)})"><path d="M${burst}Z" fill="#ffffff" stroke="${A1}" stroke-width="${S(4)}" stroke-linejoin="round"/>`
        + text(hx, hy, T, 34, A2, `${mid} font-weight="900"`) + `</g>`;
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(6)), rad + 6)}" transform="translate(${S(10)} ${S(10)})" fill="none" stroke="${A1}" stroke-width="${S(10)}"/><path d="${holeD(mkGrow(r, S(6)), rad + 6)}" fill="none" stroke="${A1}" stroke-width="${S(10)}"/>`);
    } else if (st === 'royal') {
      rad = 4;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="#000" stop-opacity=".9"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const dia = (x, y) => `<path d="M${mkR(x)} ${mkR(y - S(14))}L${mkR(x + S(14))} ${mkR(y)}L${mkR(x)} ${mkR(y + S(14))}L${mkR(x - S(14))} ${mkR(y)}Z" fill="${A1}"/>`;
      const rw = tw(T, 26, S(6)) / 2 + S(22);
      badge = text(hx + S(3), hy, T, 26, A1, `${mid} letter-spacing="${S(6)}" font-family="Georgia, serif"`) + dia(hx - rw, hy) + dia(hx + rw, hy);
      lines = both((r) => { const a = mkGrow(r, S(6)), b = mkGrow(r, S(16)); return `<path d="${holeD(a, rad)}" fill="none" stroke="url(#${id}a)" stroke-width="${S(4)}"/><path d="${holeD(b, rad)}" fill="none" stroke="${A1}" stroke-width="${S(1.5)}"/>` + dia(b.x, b.y) + dia(b.x + b.w, b.y) + dia(b.x, b.y + b.h) + dia(b.x + b.w, b.y + b.h); });
    } else if (st === 'techwear') {
      rad = 6;
      defs += `<pattern id="${id}z" width="${S(16)}" height="${S(16)}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="${S(7)}" height="${S(16)}" fill="${A1}"/></pattern>`;
      deco += rr(P.x, P.y, P.w, S(34), `fill="${A1}"`)
        + text(P.x + S(14), P.y + S(17), W_('twTop', 'CURRENT'), 18, B, `dominant-baseline="central" font-weight="800" ${mono} letter-spacing="${S(2)}" data-mkw`)
        + text(P.x + P.w - S(14), P.y + S(17), W_('twNum', '// 0303'), 18, B, `text-anchor="end" dominant-baseline="central" font-weight="800" ${mono} data-mkw`)
        + rr(P.x + S(14), P.y + S(96), P.w - S(28), S(10), `fill="url(#${id}z)"`);
      const ew = Math.max(S(160), tw(T, 22, S(2)) + S(44));
      badge = rr(hx - ew / 2, hy - S(14), ew, S(40), `fill="${A1}" fill-opacity=".12" stroke="${A1}" stroke-width="${S(2)}"`) + text(hx, hy + S(6), T, 22, A1, `${mid} font-weight="800" ${mono} letter-spacing="${S(2)}"`);
      const barcode = (x, y, h) => { let o2 = '', xx = x; [3, 1, 2, 1, 4, 1, 1, 2, 3, 1, 2, 2, 1, 3, 4, 1, 2, 1].forEach((wd, i) => { if (i % 2 === 0) o2 += rr(xx, y, wd * 2 * s, h, `fill="${A1}"`); xx += wd * 2 * s; }); return o2; };
      const outer = g.left ? G.x + G.w + S(8) : G.x - S(20);
      for (let i = 0; i < 18; i++) deco += rr(outer + (i % 5 ? S(4) : 0), G.y + S(30) + i * S(14), i % 5 ? S(8) : S(12), S(3), `fill="${A1}" fill-opacity=".75"`);
      if (g.strip) {
        const T = g.strip;
        deco += barcode(T.x + S(10), T.y + S(14), S(28)) + text(T.x + S(10), T.y + S(62), W_('twStrip', '#0303 // STREAM'), 18, A1, `dominant-baseline="central" ${mono} letter-spacing="${S(2)}" data-mkw`)
          + `<path d="M${mkR(T.x + T.w * 0.52)} ${mkR(T.y + S(14))}H${mkR(T.x + T.w)}V${mkR(T.y + S(42))}H${mkR(T.x + T.w * 0.52 - S(28))}Z" fill="url(#${id}z)"/>`
          + rr(T.x, T.y + T.h - S(10), T.w, S(3), `fill="${A1}" fill-opacity=".6"`);
      } else deco += barcode(G.x + S(10), g.H - S(22), S(14));
      lines = both((r) => { const a = mkGrow(r, S(10)), L = S(46); return `<path d="${holeD(mkGrow(r, S(4)), rad + 4)}" fill="none" stroke="${A1}" stroke-width="${S(3)}"/>`
        + `<path d="M${mkR(a.x)} ${mkR(a.y + L)}V${mkR(a.y)}H${mkR(a.x + L)}M${mkR(a.x + a.w - L)} ${mkR(a.y + a.h)}H${mkR(a.x + a.w)}V${mkR(a.y + a.h - L)}" fill="none" stroke="${A1}" stroke-width="${S(7)}"/>`; });
    } else if (st === 'rpg') {
      rad = 8;
      const pf = `font-family="'MS Gothic', 'Yu Gothic', Consolas, monospace"`;
      const box = (r, label) => {
        let o2 = `<path d="${mkRound(r, S(10))}" fill="none" stroke="${A1}" stroke-width="${S(5)}"/><path d="${mkRound(mkGrow(r, -S(8)), S(6))}" fill="none" stroke="${A1}" stroke-width="${S(1.5)}" stroke-opacity=".7"/>`;
        if (label) o2 += rr(r.x + S(22), r.y - S(6), twRaw(label, 20) * 1.1 + S(20), S(12), `fill="${B}"`) + text(r.x + S(32), r.y, label, 20, A1, `dominant-baseline="central" ${pf} data-mkw`);
        return o2;
      };
      roomFor(2 * g.pad + S(52));   // long words run to the right end of the box, the same 26 px gap as on the left
      const hw3 = P.w - 2 * g.pad, head = { x: hx - hw3 / 2, y: P.y + S(12), w: hw3, h: S(84) };
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(3)), rad)}" fill="none" stroke="${A1}" stroke-width="${S(1.5)}" stroke-opacity=".8"/><path d="${holeD(mkGrow(r, S(10)), rad + 6)}" fill="none" stroke="${A1}" stroke-width="${S(5)}"/>`)
        + (g.chat.h > S(60) ? box(mkGrow(g.chat, S(4)), W_('rpgChat', 'COMMENT')) : '');
      badge = box(head) + text(head.x + S(26), head.y + head.h / 2, T, 28, A1, `dominant-baseline="central" ${pf}`);
      if (g.strip) { const t = mkGrow(g.strip, -S(8)); lines += box(t) + text(t.x + t.w / 2, t.y + t.h - S(18), '▼', 18, A1, mid); }
    } else if (st === 'sakura') {
      rad = 28;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="${A2}"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const petal = (x, y, r, rot, c, op) => `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(r)}" ry="${mkR(r * .58)}" fill="${c}" fill-opacity="${op}" transform="rotate(${rot} ${mkR(x)} ${mkR(y)})"/>`;
      const flower = (x, y, r, c) => [0, 72, 144, 216, 288].map(a => { const t = (a - 90) * Math.PI / 180; return petal(x + Math.cos(t) * r, y + Math.sin(t) * r, r, a - 90, c, 1); }).join('') + `<circle cx="${mkR(x)}" cy="${mkR(y)}" r="${mkR(r * .45)}" fill="#fde68a"/>`;
      for (let i = 0; i < 46; i++) deco += petal(rnd(i) * g.W, rnd(i + 99) * g.H, S(8 + rnd(i + 7) * 10), Math.round(rnd(i + 3) * 180), i % 3 ? A1 : '#ffffff', (0.3 + rnd(i + 5) * 0.45).toFixed(2));
      const sx0 = hx - (S(62) + tw(T, 34, S(4))) / 2;
      badge = flower(sx0 + S(26), hy, S(15), A1) + text(sx0 + S(62), hy, T, 34, A1, `dominant-baseline="central" font-weight="700" letter-spacing="${S(4)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(6)), rad + 6)}" fill="none" stroke="#ffffff" stroke-width="${S(10)}"/><path d="${holeD(mkGrow(r, S(15)), rad + 15)}" fill="none" stroke="${A1}" stroke-width="${S(2)}" stroke-opacity=".7"/>`);
    } else if (st === 'candy') {
      rad = 34;
      deco += `<pattern id="${id}s" width="${S(44)}" height="${S(44)}" patternUnits="userSpaceOnUse" patternTransform="rotate(-35)"><rect width="${S(15)}" height="${S(44)}" fill="${A1}" fill-opacity=".13"/><rect x="${S(22)}" width="${S(6)}" height="${S(44)}" fill="${A2}" fill-opacity=".12"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}s)"/>`;
      const cw2 = Math.max(S(192), tw(T, 32, S(2)) + S(60));
      badge = rr(hx - cw2 / 2, hy - S(32), cw2, S(64), `rx="${S(32)}" fill="${A2}" stroke="#ffffff" stroke-width="${S(5)}"`) + text(hx, hy, T, 32, '#ffffff', `${mid} font-weight="800" letter-spacing="${S(2)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(8)), rad + 8)}" fill="none" stroke="#ffffff" stroke-width="${S(13)}"/><path d="${holeD(mkGrow(r, S(8)), rad + 8)}" fill="none" stroke="${A1}" stroke-width="${S(13)}" stroke-dasharray="${S(18)} ${S(18)}"/><path d="${holeD(mkGrow(r, S(19)), rad + 19)}" fill="none" stroke="${A2}" stroke-width="${S(3)}"/>`);
    } else if (st === 'cyberpunk') {
      shape = 'chamfer'; rad = 36;
      for (let i = 0; i < 16; i++) deco += rr(rnd(i + 11) * g.W, rnd(i + 51) * g.H, S(40 + rnd(i + 31) * 170), S(3 + rnd(i + 71) * 6), `fill="${i % 2 ? A1 : A2}" fill-opacity=".45"`);
      const para = (cx, cy, w, h, sk, f) => `<path d="M${mkR(cx - w / 2 + sk)} ${mkR(cy - h / 2)}H${mkR(cx + w / 2 + sk)}L${mkR(cx + w / 2 - sk)} ${mkR(cy + h / 2)}H${mkR(cx - w / 2 - sk)}Z" fill="${f}"/>`;
      const yw = Math.max(S(230), tw(T, 32, S(3)) + S(76));
      badge = para(hx + S(8), hy + S(7), yw, S(60), S(16), A2) + para(hx, hy, yw, S(60), S(16), A1) + text(hx, hy, T, 32, B, `${mid} font-weight="900" font-style="italic" letter-spacing="${S(3)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(5)), rad + 2)}" transform="translate(${-S(6)} ${S(5)})" fill="none" stroke="${A2}" stroke-width="${S(2)}"/><path d="${holeD(mkGrow(r, S(5)), rad + 2)}" fill="none" stroke="${A1}" stroke-width="${S(4)}"/>`);
    } else if (st === 'galaxy') {
      rad = 24;
      defs += glow(5) + `<radialGradient id="${id}n1"><stop offset="0" stop-color="${A1}" stop-opacity=".5"/><stop offset="1" stop-color="${A1}" stop-opacity="0"/></radialGradient><radialGradient id="${id}n2"><stop offset="0" stop-color="${A2}" stop-opacity=".38"/><stop offset="1" stop-color="${A2}" stop-opacity="0"/></radialGradient>`;
      deco += `<ellipse cx="${mkR(g.W * .86)}" cy="${mkR(g.H * .25)}" rx="${mkR(g.W * .3)}" ry="${mkR(g.H * .45)}" fill="url(#${id}n1)"/><ellipse cx="${mkR(g.W * .15)}" cy="${mkR(g.H * .9)}" rx="${mkR(g.W * .35)}" ry="${mkR(g.H * .3)}" fill="url(#${id}n2)"/>`;
      for (let i = 0; i < 90; i++) deco += `<circle cx="${mkR(rnd(i + 200) * g.W)}" cy="${mkR(rnd(i + 400) * g.H)}" r="${mkR(S(0.8 + rnd(i + 600) * 1.8))}" fill="#ffffff" fill-opacity="${(0.35 + rnd(i + 800) * 0.6).toFixed(2)}"/>`;
      for (let i = 0; i < 7; i++) deco += star(rnd(i + 900) * g.W, rnd(i + 950) * g.H, S(8 + rnd(i + 990) * 10), '#ffffff');
      const gx2 = Math.max(S(80), tw(T, 34, S(6)) / 2 + S(32));
      badge = star(hx - gx2, hy, S(13), A2) + star(hx + gx2, hy, S(13), A2) + text(hx + S(3), hy, T, 34, '#ffffff', `${mid} font-weight="700" letter-spacing="${S(6)}" filter="url(#${id}g)"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(4)), rad + 4)}" fill="none" stroke="url(#${id}a)" stroke-width="${S(3)}" filter="url(#${id}g)"/>`);
    } else if (st === 'cafe') {
      rad = 8;
      deco += `<pattern id="${id}w" width="${S(420)}" height="${S(28)}" patternUnits="userSpaceOnUse"><path d="M0 ${S(10)}Q${S(105)} ${S(2)} ${S(210)} ${S(10)}T${S(420)} ${S(10)}" fill="none" stroke="#000" stroke-opacity=".14" stroke-width="${S(2)}"/><path d="M0 ${S(22)}Q${S(140)} ${S(26)} ${S(260)} ${S(20)}T${S(420)} ${S(22)}" fill="none" stroke="#fff" stroke-opacity=".06" stroke-width="${S(3)}"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}w)"/>`;
      const fw2 = Math.max(S(224), tw(T, 30) * 1.15 + S(56));
      badge = rr(hx - fw2 / 2, hy - S(37), fw2, S(74), `rx="${S(6)}" fill="#1f3a2e" stroke="${A2}" stroke-width="${S(6)}"`) + text(hx, hy, T, 30, A1, `${mid} font-family="'Segoe Print', 'Comic Sans MS', cursive" font-weight="700"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(7)), rad + 7)}" fill="none" stroke="${A1}" stroke-width="${S(11)}"/><path d="${holeD(mkGrow(r, S(1)), rad)}" fill="none" stroke="#2a1a10" stroke-width="${S(2)}"/><path d="${holeD(mkGrow(r, S(16)), rad + 16)}" fill="none" stroke="${A2}" stroke-width="${S(2)}"/>`);
    } else if (st === 'carbon') {
      rad = 12;
      deco += `<pattern id="${id}c2" width="${S(12)}" height="${S(12)}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="${S(6)}" height="${S(6)}" fill="#ffffff" fill-opacity=".05"/><rect x="${S(6)}" y="${S(6)}" width="${S(6)}" height="${S(6)}" fill="#ffffff" fill-opacity=".05"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}c2)"/>`;
      [[S(14), S(14)], [g.W - S(14), S(14)], [S(14), g.H - S(14)], [g.W - S(14), g.H - S(14)]].forEach(([x, y]) => { deco += `<circle cx="${mkR(x)}" cy="${mkR(y)}" r="${S(5)}" fill="#9ca3af" stroke="#3f3f46" stroke-width="${S(1.5)}"/>`; });
      roomFor(S(30));   // words only: nothing beside them, so they never reach the game screen
      badge = text(hx, hy, T, 40, '#ffffff', `${mid} font-weight="900" font-style="italic" letter-spacing="${S(3)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(4)), rad + 4)}" fill="none" stroke="${A1}" stroke-width="${S(4)}"/><path d="${holeD(mkGrow(r, S(11)), rad + 11)}" fill="none" stroke="#52525b" stroke-width="${S(3)}"/>`);
    } else if (st === 'vaporwave') {
      rad = 4;
      defs += glow(4) + `<linearGradient id="${id}b" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="${g.H}"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="${A1}"/></linearGradient><linearGradient id="${id}u" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fde047"/><stop offset="1" stop-color="${A1}"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const y0 = g.H * 0.7;
      for (let k = 1; k <= 8; k++) { const y = y0 + (g.H - y0) * (k / 8) ** 2; deco += rr(0, y, g.W, S(2), `fill="${A2}" fill-opacity=".45"`); }
      for (let i = -14; i <= 14; i++) deco += `<path d="M${mkR(g.W / 2 + i * S(40))} ${mkR(y0)}L${mkR(g.W / 2 + i * S(330))} ${g.H}" stroke="${A2}" stroke-opacity=".4" stroke-width="${S(2)}"/>`;
      roomFor(S(170));
      const v0 = hx - (S(90) + tw(T, 36, S(8))) / 2, sx = v0 + S(38), sr = S(38);
      badge = `<circle cx="${mkR(sx)}" cy="${mkR(hy)}" r="${sr}" fill="url(#${id}u)"/>`;
      for (let k = 0; k < 4; k++) badge += rr(sx - sr, hy + S(4) + k * S(9), sr * 2, S(2 + k), `fill="url(#${id}b)"`);
      badge += text(v0 + S(90), hy, T, 36, A2, `dominant-baseline="central" font-weight="800" font-style="italic" letter-spacing="${S(8)}" filter="url(#${id}g)"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(4)), rad + 2)}" fill="none" stroke="${A2}" stroke-width="${S(3)}" filter="url(#${id}g)"/><path d="${holeD(mkGrow(r, S(11)), rad + 4)}" fill="none" stroke="${A1}" stroke-width="${S(2)}"/>`);
    } else if (st === 'idol') {
      rad = 32;
      defs += dots(30, 2.4, A1);
      deco += `<rect width="${g.W}" height="${g.H}" fill="url(#${id}d)" opacity=".28"/>`;
      for (let i = 0; i < 16; i++) deco += star(rnd(i + 300) * g.W, rnd(i + 330) * g.H, S(8 + rnd(i + 360) * 12), i % 2 ? A1 : A2);
      const iw = Math.max(S(124), tw(T, 30, S(3)) / 2 + S(44));
      badge = `<path d="M${mkR(hx - iw)} ${mkR(hy - S(28))}H${mkR(hx + iw)}L${mkR(hx + iw - S(18))} ${mkR(hy)}L${mkR(hx + iw)} ${mkR(hy + S(28))}H${mkR(hx - iw)}L${mkR(hx - iw + S(18))} ${mkR(hy)}Z" fill="url(#${id}a)"/>`
        + text(hx, hy, T, 30, '#ffffff', `${mid} font-weight="800" letter-spacing="${S(3)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(5)), rad + 5)}" fill="none" stroke="url(#${id}a)" stroke-width="${S(6)}"/><path d="${holeD(mkGrow(r, S(15)), rad + 15)}" fill="none" stroke="${A2}" stroke-width="${S(4)}" stroke-dasharray="0 ${S(11)}" stroke-linecap="round"/>`);
    } else if (st === 'sumi') {
      rad = 4;
      const sealT = W_('sumiSeal', 'ON AIR'), sealW = Math.max(S(40), twRaw(sealT, 26) + S(14));
      roomFor(sealW / 2 + S(190));
      const uw = tw(T, 30, S(6)), gw_ = uw + sealW / 2 + S(102), ut = hx - gw_ / 2 + S(46) + uw / 2, uk = ut + uw / 2 + sealW / 2 + S(20);
      const u0 = Math.max(P.x + S(26), Math.min(hx - S(150), ut - uw / 2 - S(46))), u1 = Math.min(P.x + P.w - S(26), Math.max(hx + S(150), uk + S(36)));
      badge = `<path d="M${mkR(u0)} ${mkR(hy + S(8))}Q${mkR((u0 + u1) / 2)} ${mkR(hy - S(22))} ${mkR(u1)} ${mkR(hy + S(2))}" fill="none" stroke="${A1}" stroke-width="${S(40)}" stroke-linecap="round" stroke-opacity=".92"/>`
        + `<path d="M${mkR(u0 + S(34))} ${mkR(hy + S(30))}Q${mkR((u0 + u1) / 2)} ${mkR(hy + S(18))} ${mkR(u1 - S(40))} ${mkR(hy + S(26))}" fill="none" stroke="${A1}" stroke-width="${S(5)}" stroke-linecap="round" stroke-opacity=".6"/>`
        + text(ut, hy - S(4), T, 30, B, `${mid} font-family="'Yu Mincho', 'MS Mincho', serif" font-weight="700" letter-spacing="${S(6)}"`)
        + (sealT ? `<g transform="rotate(-6 ${mkR(uk)} ${mkR(hy - S(4))})">` + rr(uk - sealW / 2, hy - S(24), sealW, S(40), `rx="${S(4)}" fill="${A2}"`) + text(uk, hy - S(4), sealT, 26, '#ffffff', `${mid} font-family="'Yu Mincho', serif" font-weight="700" data-mkw`) + `</g>` : '');
      if (g.strip) deco += `<path d="M${mkR(g.strip.x + S(30))} ${mkR(g.strip.y + g.strip.h - S(34))}Q${mkR(g.strip.x + g.strip.w * .3)} ${mkR(g.strip.y + g.strip.h - S(48))} ${mkR(g.strip.x + g.strip.w * .62)} ${mkR(g.strip.y + g.strip.h - S(30))}" fill="none" stroke="${A1}" stroke-width="${S(14)}" stroke-linecap="round" stroke-opacity=".7"/>`;
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(5)), rad)}" fill="none" stroke="${A1}" stroke-width="${S(4)}"/><path d="${holeD(mkGrow(r, S(13)), rad)}" fill="none" stroke="${A1}" stroke-width="${S(1.5)}" stroke-opacity=".5"/>`);
    } else if (st === 'esports') {
      shape = 'chamfer'; rad = 28;
      deco += `<pattern id="${id}s" width="${S(26)}" height="${S(26)}" patternUnits="userSpaceOnUse" patternTransform="rotate(-30)"><rect width="${S(3)}" height="${S(26)}" fill="${A1}" fill-opacity=".07"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}s)"/>`;
      const para = (x1, x2, y, h, f) => `<path d="M${mkR(x1 + h * .4)} ${mkR(y)}H${mkR(x2 + h * .4)}L${mkR(x2 - h * .4)} ${mkR(y + h)}H${mkR(x1 - h * .4)}Z" fill="${f}"/>`;
      roomFor(S(210));
      const ow = tw(T, 38, S(4)), ox = hx - S(22), oe = ox + ow / 2 + S(30);
      badge = para(ox - ow / 2 - S(30), oe, hy - S(30), S(60), A1) + para(oe + S(12), oe + S(26), hy - S(30), S(60), A2) + para(oe + S(36), oe + S(44), hy - S(30), S(60), A2)
        + text(ox, hy, T, 38, B, `${mid} font-weight="900" font-style="italic" letter-spacing="${S(4)}"`);
      if (g.strip) { const T = g.strip; for (let k = 0; k < 4; k++) deco += para(T.x + T.w - S(60) - k * S(36), T.x + T.w - S(44) - k * S(36), T.y + S(16), T.h - S(32), k % 2 ? A2 : A1); }
      lines = both((r) => { const a = mkGrow(r, S(12)), t = S(44); return `<path d="${holeD(mkGrow(r, S(4)), rad + 2)}" fill="none" stroke="${A1}" stroke-width="${S(4)}"/>`
        + `<path d="M${mkR(a.x)} ${mkR(a.y)}h${t}L${mkR(a.x)} ${mkR(a.y + t)}Z" fill="${A2}"/><path d="M${mkR(a.x + a.w)} ${mkR(a.y + a.h)}h${-t}L${mkR(a.x + a.w)} ${mkR(a.y + a.h - t)}Z" fill="${A1}"/>`; });
    } else if (st === 'frost') {
      rad = 20;
      defs += glow(4) + `<linearGradient id="${id}b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="#ffffff"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const flake = (x, y, r, op) => { let d = ''; for (let k = 0; k < 3; k++) { const t = k * Math.PI / 3, c = Math.cos(t), n = Math.sin(t); d += `M${mkR(x - c * r)} ${mkR(y - n * r)}L${mkR(x + c * r)} ${mkR(y + n * r)}`; } for (let k = 0; k < 6; k++) { const t = k * Math.PI / 3, bx = x + Math.cos(t) * r * .6, by = y + Math.sin(t) * r * .6; [t + 0.7, t - 0.7].forEach(u => { d += `M${mkR(bx)} ${mkR(by)}L${mkR(bx + Math.cos(u) * r * .3)} ${mkR(by + Math.sin(u) * r * .3)}`; }); } return `<path d="${d}" stroke="${A1}" stroke-opacity="${op}" stroke-width="${S(2)}" stroke-linecap="round" fill="none"/>`; };
      for (let i = 0; i < 26; i++) deco += flake(rnd(i + 500) * g.W, rnd(i + 540) * g.H, S(10 + rnd(i + 580) * 16), (0.25 + rnd(i + 620) * 0.4).toFixed(2));
      const fx2 = Math.max(S(74), tw(T, 32, S(5)) / 2 + S(32));
      badge = flake(hx - fx2, hy, S(16), 1) + flake(hx + fx2, hy, S(16), 1) + text(hx + S(2), hy, T, 32, A1, `${mid} font-weight="700" letter-spacing="${S(5)}"`);
      lines = both((r) => `<path d="${holeD(mkGrow(r, S(6)), rad + 6)}" fill="none" stroke="#ffffff" stroke-width="${S(9)}" filter="url(#${id}g)"/><path d="${holeD(mkGrow(r, S(14)), rad + 14)}" fill="none" stroke="${A1}" stroke-width="${S(2)}"/>`);
    } else if (st === 'blueprint') {
      rad = 3;
      deco += `<pattern id="${id}f" width="${S(20)}" height="${S(20)}" patternUnits="userSpaceOnUse"><path d="M${S(20)} 0H0V${S(20)}" fill="none" stroke="#ffffff" stroke-opacity=".08" stroke-width="${S(1)}"/></pattern><pattern id="${id}k" width="${S(100)}" height="${S(100)}" patternUnits="userSpaceOnUse"><path d="M${S(100)} 0H0V${S(100)}" fill="none" stroke="#ffffff" stroke-opacity=".18" stroke-width="${S(1.5)}"/></pattern><rect width="${g.W}" height="${g.H}" fill="url(#${id}f)"/><rect width="${g.W}" height="${g.H}" fill="url(#${id}k)"/>`;
      const bw2 = Math.max(S(220), tw(T, 26, S(3)) + S(86)), b0 = hx - bw2 / 2;
      badge = rr(b0, hy - S(32), bw2, S(64), `fill="none" stroke="${A1}" stroke-width="${S(2)}"`) + `<circle cx="${mkR(b0 + S(40))}" cy="${mkR(hy)}" r="${S(9)}" fill="#ef4444"/>`
        + text(b0 + S(62), hy, T, 26, A1, `dominant-baseline="central" ${mono} letter-spacing="${S(3)}"`);
      const dy = G.y - S(14), bpWord = W_('bpScreen', 'SCREEN'), bpT = bpWord ? bpWord + ' ' + o.game : '', bpW = Math.max(S(140), twRaw(bpT, 15) * 1.15 + S(24));
      deco += `<path d="M${mkR(G.x)} ${mkR(dy)}H${mkR(G.x + G.w)}M${mkR(G.x)} ${mkR(dy - S(7))}V${mkR(dy + S(7))}M${mkR(G.x + G.w)} ${mkR(dy - S(7))}V${mkR(dy + S(7))}" stroke="${A2}" stroke-width="${S(1.5)}"/>`
        + (bpT ? rr(G.x + G.w / 2 - bpW / 2, dy - S(10), bpW, S(20), `fill="${B}"`) + text(G.x + G.w / 2, dy, bpT, 15, A2, `${mid} ${mono} data-mkw`) : '');
      lines = both((r) => { const a = mkGrow(r, S(12)), L = S(18); let x = `<path d="${holeD(mkGrow(r, S(5)), rad)}" fill="none" stroke="${A1}" stroke-width="${S(2)}"/><path d="${holeD(a, rad)}" fill="none" stroke="${A2}" stroke-width="${S(1)}" stroke-dasharray="${S(8)} ${S(6)}" stroke-opacity=".8"/>`;
        [[a.x, a.y], [a.x + a.w, a.y], [a.x, a.y + a.h], [a.x + a.w, a.y + a.h]].forEach(([cx, cy]) => { x += `<path d="M${mkR(cx - L)} ${mkR(cy)}H${mkR(cx + L)}M${mkR(cx)} ${mkR(cy - L)}V${mkR(cy + L)}" stroke="${A1}" stroke-width="${S(1.5)}"/>`; });
        return x; });
    } else if (st === 'aurora') {
      rad = 24;
      defs += glow(10) + `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="#0b2a3a"/></linearGradient>`;
      fill = `url(#${id}b)`;
      // a wavy ribbon of light; both ends meet at the same height so it can slide round and round
      const band = (w, h, c, op, y0) => `<path d="M0 ${mkR(y0)}C${mkR(w * .25)} ${mkR(y0 - h * .5)} ${mkR(w * .5)} ${mkR(y0 + h * .4)} ${mkR(w)} ${mkR(y0)}V${mkR(y0 + h)}C${mkR(w * .5)} ${mkR(y0 + h * 1.3)} ${mkR(w * .25)} ${mkR(y0 + h * .5)} 0 ${mkR(y0 + h)}Z" fill="${c}" fill-opacity="${op}"/>`;
      deco += scatter(70, 700, g.W, g.H, (x, y, k) => circ(x, y, S(0.8 + k * 1.6), `fill="#ffffff" fill-opacity="${(0.2 + k * 0.5).toFixed(2)}"`))
        + band(g.W, S(140), A1, .16, g.H * .12) + band(g.W, S(90), A2, .12, g.H * .22);
      moving(chatR, 'left', 45, (w, h) => band(w, h * .22, A1, .3, h * .2) + band(w, h * .16, A2, .26, h * .46) + band(w, h * .2, A1, .18, h * .7), 0, 'x');
      moving(stripR, 'left', 60, (w, h) => band(w, h * .45, A2, .26, h * .25), 0, 'x');
      const aw = lab(30, 6, 90);
      badge = pill(hx, hy, aw, S(60), `fill="${A1}" fill-opacity=".14" stroke="url(#${id}a)" stroke-width="${S(3)}" filter="url(#${id}g)"`) + word(30, '#ffffff', 'font-weight="700"', 6);
      lines = both((r) => ring(r, 4, 4, `stroke="url(#${id}a)" stroke-width="${S(4)}" filter="url(#${id}g)"`) + ring(r, 12, 12, `stroke="${A2}" stroke-opacity=".35" stroke-width="${S(2)}"`));
    } else if (st === 'deepsea') {
      rad = 30;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0c4a6e"/><stop offset="1" stop-color="${B}"/></linearGradient>`;
      fill = `url(#${id}b)`;
      for (let i = 0; i < 7; i++) { const x = g.W * (0.05 + i * 0.15); deco += `<path d="M${mkR(x)} 0H${mkR(x + S(60))}L${mkR(x + S(260))} ${g.H}H${mkR(x + S(120))}Z" fill="#ffffff" fill-opacity=".035"/>`; }   // light from above
      deco += scatter(16, 760, g.W, 1, (x, _y, k) => `<path d="M${mkR(x)} ${g.H}q${S(-20)} ${S(-60)} 0 ${S(-120)}t0 ${S(-120)}" fill="none" stroke="${A2}" stroke-opacity=".22" stroke-width="${S(8 + k * 6)}" stroke-linecap="round"/>`);   // seaweed
      const bub = (w, h) => scatter(18, 800, w, h, (x, y, k) => circ(x, y, S(3 + k * 9), `fill="none" stroke="#ffffff" stroke-opacity="${(0.25 + k * .35).toFixed(2)}" stroke-width="${S(1.5)}"`));
      moving(chatR, 'up', 40, bub); moving(stripR, 'up', 30, bub);
      const dw = lab(30, 4, 100);
      badge = pill(hx, hy, dw, S(62), `fill="#ffffff" fill-opacity=".12" stroke="${A1}" stroke-width="${S(3)}"`)
        + circ(hx - dw / 2 + S(28), hy + S(9), S(7), `fill="none" stroke="#ffffff" stroke-width="${S(2)}"`) + circ(hx - dw / 2 + S(40), hy - S(3), S(4.5), `fill="none" stroke="#ffffff" stroke-width="${S(1.5)}"`) + circ(hx - dw / 2 + S(31), hy - S(13), S(3), `fill="none" stroke="#ffffff" stroke-width="${S(1.5)}"`)
        + word(30, '#ffffff', 'font-weight="700"', 4, S(14));
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(4)}"`) + ring(r, 13, 13, `stroke="${A2}" stroke-opacity=".45" stroke-width="${S(3)}" stroke-dasharray="0 ${S(12)}" stroke-linecap="round"`));
    } else if (st === 'lava') {
      rad = 10;
      defs += glow(8);
      let cr = '';   // cooled rock with glowing cracks
      for (let i = 0; i < 26; i++) {
        let x = rnd(i + 900) * g.W, y = rnd(i + 930) * g.H, d = `M${mkR(x)} ${mkR(y)}`;
        for (let k = 0; k < 5; k++) { x += (rnd(i * 7 + k + 960) - .5) * S(160); y += (rnd(i * 5 + k + 990) - .3) * S(120); d += `L${mkR(x)} ${mkR(y)}`; }
        cr += `<path d="${d}" fill="none" stroke="${A1}" stroke-width="${S(2 + rnd(i + 1020) * 3)}" stroke-linejoin="round" stroke-opacity=".7"/>`;
      }
      deco += `<g filter="url(#${id}g)">${cr}</g>`;
      const emb = (w, h) => scatter(22, 1050, w, h, (x, y, k) => circ(x, y, S(2 + k * 4), `fill="${k > .5 ? A2 : A1}" fill-opacity=".8"`));
      moving(chatR, 'up', 34, emb);
      moving(stripR, 'breathe', 7, emb);
      const lw = lab(34, 4, 70);
      badge = `<path d="M${mkR(hx - lw / 2)} ${mkR(hy - S(30))}H${mkR(hx + lw / 2)}L${mkR(hx + lw / 2 - S(14))} ${mkR(hy + S(30))}H${mkR(hx - lw / 2 + S(14))}Z" fill="#000000" stroke="${A1}" stroke-width="${S(3)}" filter="url(#${id}g)"/>` + word(34, A2, 'font-weight="900"', 4);
      lines = both((r) => ring(r, 4, 2, `stroke="${A1}" stroke-width="${S(5)}" filter="url(#${id}g)"`) + ring(r, 11, 8, `stroke="#000000" stroke-width="${S(4)}"`));
    } else if (st === 'circuit') {
      shape = 'chamfer'; rad = 16;
      for (let i = 0; i < 40; i++) {
        const x = rnd(i + 1100) * g.W, y = rnd(i + 1140) * g.H, l1 = S(60 + rnd(i + 1180) * 200), l2 = S(30 + rnd(i + 1220) * 120), up = rnd(i + 1260) > .5 ? 1 : -1;
        deco += `<path d="M${mkR(x)} ${mkR(y)}h${mkR(l1)}l${mkR(l2 * .7)} ${mkR(up * l2 * .7)}h${mkR(l1 * .6)}" fill="none" stroke="${A1}" stroke-opacity=".35" stroke-width="${S(2.5)}"/>` + circ(x, y, S(5), `fill="${B}" stroke="${A1}" stroke-opacity=".6" stroke-width="${S(2)}"`);
      }
      deco += scatter(8, 1300, g.W, g.H, (x, y) => rr(x, y, S(46), S(30), `rx="${S(3)}" fill="#000000" fill-opacity=".45"`));
      const nodes = (w, h) => scatter(16, 1320, w, h, (x, y, k) => circ(x, y, S(4 + k * 3), `fill="${A2}"`) + circ(x, y, S(10 + k * 6), `fill="${A2}" fill-opacity=".18"`));
      moving(chatR, 'breathe', 6, nodes); moving(stripR, 'breathe', 8, nodes, 3);
      const cw = lab(28, 4, 92);
      badge = rr(hx - cw / 2, hy - S(28), cw, S(56), `rx="${S(4)}" fill="#0a0a0a" stroke="${A1}" stroke-width="${S(2)}"`);
      for (let k = 0; k < 6; k++) { const px = hx - cw / 2 + S(16) + k * (cw - S(32)) / 5 - S(3); badge += rr(px, hy - S(36), S(6), S(8), `fill="${A2}"`) + rr(px, hy + S(28), S(6), S(8), `fill="${A2}"`); }
      badge += word(28, A1, `${mono} font-weight="700"`, 4);
      lines = both((r) => ring(r, 4, 2, `stroke="${A1}" stroke-width="${S(3)}"`) + ring(r, 10, 6, `stroke="${A2}" stroke-width="${S(1.5)}" stroke-dasharray="${S(14)} ${S(6)} ${S(3)} ${S(6)}"`));
    } else if (st === 'terminal') {
      rad = 6;
      defs += glow(3);
      for (let i = 0; S(30) + i * S(18) < g.H; i++) {   // faint rows of "code" made of dashes (no readable words)
        let d = '', xx = S(20) + rnd(i + 1400) * S(60), j = 0; const y = S(30) + i * S(18);
        while (xx < g.W) { const L = S(16 + rnd(i * 31 + j + 1440) * 80); if (rnd(i * 17 + j + 1500) > .35) d += `M${mkR(xx)} ${mkR(y)}h${mkR(L)}`; xx += L + S(10 + rnd(i * 13 + j + 1560) * 40); j++; }
        if (d) deco += `<path d="${d}" stroke="${A1}" stroke-opacity=".12" stroke-width="${S(6)}"/>`;
      }
      deco += pat('l', S(4), S(4), `<rect width="${S(4)}" height="${S(1.4)}" fill="#000000" fill-opacity=".35"/>`) + full('l');
      moving(chatR, 'down', 16, (w, h) => `<rect y="${mkR(h * .3)}" width="${mkR(w)}" height="${mkR(h * .12)}" fill="${A1}" fill-opacity=".07"/>`, 0, 'x');
      const tw5 = lab(28, 2, 60);
      badge = word(28, A1, `${mono} font-weight="700" filter="url(#${id}g)"`, 2) + rr(hx - tw5 / 2, hy + S(26), tw5, S(3), `fill="${A1}" fill-opacity=".5"`);
      lines = both((r) => ring(r, 4, 2, `stroke="${A1}" stroke-width="${S(2)}"`) + ring(r, 10, 6, `stroke="${A1}" stroke-opacity=".35" stroke-width="${S(1)}"`));
    } else if (st === 'handheld') {
      shape = 'pixel'; rad = 16;
      deco += pat('p', S(8), S(8), `<rect width="${S(4)}" height="${S(4)}" fill="${A2}" fill-opacity=".12"/>`) + full('p');
      if (g.strip && g.strip.h > S(70)) {   // a cross pad and two round buttons in the strip under the game
        const hb = g.strip, cy = hb.y + hb.h / 2, u = Math.min(S(22), hb.h / 5), cx = hb.x + S(80);
        deco += rr(cx - u * 3, cy - u, u * 6, u * 2, `fill="${A1}"`) + rr(cx - u, cy - u * 3, u * 2, u * 6, `fill="${A1}"`)
          + circ(hb.x + hb.w - S(70), cy - u * .6, u * 1.4, `fill="#8b1e3f"`) + circ(hb.x + hb.w - S(140), cy + u * .8, u * 1.4, `fill="#8b1e3f"`);
      }
      const pw = lab(26, 2, 60);
      badge = rr(hx - pw / 2, hy - S(28), pw, S(56), `fill="${A2}"`) + rr(hx - pw / 2 + S(6), hy - S(22), pw - S(12), S(44), `fill="${B}"`) + word(26, A1, `font-family="Consolas, monospace" font-weight="900"`, 2);
      lines = both((r) => ring(r, 6, 0, `stroke="${A1}" stroke-width="${S(8)}"`) + ring(r, 16, 6, `stroke="${A2}" stroke-width="${S(4)}"`));
    } else if (st === 'arcade') {
      rad = 18;
      defs += glow(6);
      deco += pat('s', S(40), S(40), star(S(20), S(20), S(4), '#ffffff')) + full('s', .16);
      const bulbs = (r) => { const a = mkGrow(r, S(16)); let x = ''; const n = Math.max(4, Math.round(a.w / S(36))), m = Math.max(3, Math.round(a.h / S(36)));
        for (let i = 0; i <= n; i++) x += circ(a.x + a.w * i / n, a.y, S(5), `fill="${i % 2 ? A1 : A2}"`) + circ(a.x + a.w * i / n, a.y + a.h, S(5), `fill="${i % 2 ? A1 : A2}"`);
        for (let j = 1; j < m; j++) x += circ(a.x, a.y + a.h * j / m, S(5), `fill="${j % 2 ? A1 : A2}"`) + circ(a.x + a.w, a.y + a.h * j / m, S(5), `fill="${j % 2 ? A1 : A2}"`);
        return x; };
      const row = (w, h) => { let x = ''; const n = Math.max(6, Math.round(w / S(40))); for (let i = 0; i < n; i++) x += circ((i + .5) * w / n, h / 2, Math.min(S(7), h / 5), `fill="${i % 2 ? A1 : A2}"`); return x; };
      if (stripR) moving({ x: stripR.x + S(20), y: stripR.y + stripR.h / 2 - S(23), w: stripR.w - S(40), h: S(46) }, 'left', 24, row);
      const aw7 = lab(28, 3, 80);
      badge = rr(hx - aw7 / 2, hy - S(32), aw7, S(64), `rx="${S(10)}" fill="#000000" stroke="${A1}" stroke-width="${S(4)}" filter="url(#${id}g)"`) + word(28, A1, `font-family="Consolas, monospace" font-weight="900" filter="url(#${id}g)"`, 3);
      lines = both((r) => ring(r, 5, 3, `stroke="${A2}" stroke-width="${S(4)}" filter="url(#${id}g)"`) + bulbs(r));
    } else if (st === 'chalk') {
      rad = 6;
      deco += `<rect x="${S(6)}" y="${S(6)}" width="${mkR(g.W - S(12))}" height="${mkR(g.H - S(12))}" fill="none" stroke="#8b5a2b" stroke-width="${S(12)}"/>`
        + scatter(10, 1600, g.W, g.H, (x, y) => `<path d="M${mkR(x)} ${mkR(y)}c${S(30)} ${S(-20)} ${S(60)} ${S(20)} ${S(90)} 0s${S(60)} ${S(-20)} ${S(90)} 0" fill="none" stroke="#ffffff" stroke-opacity=".18" stroke-width="${S(3)}" stroke-linecap="round"/>`)
        + scatter(8, 1660, g.W, g.H, (x, y) => star(x, y, S(14), 'rgba(255,255,255,.16)'))
        + scatter(6, 1700, g.W, g.H, (x, y, k) => `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${S(120)}" ry="${S(40)}" fill="#ffffff" fill-opacity=".04" transform="rotate(${mkR(k * 40 - 20)} ${mkR(x)} ${mkR(y)})"/>`);
      const cw8 = lab(32, 4, 70);
      badge = `<path d="M${mkR(hx - cw8 / 2)} ${mkR(hy + S(26))}q${mkR(cw8 / 2)} ${S(-8)} ${mkR(cw8)} 0" fill="none" stroke="${A2}" stroke-width="${S(4)}" stroke-linecap="round" stroke-dasharray="${S(18)} ${S(6)}"/>`
        + word(32, A1, `font-family="'Segoe Print', 'Comic Sans MS', cursive" font-weight="700"`, 4);
      lines = both((r) => ring(r, 5, 2, `stroke="#ffffff" stroke-opacity=".75" stroke-width="${S(3)}" stroke-dasharray="${S(26)} ${S(5)} ${S(8)} ${S(4)}"`) + ring(r, 12, 6, `stroke="#ffffff" stroke-opacity=".25" stroke-width="${S(2)}"`));
    } else if (st === 'notebook') {
      rad = 4;
      deco += pat('n', S(40), S(34), `<path d="M0 ${S(33)}H${S(40)}" stroke="${A2}" stroke-opacity=".45" stroke-width="${S(1.5)}"/>`) + full('n')
        + `<path d="M${mkR(P.x + S(56))} 0V${g.H}" stroke="${A1}" stroke-opacity=".6" stroke-width="${S(2)}"/>`;
      const ex = g.left ? S(14) : g.W - S(14);
      for (let y = S(80); y < g.H - S(40); y += S(90)) deco += circ(ex, y, S(8), `fill="#d4d4d4"`);   // punched holes on the outer edge
      const nw9 = lab(30, 2, 50);
      badge = `<path d="M${mkR(hx - nw9 / 2)} ${mkR(hy - S(16))}L${mkR(hx + nw9 / 2)} ${mkR(hy - S(20))}L${mkR(hx + nw9 / 2 - S(4))} ${mkR(hy + S(18))}L${mkR(hx - nw9 / 2 + S(3))} ${mkR(hy + S(20))}Z" fill="#fde047" fill-opacity=".75"/>`
        + word(30, '#1e293b', `font-family="'Segoe Print', 'Comic Sans MS', cursive" font-weight="700"`, 2);
      lines = both((r) => ring(r, 4, 0, `stroke="#1e293b" stroke-width="${S(2)}"`) + ring(r, 10, 4, `stroke="${A2}" stroke-width="${S(1.5)}" stroke-dasharray="${S(6)} ${S(6)}"`));
    } else if (st === 'cork') {
      rad = 6;
      deco += pat('k', S(120), S(120), scatter(26, 1800, S(120), S(120), (x, y, k) => circ(x, y, S(1 + k * 2.2), `fill="${k > .5 ? '#6b4423' : '#e6c39a'}" fill-opacity=".6"`))) + full('k');
      if (g.strip && g.strip.h > S(80)) {   // sticky notes pinned in the strip under the game
        const T2 = g.strip, cw2 = (T2.w - S(80)) / 4;
        for (let k = 0; k < 4; k++) {
          const w2 = Math.min(S(150), cw2 - S(30)), h2 = Math.min(T2.h - S(40), S(150)), x = T2.x + S(40) + k * cw2 + (cw2 - w2) / 2, y = T2.y + (T2.h - h2) / 2;
          deco += `<g transform="rotate(${((rnd(k + 1900) - .5) * 10).toFixed(1)} ${mkR(x + w2 / 2)} ${mkR(y + h2 / 2)})">` + rr(x, y, w2, h2, `fill="${['#fde68a', '#bbf7d0', '#fbcfe8', '#bfdbfe'][k]}"`) + circ(x + w2 / 2, y + S(10), S(7), `fill="${A1}"`) + `</g>`;
        }
      }
      const kw = lab(30, 2, 70);
      badge = `<g transform="rotate(-2 ${mkR(hx)} ${mkR(hy)})">` + rr(hx - kw / 2, hy - S(30), kw, S(60), `fill="#fffdf5"`) + circ(hx, hy - S(30), S(8), `fill="${A1}"`) + word(30, '#3f2a1a', 'font-weight="700"', 2) + `</g>`;
      lines = both((r) => ring(r, 7, 3, `stroke="#8b5a2b" stroke-width="${S(12)}"`) + ring(r, 14, 8, `stroke="#5c3a1e" stroke-width="${S(2)}"`));
    } else if (st === 'denim') {
      rad = 14;
      deco += pat('j', S(10), S(10), `<path d="M0 ${S(10)}L${S(10)} 0" stroke="#ffffff" stroke-opacity=".08" stroke-width="${S(2)}"/><path d="M${S(-5)} ${S(5)}L${S(5)} ${S(-5)}M${S(5)} ${S(15)}L${S(15)} ${S(5)}" stroke="#000000" stroke-opacity=".12" stroke-width="${S(1.5)}"/>`) + full('j');
      [[S(16), S(16)], [g.W - S(16), S(16)], [S(16), g.H - S(16)], [g.W - S(16), g.H - S(16)]].forEach(([x, y]) => { deco += circ(x, y, S(7), `fill="#b87333" stroke="#7c4a24" stroke-width="${S(2)}"`); });   // rivets
      const dw11 = lab(30, 4, 70);
      badge = rr(hx - dw11 / 2, hy - S(32), dw11, S(64), `rx="${S(8)}" fill="#7c4a24"`) + rr(hx - dw11 / 2 + S(6), hy - S(26), dw11 - S(12), S(52), `rx="${S(5)}" fill="none" stroke="${A2}" stroke-width="${S(2)}" stroke-dasharray="${S(6)} ${S(4)}"`) + word(30, A2, 'font-weight="800"', 4);
      lines = both((r) => ring(r, 2, 2, `stroke="#0b1d33" stroke-width="${S(4)}"`) + ring(r, 7, 7, `stroke="${A1}" stroke-width="${S(2.5)}" stroke-dasharray="${S(9)} ${S(6)}"`) + ring(r, 15, 15, `stroke="${A1}" stroke-width="${S(2.5)}" stroke-dasharray="${S(9)} ${S(6)}"`));
    } else if (st === 'leather') {
      rad = 18;
      defs += `<radialGradient id="${id}b" cx=".5" cy=".4" r=".8"><stop offset="0" stop-color="#7a5038"/><stop offset="1" stop-color="${B}"/></radialGradient>`;
      fill = `url(#${id}b)`;
      deco += pat('t', S(60), S(60), scatter(14, 2000, S(60), S(60), (x, y) => `<path d="M${mkR(x)} ${mkR(y)}q${S(6)} ${S(-3)} ${S(12)} 0" fill="none" stroke="#000000" stroke-opacity=".15" stroke-width="${S(1)}"/>`)) + full('t')
        + `<rect x="${S(10)}" y="${S(10)}" width="${mkR(g.W - S(20))}" height="${mkR(g.H - S(20))}" rx="${S(14)}" fill="none" stroke="${A2}" stroke-opacity=".6" stroke-width="${S(2)}" stroke-dasharray="${S(10)} ${S(7)}"/>`;
      const lw12 = lab(28, 6, 90);
      badge = `<ellipse cx="${mkR(hx)}" cy="${mkR(hy)}" rx="${mkR(lw12 / 2)}" ry="${S(34)}" fill="#000000" fill-opacity=".22" stroke="${A1}" stroke-width="${S(2)}"/><ellipse cx="${mkR(hx)}" cy="${mkR(hy)}" rx="${mkR(lw12 / 2 - S(7))}" ry="${S(27)}" fill="none" stroke="${A1}" stroke-opacity=".6" stroke-width="${S(1)}"/>`
        + word(28, A1, `font-family="Georgia, serif" font-weight="700"`, 6);
      lines = both((r) => ring(r, 4, 2, `stroke="#1a0f08" stroke-width="${S(5)}"`) + ring(r, 12, 8, `stroke="${A2}" stroke-width="${S(2)}" stroke-dasharray="${S(10)} ${S(7)}"`));
    } else if (st === 'marble') {
      rad = 20;
      const vein = (n, seed, col, w0, w1, o0, o1) => { let v = '';
        for (let i = 0; i < n; i++) {
          let x = rnd(seed + i) * g.W, y = rnd(seed + 40 + i) * g.H, d = `M${mkR(x)} ${mkR(y)}`;
          for (let k = 0; k < 4; k++) { const nx = x + S(80 + rnd(seed + i * 4 + k + 80) * 160), ny = y + (rnd(seed + i * 4 + k + 160) - .5) * S(160); d += `Q${mkR((x + nx) / 2 + (rnd(seed + i + k + 240) - .5) * S(60))} ${mkR((y + ny) / 2 + (rnd(seed + i + k + 280) - .5) * S(60))} ${mkR(nx)} ${mkR(ny)}`; x = nx; y = ny; }
          v += `<path d="${d}" fill="none" stroke="${col}" stroke-opacity="${(o0 + rnd(seed + i + 320) * (o1 - o0)).toFixed(2)}" stroke-width="${S(w0 + rnd(seed + i + 360) * (w1 - w0))}"/>`;
        } return v; };
      deco += vein(18, 2100, A2, 1, 4, .15, .4) + vein(8, 2500, A1, 1, 2, .5, .8);
      const mw = lab(28, 8, 100);
      badge = rr(hx - mw / 2, hy - S(30), mw, S(60), `fill="#ffffff" stroke="${A1}" stroke-width="${S(2)}"`) + rr(hx - mw / 2 + S(6), hy - S(24), mw - S(12), S(48), `fill="none" stroke="${A1}" stroke-width="${S(1)}"`)
        + word(28, '#3f3f46', `font-family="Georgia, serif"`, 8);
      lines = both((r) => ring(r, 4, 4, `stroke="${A1}" stroke-width="${S(3)}"`) + ring(r, 10, 10, `stroke="${A1}" stroke-opacity=".45" stroke-width="${S(1)}"`));
    } else if (st === 'tropical') {
      rad = 28;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="#fed7aa"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const leaf = (x, y, L, ang, col, op) => `<g transform="rotate(${mkR(ang)} ${mkR(x)} ${mkR(y)})"><path d="M${mkR(x)} ${mkR(y)}q${mkR(L * .5)} ${mkR(-L * .28)} ${mkR(L)} 0q${mkR(-L * .5)} ${mkR(L * .28)} ${mkR(-L)} 0z" fill="${col}" fill-opacity="${op}"/><path d="M${mkR(x)} ${mkR(y)}h${mkR(L)}" stroke="#ffffff" stroke-opacity=".35" stroke-width="${S(2)}"/></g>`;
      [[0, 0, 20], [g.W, 0, 160], [0, g.H, -20], [g.W, g.H, 200]].forEach(([x, y, a]) => { for (let k = 0; k < 5; k++) deco += leaf(x, y, S(220 + k * 30), a + (k - 2) * 14, k % 2 ? A2 : '#15803d', .55); });   // palm leaves from the corners
      deco += circ(P.x + P.w * .7, P.y + P.h * .45, S(90), `fill="${A1}" fill-opacity=".22"`);
      moving(chatR, 'sway', 9, (w, h) => leaf(w * .05, h * .9, w * .5, -40, A2, .35) + leaf(w * .95, h * .15, w * .45, 200, '#15803d', .3));
      const tw14 = lab(30, 3, 80);
      badge = pill(hx, hy, tw14, S(60), `fill="${A1}"`) + pill(hx, hy + S(14), tw14 - S(24), S(10), `fill="#ffffff" fill-opacity=".22"`) + word(30, '#ffffff', 'font-weight="800"', 3);
      lines = both((r) => ring(r, 5, 5, `stroke="#ffffff" stroke-width="${S(6)}"`) + ring(r, 13, 13, `stroke="${A2}" stroke-width="${S(3)}"`));
    } else if (st === 'spooky') {
      rad = 16;
      defs += glow(8);
      const bat = (x, y, sz, col, op = 1) => { const f = (dx, dy) => `${mkR(x + dx * sz)} ${mkR(y + dy * sz)}`;
        return `<path d="M${f(0, 0)}Q${f(-.3, -.5)} ${f(-1, -.3)}Q${f(-.75, -.05)} ${f(-.8, .2)}Q${f(-.55, .05)} ${f(-.4, .2)}Q${f(-.25, .05)} ${f(0, .15)}Q${f(.25, .05)} ${f(.4, .2)}Q${f(.55, .05)} ${f(.8, .2)}Q${f(.75, -.05)} ${f(1, -.3)}Q${f(.3, -.5)} ${f(0, 0)}Z" fill="${col}" fill-opacity="${op}"/>` + circ(x, y - sz * .05, sz * .14, `fill="${col}" fill-opacity="${op}"`); };
      deco += scatter(10, 2400, g.W, g.H, (x, y, k) => bat(x, y, S(18 + k * 20), A2, .35));
      moving(chatR, 'right', 50, (w, h) => scatter(5, 2450, w, h, (x, y, k) => bat(x, y, S(14 + k * 16), A2, .55)));
      if (g.strip) for (let k = 0; k < 5; k++) {   // pumpkins along the bottom of the strip
        const x = g.strip.x + g.strip.w * (0.12 + k * .19), r0 = S(26 + rnd(k + 2500) * 12), y = g.strip.y + g.strip.h - r0 - S(8);
        deco += `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(r0 * 1.25)}" ry="${mkR(r0)}" fill="${A1}"/><ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(r0 * .45)}" ry="${mkR(r0)}" fill="none" stroke="#7c2d12" stroke-opacity=".5" stroke-width="${S(2)}"/>` + rr(x - S(3), y - r0 - S(10), S(6), S(12), `fill="#3f6212"`);
      }
      const sw15 = lab(30, 4, 80);
      badge = `<path d="M${mkR(hx - sw15 / 2)} ${mkR(hy - S(30))}H${mkR(hx + sw15 / 2)}l${S(-10)} ${S(30)}l${S(10)} ${S(30)}H${mkR(hx - sw15 / 2)}l${S(10)} ${S(-30)}Z" fill="#000000" stroke="${A1}" stroke-width="${S(3)}"/>` + word(30, A1, `font-weight="900" filter="url(#${id}g)"`, 4);
      lines = both((r) => ring(r, 5, 3, `stroke="${A1}" stroke-width="${S(4)}" filter="url(#${id}g)"`) + ring(r, 13, 9, `stroke="${A2}" stroke-width="${S(2)}" stroke-dasharray="${S(16)} ${S(8)}"`));
    } else if (st === 'xmas') {
      rad = 20;
      deco += pat('x', S(46), S(46), `<path d="M${S(23)} ${S(13)}V${S(33)}M${S(13)} ${S(23)}H${S(33)}M${S(16)} ${S(16)}L${S(30)} ${S(30)}M${S(30)} ${S(16)}L${S(16)} ${S(30)}" stroke="#ffffff" stroke-opacity=".07" stroke-width="${S(2)}"/>`) + full('x');
      const lights = (x0, x1, y, sag) => { let b = ''; const n = Math.max(3, Math.round((x1 - x0) / S(60)));
        for (let i = 1; i < n; i++) { const t = i / n, bx = x0 + (x1 - x0) * t, by = y + sag * 2 * t * (1 - t); b += `<ellipse cx="${mkR(bx)}" cy="${mkR(by + S(9))}" rx="${S(6)}" ry="${S(9)}" fill="${['#ef4444', '#facc15', '#22c55e', '#3b82f6'][i % 4]}"/>`; }
        return `<path d="M${mkR(x0)} ${mkR(y)}Q${mkR((x0 + x1) / 2)} ${mkR(y + sag)} ${mkR(x1)} ${mkR(y)}" fill="none" stroke="#14532d" stroke-width="${S(2)}"/>` + b; };
      deco += lights(P.x, P.x + P.w, P.y + S(110), S(30));
      const snow = (w, h) => scatter(26, 2600, w, h, (x, y, k) => circ(x, y, S(1.5 + k * 3), `fill="#ffffff" fill-opacity="${(0.4 + k * .5).toFixed(2)}"`));
      moving(chatR, 'down', 36, snow); moving(stripR, 'down', 28, snow);
      const xw = lab(30, 3, 84);
      badge = rr(hx - xw / 2, hy - S(30), xw, S(60), `rx="${S(12)}" fill="${A1}"`) + rr(hx - xw / 2, hy - S(30), xw, S(60), `rx="${S(12)}" fill="none" stroke="#ffffff" stroke-width="${S(4)}" stroke-dasharray="${S(10)} ${S(10)}"`) + word(30, '#ffffff', 'font-weight="800"', 3);
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(8)}"`) + ring(r, 5, 5, `stroke="#ffffff" stroke-width="${S(8)}" stroke-dasharray="${S(12)} ${S(12)}"`) + ring(r, 14, 14, `stroke="${A2}" stroke-width="${S(3)}"`));
    } else if (st === 'fireworks') {
      rad = 22;
      defs += glow(5);
      const burst = (cx, cy, R, col, n = 14) => { let d = '', e = '';
        for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2; d += `M${mkR(cx + Math.cos(a) * R * .3)} ${mkR(cy + Math.sin(a) * R * .3)}L${mkR(cx + Math.cos(a) * R)} ${mkR(cy + Math.sin(a) * R)}`; e += circ(cx + Math.cos(a) * R * 1.12, cy + Math.sin(a) * R * 1.12, S(2.5), `fill="${col}"`); }
        return `<path d="${d}" stroke="${col}" stroke-width="${S(2.5)}" stroke-linecap="round"/>` + e; };
      deco += scatter(60, 2700, g.W, g.H, (x, y, k) => circ(x, y, S(.8 + k * 1.4), `fill="#ffffff" fill-opacity="${(.2 + k * .5).toFixed(2)}"`))
        + scatter(7, 2780, g.W, g.H, (x, y, k) => `<g opacity=".3">${burst(x, y, S(50 + k * 50), k > .5 ? A1 : A2)}</g>`);
      const bA = (w, h) => scatter(3, 2800, w * .7, h * .7, (x, y, k) => burst(x + w * .15, y + h * .15, Math.min(w, h) * (.12 + k * .1), A1, 16));
      const bB = (w, h) => scatter(3, 2830, w * .7, h * .7, (x, y, k) => burst(x + w * .15, y + h * .15, Math.min(w, h) * (.1 + k * .1), A2, 12));
      moving(chatR, 'breathe', 7, bA); moving(chatR, 'breathe', 9, bB, 4); moving(stripR, 'breathe', 8, bA, 2);
      const fw = lab(32, 6, 80);
      badge = star(hx - fw / 2 + S(20), hy, S(12), A2) + star(hx + fw / 2 - S(20), hy, S(12), A2) + word(32, '#ffffff', `font-weight="800" filter="url(#${id}g)"`, 6);
      lines = both((r) => ring(r, 5, 5, `stroke="url(#${id}a)" stroke-width="${S(4)}" filter="url(#${id}g)"`) + ring(r, 13, 13, `stroke="#ffffff" stroke-opacity=".5" stroke-width="${S(2)}" stroke-dasharray="0 ${S(14)}" stroke-linecap="round"`));
    } else if (st === 'songkran') {
      rad = 26;
      const fl = (x, y, r, col) => [0, 1, 2, 3].map(k => { const px = x + Math.cos(k * Math.PI / 2) * r, py = y + Math.sin(k * Math.PI / 2) * r; return `<ellipse cx="${mkR(px)}" cy="${mkR(py)}" rx="${mkR(r * .9)}" ry="${mkR(r * .55)}" transform="rotate(${k * 90} ${mkR(px)} ${mkR(py)})" fill="${col}"/>`; }).join('') + circ(x, y, r * .45, `fill="#facc15"`);
      deco += pat('f', S(110), S(110), `<g opacity=".22">${fl(S(28), S(28), S(9), A1)}${fl(S(83), S(83), S(9), A2)}</g>`) + full('f');
      const drop = (x, y, sz, col, op) => `<path d="M${mkR(x)} ${mkR(y - sz)}C${mkR(x + sz * .6)} ${mkR(y - sz * .1)} ${mkR(x + sz * .6)} ${mkR(y + sz * .6)} ${mkR(x)} ${mkR(y + sz * .6)}C${mkR(x - sz * .6)} ${mkR(y + sz * .6)} ${mkR(x - sz * .6)} ${mkR(y - sz * .1)} ${mkR(x)} ${mkR(y - sz)}Z" fill="${col}" fill-opacity="${op}"/>`;
      const drops = (w, h) => scatter(14, 2900, w, h, (x, y, k) => drop(x, y, S(8 + k * 10), A1, .35));
      moving(chatR, 'down', 30, drops); moving(stripR, 'down', 24, drops);
      const sw18 = lab(30, 3, 96);
      badge = pill(hx, hy, sw18, S(60), `fill="${A1}"`) + drop(hx - sw18 / 2 + S(28), hy + S(2), S(14), '#ffffff', .9) + word(30, '#ffffff', 'font-weight="800"', 3, S(14));
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(5)}"`) + ring(r, 14, 14, `stroke="${A2}" stroke-width="${S(3)}" stroke-dasharray="${S(2)} ${S(9)}" stroke-linecap="round"`));
    } else if (st === 'thaigold') {
      rad = 14;
      const kanok = (x, y, sz, col) => `<path d="M${mkR(x)} ${mkR(y + sz)}C${mkR(x - sz * .6)} ${mkR(y + sz * .2)} ${mkR(x + sz * .1)} ${mkR(y - sz * .3)} ${mkR(x + sz * .1)} ${mkR(y - sz)}C${mkR(x + sz * .35)} ${mkR(y - sz * .4)} ${mkR(x + sz * .7)} ${mkR(y + sz * .1)} ${mkR(x)} ${mkR(y + sz)}Z" fill="${col}"/>` + circ(x - sz * .05, y + sz * .35, sz * .18, `fill="${B}"`);
      deco += pat('t', S(70), S(70), `<g opacity=".16">${kanok(S(20), S(30), S(18), A1)}${kanok(S(55), S(65), S(14), A2)}</g>`) + full('t');
      let fr = '';   // a row of flame points along the top and bottom edges
      for (let x = 0; x < g.W; x += S(36)) fr += `M${mkR(x)} 0L${mkR(x + S(18))} ${S(18)}L${mkR(x + S(36))} 0ZM${mkR(x)} ${g.H}L${mkR(x + S(18))} ${mkR(g.H - S(18))}L${mkR(x + S(36))} ${g.H}Z`;
      deco += `<path d="${fr}" fill="${A1}"/>`;
      const tg = lab(30, 4, 110);
      badge = `<path d="M${mkR(hx - tg / 2)} ${mkR(hy)}L${mkR(hx - tg / 2 + S(26))} ${mkR(hy - S(30))}H${mkR(hx + tg / 2 - S(26))}L${mkR(hx + tg / 2)} ${mkR(hy)}L${mkR(hx + tg / 2 - S(26))} ${mkR(hy + S(30))}H${mkR(hx - tg / 2 + S(26))}Z" fill="${B}" stroke="${A1}" stroke-width="${S(3)}"/>`
        + kanok(hx - tg / 2 + S(34), hy, S(12), A1) + kanok(hx + tg / 2 - S(34), hy, S(12), A1) + word(30, A2, `font-family="Georgia, serif" font-weight="700"`, 4);
      lines = both((r) => ring(r, 4, 2, `stroke="${A1}" stroke-width="${S(5)}"`) + ring(r, 12, 8, `stroke="${A2}" stroke-width="${S(1.5)}"`) + ring(r, 18, 12, `stroke="${A1}" stroke-width="${S(1.5)}" stroke-dasharray="${S(4)} ${S(4)}"`));
    } else if (st === 'lunar') {
      rad = 18;
      const cloud = (x, y, sz, col) => `<path d="M${mkR(x - sz)} ${mkR(y)}a${mkR(sz * .4)} ${mkR(sz * .4)} 0 0 1 ${mkR(sz * .6)} ${mkR(-sz * .3)}a${mkR(sz * .5)} ${mkR(sz * .5)} 0 0 1 ${mkR(sz * .9)} 0a${mkR(sz * .4)} ${mkR(sz * .4)} 0 0 1 ${mkR(sz * .5)} ${mkR(sz * .3)}Z" fill="none" stroke="${col}" stroke-width="${S(2)}"/><path d="M${mkR(x - sz * .4)} ${mkR(y)}a${mkR(sz * .25)} ${mkR(sz * .25)} 0 0 1 ${mkR(sz * .5)} 0" fill="none" stroke="${col}" stroke-width="${S(1.5)}"/>`;
      deco += pat('c', S(150), S(110), `<g opacity=".22">${cloud(S(50), S(40), S(30), A1)}${cloud(S(120), S(95), S(22), A2)}</g>`) + full('c');
      const lantern = (x, y, sz) => `<path d="M${mkR(x)} ${mkR(y - sz * 1.6)}V${mkR(y - sz)}" stroke="${A1}" stroke-width="${S(2)}"/>` + rr(x - sz * .5, y - sz * 1.05, sz, sz * .15, `fill="${A1}"`)
        + `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(sz * .85)}" ry="${mkR(sz)}" fill="#dc2626" stroke="${A1}" stroke-width="${S(2)}"/><ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(sz * .35)}" ry="${mkR(sz)}" fill="none" stroke="${A1}" stroke-opacity=".7" stroke-width="${S(1.5)}"/>`
        + rr(x - sz * .5, y + sz * .9, sz, sz * .15, `fill="${A1}"`) + `<path d="M${mkR(x)} ${mkR(y + sz * 1.05)}v${mkR(sz * .6)}" stroke="${A1}" stroke-width="${S(3)}"/>`;
      moving(chatR, 'sway', 8, (w, h) => lantern(w * .25, S(70), S(30)) + lantern(w * .72, S(110), S(24)));
      if (g.strip && g.strip.h > S(90)) for (let k = 0; k < 6; k++) deco += lantern(g.strip.x + g.strip.w * (k + .5) / 6, g.strip.y + g.strip.h * .5, Math.min(S(30), g.strip.h * .22));
      const lw20 = lab(30, 4, 80);
      badge = rr(hx - lw20 / 2, hy - S(32), lw20, S(64), `rx="${S(6)}" fill="#b91c1c" stroke="${A1}" stroke-width="${S(3)}"`) + rr(hx - lw20 / 2 + S(6), hy - S(26), lw20 - S(12), S(52), `rx="${S(4)}" fill="none" stroke="${A1}" stroke-width="${S(1)}"`)
        + word(30, A1, `font-family="'Yu Mincho', 'MS Mincho', serif" font-weight="700"`, 4);
      lines = both((r) => ring(r, 4, 2, `stroke="${A1}" stroke-width="${S(4)}"`) + ring(r, 11, 7, `stroke="${A2}" stroke-width="${S(1.5)}"`));
    } else if (st === 'pharaoh') {
      rad = 4;
      deco += pat('s', S(120), S(60), `<path d="M0 ${S(60)}H${S(120)}M${S(60)} 0V${S(30)}M0 ${S(30)}H${S(120)}M0 ${S(30)}V${S(60)}" stroke="#7c5c34" stroke-opacity=".25" stroke-width="${S(2)}"/>`) + full('s');   // sandstone blocks
      const GL = ['M0 0h20v20h-20z', 'M10 0a10 10 0 1 1 0 20a10 10 0 1 1 0-20', 'M0 20L10 0L20 20Z', 'M0 10h20M10 0v20', 'M0 0q10 20 20 0', 'M0 20V8a10 8 0 0 1 20 0v12'];
      deco += scatter(40, 3100, g.W, g.H, (x, y, k) => `<path d="${GL[Math.floor(k * GL.length)]}" transform="translate(${mkR(x)} ${mkR(y)}) scale(${mkR(s * 1.1)})" fill="none" stroke="#5b4523" stroke-opacity=".25" stroke-width="2"/>`);   // carved shapes (no words)
      deco += rr(0, 0, g.W, S(10), `fill="${A2}"`) + rr(0, S(10), g.W, S(6), `fill="${A1}"`) + rr(0, g.H - S(16), g.W, S(6), `fill="${A1}"`) + rr(0, g.H - S(10), g.W, S(10), `fill="${A2}"`);
      const pw21 = lab(28, 6, 100);
      badge = `<path d="M${mkR(hx - pw21 / 2)} ${mkR(hy + S(30))}L${mkR(hx - pw21 / 2 + S(20))} ${mkR(hy - S(30))}H${mkR(hx + pw21 / 2 - S(20))}L${mkR(hx + pw21 / 2)} ${mkR(hy + S(30))}Z" fill="${A2}" stroke="${A1}" stroke-width="${S(3)}"/>` + word(28, A1, `font-family="Georgia, serif" font-weight="700"`, 6);
      lines = both((r) => ring(r, 4, 0, `stroke="${A1}" stroke-width="${S(5)}"`) + ring(r, 11, 0, `stroke="${A2}" stroke-width="${S(4)}"`) + ring(r, 16, 0, `stroke="${A1}" stroke-width="${S(1.5)}"`));
    } else if (st === 'steampunk') {
      rad = 14;
      const gear = (cx, cy, R, teeth, col, op = 1) => { let d = '';
        for (let i = 0; i < teeth * 2; i++) { const a0 = i / (teeth * 2) * Math.PI * 2, a1 = (i + 1) / (teeth * 2) * Math.PI * 2, q = i % 2 ? R : R * 1.18; d += `${i ? 'L' : 'M'}${mkR(cx + Math.cos(a0) * q)} ${mkR(cy + Math.sin(a0) * q)}L${mkR(cx + Math.cos(a1) * q)} ${mkR(cy + Math.sin(a1) * q)}`; }
        return `<path d="${d}Z" fill="${col}" fill-opacity="${op}"/>` + circ(cx, cy, R * .45, `fill="${B}"`) + circ(cx, cy, R * .2, `fill="${col}" fill-opacity="${op}"`); };
      deco += scatter(9, 3200, g.W, g.H, (x, y, k) => gear(x, y, S(30 + k * 60), 10 + Math.floor(k * 8), k > .5 ? A1 : A2, .18));
      moving(chatR, 'spin', 60, (w, h) => gear(w / 2, h / 2, Math.min(w, h) * .3, 16, A1, .3));
      moving(stripR, 'spinr', 45, (w, h) => gear(w / 2, h / 2, Math.min(w, h) * .3, 12, A2, .35));
      const sw22 = lab(28, 4, 110);
      badge = rr(hx - sw22 / 2, hy - S(30), sw22, S(60), `rx="${S(30)}" fill="#3b2a1c" stroke="${A1}" stroke-width="${S(4)}"`)
        + [hx - sw22 / 2 + S(24), hx + sw22 / 2 - S(24)].map(x => circ(x, hy, S(8), `fill="${A1}"`) + circ(x, hy, S(3), `fill="#3b2a1c"`)).join('') + word(28, A1, `font-family="Georgia, serif" font-weight="700"`, 4);
      lines = both((r) => ring(r, 5, 3, `stroke="${A1}" stroke-width="${S(6)}"`) + ring(r, 5, 3, `stroke="${A2}" stroke-width="${S(2)}"`) + ring(r, 14, 10, `stroke="${A2}" stroke-width="${S(3)}" stroke-dasharray="${S(3)} ${S(22)}" stroke-linecap="round"`));
    } else if (st === 'station') {
      shape = 'chamfer'; rad = 18;
      deco += pat('m', S(160), S(120), `<rect x="${S(2)}" y="${S(2)}" width="${S(156)}" height="${S(116)}" fill="none" stroke="#000000" stroke-opacity=".25" stroke-width="${S(2)}"/>` + [[10, 10], [150, 10], [10, 110], [150, 110]].map(([x, y]) => circ(S(x), S(y), S(2.5), `fill="#ffffff" fill-opacity=".25"`)).join('')) + full('m')
        + pat('h', S(28), S(28), `<path d="M0 ${S(28)}L${S(28)} 0H${S(14)}L0 ${S(14)}ZM${S(14)} ${S(28)}L${S(28)} ${S(14)}V${S(28)}Z" fill="${A1}"/>`)
        + rr(0, g.H - S(14), g.W, S(14), `fill="url(#${id}xh)"`) + rr(0, 0, g.W, S(14), `fill="url(#${id}xh)"`);
      if (stripR) moving({ x: stripR.x + S(30), y: stripR.y + S(20), w: S(210), h: S(46) }, 'breathe', 5, (w, h) => [0, 1, 2, 3, 4].map(i => circ(S(20) + i * S(40), h / 2, S(8), `fill="${i % 2 ? A1 : '#22c55e'}"`)).join(''));
      const sw23 = lab(28, 4, 80);
      badge = `<path d="${mkChamfer({ x: hx - sw23 / 2, y: hy - S(30), w: sw23, h: S(60) }, S(14))}" fill="#1f2937" stroke="${A2}" stroke-width="${S(2)}"/>` + rr(hx - sw23 / 2 + S(14), hy + S(21), sw23 - S(28), S(4), `fill="${A1}"`) + word(28, A2, `${mono} font-weight="700"`, 4, 0, S(-3));
      lines = both((r) => ring(r, 4, 2, `stroke="#111827" stroke-width="${S(6)}"`) + ring(r, 10, 6, `stroke="${A1}" stroke-width="${S(3)}"`));
    } else if (st === 'hazard') {
      rad = 4;
      deco += pat('h', S(40), S(40), `<path d="M0 ${S(40)}L${S(40)} 0H${S(20)}L0 ${S(20)}ZM${S(20)} ${S(40)}L${S(40)} ${S(20)}V${S(40)}Z" fill="${A1}"/>`)
;
      if (stripR) moving({ x: stripR.x, y: stripR.y + stripR.h / 2 - S(24), w: stripR.w, h: S(48) }, 'left', 30, (w, h) => { let x = ''; const n = Math.max(4, Math.round(w / S(40))), u = w / n;
        for (let i = -2; i < n; i++) x += `<path d="M${mkR(i * u)} ${mkR(h)}L${mkR(i * u + h)} 0H${mkR(i * u + h + u / 2)}L${mkR(i * u + u / 2)} ${mkR(h)}Z" fill="${A1}"/>`;
        return `<rect width="${mkR(w)}" height="${mkR(h)}" fill="${A2}"/>` + x; });
      const hw24 = lab(30, 3, 60);
      badge = rr(hx - hw24 / 2, hy - S(30), hw24, S(60), `fill="${A1}"`) + rr(hx - hw24 / 2 + S(5), hy - S(25), hw24 - S(10), S(50), `fill="none" stroke="${A2}" stroke-width="${S(3)}"`) + word(30, A2, 'font-weight="900"', 3);
      lines = both((r) => ring(r, 6, 2, `stroke="url(#${id}xh)" stroke-width="${S(12)}"`) + ring(r, 14, 6, `stroke="${A1}" stroke-width="${S(2)}"`));
    } else if (st === 'camo') {
      rad = 8;
      const blob = (x, y, r0, col, seed) => { let d = ''; for (let i = 0; i <= 7; i++) { const a = i / 7 * Math.PI * 2, q = r0 * (.7 + rnd(seed + i) * .5); d += `${i ? 'L' : 'M'}${mkR(x + Math.cos(a) * q)} ${mkR(y + Math.sin(a) * q)}`; } return `<path d="${d}Z" fill="${col}" stroke="${col}" stroke-width="${mkR(r0 * .3)}" stroke-linejoin="round"/>`; };
      deco += pat('c', S(300), S(300), scatter(14, 3300, S(300), S(300), (x, y, k, i) => blob(x, y, S(28 + k * 36), ['#556b2f', '#2f3a1f', '#7a6a43', '#1f2614'][i % 4], 3350 + i * 9))) + full('c', .9);
      lines = both((r) => { const a = mkGrow(r, S(10)), L = S(40); let x = ring(r, 4, 2, `stroke="#1a1f12" stroke-width="${S(5)}"`);
        [[a.x, a.y, 1, 1], [a.x + a.w, a.y, -1, 1], [a.x, a.y + a.h, 1, -1], [a.x + a.w, a.y + a.h, -1, -1]].forEach(([cx, cy, dx, dy]) => { x += `<path d="M${mkR(cx)} ${mkR(cy + dy * L)}V${mkR(cy)}H${mkR(cx + dx * L)}" fill="none" stroke="${A1}" stroke-width="${S(4)}"/>`; });
        return x; });
      const cw25 = lab(28, 6, 70);
      badge = rr(hx - cw25 / 2, hy - S(28), cw25, S(56), `fill="#1a1f12" stroke="${A1}" stroke-width="${S(2)}"`) + word(28, A1, `${mono} font-weight="900"`, 6);
    } else if (st === 'graffiti') {
      rad = 10;
      deco += pat('b', S(96), S(48), `<path d="M0 ${S(24)}H${S(96)}M0 ${S(48)}H${S(96)}M${S(48)} 0V${S(24)}M0 ${S(24)}V${S(48)}M${S(96)} ${S(24)}V${S(48)}" stroke="#1f1414" stroke-opacity=".55" stroke-width="${S(3)}"/>`) + full('b')   // brick wall
        + scatter(10, 3400, g.W, g.H, (x, y, k, i) => { const c = i % 2 ? A1 : A2; return circ(x, y, S(30 + k * 50), `fill="${c}" fill-opacity=".18"`) + rr(x - S(3), y, S(6), S(40 + k * 80), `rx="${S(3)}" fill="${c}" fill-opacity=".3"`); });   // spray splats with drips
      const gw26 = lab(34, 2, 70);
      badge = `<g transform="rotate(-4 ${mkR(hx)} ${mkR(hy)})"><path d="M${mkR(hx - gw26 / 2)} ${mkR(hy - S(26))}Q${mkR(hx)} ${mkR(hy - S(40))} ${mkR(hx + gw26 / 2)} ${mkR(hy - S(26))}L${mkR(hx + gw26 / 2 - S(8))} ${mkR(hy + S(28))}Q${mkR(hx)} ${mkR(hy + S(36))} ${mkR(hx - gw26 / 2 + S(6))} ${mkR(hy + S(28))}Z" fill="${A1}"/>`
        + rr(hx + gw26 * .2, hy + S(28), S(6), S(22), `rx="${S(3)}" fill="${A1}"`) + word(34, '#ffffff', `font-weight="900" font-style="italic" stroke="#000000" stroke-width="${S(2)}" paint-order="stroke"`, 2) + `</g>`;
      lines = both((r) => ring(r, 5, 3, `stroke="${A2}" stroke-width="${S(6)}" stroke-linecap="round"`) + ring(r, 13, 9, `stroke="#000000" stroke-opacity=".5" stroke-width="${S(3)}"`));
    } else if (st === 'watercolor') {
      rad = 28;
      const blobD = (x, y, r0, seed) => { const p = []; for (let i = 0; i < 9; i++) { const a = i / 9 * Math.PI * 2, q = r0 * (.75 + rnd(seed + i) * .45); p.push([x + Math.cos(a) * q, y + Math.sin(a) * q]); }
        const m = (a, b) => `${mkR((a[0] + b[0]) / 2)} ${mkR((a[1] + b[1]) / 2)}`; let d = `M${m(p[8], p[0])}`; for (let i = 0; i < 9; i++) d += `Q${mkR(p[i][0])} ${mkR(p[i][1])} ${m(p[i], p[(i + 1) % 9])}`; return d + 'Z'; };
      // a soft wash: three rounded layers, lighter towards the edge (no outline)
      const wash = (x, y, r0, col, op, seed) => [1, .78, .55].map((k, j) => `<path d="${blobD(x, y, r0 * k, seed + j * 5)}" fill="${col}" fill-opacity="${(op * .55).toFixed(2)}"/>`).join('');
      deco += scatter(14, 3500, g.W, g.H, (x, y, k, i) => wash(x, y, S(80 + k * 140), [A1, A2, '#fbbf24'][i % 3], (0.08 + k * .08).toFixed(2), 3550 + i * 11));
      moving(chatR, 'breathe', 11, (w, h) => wash(w * .3, h * .35, Math.min(w, h) * .28, A1, .18, 3700) + wash(w * .7, h * .7, Math.min(w, h) * .24, A2, .18, 3720));
      const ww = lab(30, 3, 90);
      badge = `<g transform="translate(${mkR(hx)} ${mkR(hy)}) scale(1 ${(S(36) / (ww / 2)).toFixed(3)})">${wash(0, 0, ww / 2.8, A1, .35, 3740)}</g>` + word(30, '#3b3b48', `font-family="'Segoe Print', 'Comic Sans MS', cursive" font-weight="700"`, 3);
      lines = both((r) => ring(r, 6, 6, `stroke="${A1}" stroke-opacity=".45" stroke-width="${S(8)}"`) + ring(r, 4, 4, `stroke="${A2}" stroke-opacity=".6" stroke-width="${S(3)}"`));
    } else if (st === 'origami') {
      shape = 'chamfer'; rad = 18;
      deco += pat('o', S(120), S(104), `<path d="M0 0L${S(60)} ${S(104)}L${S(120)} 0Z" fill="#000000" fill-opacity=".04"/><path d="M${S(60)} ${S(104)}L${S(120)} 0L${S(120)} ${S(104)}Z" fill="#ffffff" fill-opacity=".35"/>`) + full('o')
        + scatter(8, 3600, g.W, g.H, (x, y, k, i) => `<path d="M${mkR(x)} ${mkR(y)}l${S(60)} ${S(-30)}l${S(-20)} ${S(60)}Z" fill="${i % 2 ? A1 : A2}" fill-opacity=".7"/><path d="M${mkR(x)} ${mkR(y)}l${S(40)} ${S(30)}l${S(20)} ${S(-60)}Z" fill="${i % 2 ? A1 : A2}" fill-opacity=".45"/>`);
      const ow28 = lab(30, 4, 80);
      badge = rr(hx - ow28 / 2, hy - S(30), ow28, S(60), `fill="${A1}"`) + `<path d="M${mkR(hx + ow28 / 2 - S(24))} ${mkR(hy + S(30))}L${mkR(hx + ow28 / 2)} ${mkR(hy + S(6))}V${mkR(hy + S(30))}Z" fill="#000000" fill-opacity=".25"/><path d="M${mkR(hx - ow28 / 2)} ${mkR(hy - S(30))}H${mkR(hx - ow28 / 2 + S(24))}L${mkR(hx - ow28 / 2)} ${mkR(hy - S(6))}Z" fill="#ffffff" fill-opacity=".4"/>`
        + word(30, '#ffffff', 'font-weight="800"', 4);
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(4)}"`) + ring(r, 12, 12, `stroke="${A2}" stroke-width="${S(2)}"`));
    } else if (st === 'lowpoly') {
      rad = 12;
      const cs = S(130), rows = Math.ceil(g.H / cs) + 1, cols = Math.ceil(g.W / cs) + 1;
      const pt = (i, j) => [i * cs + (rnd(i * 31 + j + 3700) - .5) * cs * .5, j * cs + (rnd(j * 29 + i + 3800) - .5) * cs * .5];
      for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
        const a = pt(i, j), b = pt(i + 1, j), c = pt(i, j + 1), d = pt(i + 1, j + 1), t1 = rnd(i * 7 + j * 13 + 3900), t2 = rnd(i * 11 + j * 5 + 4000);
        deco += `<path d="M${mkR(a[0])} ${mkR(a[1])}L${mkR(b[0])} ${mkR(b[1])}L${mkR(c[0])} ${mkR(c[1])}Z" fill="${t1 > .5 ? A1 : A2}" fill-opacity="${(t1 * .32).toFixed(2)}"/><path d="M${mkR(b[0])} ${mkR(b[1])}L${mkR(d[0])} ${mkR(d[1])}L${mkR(c[0])} ${mkR(c[1])}Z" fill="${t2 > .5 ? A1 : A2}" fill-opacity="${(t2 * .32).toFixed(2)}"/>`;
      }
      const pw29 = lab(30, 4, 90);
      badge = `<path d="M${mkR(hx - pw29 / 2)} ${mkR(hy)}L${mkR(hx - pw29 / 2 + S(22))} ${mkR(hy - S(30))}H${mkR(hx + pw29 / 2 - S(10))}L${mkR(hx + pw29 / 2)} ${mkR(hy + S(8))}L${mkR(hx + pw29 / 2 - S(26))} ${mkR(hy + S(30))}H${mkR(hx - pw29 / 2 + S(8))}Z" fill="url(#${id}a)"/>` + word(30, '#ffffff', 'font-weight="800"', 4);
      lines = both((r) => ring(r, 4, 2, `stroke="#ffffff" stroke-opacity=".8" stroke-width="${S(3)}"`) + ring(r, 10, 6, `stroke="url(#${id}a)" stroke-width="${S(3)}"`));
    } else if (st === 'memphis') {
      rad = 24;
      deco += pat('m', S(240), S(200), `<path d="M${S(20)} ${S(40)}q${S(12)} ${S(-14)} ${S(24)} 0t${S(24)} 0t${S(24)} 0" fill="none" stroke="#111111" stroke-width="${S(4)}" stroke-linecap="round"/><path d="M${S(150)} ${S(30)}l${S(26)} ${S(44)}h${S(-52)}z" fill="${A1}"/>`
        + circ(S(60), S(140), S(14), `fill="${A2}"`) + rr(S(170), S(130), S(40), S(12), `fill="#facc15" transform="rotate(30 ${S(190)} ${S(136)})"`) + circ(S(120), S(100), S(5), `fill="#111111"`) + circ(S(210), S(180), S(5), `fill="#111111"`)) + full('m');
      const mw30 = lab(30, 3, 70);
      badge = rr(hx - mw30 / 2 + S(8), hy - S(22), mw30, S(56), `fill="#111111"`) + rr(hx - mw30 / 2, hy - S(30), mw30, S(56), `fill="${A2}" stroke="#111111" stroke-width="${S(3)}"`) + word(30, '#111111', 'font-weight="900"', 3, 0, S(-2));
      lines = both((r) => ring(r, 5, 5, `stroke="#111111" stroke-width="${S(4)}"`) + ring(r, 14, 14, `stroke="${A1}" stroke-width="${S(6)}" stroke-dasharray="${S(18)} ${S(10)}"`));
    } else if (st === 'bauhaus') {
      rad = 2;
      deco += pat('u', S(240), S(240), `<path d="M0 0H${S(120)}A${S(120)} ${S(120)} 0 0 1 0 ${S(120)}Z" fill="${A1}" fill-opacity=".14"/>` + circ(S(180), S(180), S(50), `fill="${A2}" fill-opacity=".14"`)
        + `<path d="M${S(120)} ${S(240)}L${S(180)} ${S(130)}L${S(240)} ${S(240)}Z" fill="#facc15" fill-opacity=".2"/>` + rr(S(20), S(160), S(70), S(14), `fill="#111111" fill-opacity=".14"`)) + full('u');
      const bw31 = lab(28, 4, 110);
      badge = rr(hx - bw31 / 2, hy - S(30), bw31, S(60), `fill="#111111"`) + circ(hx - bw31 / 2 + S(30), hy, S(16), `fill="${A1}"`)
        + `<path d="M${mkR(hx + bw31 / 2 - S(46))} ${mkR(hy + S(16))}L${mkR(hx + bw31 / 2 - S(30))} ${mkR(hy - S(16))}L${mkR(hx + bw31 / 2 - S(14))} ${mkR(hy + S(16))}Z" fill="#facc15"/>` + word(28, '#ffffff', `font-family="'Segoe UI', sans-serif" font-weight="700"`, 4);
      lines = both((r) => ring(r, 4, 0, `stroke="#111111" stroke-width="${S(6)}"`) + `<path d="M${mkR(r.x - S(10))} ${mkR(r.y + r.h + S(12))}H${mkR(r.x + r.w * .4)}" stroke="${A1}" stroke-width="${S(8)}"/><path d="M${mkR(r.x + r.w + S(12))} ${mkR(r.y - S(10))}V${mkR(r.y + r.h * .35)}" stroke="${A2}" stroke-width="${S(8)}"/>`);
    } else if (st === 'artdeco') {
      rad = 2;
      const fan = (cx, cy, R, col) => { let d = ''; for (let i = 0; i <= 8; i++) { const a = Math.PI + i / 8 * Math.PI; d += `M${mkR(cx)} ${mkR(cy)}L${mkR(cx + Math.cos(a) * R)} ${mkR(cy + Math.sin(a) * R)}`; }
        return `<path d="${d}M${mkR(cx - R)} ${mkR(cy)}A${mkR(R)} ${mkR(R)} 0 0 1 ${mkR(cx + R)} ${mkR(cy)}M${mkR(cx - R * .6)} ${mkR(cy)}A${mkR(R * .6)} ${mkR(R * .6)} 0 0 1 ${mkR(cx + R * .6)} ${mkR(cy)}" fill="none" stroke="${col}" stroke-width="${S(1.5)}"/>`; };
      deco += pat('f', S(120), S(60), `<g opacity=".22">${fan(S(60), S(60), S(56), A1)}</g>`) + full('f');
      lines = both((r) => { const a = mkGrow(r, S(10)), k = S(14); let x = ring(r, 4, 0, `stroke="${A1}" stroke-width="${S(3)}"`) + ring(r, 8, 0, `stroke="${A1}" stroke-width="${S(1)}"`);
        [[a.x, a.y, 1, 1], [a.x + a.w, a.y, -1, 1], [a.x, a.y + a.h, 1, -1], [a.x + a.w, a.y + a.h, -1, -1]].forEach(([cx, cy, dx, dy]) => { x += `<path d="M${mkR(cx)} ${mkR(cy + dy * k * 3)}V${mkR(cy + dy * k * 2)}H${mkR(cx + dx * k)}V${mkR(cy + dy * k)}H${mkR(cx + dx * k * 2)}V${mkR(cy)}H${mkR(cx + dx * k * 3)}" fill="none" stroke="${A1}" stroke-width="${S(3)}"/>`; });
        return x; });
      const dw32 = lab(26, 10, 90);
      badge = fan(hx, hy - S(28), S(24), A1) + rr(hx - dw32 / 2, hy - S(26), dw32, S(52), `fill="#000000" stroke="${A1}" stroke-width="${S(2)}"`) + rr(hx - dw32 / 2 + S(5), hy - S(21), dw32 - S(10), S(42), `fill="none" stroke="${A1}" stroke-width="${S(1)}"`)
        + word(26, A2, `font-family="Georgia, serif"`, 10);
    } else if (st === 'stained') {
      rad = 30;
      defs += `<linearGradient id="${id}lg" x1="0" y1="0" x2="1" y2="1"><stop offset=".2" stop-color="#ffffff" stop-opacity="0"/><stop offset=".5" stop-color="#ffffff" stop-opacity=".22"/><stop offset=".8" stop-color="#ffffff" stop-opacity="0"/></linearGradient>`;
      const cs = S(110), cols = Math.ceil(g.W / cs) + 1, rows = Math.ceil(g.H / cs) + 1, pal = [A1, A2, '#ef4444', '#22c55e', '#a855f7', '#facc15'];
      const q = (i, j) => [i * cs + (rnd(i * 17 + j * 3 + 4100) - .5) * cs * .6, j * cs + (rnd(j * 19 + i * 7 + 4200) - .5) * cs * .6];
      for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {   // coloured glass cells with dark lead lines
        const a = q(i, j), b = q(i + 1, j), c = q(i, j + 1), d = q(i + 1, j + 1);
        deco += `<path d="M${mkR(a[0])} ${mkR(a[1])}L${mkR(b[0])} ${mkR(b[1])}L${mkR(d[0])} ${mkR(d[1])}L${mkR(c[0])} ${mkR(c[1])}Z" fill="${pal[Math.floor(rnd(i * 13 + j * 7 + 4300) * pal.length)]}" fill-opacity=".38" stroke="#0a0a0a" stroke-width="${S(5)}" stroke-linejoin="round"/>`;
      }
      moving(chatR, 'breathe', 10, (w, h) => `<rect width="${mkR(w)}" height="${mkR(h)}" fill="url(#${id}lg)"/>`);
      const sw33 = lab(28, 4, 80);
      badge = rr(hx - sw33 / 2, hy - S(32), sw33, S(64), `rx="${S(32)}" fill="#0a0a0a"`) + rr(hx - sw33 / 2 + S(6), hy - S(26), sw33 - S(12), S(52), `rx="${S(26)}" fill="url(#${id}a)" fill-opacity=".85"`)
        + word(28, '#ffffff', `font-family="Georgia, serif" font-weight="700" stroke="#0a0a0a" stroke-width="${S(3)}" paint-order="stroke"`, 4);
      lines = both((r) => ring(r, 5, 5, `stroke="#0a0a0a" stroke-width="${S(10)}"`) + ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(2)}"`));
    } else if (st === 'honeycomb') {
      rad = 16;
      const hex = (cx, cy, R) => { let d = ''; for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; d += `${i ? 'L' : 'M'}${mkR(cx + Math.cos(a) * R)} ${mkR(cy + Math.sin(a) * R)}`; } return d + 'Z'; };
      const R35 = S(34), hw = R35 * Math.sqrt(3);
      deco += pat('h', hw, R35 * 3, `<path d="${hex(hw / 2, R35, R35 * .92)}${hex(0, R35 * 2.5, R35 * .92)}${hex(hw, R35 * 2.5, R35 * .92)}${hex(0, -R35 * .5, R35 * .92)}${hex(hw, -R35 * .5, R35 * .92)}" fill="${A1}" fill-opacity=".07" stroke="${A1}" stroke-opacity=".35" stroke-width="${S(2.5)}"/>`) + full('h');
      moving(chatR, 'breathe', 8, (w, h, r) => scatter(8, 4400, w, h, (x, y) => {   // a few cells glow, lined up with the comb
        const row = Math.round((y + r.y - R35) / (R35 * 1.5)), odd = ((row % 2) + 2) % 2, col = Math.round((x + r.x - (odd ? 0 : hw / 2)) / hw);
        return `<path d="${hex(col * hw + (odd ? 0 : hw / 2) - r.x, R35 + row * R35 * 1.5 - r.y, R35 * .92)}" fill="${A1}" fill-opacity=".35"/>`; }));
      const hw35 = lab(30, 4, 80);
      badge = `<path d="M${mkR(hx - hw35 / 2)} ${mkR(hy)}L${mkR(hx - hw35 / 2 + S(18))} ${mkR(hy - S(30))}H${mkR(hx + hw35 / 2 - S(18))}L${mkR(hx + hw35 / 2)} ${mkR(hy)}L${mkR(hx + hw35 / 2 - S(18))} ${mkR(hy + S(30))}H${mkR(hx - hw35 / 2 + S(18))}Z" fill="${A1}"/>`
        + rr(hx - S(30), hy + S(24), S(12), S(22), `rx="${S(6)}" fill="${A1}"`) + rr(hx + S(22), hy + S(24), S(10), S(14), `rx="${S(5)}" fill="${A1}"`) + word(30, B, 'font-weight="900"', 4);
      lines = both((r) => ring(r, 5, 3, `stroke="${A1}" stroke-width="${S(5)}"`) + ring(r, 13, 9, `stroke="${A2}" stroke-width="${S(2)}"`));
    } else if (st === 'digirain') {
      rad = 6;
      defs += glow(3);
      const rain = (w, h, seed, op) => { let x = ''; const cols = Math.max(4, Math.round(w / S(26)));
        for (let c = 0; c < cols; c++) { const cx = (c + .5) * w / cols, y0 = rnd(seed + c) * h, n = 4 + Math.floor(rnd(seed + c + 40) * 8);
          for (let k = 0; k < n; k++) x += rr(cx - S(5), (y0 + k * S(22)) % h, S(10), S(4 + rnd(seed + c * 9 + k) * 12), `fill="${k === n - 1 ? A2 : A1}" fill-opacity="${((k + 1) / n * op).toFixed(2)}"`); }
        return x; };
      deco += rain(g.W, g.H, 4500, .22);
      moving(chatR, 'down', 22, (w, h) => rain(w, h, 4600, .7)); moving(stripR, 'down', 18, (w, h) => rain(w, h, 4700, .6));
      const rw36 = lab(28, 4, 70);
      badge = `<path d="M${mkR(hx - rw36 / 2 + S(14))} ${mkR(hy - S(28))}H${mkR(hx - rw36 / 2)}V${mkR(hy + S(28))}H${mkR(hx - rw36 / 2 + S(14))}M${mkR(hx + rw36 / 2 - S(14))} ${mkR(hy - S(28))}H${mkR(hx + rw36 / 2)}V${mkR(hy + S(28))}H${mkR(hx + rw36 / 2 - S(14))}" fill="none" stroke="${A1}" stroke-width="${S(3)}"/>`
        + word(28, A2, `${mono} font-weight="700" filter="url(#${id}g)"`, 4);
      lines = both((r) => ring(r, 4, 2, `stroke="${A1}" stroke-width="${S(2)}" filter="url(#${id}g)"`) + ring(r, 9, 5, `stroke="${A1}" stroke-opacity=".3" stroke-width="${S(1)}"`));
    } else if (st === 'glitch') {
      rad = 4;
      deco += scatter(30, 4800, g.W, g.H, (x, y, k, i) => rr(x, y, S(40 + k * 200), S(4 + k * 14), `fill="${i % 3 === 0 ? A1 : i % 3 === 1 ? A2 : '#ffffff'}" fill-opacity="${(0.08 + k * .2).toFixed(2)}"`))
        + pat('s', S(4), S(4), `<rect width="${S(4)}" height="${S(1)}" fill="#ffffff" fill-opacity=".05"/>`) + full('s');
      moving(chatR, 'breathe', 6, (w, h) => scatter(6, 4900, w, h, (x, y, k, i) => rr(x - w * .2, y, w * (.2 + k * .4), S(6 + k * 10), `fill="${i % 2 ? A1 : A2}" fill-opacity=".35"`)));
      const gw37 = lab(32, 4, 60);
      badge = rr(hx - gw37 / 2, hy - S(30), gw37, S(60), `fill="#000000" fill-opacity=".6"`) + word(32, A1, 'font-weight="900" fill-opacity=".85"', 4, S(-3)) + word(32, A2, 'font-weight="900" fill-opacity=".85"', 4, S(3)) + word(32, '#ffffff', 'font-weight="900"', 4);
      lines = both((r) => `<g transform="translate(${S(-4)} 0)">${ring(r, 5, 3, `stroke="${A1}" stroke-width="${S(3)}" stroke-opacity=".9"`)}</g><g transform="translate(${S(4)} 0)">${ring(r, 5, 3, `stroke="${A2}" stroke-width="${S(3)}" stroke-opacity=".9"`)}</g>` + ring(r, 5, 3, `stroke="#ffffff" stroke-width="${S(2)}"`));
    } else if (st === 'hologram') {
      rad = 18;
      defs += glow(6) + `<linearGradient id="${id}h" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${A1}"/><stop offset=".5" stop-color="#ffffff"/><stop offset="1" stop-color="${A2}"/></linearGradient>`
        + `<linearGradient id="${id}h2" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${A1}"/><stop offset=".5" stop-color="${A2}"/><stop offset="1" stop-color="${A1}"/></linearGradient>`;
      deco += pat('n', S(60), S(60), `<path d="M${S(60)} 0H0V${S(60)}" fill="none" stroke="${A1}" stroke-opacity=".12" stroke-width="${S(1)}"/>`) + full('n');
      moving(chatR, 'up', 14, (w, h) => `<rect y="${mkR(h * .2)}" width="${mkR(w)}" height="${S(3)}" fill="${A1}" fill-opacity=".35"/><rect y="${mkR(h * .62)}" width="${mkR(w)}" height="${S(2)}" fill="${A2}" fill-opacity=".3"/>`, 0, 'x');
      const hw38 = lab(30, 6, 80);
      badge = rr(hx - hw38 / 2, hy - S(30), hw38, S(60), `rx="${S(8)}" fill="${A1}" fill-opacity=".08" stroke="url(#${id}h)" stroke-width="${S(2)}"`)
        + `<path d="M${mkR(hx - hw38 / 2 + S(10))} ${mkR(hy + S(38))}H${mkR(hx + hw38 / 2 - S(10))}" stroke="${A1}" stroke-opacity=".5" stroke-width="${S(2)}" stroke-dasharray="${S(2)} ${S(4)}"/>` + word(30, `url(#${id}h)`, `font-weight="700" filter="url(#${id}g)"`, 6);
      lines = both((r) => ring(r, 4, 4, `stroke="url(#${id}h)" stroke-width="${S(3)}" filter="url(#${id}g)"`) + ring(r, 12, 12, `stroke="${A1}" stroke-opacity=".3" stroke-width="${S(1)}" stroke-dasharray="${S(20)} ${S(6)}"`));
    } else if (st === 'amethyst') {
      shape = 'chamfer'; rad = 22;
      defs += glow(5);
      const gem = (x, y, sz, col) => `<path d="M${mkR(x)} ${mkR(y - sz)}L${mkR(x + sz * .45)} ${mkR(y - sz * .2)}L${mkR(x + sz * .3)} ${mkR(y + sz * .6)}L${mkR(x - sz * .3)} ${mkR(y + sz * .6)}L${mkR(x - sz * .45)} ${mkR(y - sz * .2)}Z" fill="${col}" fill-opacity=".55"/><path d="M${mkR(x)} ${mkR(y - sz)}L${mkR(x + sz * .1)} ${mkR(y + sz * .6)}L${mkR(x - sz * .45)} ${mkR(y - sz * .2)}Z" fill="#ffffff" fill-opacity=".25"/>`;
      if (stripR) [[stripR.x, stripR.y + stripR.h], [stripR.x + stripR.w, stripR.y + stripR.h]].forEach(([x, y], c) => { for (let k = 0; k < 6; k++) {   // crystal clusters at the ends of the strip under the game (clear of the label and the camera)
        const sz = S(40 + rnd(c * 9 + k + 4700) * 70), ox = x + (c ? -1 : 1) * S(20 + k * 22), ang = (k - 2.5) * 16 * (c ? -1 : 1);
        deco += `<g transform="rotate(${mkR(ang)} ${mkR(ox)} ${mkR(y)})">${gem(ox, y - sz * .4, sz, k % 2 ? A1 : A2)}</g>`; } });
      moving(chatR, 'breathe', 7, (w, h) => scatter(10, 5000, w, h, (x, y, k) => star(x, y, S(6 + k * 10), '#ffffff')));
      moving(chatR, 'breathe', 9, (w, h) => scatter(8, 5050, w, h, (x, y, k) => star(x, y, S(5 + k * 8), A2)), 4);
      const aw39 = lab(30, 5, 110);
      badge = `<path d="${mkChamfer({ x: hx - aw39 / 2, y: hy - S(30), w: aw39, h: S(60) }, S(16))}" fill="url(#${id}a)" fill-opacity=".9"/>` + gem(hx - aw39 / 2 + S(30), hy + S(6), S(20), '#ffffff') + gem(hx + aw39 / 2 - S(30), hy + S(6), S(20), '#ffffff')
        + word(30, '#ffffff', `font-weight="800" filter="url(#${id}g)"`, 5);
      lines = both((r) => ring(r, 5, 3, `stroke="url(#${id}a)" stroke-width="${S(5)}" filter="url(#${id}g)"`) + ring(r, 13, 9, `stroke="${A2}" stroke-opacity=".4" stroke-width="${S(2)}"`));
    } else if (st === 'cloudy') {
      rad = 34;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#93c5fd"/><stop offset="1" stop-color="${B}"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const puff = (x, y, sz, op) => `<g fill="#ffffff" opacity="${op}">` + circ(x - sz * .5, y, sz * .35) + circ(x, y - sz * .2, sz * .5) + circ(x + sz * .5, y, sz * .38) + rr(x - sz * .85, y, sz * 1.7, sz * .35, `rx="${mkR(sz * .17)}"`) + `</g>`;
      deco += scatter(12, 5100, g.W, g.H, (x, y, k) => puff(x, y, S(60 + k * 80), (0.45 + k * .4).toFixed(2)));
      const drift = (w, h) => scatter(4, 5150, w, h, (x, y, k) => puff(x, y, S(50 + k * 50), .8));
      moving(chatR, 'right', 70, drift); moving(stripR, 'right', 90, drift);
      const cw40 = lab(30, 3, 80);
      badge = `<g fill="#ffffff">` + pill(hx, hy + S(4), cw40, S(52)) + circ(hx - cw40 * .22, hy - S(16), S(22)) + circ(hx + cw40 * .12, hy - S(20), S(26)) + `</g>` + word(30, A1, 'font-weight="800"', 3, 0, S(4));
      lines = both((r) => ring(r, 6, 6, `stroke="#ffffff" stroke-width="${S(10)}"`) + ring(r, 15, 15, `stroke="${A1}" stroke-opacity=".5" stroke-width="${S(3)}" stroke-dasharray="${S(1)} ${S(12)}" stroke-linecap="round"`));
    } else if (st === 'nightcity') {
      rad = 12;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${B}"/><stop offset="1" stop-color="#2e1a47"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const sky = (base, hmax, seed, col) => { let x = 0, i = 0, d = ''; const out = []; while (x < g.W) { const bw = S(40 + rnd(seed + i) * 70), bh = hmax * (.35 + rnd(seed + i + 70) * .65); d += rr(x, base - bh, bw, bh, `fill="${col}"`); out.push([x, base - bh, bw, bh]); x += bw + S(4); i++; } return [d, out]; };
      const [back] = sky(g.H, S(260), 5200, '#0a0618'), [front, blocks] = sky(g.H, S(160), 5300, '#150c2b');
      deco += scatter(50, 5250, g.W, g.H * .6, (x, y, k) => circ(x, y, S(.8 + k * 1.2), `fill="#ffffff" fill-opacity="${(0.2 + k * .5).toFixed(2)}"`)) + back + front;
      moving(stripR, 'breathe', 9, (w, h, r) => { let wn = '';   // lit windows on the front buildings
        blocks.forEach(([bx, by, bw, bh], i) => { for (let yy = by + S(12); yy < by + bh - S(10); yy += S(18)) for (let xx = bx + S(8); xx < bx + bw - S(10); xx += S(14))
          if (rnd(i * 97 + Math.round(yy / S(18)) * 13 + Math.round(xx / S(14)) + 5400) > .55 && xx > r.x && xx < r.x + r.w && yy > r.y && yy < r.y + r.h) wn += rr(xx - r.x, yy - r.y, S(6), S(8), `fill="${A1}" fill-opacity=".85"`); });
        return wn; });
      const nw41 = lab(30, 4, 70);
      badge = rr(hx - nw41 / 2 + S(16), hy + S(26), S(6), S(22), `fill="#1f1633"`) + rr(hx + nw41 / 2 - S(22), hy + S(26), S(6), S(22), `fill="#1f1633"`)
        + rr(hx - nw41 / 2, hy - S(30), nw41, S(58), `rx="${S(4)}" fill="#0b0618" stroke="${A2}" stroke-width="${S(3)}"`) + word(30, A1, 'font-weight="800"', 4, 0, S(-1));
      for (let k = 0; k < 7; k++) badge += circ(hx - nw41 / 2 + S(14) + k * (nw41 - S(28)) / 6, hy - S(30), S(3), `fill="${A1}"`);
      lines = both((r) => ring(r, 4, 2, `stroke="${A2}" stroke-width="${S(3)}"`) + ring(r, 10, 6, `stroke="${A1}" stroke-opacity=".35" stroke-width="${S(2)}"`));
    } else if (st === 'moonlight') {
      rad = 26;
      defs += glow(10) + `<radialGradient id="${id}b" cx=".7" cy=".2" r="1"><stop offset="0" stop-color="#1e3a5f"/><stop offset="1" stop-color="${B}"/></radialGradient>`;
      fill = `url(#${id}b)`;
      deco += scatter(80, 5500, g.W, g.H, (x, y, k) => circ(x, y, S(.7 + k * 1.3), `fill="#ffffff" fill-opacity="${(0.15 + k * .45).toFixed(2)}"`))
        + scatter(6, 5600, g.W, g.H, (x, y, k) => `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(S(160 + k * 160))}" ry="${mkR(S(18 + k * 14))}" fill="#ffffff" fill-opacity=".05"/>`);
      const mb = g.strip && g.strip.h > S(90) ? { x: g.strip.x + g.strip.w * .82, y: g.strip.y + g.strip.h * .5, r: g.strip.h * .32 } : { x: P.x + P.w * .7, y: P.y + P.h * .3, r: S(50) };
      deco += circ(mb.x, mb.y, mb.r, `fill="${A1}" filter="url(#${id}g)"`) + circ(mb.x + mb.r * .4, mb.y - mb.r * .25, mb.r * .85, `fill="${B}"`);   // crescent moon
      const twinkle = (seed) => (w, h) => scatter(12, seed, w, h, (x, y, k) => star(x, y, S(4 + k * 7), '#ffffff'));
      moving(chatR, 'breathe', 6, twinkle(5700)); moving(chatR, 'breathe', 8, twinkle(5750), 4); moving(stripR, 'breathe', 7, twinkle(5800), 2);
      const mw42 = lab(28, 4, 90);
      badge = circ(hx - mw42 / 2 + S(26), hy, S(15), `fill="${A1}"`) + circ(hx - mw42 / 2 + S(33), hy - S(5), S(13), `fill="${B}"`) + word(28, A1, `font-family="Georgia, serif" font-style="italic"`, 4, S(14));
      lines = both((r) => ring(r, 5, 5, `stroke="${A2}" stroke-opacity=".7" stroke-width="${S(2)}"`) + ring(r, 12, 12, `stroke="${A1}" stroke-opacity=".35" stroke-width="${S(1)}"`));
    } else if (st === 'rainy') {
      rad = 16;
      deco += scatter(40, 5900, g.W, g.H, (x, y, k) => circ(x, y, S(2 + k * 5), `fill="#ffffff" fill-opacity=".1" stroke="#ffffff" stroke-opacity=".25" stroke-width="${S(1)}"`));   // drops on the glass
      const streaks = (w, h) => scatter(30, 5950, w, h, (x, y, k) => `<path d="M${mkR(x)} ${mkR(y)}l${S(-8)} ${S(40 + k * 60)}" stroke="${A1}" stroke-opacity="${(0.25 + k * .35).toFixed(2)}" stroke-width="${S(1.5)}" stroke-linecap="round"/>`);
      moving(chatR, 'down', 14, streaks); moving(stripR, 'down', 12, streaks);
      const um = (x, y, sz) => `<path d="M${mkR(x - sz)} ${mkR(y)}A${mkR(sz)} ${mkR(sz)} 0 0 1 ${mkR(x + sz)} ${mkR(y)}Z" fill="${A1}"/><path d="M${mkR(x)} ${mkR(y)}v${mkR(sz * .9)}a${mkR(sz * .2)} ${mkR(sz * .2)} 0 0 1 ${mkR(-sz * .4)} 0" fill="none" stroke="${A1}" stroke-width="${S(2.5)}" stroke-linecap="round"/>`;
      const rw43 = lab(28, 4, 96);
      badge = rr(hx - rw43 / 2, hy - S(30), rw43, S(60), `rx="${S(12)}" fill="#0f172a" fill-opacity=".6" stroke="${A2}" stroke-opacity=".6" stroke-width="${S(2)}"`) + um(hx - rw43 / 2 + S(32), hy - S(4), S(16)) + word(28, '#e2e8f0', 'font-weight="600"', 4, S(16));
      lines = both((r) => ring(r, 5, 5, `stroke="${A2}" stroke-opacity=".7" stroke-width="${S(3)}"`) + ring(r, 13, 13, `stroke="#000000" stroke-opacity=".3" stroke-width="${S(5)}"`));
    } else if (st === 'autumn') {
      rad = 24;
      const mleaf = (x, y, sz, ang, col, op) => { const f = (dx, dy) => `${mkR(x + dx * sz)} ${mkR(y + dy * sz)}`;
        return `<g transform="rotate(${mkR(ang)} ${mkR(x)} ${mkR(y)})"><path d="M${f(0, -1)}L${f(.25, -.45)}L${f(.8, -.6)}L${f(.55, -.1)}L${f(.9, .15)}L${f(.3, .2)}L${f(.1, .6)}L${f(0, .35)}L${f(-.1, .6)}L${f(-.3, .2)}L${f(-.9, .15)}L${f(-.55, -.1)}L${f(-.8, -.6)}L${f(-.25, -.45)}Z" fill="${col}" fill-opacity="${op}"/><path d="M${f(0, .35)}L${f(0, .95)}" stroke="${col}" stroke-opacity="${op}" stroke-width="${S(2)}"/></g>`; };
      const LC = [A1, A2, '#b91c1c'];
      deco += scatter(16, 6000, g.W, g.H, (x, y, k, i) => mleaf(x, y, S(20 + k * 30), k * 360, LC[i % 3], .3));
      moving(chatR, 'down', 40, (w, h) => scatter(7, 6050, w, h, (x, y, k, i) => mleaf(x, y, S(14 + k * 16), k * 360, LC[i % 3], .75)));
      moving(stripR, 'right', 50, (w, h) => scatter(6, 6100, w, h, (x, y, k, i) => mleaf(x, y, S(14 + k * 14), k * 360, LC[i % 3], .7)));
      const aw44 = lab(30, 3, 96);
      badge = rr(hx - aw44 / 2, hy - S(30), aw44, S(60), `rx="${S(10)}" fill="#7c2d12"`) + mleaf(hx - aw44 / 2 + S(28), hy, S(16), -20, A2, 1) + word(30, '#fff7ed', 'font-weight="800"', 3, S(14));
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(5)}"`) + ring(r, 13, 13, `stroke="#7c2d12" stroke-opacity=".5" stroke-width="${S(2)}" stroke-dasharray="${S(12)} ${S(6)}"`));
    } else if (st === 'knit') {
      rad = 22;
      deco += pat('k', S(24), S(20), `<path d="M${S(2)} ${S(2)}Q${S(4)} ${S(14)} ${S(12)} ${S(18)}Q${S(20)} ${S(14)} ${S(22)} ${S(2)}" fill="none" stroke="#000000" stroke-opacity=".22" stroke-width="${S(3)}"/><path d="M${S(4)} ${S(3)}Q${S(6)} ${S(12)} ${S(12)} ${S(15)}Q${S(18)} ${S(12)} ${S(20)} ${S(3)}" fill="none" stroke="#ffffff" stroke-opacity=".12" stroke-width="${S(2)}"/>`) + full('k')
        + rr(0, S(4), g.W, S(16), `fill="${A2}" fill-opacity=".55"`) + rr(0, g.H - S(40), g.W, S(36), `fill="${A2}" fill-opacity=".55"`);
      for (let x = S(20); x < g.W; x += S(44)) deco += circ(x, g.H - S(22), S(5), `fill="${A1}"`);
      const kw45 = lab(30, 3, 70);
      badge = rr(hx - kw45 / 2, hy - S(30), kw45, S(60), `rx="${S(16)}" fill="${A1}"`) + rr(hx - kw45 / 2 + S(5), hy - S(25), kw45 - S(10), S(50), `rx="${S(12)}" fill="none" stroke="${B}" stroke-width="${S(2)}" stroke-dasharray="${S(5)} ${S(5)}"`) + word(30, B, 'font-weight="800"', 3);
      lines = both((r) => ring(r, 6, 6, `stroke="${A1}" stroke-width="${S(9)}" stroke-dasharray="${S(4)} ${S(3)}"`) + ring(r, 15, 15, `stroke="${A2}" stroke-width="${S(3)}"`));
    } else if (st === 'gingham') {
      rad = 20;
      deco += pat('q', S(40), S(40), rr(0, 0, S(20), S(40), `fill="${A1}" fill-opacity=".28"`) + rr(0, 0, S(40), S(20), `fill="${A1}" fill-opacity=".28"`)) + full('q');
      const cherry = (x, y, sz) => circ(x - sz * .5, y, sz * .5, `fill="${A1}"`) + circ(x + sz * .5, y + sz * .1, sz * .5, `fill="${A1}"`)
        + `<path d="M${mkR(x - sz * .5)} ${mkR(y - sz * .4)}Q${mkR(x)} ${mkR(y - sz * 1.6)} ${mkR(x + sz * .6)} ${mkR(y - sz * 1.4)}M${mkR(x + sz * .5)} ${mkR(y - sz * .3)}Q${mkR(x + sz * .5)} ${mkR(y - sz)} ${mkR(x + sz * .6)} ${mkR(y - sz * 1.4)}" fill="none" stroke="#15803d" stroke-width="${S(2)}"/>`;
      deco += scatter(10, 6200, g.W, g.H, (x, y, k) => cherry(x, y, S(14 + k * 10)));
      const gw46 = lab(30, 3, 80);
      badge = pill(hx, hy, gw46, S(60), `fill="#ffffff" stroke="${A1}" stroke-width="${S(3)}"`) + cherry(hx - gw46 / 2 + S(26), hy + S(6), S(10)) + word(30, A1, 'font-weight="800"', 3, S(12));
      lines = both((r) => ring(r, 8, 8, `stroke="#ffffff" stroke-width="${S(12)}" stroke-dasharray="0 ${S(16)}" stroke-linecap="round"`) + ring(r, 4, 4, `stroke="#ffffff" stroke-width="${S(6)}"`) + ring(r, 15, 15, `stroke="${A1}" stroke-width="${S(2)}"`));
    } else if (st === 'seventies') {
      rad = 40;
      const arcs = (cx, cy, R) => [A1, '#f59e0b', A2, '#a16207'].map((c, i) => `<path d="M${mkR(cx - R + i * S(28))} ${mkR(cy)}A${mkR(R - i * S(28))} ${mkR(R - i * S(28))} 0 0 1 ${mkR(cx + R - i * S(28))} ${mkR(cy)}" fill="none" stroke="${c}" stroke-width="${S(26)}"/>`).join('');
      const daisy = (x, y, sz) => { let d = ''; for (let i = 0; i < 8; i++) { const a = i / 8 * Math.PI * 2, px = x + Math.cos(a) * sz * .6, py = y + Math.sin(a) * sz * .6; d += `<ellipse cx="${mkR(px)}" cy="${mkR(py)}" rx="${mkR(sz * .4)}" ry="${mkR(sz * .2)}" transform="rotate(${mkR(a * 180 / Math.PI)} ${mkR(px)} ${mkR(py)})" fill="#fff7ed"/>`; } return d + circ(x, y, sz * .3, `fill="${A2}"`); };
      deco += arcs(g.W * .12, g.H + S(20), S(300)) + (chatR && chatR.w > S(260) ? arcs(chatR.x + chatR.w / 2, chatR.y + chatR.h, Math.min(chatR.w / 2 - S(10), S(200))) : '') + scatter(8, 6300, g.W, g.H, (x, y, k) => daisy(x, y, S(20 + k * 24)));
      const sw47 = lab(32, 2, 70);
      badge = pill(hx, hy, sw47, S(62), `fill="#2a170d" stroke="${A1}" stroke-width="${S(4)}"`) + pill(hx, hy, sw47 - S(14), S(48), `fill="none" stroke="${A2}" stroke-width="${S(2)}"`) + word(32, A2, `font-family="Georgia, serif" font-weight="700" font-style="italic"`, 2);
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(8)}"`) + ring(r, 14, 14, `stroke="#f59e0b" stroke-width="${S(6)}"`) + ring(r, 22, 22, `stroke="${A2}" stroke-width="${S(4)}"`));
    } else if (st === 'millennium') {
      rad = 30;
      defs += `<linearGradient id="${id}h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="${A1}"/><stop offset=".55" stop-color="#6b7280"/><stop offset="1" stop-color="#f8fafc"/></linearGradient>`;
      deco += scatter(10, 6400, g.W, g.H, (x, y, k) => `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${S(40 + k * 80)}" ry="${S(24 + k * 50)}" fill="url(#${id}h)" fill-opacity=".35"/>`) + scatter(24, 6450, g.W, g.H, (x, y, k) => star(x, y, S(6 + k * 14), A2));
      const sparkle = (seed, col) => (w, h) => scatter(8, seed, w, h, (x, y, k) => star(x, y, S(8 + k * 14), col));
      moving(chatR, 'breathe', 6, sparkle(6500, '#ffffff')); moving(chatR, 'breathe', 8, sparkle(6550, A2), 3);
      const yw = lab(30, 4, 80);
      badge = pill(hx, hy, yw, S(60), `fill="url(#${id}h)" stroke="#ffffff" stroke-width="${S(3)}"`) + word(30, '#ffffff', `font-weight="900" font-style="italic" stroke="${A2}" stroke-width="${S(3)}" paint-order="stroke"`, 4);
      lines = both((r) => ring(r, 5, 5, `stroke="url(#${id}h)" stroke-width="${S(8)}"`) + ring(r, 14, 14, `stroke="${A2}" stroke-width="${S(2)}"`));
    } else if (st === 'retroos') {
      rad = 2;
      deco += pat('d', S(4), S(4), rr(0, 0, S(2), S(2), `fill="#000000" fill-opacity=".05"`)) + full('d');
      // sunken 3D bevels round each hole, like an old desktop window
      lines = both((r) => { const a = mkGrow(r, S(4)), b2 = mkGrow(r, S(9)), L = (q, c1, c2) => `<path d="M${mkR(q.x)} ${mkR(q.y + q.h)}V${mkR(q.y)}H${mkR(q.x + q.w)}" fill="none" stroke="${c1}" stroke-width="${S(4)}"/><path d="M${mkR(q.x + q.w)} ${mkR(q.y)}V${mkR(q.y + q.h)}H${mkR(q.x)}" fill="none" stroke="${c2}" stroke-width="${S(4)}"/>`;
        return L(a, '#808080', '#ffffff') + L(b2, '#ffffff', '#404040'); });
      // the label is the panel's title bar: words on the left, three window buttons on the right
      roomFor(S(28 + 28 + 116));
      const bx0 = P.x + S(14), bw49 = P.w - S(28);
      badge = rr(bx0, hy - S(22), bw49, S(44), `fill="url(#${id}a)"`);
      [0, 1, 2].forEach(i => { const x = bx0 + bw49 - S(36) - i * S(34); badge += rr(x, hy - S(14), S(28), S(28), `fill="#c0c0c0" stroke="#404040" stroke-width="${S(1.5)}"`)
        + `<path d="${['M' + mkR(x + S(8)) + ' ' + mkR(hy - S(6)) + 'L' + mkR(x + S(20)) + ' ' + mkR(hy + S(6)) + 'M' + mkR(x + S(20)) + ' ' + mkR(hy - S(6)) + 'L' + mkR(x + S(8)) + ' ' + mkR(hy + S(6)), 'M' + mkR(x + S(8)) + ' ' + mkR(hy - S(6)) + 'h' + S(12) + 'v' + S(12) + 'h' + S(-12) + 'Z', 'M' + mkR(x + S(8)) + ' ' + mkR(hy + S(6)) + 'h' + S(12)][i]}" fill="none" stroke="#000000" stroke-width="${S(2)}"/>`; });
      badge += text(bx0 + S(14), hy, T, 24, '#ffffff', `dominant-baseline="central" font-family="'Segoe UI', Tahoma, sans-serif" font-weight="700" letter-spacing="${S(1)}"`);
    } else if (st === 'manga') {
      rad = 4;
      deco += pat('t', S(10), S(10), circ(S(5), S(5), S(1.6), `fill="#000000" fill-opacity=".2"`)) + full('t');
      let sp = '';   // speed lines bursting out from the label
      for (let i = 0; i < 90; i++) { const a = rnd(i + 6600) * Math.PI * 2, r0 = S(160 + rnd(i + 6700) * 220), r1 = S(2400), wd = S(3 + rnd(i + 6800) * 6), n = [-Math.sin(a), Math.cos(a)];
        sp += `M${mkR(hx + Math.cos(a) * r0)} ${mkR(hy + Math.sin(a) * r0)}L${mkR(hx + Math.cos(a) * r1 + n[0] * wd)} ${mkR(hy + Math.sin(a) * r1 + n[1] * wd)}L${mkR(hx + Math.cos(a) * r1 - n[0] * wd)} ${mkR(hy + Math.sin(a) * r1 - n[1] * wd)}Z`; }
      deco += `<path d="${sp}" fill="#000000" fill-opacity=".55"/>`;
      lines = both((r) => ring(r, 5, 0, `stroke="#000000" stroke-width="${S(7)}"`) + ring(r, 14, 0, `stroke="#000000" stroke-width="${S(2)}"`));
      const mw50 = lab(32, 2, 80);
      badge = `<path d="M${mkR(hx - S(10))} ${mkR(hy + S(26))}l${S(-24)} ${S(26)}l${S(40)} ${S(-30)}Z" fill="#ffffff" stroke="#000000" stroke-width="${S(3)}" stroke-linejoin="round"/>`
        + `<ellipse cx="${mkR(hx)}" cy="${mkR(hy)}" rx="${mkR(mw50 / 2)}" ry="${S(36)}" fill="#ffffff" stroke="#000000" stroke-width="${S(4)}"/>` + word(32, '#000000', 'font-weight="900"', 2);
    } else if (st === 'studio') {
      rad = 18;
      defs += glow(5);
      deco += pat('f', S(60), S(60), `<path d="M0 0L${S(30)} ${S(30)}L0 ${S(60)}ZM${S(60)} 0L${S(30)} ${S(30)}L${S(60)} ${S(60)}Z" fill="#000000" fill-opacity=".25"/><path d="M0 0L${S(30)} ${S(30)}L${S(60)} 0Z" fill="#ffffff" fill-opacity=".04"/>`) + full('f');   // sound foam
      if (g.strip && g.strip.h > S(70)) {   // piano keys in the strip under the game
        const T2 = g.strip, kh = Math.min(T2.h - S(30), S(110)), ky = T2.y + T2.h - kh - S(10), n = Math.floor((T2.w - S(40)) / S(34)); let kx = '';
        for (let i = 0; i < n; i++) kx += rr(T2.x + S(20) + i * S(34), ky, S(32), kh, `rx="${S(3)}" fill="#f8fafc"`);
        for (let i = 0; i < n - 1; i++) if ([0, 1, 3, 4, 5].includes(i % 7)) kx += rr(T2.x + S(20) + i * S(34) + S(22), ky, S(22), kh * .6, `rx="${S(2)}" fill="#0f172a"`);
        deco += kx;
      }
      moving(chatR, 'breathe', 5, (w, h) => { let x = ''; const n = Math.max(6, Math.round(w / S(26))); for (let i = 0; i < n; i++) { const bh = h * (.15 + rnd(i + 6900) * .35); x += rr(i * w / n + S(4), h - bh, w / n - S(8), bh, `rx="${S(3)}" fill="url(#${id}a)" fill-opacity=".35"`); } return x; });
      const ow53 = lab(30, 6, 100);
      badge = rr(hx - ow53 / 2, hy - S(30), ow53, S(60), `rx="${S(8)}" fill="#0b0f19" stroke="${A1}" stroke-width="${S(3)}"`) + circ(hx - ow53 / 2 + S(30), hy, S(10), `fill="#ef4444" filter="url(#${id}g)"`) + word(30, A1, `font-weight="800" filter="url(#${id}g)"`, 6, S(14));
      lines = both((r) => ring(r, 4, 4, `stroke="url(#${id}a)" stroke-width="${S(4)}"`) + ring(r, 11, 11, `stroke="#000000" stroke-width="${S(4)}"`));
    } else if (st === 'ninja') {
      rad = 4;
      const sun = g.strip && g.strip.h > S(90) ? { x: g.strip.x + g.strip.w * .8, y: g.strip.y + g.strip.h * .62, r: g.strip.h * .55 } : { x: P.x + P.w / 2, y: P.y + P.h * .45, r: P.w * .3 };
      deco += circ(sun.x, sun.y, sun.r, `fill="${A1}" fill-opacity=".85"`)
        + scatter(12, 7000, g.W, g.H, (x, y, k) => star(x, y, S(10 + k * 12), '#57534e') + circ(x, y, S(3 + k * 3), `fill="${B}"`));   // throwing stars
      const ex = g.left ? S(40) : g.W - S(40);   // bamboo stalk on the outer edge
      deco += rr(ex - S(9), 0, S(18), g.H, `fill="#14532d" fill-opacity=".6"`);
      for (let y = S(90); y < g.H; y += S(120)) deco += rr(ex - S(11), y, S(22), S(5), `fill="#052e16" fill-opacity=".7"`);
      moving(chatR, 'left', 60, (w, h) => [.3, .7].map(t => `<path d="M0 ${mkR(h * t)}Q${mkR(w * .25)} ${mkR(h * t - S(30))} ${mkR(w * .5)} ${mkR(h * t)}T${mkR(w)} ${mkR(h * t)}" fill="none" stroke="#ffffff" stroke-opacity=".08" stroke-width="${S(40)}" stroke-linecap="round"/>`).join(''), 0, 'x');
      const nw54 = lab(32, 6, 70);
      badge = rr(hx - nw54 / 2, hy - S(30), nw54, S(60), `fill="#000000" stroke="#292524" stroke-width="${S(2)}"`) + `<path d="M${mkR(hx - nw54 / 2 + S(10))} ${mkR(hy + S(22))}L${mkR(hx + nw54 / 2 - S(10))} ${mkR(hy - S(22))}" stroke="${A1}" stroke-width="${S(5)}" stroke-linecap="round" stroke-opacity=".9"/>`
        + word(32, A2, `font-family="'Yu Mincho', 'MS Mincho', serif" font-weight="700"`, 6);
      lines = both((r) => ring(r, 4, 0, `stroke="${A1}" stroke-width="${S(3)}"`) + ring(r, 10, 0, `stroke="#292524" stroke-width="${S(6)}"`));
    } else if (st === 'arcane') {
      rad = 26;
      defs += glow(6);
      const magic = (cx, cy, R, col) => { let x = circ(cx, cy, R, `fill="none" stroke="${col}" stroke-width="${S(2)}"`) + circ(cx, cy, R * .86, `fill="none" stroke="${col}" stroke-width="${S(1)}"`) + circ(cx, cy, R * .5, `fill="none" stroke="${col}" stroke-width="${S(1.5)}"`), d = '';
        for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 - Math.PI / 2, b = (i + 2) / 6 * Math.PI * 2 - Math.PI / 2; d += `M${mkR(cx + Math.cos(a) * R * .86)} ${mkR(cy + Math.sin(a) * R * .86)}L${mkR(cx + Math.cos(b) * R * .86)} ${mkR(cy + Math.sin(b) * R * .86)}`; }
        for (let i = 0; i < 24; i++) { const a = i / 24 * Math.PI * 2; d += `M${mkR(cx + Math.cos(a) * R * .89)} ${mkR(cy + Math.sin(a) * R * .89)}L${mkR(cx + Math.cos(a) * R * .97)} ${mkR(cy + Math.sin(a) * R * .97)}`; }
        return x + `<path d="${d}" stroke="${col}" stroke-width="${S(1.5)}" fill="none"/>`; };
      deco += scatter(40, 7100, g.W, g.H, (x, y, k) => circ(x, y, S(1 + k * 2), `fill="${A2}" fill-opacity="${(0.15 + k * .4).toFixed(2)}"`)) + `<g opacity=".14">${magic(G.x + G.w, G.y + G.h, S(240), A1)}${magic(0, g.H, S(200), A2)}</g>`;
      moving(chatR, 'spin', 80, (w, h) => `<g opacity=".4">${magic(w / 2, h / 2, Math.min(w, h) * .4, A1)}</g>`);
      moving(stripR, 'spinr', 60, (w, h) => `<g opacity=".35">${magic(w / 2, h / 2, Math.min(w, h) * .42, A2)}</g>`);
      const aw55 = lab(30, 5, 110);
      badge = pill(hx, hy, aw55, S(60), `fill="#000000" fill-opacity=".45" stroke="${A1}" stroke-width="${S(2)}"`) + magic(hx - aw55 / 2 + S(30), hy, S(18), A2) + magic(hx + aw55 / 2 - S(30), hy, S(18), A2)
        + word(30, A2, `font-family="Georgia, serif" font-weight="700" filter="url(#${id}g)"`, 5);
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(3)}" filter="url(#${id}g)"`) + ring(r, 13, 13, `stroke="${A2}" stroke-opacity=".5" stroke-width="${S(1.5)}" stroke-dasharray="${S(3)} ${S(9)}"`));
    } else if (st === 'biolab') {
      rad = 30;
      const cell = (x, y, r0, col, op, seed) => { let d = ''; for (let i = 0; i <= 12; i++) { const a = i / 12 * Math.PI * 2, q = r0 * (.85 + rnd(seed + i) * .3); d += `${i ? 'L' : 'M'}${mkR(x + Math.cos(a) * q)} ${mkR(y + Math.sin(a) * q)}`; }
        return `<path d="${d}Z" fill="${col}" fill-opacity="${(op * .4).toFixed(2)}" stroke="${col}" stroke-opacity="${op}" stroke-width="${S(2)}" stroke-linejoin="round"/>` + circ(x + r0 * .2, y - r0 * .1, r0 * .28, `fill="${col}" fill-opacity="${op}"`); };
      deco += scatter(30, 7200, g.W, g.H, (x, y, k, i) => cell(x, y, S(14 + k * 40), i % 2 ? A1 : A2, .3, 7250 + i * 13));
      moving(chatR, 'up', 45, (w, h) => scatter(12, 7300, w, h, (x, y, k, i) => circ(x, y, S(4 + k * 10), `fill="none" stroke="${i % 2 ? A1 : A2}" stroke-opacity=".5" stroke-width="${S(2)}"`)));
      moving(stripR, 'breathe', 9, (w, h) => scatter(6, 7350, w, h, (x, y, k, i) => cell(x, y, S(16 + k * 20), A1, .7, 7400 + i * 13)));
      const bw56 = lab(30, 3, 100);
      badge = rr(hx - bw56 / 2, hy - S(30), bw56, S(60), `rx="${S(30)}" fill="#03140c" stroke="${A1}" stroke-width="${S(3)}"`)
        + `<path d="M${mkR(hx - bw56 / 2 + S(24))} ${mkR(hy - S(18))}v${S(26)}a${S(8)} ${S(8)} 0 0 0 ${S(16)} 0v${S(-26)}" fill="none" stroke="${A2}" stroke-width="${S(3)}"/>` + rr(hx - bw56 / 2 + S(26), hy, S(12), S(10), `fill="${A1}"`)
        + word(30, A1, `${mono} font-weight="700"`, 3, S(16));
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(4)}"`) + ring(r, 13, 13, `stroke="${A2}" stroke-opacity=".4" stroke-width="${S(6)}" stroke-dasharray="${S(1)} ${S(14)}" stroke-linecap="round"`));
    } else if (st === 'papercut') {
      rad = 30;
      defs += `<filter id="${id}p" x="-5%" y="-10%" width="110%" height="130%"><feDropShadow dx="0" dy="${S(4)}" stdDeviation="${S(5)}" flood-opacity=".22"/></filter>`;
      for (let k = 0; k < 5; k++) {   // layered wavy paper sheets, each casting a soft shadow on the one behind
        const y0 = g.H * (.12 + k * .2), amp = S(30 + k * 8); let d = `M0 ${mkR(y0)}`;
        for (let x = 0; x <= g.W; x += S(240)) d += `Q${mkR(x + S(60))} ${mkR(y0 - amp)} ${mkR(x + S(120))} ${mkR(y0)}T${mkR(x + S(240))} ${mkR(y0)}`;
        d += `V${g.H}H0Z`;
        deco += `<path d="${d}" fill="${B}" filter="url(#${id}p)"/><path d="${d}" fill="${k % 2 ? A1 : A2}" fill-opacity="${(.1 + k * .09).toFixed(2)}"/>`;
      }
      const pw57 = lab(30, 3, 70);
      badge = rr(hx - pw57 / 2, hy - S(30), pw57, S(60), `rx="${S(30)}" fill="#ffffff" filter="url(#${id}p)"`) + rr(hx - pw57 / 2 + S(8), hy - S(22), pw57 - S(16), S(44), `rx="${S(22)}" fill="${A1}"`) + word(30, '#ffffff', 'font-weight="800"', 3);
      lines = both((r) => ring(r, 6, 6, `stroke="#ffffff" stroke-width="${S(10)}" filter="url(#${id}p)"`) + ring(r, 4, 4, `stroke="${A2}" stroke-width="${S(2)}"`));
    } else if (st === 'scrapbook') {
      rad = 6;
      deco += pat('g', S(30), S(30), `<path d="M${S(30)} 0H0V${S(30)}" fill="none" stroke="${A2}" stroke-opacity=".18" stroke-width="${S(1)}"/>`) + full('g');
      const heart = (x, y, sz, col) => `<path d="M${mkR(x)} ${mkR(y + sz * .3)}C${mkR(x - sz)} ${mkR(y - sz * .4)} ${mkR(x - sz * .3)} ${mkR(y - sz)} ${mkR(x)} ${mkR(y - sz * .35)}C${mkR(x + sz * .3)} ${mkR(y - sz)} ${mkR(x + sz)} ${mkR(y - sz * .4)} ${mkR(x)} ${mkR(y + sz * .3)}Z" fill="${col}"/>`;
      deco += scatter(14, 7500, g.W, g.H, (x, y, k, i) => i % 2 ? star(x, y, S(10 + k * 10), A1) : heart(x, y, S(12 + k * 10), A2));
      const tape = (x, y, ang, col) => `<g transform="rotate(${ang} ${mkR(x)} ${mkR(y)})"><path d="M${mkR(x - S(55))} ${mkR(y - S(16))}h${S(110)}l${S(-4)} ${S(8)}l${S(4)} ${S(8)}l${S(-4)} ${S(8)}l${S(4)} ${S(8)}h${S(-110)}l${S(4)} ${S(-8)}l${S(-4)} ${S(-8)}l${S(4)} ${S(-8)}Z" fill="${col}" fill-opacity=".8"/></g>`;
      lines = both((r) => ring(r, 10, 4, `stroke="#ffffff" stroke-width="${S(18)}"`) + ring(r, 19, 8, `stroke="#000000" stroke-opacity=".12" stroke-width="${S(2)}"`) + tape(r.x - S(6), r.y - S(6), -40, A1) + tape(r.x + r.w + S(6), r.y + r.h + S(6), -40, A2));
      const sw58 = lab(30, 2, 60);
      badge = `<g transform="rotate(-3 ${mkR(hx)} ${mkR(hy)})">` + rr(hx - sw58 / 2, hy - S(28), sw58, S(56), `fill="#ffffff" stroke="#000000" stroke-opacity=".1" stroke-width="${S(1)}"`) + word(30, '#3f3f46', `font-family="'Segoe Print', 'Comic Sans MS', cursive" font-weight="700"`, 2) + `</g>` + tape(hx, hy - S(38), 4, A2);
    } else if (st === 'botanical') {
      rad = 22;
      const twig = (x, y, L, ang, col) => { let lv = ''; for (let k = 1; k < 6; k++) { const t = k / 6 * L, sd = k % 2 ? -1 : 1; lv += `<path d="M${mkR(t)} 0q${mkR(L * .05)} ${mkR(sd * L * .12)} ${mkR(L * .14)} ${mkR(sd * L * .1)}q${mkR(-L * .1)} ${mkR(-sd * L * .02)} ${mkR(-L * .14)} ${mkR(-sd * L * .1)}Z" fill="none" stroke="${col}" stroke-width="${S(1.5)}"/>`; }
        return `<g transform="translate(${mkR(x)} ${mkR(y)}) rotate(${mkR(ang)})"><path d="M0 0Q${mkR(L * .5)} ${mkR(-L * .08)} ${mkR(L)} 0" fill="none" stroke="${col}" stroke-width="${S(2)}"/>${lv}</g>`; };
      deco += scatter(14, 7600, g.W, g.H, (x, y, k, i) => twig(x, y, S(120 + k * 160), k * 360, i % 3 ? A1 : A2));
      moving(chatR, 'sway', 12, (w, h) => twig(0, h * .8, w * .7, -35, A1) + twig(w, h * .25, w * .6, 210, A2));
      const bw59 = lab(28, 6, 120);
      badge = twig(hx - bw59 / 2 + S(52), hy, S(48), 180, A1) + twig(hx + bw59 / 2 - S(52), hy, S(48), 0, A1) + `<path d="M${mkR(hx - bw59 / 2 + S(60))} ${mkR(hy + S(24))}H${mkR(hx + bw59 / 2 - S(60))}" stroke="${A2}" stroke-width="${S(1)}"/>`
        + word(28, A1, `font-family="Georgia, serif" font-style="italic"`, 6);
      lines = both((r) => ring(r, 5, 5, `stroke="${A1}" stroke-width="${S(2)}"`) + ring(r, 11, 11, `stroke="${A2}" stroke-width="${S(1)}"`));
    } else if (st === 'mecha') {
      shape = 'chamfer'; rad = 24;
      deco += pat('p', S(220), S(140), `<path d="M0 ${S(70)}H${S(80)}L${S(100)} ${S(50)}H${S(220)}M${S(140)} 0V${S(50)}M${S(60)} ${S(70)}V${S(140)}" fill="none" stroke="#000000" stroke-opacity=".35" stroke-width="${S(3)}"/><path d="M0 ${S(72)}H${S(80)}L${S(100)} ${S(52)}H${S(220)}" fill="none" stroke="#ffffff" stroke-opacity=".08" stroke-width="${S(2)}"/>`
        + circ(S(20), S(20), S(4), `fill="#9ca3af"`) + circ(S(200), S(120), S(4), `fill="#9ca3af"`)) + full('p')
        + `<path d="M${mkR(P.x + S(10))} ${mkR(P.y + S(150))}l${S(30)} ${S(-30)}h${S(18)}l${S(-30)} ${S(30)}Zm${S(34)} 0l${S(30)} ${S(-30)}h${S(18)}l${S(-30)} ${S(30)}Z" fill="${A1}"/>`;
      if (stripR) moving({ x: stripR.x + stripR.w - S(260), y: stripR.y + S(24), w: S(230), h: S(44) }, 'breathe', 6, (w, h) => [0, 1, 2, 3, 4, 5].map(i => rr(i * S(38), S(10), S(30), h - S(20), `fill="${i < 4 ? A1 : '#ef4444'}"`)).join(''));
      const mw60 = lab(30, 4, 90);
      badge = `<path d="${mkChamfer({ x: hx - mw60 / 2, y: hy - S(32), w: mw60, h: S(64) }, S(18))}" fill="#1f2937" stroke="${A2}" stroke-width="${S(2)}"/>` + rr(hx - mw60 / 2 + S(14), hy - S(24), S(8), S(48), `fill="${A1}"`) + rr(hx + mw60 / 2 - S(22), hy - S(24), S(8), S(48), `fill="${A1}"`)
        + word(30, A2, `font-weight="900" font-style="italic"`, 4);
      lines = both((r) => ring(r, 5, 3, `stroke="#111827" stroke-width="${S(8)}"`) + ring(r, 5, 3, `stroke="${A1}" stroke-width="${S(2)}"`) + ring(r, 14, 9, `stroke="${A2}" stroke-opacity=".35" stroke-width="${S(2)}"`));
    } else if (st === 'gothic') {
      rad = 8;
      defs += `<radialGradient id="${id}r"><stop offset="0" stop-color="${A1}" stop-opacity=".35"/><stop offset="1" stop-color="${A1}" stop-opacity="0"/></radialGradient>`;
      deco += pat('a', S(80), S(160), `<path d="M${S(10)} ${S(160)}V${S(70)}Q${S(10)} ${S(10)} ${S(40)} ${S(10)}Q${S(70)} ${S(10)} ${S(70)} ${S(70)}V${S(160)}" fill="none" stroke="#ffffff" stroke-opacity=".06" stroke-width="${S(2)}"/>`) + full('a');   // pointed arches
      const vine = (y, col) => { let d = `M0 ${mkR(y)}`, th = ''; for (let x = 0; x < g.W; x += S(120)) { d += `q${S(30)} ${S(-24)} ${S(60)} 0t${S(60)} 0`; th += `M${mkR(x + S(30))} ${mkR(y - S(12))}l${S(-4)} ${S(-12)}l${S(10)} ${S(8)}ZM${mkR(x + S(90))} ${mkR(y + S(12))}l${S(4)} ${S(12)}l${S(-10)} ${S(-8)}Z`; }
        return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${S(3)}"/><path d="${th}" fill="${col}"/>`; };
      deco += vine(S(14), A1) + vine(g.H - S(14), A1);
      moving(chatR, 'breathe', 9, (w, h) => `<ellipse cx="${mkR(w / 2)}" cy="${mkR(h / 2)}" rx="${mkR(w * .5)}" ry="${mkR(h * .4)}" fill="url(#${id}r)"/>`);
      const gw61 = lab(28, 6, 80);
      badge = `<path d="M${mkR(hx - gw61 / 2)} ${mkR(hy + S(30))}V${mkR(hy - S(10))}Q${mkR(hx - gw61 / 2)} ${mkR(hy - S(30))} ${mkR(hx - gw61 * .25)} ${mkR(hy - S(30))}L${mkR(hx)} ${mkR(hy - S(46))}L${mkR(hx + gw61 * .25)} ${mkR(hy - S(30))}Q${mkR(hx + gw61 / 2)} ${mkR(hy - S(30))} ${mkR(hx + gw61 / 2)} ${mkR(hy - S(10))}V${mkR(hy + S(30))}Z" fill="#0b0612" stroke="${A1}" stroke-width="${S(2.5)}"/>`
        + word(28, A2, `font-family="'Old English Text MT', Georgia, serif"`, 6, 0, S(4));
      lines = both((r) => ring(r, 4, 0, `stroke="${A1}" stroke-width="${S(3)}"`) + ring(r, 10, 4, `stroke="#000000" stroke-width="${S(5)}"`) + ring(r, 15, 8, `stroke="${A1}" stroke-opacity=".4" stroke-width="${S(1)}"`));
    } else if (st === 'zen') {
      rad = 40;
      deco += pat('z', S(400), S(16), `<path d="M0 ${S(8)}H${S(400)}" stroke="#a8a29e" stroke-opacity=".45" stroke-width="${S(2)}"/>`) + full('z');   // raked sand
      const stone = (x, y, r0) => { let rip = ''; for (let k = 4; k >= 1; k--) rip += `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(r0 * 1.3 + k * S(14))}" ry="${mkR(r0 * .9 + k * S(12))}" fill="${B}" stroke="#a8a29e" stroke-opacity=".6" stroke-width="${S(2)}"/>`;
        return rip + `<ellipse cx="${mkR(x)}" cy="${mkR(y)}" rx="${mkR(r0 * 1.3)}" ry="${mkR(r0 * .9)}" fill="${A1}"/><ellipse cx="${mkR(x - r0 * .3)}" cy="${mkR(y - r0 * .35)}" rx="${mkR(r0 * .5)}" ry="${mkR(r0 * .25)}" fill="#ffffff" fill-opacity=".15"/><ellipse cx="${mkR(x + r0 * .4)}" cy="${mkR(y - r0 * .5)}" rx="${mkR(r0 * .45)}" ry="${mkR(r0 * .2)}" fill="${A2}" fill-opacity=".8"/>`; };
      if (g.strip && g.strip.h > S(80)) { deco += stone(g.strip.x + g.strip.w * .2, g.strip.y + g.strip.h / 2, S(30)) + stone(g.strip.x + g.strip.w * .7, g.strip.y + g.strip.h / 2, S(22)); }
      deco += stone(g.left ? S(14) : g.W - S(14), g.H * .5, S(26));
      const zw = lab(28, 8, 80);
      badge = pill(hx, hy, zw, S(56), `fill="${A1}"`) + pill(hx - S(4), hy - S(5), zw - S(24), S(36), `fill="#ffffff" fill-opacity=".12"`) + word(28, '#fafaf9', `font-family="'Yu Mincho', Georgia, serif"`, 8);
      lines = both((r) => ring(r, 6, 6, `stroke="#78716c" stroke-width="${S(4)}"`) + ring(r, 16, 16, `stroke="#a8a29e" stroke-width="${S(2)}"`) + ring(r, 26, 26, `stroke="#a8a29e" stroke-opacity=".6" stroke-width="${S(2)}"`));
    } else if (st === 'radar') {
      rad = 10;
      defs += glow(4) + `<linearGradient id="${id}w" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="${A1}" stop-opacity="0"/><stop offset="1" stop-color="${A1}" stop-opacity=".45"/></linearGradient>`;
      deco += pat('g', S(50), S(50), `<path d="M${S(50)} 0H0V${S(50)}" fill="none" stroke="${A1}" stroke-opacity=".1" stroke-width="${S(1)}"/>`) + full('g');
      if (chatR) {   // the scope's rings stay still; only the sweep turns, slowly
        const R0 = Math.min(chatR.w, chatR.h) * .42, cx = chatR.x + chatR.w / 2, cy = chatR.y + chatR.h / 2;
        for (let k = 1; k <= 4; k++) deco += circ(cx, cy, R0 * k / 4, `fill="none" stroke="${A1}" stroke-opacity=".25" stroke-width="${S(1.5)}"`);
        deco += `<path d="M${mkR(cx - R0)} ${mkR(cy)}H${mkR(cx + R0)}M${mkR(cx)} ${mkR(cy - R0)}V${mkR(cy + R0)}" stroke="${A1}" stroke-opacity=".2" stroke-width="${S(1)}"/>`;
      }
      moving(chatR, 'spin', 16, (w, h) => { const R0 = Math.min(w, h) * .42, cx = w / 2, cy = h / 2; return `<path d="M${mkR(cx)} ${mkR(cy)}L${mkR(cx + R0)} ${mkR(cy)}A${mkR(R0)} ${mkR(R0)} 0 0 0 ${mkR(cx + R0 * Math.SQRT1_2)} ${mkR(cy - R0 * Math.SQRT1_2)}Z" fill="url(#${id}w)"/><path d="M${mkR(cx)} ${mkR(cy)}L${mkR(cx + R0)} ${mkR(cy)}" stroke="${A1}" stroke-width="${S(2)}"/>`; });
      moving(chatR, 'breathe', 6, (w, h) => scatter(5, 7700, w * .6, h * .6, (x, y) => circ(x + w * .2, y + h * .2, S(5), `fill="${A2}"`)), 3);
      const rw63 = lab(26, 4, 100);
      badge = rr(hx - rw63 / 2, hy - S(28), rw63, S(56), `rx="${S(6)}" fill="#000000" fill-opacity=".5" stroke="${A1}" stroke-width="${S(2)}"`) + circ(hx - rw63 / 2 + S(30), hy, S(14), `fill="none" stroke="${A1}" stroke-width="${S(2)}"`)
        + `<path d="M${mkR(hx - rw63 / 2 + S(30))} ${mkR(hy)}l${S(12)} ${S(-7)}" stroke="${A1}" stroke-width="${S(2)}"/>` + word(26, A2, `${mono} font-weight="700" filter="url(#${id}g)"`, 4, S(16));
      lines = both((r) => ring(r, 4, 2, `stroke="${A1}" stroke-width="${S(2)}" filter="url(#${id}g)"`) + ring(r, 10, 6, `stroke="${A1}" stroke-opacity=".3" stroke-width="${S(1)}" stroke-dasharray="${S(4)} ${S(4)}"`));
    } else if (st === 'vinyl') {
      shape = 'round'; rad = 40;
      const rec = (cx, cy, R) => { let d = circ(cx, cy, R, `fill="#0a0a0a"`); for (let k = 1; k <= 7; k++) d += circ(cx, cy, R * (0.42 + k * 0.08), `fill="none" stroke="#3f3f46" stroke-opacity=".6" stroke-width="${S(1.5)}"`);
        return d + circ(cx, cy, R * .34, `fill="${A1}"`) + circ(cx, cy, R * .05, `fill="${B}"`); };
      deco += rec(g.left ? 0 : g.W, g.H * .42, S(300)) + rec(g.W * .5, g.H, S(260)) + scatter(10, 8100, g.W, g.H, (x, y, k) => text(x, y, k > .5 ? '♪' : '♫', 26 + k * 30, A2, 'fill-opacity=".18"'));
      const vw = lab(26, 3, 110);
      badge = pill(hx, hy, vw, S(58), `fill="#18181b" stroke="${A1}" stroke-width="${S(3)}"`) + circ(hx - vw / 2 + S(32), hy, S(18), `fill="#0a0a0a" stroke="#52525b" stroke-width="${S(1.5)}"`)
        + circ(hx - vw / 2 + S(32), hy, S(7), `fill="${A1}"`) + word(26, A2, 'font-weight="700"', 3, S(20));
      lines = both((r) => band(r, 11, `stroke="#18181b" stroke-width="${S(22)}"`) + [5, 9, 13, 17].map(d => band(r, d, `stroke="#52525b" stroke-opacity=".7" stroke-width="${S(1)}"`)).join('') + band(r, 23, `stroke="${A1}" stroke-width="${S(3)}"`)
        + corners(r, 0, (x, y, sx, sy, i) => i !== 2 ? '' : circ(x, y, S(54), `fill="#0a0a0a" stroke="#3f3f46" stroke-width="${S(2)}"`) + circ(x, y, S(38), `fill="none" stroke="#27272a" stroke-width="${S(2)}"`) + circ(x, y, S(18), `fill="${A1}"`) + circ(x, y, S(3), `fill="#000000"`)));
    } else if (st === 'film') {
      shape = 'square'; rad = 0;
      // a soft projector beam from the top corner instead of sprocket rows (the owner found edge rows too busy)
      deco += `<path d="M${g.left ? mkR(g.W) : 0} 0L${mkR(g.W * .55)} ${mkR(g.H)}H${mkR(g.W * .15)}Z" fill="${A2}" fill-opacity=".06"/>` + scatter(6, 8150, g.W, g.H, (x, y, k) => rr(x, y, S(60 + k * 80), S(40 + k * 50), `fill="${A2}" fill-opacity=".04"`));
      const fw = lab(26, 4, 80);
      badge = rr(hx - fw / 2, hy - S(30), fw, S(60), `rx="${S(4)}" fill="${A1}"`) + rr(hx - fw / 2, hy - S(30), fw, S(8), `fill="#000000" fill-opacity=".35"`)
        + rr(hx - fw / 2, hy + S(22), fw, S(8), `fill="#000000" fill-opacity=".35"`) + word(26, '#111111', 'font-weight="800"', 4);
      lines = both((r) => band(r, 4, `stroke="#ffffff" stroke-opacity=".25" stroke-width="${S(2)}"`)
        + corners(r, 14, (x, y, sx, sy) => `<path d="M${mkR(x)} ${mkR(y - sy * S(70))}V${mkR(y)}H${mkR(x - sx * S(70))}" fill="none" stroke="${A2}" stroke-width="${S(7)}" stroke-linecap="square"/>`)
        + corners(r, 14, (x, y, sx, sy, i) => i ? '' : circ(x + S(110), y - S(16), S(9), `fill="#ef4444"`) + `<text x="${mkR(x + S(126))}" y="${mkR(y - S(16))}" font-size="${S(20)}" fill="#ffffff" ${mono} font-weight="700" dominant-baseline="central">REC</text>`));
    } else if (st === 'desert') {
      shape = 'leaf'; rad = 70;
      const dune = (y0, amp, col, op) => { let d = `M0 ${mkR(g.H)}V${mkR(y0)}`; for (let x = 0; x <= g.W; x += S(240)) d += `Q${mkR(x + S(120))} ${mkR(y0 - amp * (x / S(240) % 2 ? -1 : 1))} ${mkR(x + S(240))} ${mkR(y0)}`; return `<path d="${d}V${mkR(g.H)}Z" fill="${col}" fill-opacity="${op}"/>`; };
      deco += circ(g.W * .8, g.H * .16, S(70), `fill="#fbbf24" fill-opacity=".55"`) + dune(g.H * .62, S(40), A1, .22) + dune(g.H * .78, S(30), A2, .2) + dune(g.H * .9, S(20), A1, .3);
      const cactus = (x, y, sz) => `<path d="M${mkR(x)} ${mkR(y)}V${mkR(y - sz)}M${mkR(x)} ${mkR(y - sz * .55)}H${mkR(x - sz * .3)}V${mkR(y - sz * .8)}M${mkR(x)} ${mkR(y - sz * .4)}H${mkR(x + sz * .3)}V${mkR(y - sz * .7)}" fill="none" stroke="#3f6212" stroke-opacity=".6" stroke-width="${mkR(sz * .14)}" stroke-linecap="round"/>`;
      deco += scatter(7, 8200, g.W, g.H * .3, (x, y, k) => cactus(x, g.H * .7 + y, S(40 + k * 40)));
      const dw = lab(28, 4, 80);
      badge = rr(hx - dw / 2, hy - S(28), dw, S(56), `rx="${S(10)}" fill="${A2}"`) + rr(hx - dw / 2 + S(6), hy - S(22), dw - S(12), S(44), `rx="${S(7)}" fill="none" stroke="${B}" stroke-opacity=".6" stroke-width="${S(1.5)}"`) + word(28, B, 'font-weight="700"', 4);
      lines = both((r) => band(r, 9, `stroke="${A1}" stroke-width="${S(14)}"`) + band(r, 9, `stroke="#ffffff" stroke-opacity=".55" stroke-width="${S(3)}" stroke-dasharray="0 ${S(12)}" stroke-linecap="round"`) + band(r, 22, `stroke="${A2}" stroke-width="${S(2)}"`)
        + corners(r, 22, (x, y, sx, sy, i) => i === 1 ? circ(x, y, S(26), `fill="#fbbf24"`) + circ(x, y, S(36), `fill="none" stroke="#fbbf24" stroke-opacity=".5" stroke-width="${S(3)}" stroke-dasharray="${S(6)} ${S(8)}"`) : ''));
    } else if (st === 'safari') {
      shape = 'round'; rad = 20;
      const stripe = (x, y, k) => `<path d="M${mkR(x)} ${mkR(y)}q${S(50)} ${S(18)} ${S(110 + k * 60)} ${S(-12)}q${S(-50)} ${S(30)} ${S(-110 - k * 60)} ${S(22)}Z" fill="${A1}" fill-opacity=".8" transform="rotate(${mkR(-30 + k * 60)} ${mkR(x)} ${mkR(y)})"/>`;
      deco += scatter(46, 8250, g.W, g.H, stripe);
      const sw = lab(28, 3, 80);
      badge = rr(hx - sw / 2, hy - S(28), sw, S(56), `rx="${S(8)}" fill="${A1}" stroke="${A2}" stroke-width="${S(3)}"`) + word(28, A2, 'font-weight="900"', 3);
      lines = both((r) => band(r, 10, `stroke="#f59e0b" stroke-width="${S(18)}"`) + band(r, 10, `stroke="#1c1917" stroke-width="${S(18)}" stroke-dasharray="${S(7)} ${S(24)} ${S(4)} ${S(34)}"`) + band(r, 22, `stroke="#1c1917" stroke-width="${S(2.5)}"`));
    } else if (st === 'chess') {
      shape = 'square'; rad = 0;
      deco += pat('c', S(96), S(96), rr(0, 0, S(48), S(48), `fill="${A2}" fill-opacity=".38"`) + rr(S(48), S(48), S(48), S(48), `fill="${A2}" fill-opacity=".38"`)) + full('c');
      const pieces = ['♜', '♞', '♝', '♛', '♚', '♟'];
      deco += scatter(12, 8300, g.W, g.H, (x, y, k, i) => text(x, y, pieces[i % 6], 50 + k * 50, A1, 'fill-opacity=".22" font-family="\'Segoe UI Symbol\', serif"'));
      const cw = lab(28, 4, 80);
      badge = rr(hx - cw / 2, hy - S(28), cw, S(56), `fill="${A1}"`) + rr(hx - cw / 2 + S(5), hy - S(23), cw - S(10), S(46), `fill="none" stroke="${A2}" stroke-width="${S(1.5)}"`) + word(28, '#f8fafc', `font-family="Georgia, serif" font-weight="700"`, 4);
      lines = both((r) => band(r, 11, `stroke="#f5e6c8" stroke-width="${S(20)}"`) + band(r, 11, `stroke="${A1}" stroke-width="${S(20)}" stroke-dasharray="${S(20)} ${S(20)}"`) + band(r, 22, `stroke="${A1}" stroke-width="${S(3)}"`) + band(r, 1, `stroke="${A1}" stroke-width="${S(2)}"`));
    } else if (st === 'beach') {
      shape = 'round'; rad = 48;
      defs += dots(22, 1.6, A2);
      let wv = `M0 0H${mkR(g.W)}V${mkR(g.H * .16)}`; for (let x = g.W; x > 0; x -= S(160)) wv += `Q${mkR(x - S(40))} ${mkR(g.H * .16 + S(26))} ${mkR(x - S(80))} ${mkR(g.H * .16)}T${mkR(x - S(160))} ${mkR(g.H * .16)}`;
      deco += `<rect width="${g.W}" height="${g.H}" fill="url(#${id}d)" opacity=".35"/><path d="${wv}Z" fill="${A1}" fill-opacity=".55"/>`
        + `<path d="${wv.replace(/^M0 0H[\d.]+V/, 'M' + mkR(g.W) + ' ')}" fill="none" stroke="#ffffff" stroke-width="${S(4)}" stroke-opacity=".8"/>`
        + scatter(9, 8350, g.W, g.H * .7, (x, y, k) => star(x, g.H * .28 + y, S(10 + k * 14), k > .5 ? A2 : '#fb7185'));
      const bw = lab(28, 3, 80);
      badge = pill(hx, hy, bw, S(58), `fill="${A1}" stroke="#ffffff" stroke-width="${S(3)}"`) + word(28, '#ffffff', 'font-weight="800"', 3);
      lines = both((r) => band(r, 9, `stroke="#d6b27a" stroke-width="${S(14)}"`) + band(r, 9, `stroke="#8b6b3e" stroke-width="${S(14)}" stroke-dasharray="${S(4)} ${S(10)}"`) + band(r, 9, `stroke="#f5deb3" stroke-opacity=".6" stroke-width="${S(3)}"`)
        + corners(r, 12, (x, y, sx, sy, i) => i === 2 ? star5(x - S(10), y - S(10), S(34), '#fb923c', `stroke="#c2410c" stroke-width="${S(2)}" stroke-linejoin="round"`) : ''));
    } else if (st === 'alpine') {
      shape = 'octa'; rad = 40;
      const range = (base, hgt, col, op, seed) => { let d = `M0 ${mkR(g.H)}V${mkR(base)}`; for (let i = 0; i <= 10; i++) d += `L${mkR(g.W * (i + .5) / 10)} ${mkR(base - hgt * (.5 + rnd(seed + i) * .5))}L${mkR(g.W * (i + 1) / 10)} ${mkR(base)}`; return `<path d="${d}V${mkR(g.H)}Z" fill="${col}" fill-opacity="${op}"/>`; };
      deco += range(g.H * .72, S(260), A1, .25, 8400) + range(g.H * .86, S(180), A1, .45, 8420);
      const pine = (x, y, sz) => `<path d="M${mkR(x)} ${mkR(y - sz)}L${mkR(x + sz * .4)} ${mkR(y)}H${mkR(x - sz * .4)}Z" fill="#14532d" fill-opacity=".7"/>`;
      deco += scatter(14, 8440, g.W, S(30), (x, y, k) => pine(x, g.H - S(10) - y, S(30 + k * 40))) + scatter(40, 8460, g.W, g.H, (x, y, k) => circ(x, y, S(2 + k * 3), `fill="#ffffff" fill-opacity=".8"`));
      const aw = lab(28, 4, 80);
      badge = rr(hx - aw / 2, hy - S(28), aw, S(56), `rx="${S(8)}" fill="${A1}"`) + `<path d="M${mkR(hx - aw / 2 + S(14))} ${mkR(hy + S(16))}l${S(12)} ${S(-18)}l${S(8)} ${S(10)}l${S(6)} ${S(-6)}l${S(10)} ${S(14)}Z" fill="#ffffff" fill-opacity=".85"/>` + word(28, '#ffffff', 'font-weight="700"', 4, S(16));
      lines = both((r) => band(r, 5, `stroke="#ffffff" stroke-width="${S(5)}"`) + band(r, 14, `stroke="${A1}" stroke-width="${S(3)}"`)
        + corners(r, 4, (x, y) => [0, 60, 120].map(a => `<path d="M${mkR(x)} ${mkR(y - S(18))}V${mkR(y + S(18))}" transform="rotate(${a} ${mkR(x)} ${mkR(y)})" stroke="#ffffff" stroke-width="${S(4)}" stroke-linecap="round"/>`).join('') + circ(x, y, S(5), `fill="${A1}"`)));
    } else if (st === 'ricefield') {
      shape = 'leaf'; rad = 50;
      deco += pat('r', S(34), S(36), `<path d="M${S(17)} ${S(34)}V${S(10)}M${S(17)} ${S(34)}q${S(-5)} ${S(-12)} ${S(-11)} ${S(-20)}M${S(17)} ${S(34)}q${S(5)} ${S(-12)} ${S(11)} ${S(-20)}" fill="none" stroke="${A1}" stroke-opacity=".4" stroke-width="${S(2)}" stroke-linecap="round"/>`) + full('r');
      deco += circ(g.W * .15, g.H * .14, S(60), `fill="${A2}" fill-opacity=".6"`) + [0.35, 0.6, 0.85].map((f, i) => `<path d="M0 ${mkR(g.H * f)}Q${mkR(g.W * .5)} ${mkR(g.H * f - S(60))} ${mkR(g.W)} ${mkR(g.H * f + S(20))}" fill="none" stroke="#4d7c0f" stroke-opacity=".35" stroke-width="${S(6 - i)}"/>`).join('');
      const rw = lab(28, 3, 80);
      badge = rr(hx - rw / 2, hy - S(28), rw, S(56), `rx="${S(28)}" fill="${A1}"`) + `<path d="M${mkR(hx - rw / 2 + S(10))} ${mkR(hy - S(2))}L${mkR(hx - rw / 2 + S(30))} ${mkR(hy - S(18))}L${mkR(hx - rw / 2 + S(50))} ${mkR(hy - S(2))}Z" fill="${A2}"/>` + word(28, '#ffffff', 'font-weight="700"', 3, S(14));
      lines = both((r) => band(r, 9, `stroke="#65a30d" stroke-width="${S(16)}"`) + band(r, 9, `stroke="#365314" stroke-width="${S(16)}" stroke-dasharray="${S(3)} ${S(64)}"`) + band(r, 5, `stroke="#bef264" stroke-opacity=".7" stroke-width="${S(2.5)}"`) + band(r, 21, `stroke="#365314" stroke-width="${S(2)}"`));
    } else if (st === 'treasure') {
      shape = 'notch'; rad = 36;
      const pts = Array.from({ length: 9 }, (_, i) => [g.W * (i + .5) / 9, g.H * (.2 + rnd(8500 + i) * .6)]);
      deco += `<path d="M${pts.map(p => mkR(p[0]) + ' ' + mkR(p[1])).join('L')}" fill="none" stroke="${A1}" stroke-opacity=".55" stroke-width="${S(4)}" stroke-dasharray="${S(14)} ${S(10)}" stroke-linecap="round"/>`
        + pts.filter((_, i) => i % 3 === 2).map(([x, y]) => `<path d="M${mkR(x - S(14))} ${mkR(y - S(14))}l${S(28)} ${S(28)}m0 ${S(-28)}l${S(-28)} ${S(28)}" stroke="${A2}" stroke-width="${S(6)}" stroke-linecap="round"/>`).join('')
        + star(g.left ? g.W - S(90) : S(90), g.H - S(90), S(60), A1) + circ(g.left ? g.W - S(90) : S(90), g.H - S(90), S(40), `fill="none" stroke="${A1}" stroke-width="${S(2)}"`)
        + scatter(8, 8520, g.W, g.H, (x, y, k) => circ(x, y, S(40 + k * 60), `fill="#7c2d12" fill-opacity=".05"`));
      const tw2 = lab(28, 2, 80);
      badge = rr(hx - tw2 / 2, hy - S(28), tw2, S(56), `rx="${S(6)}" fill="#e9d3a0" stroke="${A1}" stroke-width="${S(3)}"`) + circ(hx - tw2 / 2, hy, S(10), `fill="${A1}"`) + circ(hx + tw2 / 2, hy, S(10), `fill="${A1}"`) + word(28, A1, `font-family="Georgia, serif" font-weight="700" font-style="italic"`, 2);
      lines = both((r) => band(r, 6, `stroke="${A1}" stroke-width="${S(4)}"`) + band(r, 16, `stroke="#b91c1c" stroke-width="${S(3)}" stroke-dasharray="${S(14)} ${S(10)}"`)
        + corners(r, 0, (x, y) => circ(x, y, S(14), `fill="#d4a017" stroke="#78350f" stroke-width="${S(3)}"`) + circ(x - S(4), y - S(4), S(4), `fill="#fde68a"`)));
    } else if (st === 'western') {
      shape = 'square'; rad = 0;
      deco += pat('w', S(400), S(60), rr(0, S(58), S(400), S(2), `fill="${A1}" fill-opacity=".35"`) + `<path d="M${S(120)} 0V${S(60)}M${S(310)} 0V${S(60)}" stroke="${A1}" stroke-opacity=".2" stroke-width="${S(2)}"/>` + circ(S(20), S(30), S(2.5), `fill="${A1}" fill-opacity=".4"`)) + full('w');
      deco += scatter(6, 8550, g.W, g.H, (x, y, k) => star(x, y, S(18 + k * 20), A2) + circ(x, y, S(8 + k * 9), `fill="${A1}" fill-opacity=".25"`));
      const ww = lab(30, 6, 90);
      badge = rr(hx - ww / 2, hy - S(30), ww, S(60), `fill="${A2}" stroke="${A1}" stroke-width="${S(4)}"`) + rr(hx - ww / 2 + S(6), hy - S(24), ww - S(12), S(48), `fill="none" stroke="${A1}" stroke-width="${S(1.5)}"`) + word(30, A1, `font-family="Georgia, serif" font-weight="900"`, 6);
      lines = both((r) => band(r, 11, `stroke="#7c4a1e" stroke-width="${S(20)}"`) + band(r, 11, `stroke="#4a2a0e" stroke-width="${S(20)}" stroke-dasharray="${S(140)} ${S(4)}"`) + band(r, 6, `stroke="#a16207" stroke-opacity=".6" stroke-width="${S(2)}"`)
        + corners(r, 11, (x, y) => circ(x, y, S(7), `fill="#d6d3d1" stroke="#44403c" stroke-width="${S(2)}"`)));
    } else if (st === 'castle') {
      shape = 'square'; rad = 0;
      deco += pat('k', S(120), S(60), `<path d="M0 ${S(30)}H${S(120)}M0 ${S(60)}H${S(120)}M${S(60)} 0V${S(30)}M0 ${S(30)}V${S(60)}M${S(120)} ${S(30)}V${S(60)}" fill="none" stroke="${A1}" stroke-opacity=".35" stroke-width="${S(2)}"/>`) + full('k');
      const kw = lab(28, 4, 80);
      let bat = ''; for (let x = hx - kw / 2; x < hx + kw / 2 - S(10); x += S(28)) bat += rr(x, hy - S(42), S(16), S(14), `fill="${A1}"`);
      badge = bat + rr(hx - kw / 2, hy - S(28), kw, S(56), `fill="${A1}"`) + word(28, '#f3f4f6', `font-family="Georgia, serif" font-weight="700"`, 4);
      lines = both((r) => { const q = mkGrow(r, S(24)); let m = ''; for (let x = q.x; x < q.x + q.w - S(20); x += S(48)) m += rr(x, q.y - S(20), S(26), S(22), `fill="#9ca3af" stroke="#4b5563" stroke-width="${S(2)}"`);
        return band(r, 12, `stroke="#9ca3af" stroke-width="${S(24)}"`) + band(r, 12, `stroke="#4b5563" stroke-width="${S(24)}" stroke-dasharray="${S(44)} ${S(4)}"`) + band(r, 24, `stroke="#4b5563" stroke-width="${S(2)}"`) + m; });
    } else if (st === 'newspaper') {
      shape = 'square'; rad = 0;
      deco += pat('n', S(170), S(16), rr(0, S(6), S(150), S(4), `fill="${A2}" fill-opacity=".3"`)) + full('n');
      deco += scatter(5, 8600, g.W, g.H, (x, y, k) => rr(x, y, S(200 + k * 160), S(22), `fill="${A1}" fill-opacity=".28"`) + rr(x, y + S(36), S(120 + k * 100), S(90), `fill="${A2}" fill-opacity=".14"`));
      const nw = lab(28, 2, 60);
      badge = rr(hx - nw / 2, hy - S(28), nw, S(56), `fill="${B}"`) + rr(hx - nw / 2, hy - S(30), nw, S(4), `fill="${A1}"`) + rr(hx - nw / 2, hy + S(26), nw, S(4), `fill="${A1}"`) + word(28, A1, `font-family="Georgia, 'Times New Roman', serif" font-weight="900"`, 2);
      lines = both((r) => band(r, 3, `stroke="#111111" stroke-width="${S(1.5)}"`) + band(r, 11, `stroke="#111111" stroke-width="${S(6)}"`)
        + corners(r, 14, (x, y, sx, sy, i) => i === 3 ? rr(x, y, S(190), S(30), `fill="#111111"`) + `<text x="${mkR(x + S(12))}" y="${mkR(y + S(15))}" font-size="${S(17)}" fill="#ffffff" font-family="Georgia, serif" font-weight="700" dominant-baseline="central" letter-spacing="${S(2)}">LIVE PHOTO</text>` : ''));
    } else if (st === 'cassette') {
      shape = 'round'; rad = 12;
      deco += scatter(5, 8640, g.W, g.H, (x, y, k) => circ(x, y, S(60 + k * 30), `fill="none" stroke="${A1}" stroke-opacity=".14" stroke-width="${S(10)}"`)) + scatter(10, 8650, g.W, g.H, (x, y) => circ(x, y, S(7), `fill="#52525b"`) + `<path d="M${mkR(x - S(4))} ${mkR(y)}H${mkR(x + S(4))}" stroke="#18181b" stroke-width="${S(2)}"/>`);
      const ctw = lab(24, 3, 130);
      const reel = (x) => circ(x, hy, S(16), `fill="#18181b"`) + circ(x, hy, S(10), `fill="none" stroke="#e4e4e7" stroke-width="${S(2)}" stroke-dasharray="${S(4)} ${S(3)}"`);
      badge = rr(hx - ctw / 2, hy - S(30), ctw, S(60), `rx="${S(8)}" fill="#f4f4f5"`) + rr(hx - ctw / 2, hy + S(14), ctw, S(6), `fill="${A1}"`) + reel(hx - ctw / 2 + S(30)) + reel(hx + ctw / 2 - S(30)) + word(24, '#18181b', `${mono} font-weight="700"`, 3, 0, S(-4));
      lines = both((r) => band(r, 8, `stroke="#3f3f46" stroke-width="${S(14)}"`) + band(r, 2, `stroke="${A1}" stroke-width="${S(2.5)}"`) + band(r, 16, `stroke="${A1}" stroke-width="${S(2)}"`)
        + corners(r, 24, (x, y) => circ(x, y, S(11), `fill="#a1a1aa" stroke="#27272a" stroke-width="${S(2)}"`) + `<path d="M${mkR(x - S(6))} ${mkR(y - S(6))}L${mkR(x + S(6))} ${mkR(y + S(6))}M${mkR(x + S(6))} ${mkR(y - S(6))}L${mkR(x - S(6))} ${mkR(y + S(6))}" stroke="#27272a" stroke-width="${S(2)}"/>`));
    } else if (st === 'pitch') {
      shape = 'square'; rad = 0;
      deco += pat('p', S(160), S(10), rr(0, 0, S(80), S(10), `fill="#ffffff" fill-opacity=".06"`)) + full('p')
        + rr(S(20), S(20), g.W - S(40), g.H - S(40), `fill="none" stroke="${A1}" stroke-opacity=".7" stroke-width="${S(4)}"`)
        + `<path d="M${mkR(g.W / 2)} ${S(20)}V${mkR(g.H - S(20))}" stroke="${A1}" stroke-opacity=".7" stroke-width="${S(4)}"/>` + circ(g.W / 2, g.H / 2, S(140), `fill="none" stroke="${A1}" stroke-opacity=".7" stroke-width="${S(4)}"`)
        + rr(S(20), g.H / 2 - S(200), S(160), S(400), `fill="none" stroke="${A1}" stroke-opacity=".7" stroke-width="${S(4)}"`) + rr(g.W - S(180), g.H / 2 - S(200), S(160), S(400), `fill="none" stroke="${A1}" stroke-opacity=".7" stroke-width="${S(4)}"`);
      const pw = lab(26, 3, 80);
      badge = rr(hx - pw / 2, hy - S(28), pw, S(56), `rx="${S(6)}" fill="#0f172a" stroke="${A1}" stroke-width="${S(2)}"`) + word(26, '#facc15', `${mono} font-weight="700"`, 3);
      lines = both((r) => band(r, 6, `stroke="#ffffff" stroke-width="${S(5)}"`)
        + corners(r, 8, (x, y, sx, sy) => `<path d="M${mkR(x)} ${mkR(y)}L${mkR(x + sx * S(26))} ${mkR(y + sy * S(34))}" stroke="#ffffff" stroke-width="${S(3)}" stroke-linecap="round"/><path d="M${mkR(x + sx * S(26))} ${mkR(y + sy * S(34))}l${mkR(sx * S(22))} ${mkR(S(6))}l${mkR(-sx * S(16))} ${mkR(S(12))}Z" fill="#facc15"/>`));
    } else if (st === 'dusk') {
      shape = 'round'; rad = 26;
      defs += `<linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${B}"/><stop offset=".6" stop-color="#7c2d5a"/><stop offset="1" stop-color="${A1}"/></linearGradient>`;
      fill = `url(#${id}b)`;
      const hills = (base, col, seed) => { let d = `M0 ${mkR(g.H)}V${mkR(base)}`; for (let i = 0; i < 6; i++) d += `Q${mkR(g.W * (i + .5) / 6)} ${mkR(base - S(60 + rnd(seed + i) * 90))} ${mkR(g.W * (i + 1) / 6)} ${mkR(base)}`; return `<path d="${d}V${mkR(g.H)}Z" fill="${col}"/>`; };
      deco += circ(g.W * .5, g.H * .86, S(150), `fill="${A2}" fill-opacity=".6"`) + hills(g.H * .88, '#2e1065', 8700) + hills(g.H * .95, '#1e1b4b', 8720)
        + scatter(8, 8740, g.W, g.H * .5, (x, y, k) => `<path d="M${mkR(x - S(10 + k * 6))} ${mkR(y)}q${S(6)} ${S(-6)} ${mkR(S(10 + k * 6))} 0q${S(6)} ${S(-6)} ${mkR(S(10 + k * 6))} 0" fill="none" stroke="#1e1b4b" stroke-width="${S(2)}"/>`);
      const uw2 = lab(28, 4, 80);
      badge = pill(hx, hy, uw2, S(56), `fill="#1e1b4b" fill-opacity=".75" stroke="${A2}" stroke-width="${S(2)}"`) + word(28, A2, 'font-weight="700"', 4);
      lines = both((r) => band(r, 8, `stroke="url(#${id}a)" stroke-width="${S(18)}" stroke-opacity=".25"`) + band(r, 8, `stroke="url(#${id}a)" stroke-width="${S(6)}"`) + band(r, 2, `stroke="#ffffff" stroke-opacity=".5" stroke-width="${S(1.5)}"`));
    } else if (st === 'moroccan') {
      shape = 'arch'; rad = 140;
      deco += pat('m', S(64), S(64), `<path d="M${S(32)} ${S(4)}L${S(60)} ${S(32)}L${S(32)} ${S(60)}L${S(4)} ${S(32)}Z" fill="none" stroke="${A1}" stroke-opacity=".4" stroke-width="${S(2)}"/>` + circ(S(32), S(32), S(10), `fill="none" stroke="${A2}" stroke-opacity=".3" stroke-width="${S(2)}"`) + circ(0, 0, S(6), `fill="${A1}" fill-opacity=".35"`) + circ(S(64), S(64), S(6), `fill="${A1}" fill-opacity=".35"`)) + full('m');
      const mw = lab(28, 4, 90);
      badge = `<path d="M${mkR(hx - mw / 2)} ${mkR(hy + S(30))}V${mkR(hy - S(10))}Q${mkR(hx - mw / 2)} ${mkR(hy - S(34))} ${mkR(hx)} ${mkR(hy - S(40))}Q${mkR(hx + mw / 2)} ${mkR(hy - S(34))} ${mkR(hx + mw / 2)} ${mkR(hy - S(10))}V${mkR(hy + S(30))}Z" fill="#134e4a" stroke="${A1}" stroke-width="${S(3)}"/>` + word(28, A1, `font-family="Georgia, serif" font-weight="700"`, 4, 0, S(4));
      lines = both((r) => band(r, 6, `stroke="${A1}" stroke-width="${S(6)}"`) + band(r, 16, `stroke="${A2}" stroke-width="${S(2)}"`) + band(r, 25, `stroke="${A1}" stroke-width="${S(6)}" stroke-dasharray="0 ${S(16)}" stroke-linecap="round"`));
    } else if (st === 'tartan') {
      shape = 'round'; rad = 10;
      deco += pat('t', S(96), S(96), rr(S(12), 0, S(28), S(96), `fill="${A1}" fill-opacity=".55"`) + rr(0, S(12), S(96), S(28), `fill="${A1}" fill-opacity=".55"`) + rr(S(70), 0, S(3), S(96), `fill="${A2}" fill-opacity=".6"`) + rr(0, S(70), S(96), S(3), `fill="${A2}" fill-opacity=".6"`) + rr(S(52), 0, S(8), S(96), `fill="#000000" fill-opacity=".25"`) + rr(0, S(52), S(96), S(8), `fill="#000000" fill-opacity=".25"`)) + full('t');
      const ttw = lab(28, 3, 80);
      badge = rr(hx - ttw / 2, hy - S(28), ttw, S(56), `rx="${S(6)}" fill="#1c1917" stroke="${A2}" stroke-width="${S(2)}"`) + word(28, A2, `font-family="Georgia, serif" font-weight="700"`, 3);
      lines = both((r) => band(r, 10, `stroke="#1c1917" stroke-width="${S(18)}"`) + band(r, 10, `stroke="#f5f5f4" stroke-width="${S(2.5)}" stroke-dasharray="${S(10)} ${S(8)}"`) + band(r, 21, `stroke="${A2}" stroke-width="${S(2)}"`));
    } else if (st === 'bubbletea') {
      shape = 'round'; rad = 60;
      let wv2 = `M0 ${mkR(g.H)}V${mkR(g.H * .8)}`; for (let x = 0; x < g.W; x += S(200)) wv2 += `q${S(50)} ${S(-30)} ${S(100)} 0t${S(100)} 0`;
      deco += `<path d="${wv2}V${mkR(g.H)}Z" fill="#c8a27a" fill-opacity=".45"/>` + scatter(40, 8800, g.W, g.H, (x, y, k) => circ(x, y, S(8 + k * 8), `fill="${A1}" fill-opacity=".8"`) + circ(x - S(3), y - S(3), S(2.5 + k * 2), `fill="#ffffff" fill-opacity=".35"`));
      const ow = lab(28, 3, 90);
      badge = pill(hx, hy, ow, S(58), `fill="${A1}" stroke="${A2}" stroke-width="${S(3)}"`) + [0, 1, 2].map(i => circ(hx + ow / 2 - S(22) - i * S(12), hy + S(14), S(4), `fill="#1c1917"`)).join('') + word(28, B, 'font-weight="800"', 3, S(-8));
      lines = both((r) => band(r, 2, `stroke="${A1}" stroke-width="${S(2.5)}"`) + band(r, 12, `stroke="#4a2c1a" stroke-width="${S(16)}" stroke-dasharray="0 ${S(22)}" stroke-linecap="round"`) + band(r, 12, `stroke="#a47551" stroke-width="${S(5)}" stroke-dasharray="0 ${S(22)}" stroke-linecap="round" stroke-opacity=".7"`));
    } else if (st === 'circus') {
      shape = 'notch'; rad = 30;
      deco += pat('s', S(90), S(90), rr(0, 0, S(45), S(90), `fill="${A1}" fill-opacity=".85"`)) + full('s');
      deco += scatter(10, 8850, g.W, g.H, (x, y, k) => star(x, y, S(12 + k * 14), A2));
      const ciw = lab(28, 4, 100);
      badge = rr(hx - ciw / 2, hy - S(30), ciw, S(60), `rx="${S(10)}" fill="${A2}" stroke="${A1}" stroke-width="${S(4)}"`) + star(hx - ciw / 2 + S(22), hy, S(12), A1) + star(hx + ciw / 2 - S(22), hy, S(12), A1) + word(28, A1, 'font-weight="900"', 4);
      lines = both((r) => band(r, 11, `stroke="${A2}" stroke-width="${S(24)}"`) + band(r, 11, `stroke="#fde047" stroke-width="${S(12)}" stroke-dasharray="0 ${S(28)}" stroke-linecap="round"`) + band(r, 11, `stroke="#ffffff" stroke-width="${S(5)}" stroke-dasharray="0 ${S(28)}" stroke-linecap="round"`) + band(r, 25, `stroke="${A1}" stroke-width="${S(3)}"`));
    } else if (st === 'loykrathong') {
      shape = 'leaf'; rad = 60;
      deco += circ(g.W * .82, g.H * .14, S(64), `fill="#fef9c3" fill-opacity=".9"`) + scatter(30, 8900, g.W, g.H * .6, (x, y, k) => circ(x, y, S(1.5 + k * 2), `fill="#ffffff" fill-opacity=".7"`))
        + [0.74, 0.82, 0.9].map((f) => `<path d="M0 ${mkR(g.H * f)}Q${mkR(g.W * .25)} ${mkR(g.H * f - S(14))} ${mkR(g.W * .5)} ${mkR(g.H * f)}T${mkR(g.W)} ${mkR(g.H * f)}" fill="none" stroke="#60a5fa" stroke-opacity=".4" stroke-width="${S(3)}"/>`).join('');
      const krathong = (x, y, sz) => `<path d="M${mkR(x - sz)} ${mkR(y)}Q${mkR(x)} ${mkR(y + sz * .7)} ${mkR(x + sz)} ${mkR(y)}Z" fill="#16a34a"/>`
        + [-0.6, -0.2, 0.2, 0.6].map(o2 => `<path d="M${mkR(x + o2 * sz - sz * .22)} ${mkR(y)}L${mkR(x + o2 * sz)} ${mkR(y - sz * .55)}L${mkR(x + o2 * sz + sz * .22)} ${mkR(y)}Z" fill="${A2}"/>`).join('')
        + rr(x - sz * .05, y - sz * .9, sz * .1, sz * .45, `fill="#fef3c7"`) + `<ellipse cx="${mkR(x)}" cy="${mkR(y - sz)}" rx="${mkR(sz * .07)}" ry="${mkR(sz * .14)}" fill="${A1}"/>`;
      deco += scatter(6, 8950, g.W, g.H * .16, (x, y, k) => krathong(x, g.H * .78 + y, S(44 + k * 30)));
      const lw = lab(28, 3, 80);
      badge = pill(hx, hy, lw, S(56), `fill="#1e3a8a" stroke="${A1}" stroke-width="${S(3)}"`) + word(28, A1, 'font-weight="700"', 3);
      lines = both((r) => band(r, 6, `stroke="${A1}" stroke-width="${S(4)}"`) + band(r, 15, `stroke="${A1}" stroke-width="${S(1.5)}"`)
        + corners(r, 12, (x, y, sx, sy, i) => i % 2 ? '' : [-38, 0, 38].map(a => `<ellipse cx="${mkR(x)}" cy="${mkR(y - S(14))}" rx="${S(9)}" ry="${S(20)}" transform="rotate(${a} ${mkR(x)} ${mkR(y + S(4))})" fill="#f472b6" stroke="#fbcfe8" stroke-width="${S(1.5)}"/>`).join('') + circ(x, y + S(4), S(5), `fill="${A1}"`)));
    }
    return { holeD, rad, fill, defs, deco, lines, ink, badge, hx, hy, anims };
  }
  // The label's width is first guessed from its letters; fonts differ (bold, italic, the owner's own font), so once the
  // frame is on the page this measures the real words, one time per draw (and again when a font finishes loading):
  // words that would poke out of their frame are squeezed to fit exactly, and sliding words slide their real length.
  let mkFitT = 0;
  function mkFitLabels() {
    mkFitT = 0;
    document.querySelectorAll('.mk-svg text[data-mkfit]').forEach(t => {
      const room = Number(t.dataset.mkfit) || 0; if (!room) return;
      t.removeAttribute('textLength'); t.removeAttribute('lengthAdjust');
      let len = 0; try { len = t.getComputedTextLength(); } catch (e) { return; }
      if (!(len > 0)) return;
      const mq = t.closest('.mk-marq, .mk-marq-still');
      if (mq && mq.classList.contains('mk-marq-still')) {   // judged short earlier (maybe before its font loaded): slide again if it no longer fits
        if (!mq.dataset.mkanc || len <= room - 1) return;
        mq.classList.remove('mk-marq-still'); mq.classList.add('mk-marq'); mq.style.animation = ''; mq.style.transform = '';
      }
      if (mq) {
        if (len <= room - 1) { mq.style.animation = 'none'; const k = mq.dataset.mkanc === 'middle' ? 0.5 : mq.dataset.mkanc === 'end' ? 1 : 0; mq.style.transform = `translateX(${((room - len) * k).toFixed(1)}px)`; mq.classList.remove('mk-marq'); mq.classList.add('mk-marq-still'); return; }   // it fits after all: stand still, centred
        const gap = Number(mq.dataset.mkgap) || 24, spd = Number(mq.dataset.mkspd) || 55, to = -(len + gap);
        if (Math.abs(parseFloat(mq.style.getPropertyValue('--mt')) - to) > 1) { mq.style.setProperty('--mt', to.toFixed(1) + 'px'); mq.style.animationDuration = ((room + len + gap) / spd).toFixed(1) + 's'; }
      } else if (len > room) { t.setAttribute('textLength', room.toFixed(1)); t.setAttribute('lengthAdjust', 'spacingAndGlyphs'); }
    });
  }
  function mkFitSoon() { if (!mkFitT) mkFitT = setTimeout(mkFitLabels, 40); }
  try { if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', () => { if (document.querySelector('.mk-svg text[data-mkfit]')) mkFitSoon(); }); } catch (e) { /* old browser */ }
  function mkSvg(w, W, H, editor) {
    mkFitSoon();
    const o = mkOpts(w), g = mkGeo(o, W, H), id = 'mk' + String(w.id || 'x').replace(/[^a-zA-Z0-9]/g, '');
    const p = mkStyleParts(o.style, o, g, id), s = g.s;
    const frame = `M0 0H${W}V${H}H0Z` + p.holeD(g.game, p.rad) + (g.cam ? p.holeD(g.cam, p.rad) : '');
    const bfx = mkTextFx(o.bts, s, id + 'tb'), ifx = mkTextFx(o.its, s, id + 'ti');
    let badge = p.badge;
    if (bfx.a) {   // the owner's font / colour / stroke / shadow replace the style's own on the label words
      const set = [...bfx.a.matchAll(/\s([a-z-]+)="/g)].map(m => m[1]);
      badge = badge.replace(/<text\b([^>]*)>/g, (m, at) => `<text${set.reduce((x, k) => x.replace(new RegExp('\\s' + k + '="[^"]*"', 'g'), ''), at)}${bfx.a}>`);
    }
    let deco = p.deco, lines = p.lines;
    // the style's other words (chat header and so on): the label's look, then their own look on top of it
    const wfx = mkTextFx(o.wts, s, id + 'tw');
    for (const fx of [bfx, wfx]) {
      if (!fx.a) continue;
      const set = [...fx.a.matchAll(/\s([a-z-]+)="/g)].map(m => m[1]);
      const own = (str) => str.replace(/<text\b([^>]*\bdata-mkw\b[^>]*)>/g, (m, at) => `<text${set.reduce((x, k) => x.replace(new RegExp('\\s' + k + '="[^"]*"', 'g'), ''), at)}${fx.a}>`);
      deco = own(deco); lines = own(lines);
    }
    // the owner's picture fills the frame (cover), zoomed and moved with the sliders. Style tiles keep the style's own look.
    let bgImg = '';
    if (o.bg.url && W >= 400) {
      const iw = o.bg.iw || W, ih = o.bg.ih || H, sc = Math.max(W / iw, H / ih) * o.bg.zoom / 100, dw = iw * sc, dh = ih * sc;
      bgImg = `<image class="mk-bg-img" href="${o.bg.url}" x="${mkR((W - dw) * o.bg.x / 1000)}" y="${mkR((H - dh) * o.bg.y / 1000)}" width="${mkR(dw)}" height="${mkR(dh)}" preserveAspectRatio="${o.bg.iw ? 'none' : 'xMidYMid slice'}"/>`;
    }
    let guide = '';
    if (editor) {   // labels for the spaces: editor only
      const lab = (r, t, dashed) => (dashed ? `<rect x="${mkR(r.x)}" y="${mkR(r.y)}" width="${mkR(r.w)}" height="${mkR(r.h)}" rx="${mkR(10 * s)}" fill="none" stroke="${p.ink}" stroke-opacity=".45" stroke-width="${mkR(2 * s)}" stroke-dasharray="${mkR(10 * s)} ${mkR(8 * s)}"/>` : '')
        + `<text x="${mkR(r.x + r.w / 2)}" y="${mkR(r.y + r.h / 2)}" font-size="${mkR(Math.max(10, Math.min(34 * s, r.w / 9)))}" fill="${dashed ? p.ink : '#ffffff'}" fill-opacity="${dashed ? .55 : .8}" text-anchor="middle" dominant-baseline="middle" font-family="Kanit, sans-serif">${t}</text>`;
      guide = `<g class="mk-guide">` + lab(g.game, 'จอเกม ' + o.game) + (g.cam ? lab(g.cam, 'กล้อง ' + o.cam) : '') + (g.chat.h > 40 * s ? lab(g.chat, 'พื้นที่แชท / วิดเจ็ต', true) : '') + (g.strip ? lab(g.strip, 'พื้นที่ข้อความ', true) : '') + `</g>`;
    }
    const open = (cls) => `<svg class="${cls}" viewBox="0 0 ${W} ${H}" width="100%" height="100%" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">`;
    const top = (o.badgeOn && badge ? `<g class="mk-badge" data-i18n-skip transform="translate(${mkR(o.bx == null ? 0 : o.bx / 1000 * W - p.hx)} ${mkR(o.by == null ? 0 : o.by / 1000 * H - p.hy)})">${badge}</g>` : '')
      + mkIconsSvg(o, W, H, s, ifx, id) + guide;
    const base = open('mk-svg') + `<defs>${p.defs}${bfx.def}${wfx.def}${ifx.def}<clipPath id="${id}c"><path d="${frame}" clip-rule="evenodd"/></clipPath></defs>`
      + `<path d="${frame}" fill-rule="evenodd" fill="${p.fill}"/>`
      + `<g clip-path="url(#${id}c)">${bgImg || deco}${lines}</g>`;
    if (!p.anims.length || bgImg) return base + top + `</svg>`;   // the owner's picture replaces the style's patterns, moving ones too
    // moving layers sit between the frame and the label / icons. Style tiles and "patterns still" draw them standing still.
    const still = W < 400 || w.maskAnim === false;
    const pc = (v, t) => (v / t * 100).toFixed(3) + '%';
    const layers = p.anims.map((a) => {
      const r = a.r, dir = { down: 'y', up: 'y', left: 'x', right: 'x' }[a.kind] || '', one = a.body(r.w, r.h, r);
      let inner = one;   // a sliding pattern is drawn 4 times end to end, so the loop has no seam
      if (dir) { inner = ''; for (let k = -1; k <= 2; k++) inner += `<g transform="translate(${dir === 'x' ? mkR(k * r.w) : 0} ${dir === 'y' ? mkR(k * r.h) : 0})">${one}</g>`; }
      const fm = a.fade ? `linear-gradient(${a.fade === 'x' ? 90 : 180}deg,transparent,#000 18%,#000 82%,transparent)` : '';
      return `<div class="mk-anim" style="left:${pc(r.x, W)};top:${pc(r.y, H)};width:${pc(r.w, W)};height:${pc(r.h, H)}${fm ? `;-webkit-mask-image:${fm};mask-image:${fm}` : ''}">`
        + `<svg class="mk-a mk-a-${a.kind}${still ? ' mk-a-still' : ''}" viewBox="0 0 ${mkR(dir === 'x' ? r.w * 2 : r.w)} ${mkR(dir === 'y' ? r.h * 2 : r.h)}" preserveAspectRatio="none" `
        + `style="width:${dir === 'x' ? 200 : 100}%;height:${dir === 'y' ? 200 : 100}%;animation-duration:${a.dur}s;animation-delay:${a.delay ? -a.delay : 0}s" xmlns="http://www.w3.org/2000/svg">${inner}</svg></div>`;
    }).join('');
    return base + `</svg>` + layers + open('mk-svg mk-top') + top + `</svg>`;
  }
  function renderMask(w) {
    const W = Math.max(40, Math.round(Number(w.width) || 1920)), H = Math.max(24, Math.round(Number(w.height) || 1080));
    const editor = !!document.getElementById('composerCanvasStage');
    const o = mkOpts(w);   // load the chosen Google fonts
    if (o.badgeOn && o.bts.font) ensureWebFont(o.bts.font);
    if (Object.values(o.icons).some(q => String(q.text || '').trim())) ensureWebFont(o.its.font);
    Object.values(o.icons).forEach(q => { if (q.tOwn && q.tFont && String(q.text || '').trim()) ensureWebFont(q.tFont); });
    if (o.wts.font) ensureWebFont(o.wts.font);
    return `<div class="composer-widget-inner widget-type-mask mk-host">${mkSvg(w, W, H, editor)}</div>`;
  }
  // where the holes are on the 1920×1080 screen (for placing the game and camera sources in OBS)
  function mkSpaces(w) {
    const o = mkOpts(w), g = mkGeo(o, Math.round(Number(w.width) || 1920), Math.round(Number(w.height) || 1080));
    const r = (q) => q ? { x: Math.round((Number(w.x) || 0) + q.x), y: Math.round((Number(w.y) || 0) + q.y), w: Math.round(q.w), h: Math.round(q.h) } : null;
    return { game: r(g.game), cam: r(g.cam), chat: r(g.chat), strip: r(g.strip) };
  }
  window.BP3MaskSpaces = (id) => { const w = (getActivePage()?.widgets || []).find(x => String(x.id) === String(id)); return w ? mkSpaces(w) : null; };
  // an X / Y pair of 0–1000 position sliders (shown in %), side by side
  function mkXY(idx, idy, vx, vy, attr = '') {
    const one = (id, label, v) => `<label class="mk-xy-one"><span class="mk-xy-lab">${label}</span><input type="range" class="cwc-slider" id="${id}" ${attr} min="0" max="1000" value="${Math.round(v)}"><span class="cwc-slider-val">${(Math.round(v) / 10).toFixed(1)}%</span></label>`;
    return `<div class="mk-xy">${one(idx, 'X', vx)}${one(idy, 'Y', vy)}</div>`;
  }
  function mkFontOpts(cur, autoLabel) {
    const gm = BP3_GAMING_FONTS, gen = BP3_WEB_FONTS.filter(f => !gm.includes(f));
    const one = (f) => `<option value="${f}" ${cur === f ? 'selected' : ''}>${f}</option>`;
    return (autoLabel ? `<option value="" ${cur ? '' : 'selected'}>${autoLabel}</option>` : '')
      + `<optgroup label="ฟอนต์ไทย และทั่วไป">${gen.map(one).join('')}</optgroup><optgroup label="ฟอนต์เกมมิ่ง ภาษาอังกฤษ">${gm.map(one).join('')}</optgroup>`;
  }
  // font, colour, stroke and shadow for one text (p = id prefix)
  function mkTextCtl(p, ts, shownColor, autoFont, extra = '') {
    const sl = (id, min, max, step, v) => `<div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="${id}" min="${min}" max="${max}" step="${step}" value="${v}"><span class="cwc-slider-val">${v}px</span></div>`;
    return `<div class="mk-txt" id="${p}Txt">
              <div class="mk-row"><span class="mk-lab">ฟอนต์</span><select class="cwc-select mk-font" id="${p}Font">${mkFontOpts(ts.font, autoFont)}</select>
                <div class="cwc-color-wrap" title="สีตัวอักษร"><input type="color" class="cwc-color-pick" id="${p}Color" value="${shownColor}"></div>
                <button type="button" class="mk-small-btn" id="${p}ColorReset" title="กลับสีเดิม"${ts.ownColor ? '' : ' disabled'}>↺</button></div>
              ${extra}
              <div class="mk-row mk-fx${ts.stroke ? ' on' : ''}"><label class="mk-chk"><input type="checkbox" id="${p}Stroke" ${ts.stroke ? 'checked' : ''}><span>ขอบ</span></label>
                ${sl(p + 'StrokeW', 1, 8, 0.5, ts.sw)}<div class="cwc-color-wrap" title="สีขอบ"><input type="color" class="cwc-color-pick" id="${p}StrokeC" value="${ts.sc}"></div></div>
              <div class="mk-row mk-fx${ts.shadow ? ' on' : ''}"><label class="mk-chk"><input type="checkbox" id="${p}Shadow" ${ts.shadow ? 'checked' : ''}><span>เงา</span></label>
                ${sl(p + 'ShadowB', 0, 20, 1, ts.sb)}<div class="cwc-color-wrap" title="สีเงา"><input type="color" class="cwc-color-pick" id="${p}ShadowC" value="${ts.shc}"></div></div>
            </div>`;
  }
  // binds the controls mkTextCtl made (p = id prefix) to the widget's keys (key + Font / Color / Stroke ...)
  function mkBindText(w, p, key, commit, live, save) {
    const $ = (id) => document.getElementById(id);
    $(p + 'Font')?.addEventListener('change', (e) => { if (e.target.value) w[key + 'Font'] = e.target.value; else delete w[key + 'Font']; commit(false); });
    $(p + 'Color')?.addEventListener('input', (e) => { w[key + 'Color'] = e.target.value; const r = $(p + 'ColorReset'); if (r) r.disabled = false; live(); });
    $(p + 'Color')?.addEventListener('change', () => save());
    $(p + 'ColorReset')?.addEventListener('click', () => { delete w[key + 'Color']; commit(true); });
    ['Stroke', 'Shadow'].forEach(f => $(p + f)?.addEventListener('change', (e) => { w[key + f] = !!e.target.checked; e.target.closest('.mk-fx')?.classList.toggle('on', e.target.checked); commit(false); }));
    ['StrokeW', 'ShadowB'].forEach(f => {
      $(p + f)?.addEventListener('input', (e) => { w[key + f] = Number(e.target.value); const v = e.target.parentElement.querySelector('.cwc-slider-val'); if (v) v.textContent = e.target.value + 'px'; live(); });
      $(p + f)?.addEventListener('change', () => save());
    });
    ['StrokeC', 'ShadowC'].forEach(f => {
      $(p + f)?.addEventListener('input', (e) => { w[key + f] = e.target.value; live(); });
      $(p + f)?.addEventListener('change', () => save());
    });
  }
  function mkSettingsHtml(w) {
    const o = mkOpts(w);
    const opt = (list, cur) => list.map(([v, n]) => `<option value="${v}" ${cur === v ? 'selected' : ''}>${n}</option>`).join('');
    const page = Math.floor(MK_STYLES.findIndex(x => x[0] === o.style) / MK_PER_PAGE), pages = Math.ceil(MK_STYLES.length / MK_PER_PAGE);
    const tiles = MK_STYLES.map(([id, name], i) => `
              <button type="button" class="pi-style-tile mk-style-tile${o.style === id ? ' active' : ''}" data-mk-style="${id}" data-mk-page="${Math.floor(i / MK_PER_PAGE)}" style="${Math.floor(i / MK_PER_PAGE) === page ? '' : 'display:none;'}" title="${name}">
                <span class="mk-tile-stage">${mkSvg({ ...w, id: 'tile' + id, maskStyle: id, maskA1: w.maskA1, maskA2: w.maskA2, maskBase: w.maskStyle === id ? w.maskBase : undefined }, 320, 180, false)}</span>
                <span class="pi-tile-name">${name}</span>
              </button>`).join('');
    const sw = MK_TONES.map(([a, b], i) => `<button type="button" class="mk-tone${o.a1 === a && o.a2 === b ? ' active' : ''}" data-mk-tone="${i}" style="background:linear-gradient(135deg,${a},${b})" title="${a} / ${b}"></button>`).join('');
    const W0 = Math.round(Number(w.width) || 1920), H0 = Math.round(Number(w.height) || 1080), g0 = mkGeo(o, W0, H0);
    const bd = { x: (g0.panel.x + g0.panel.w / 2) / W0 * 1000, y: (g0.panel.y + 58 * g0.s) / H0 * 1000 };   // where the label sits by default
    const sp = mkSpaces(w), line = (label, q) => q ? `<div class="mk-space"><span>${label}</span><code>x ${q.x}  y ${q.y}  ·  ${q.w} × ${q.h}</code></div>` : '';
    const picked = MK_ICONS.filter(([k]) => o.icons[k]);
    if (!o.icons[MK_UI.edit]) MK_UI.edit = picked.length ? picked[picked.length - 1][0] : '';
    const ed = MK_ICONS.find(([k]) => k === MK_UI.edit);
    const styleName = (MK_STYLES.find(x => x[0] === o.style) || [, ''])[1];
    const sec = (key, title, sum, body) => `
        <div class="comp-card-section mk-sec${MK_UI.open === key ? ' open' : ''}" data-mk-sec="${key}">
          <button type="button" class="comp-card-header mk-acc" data-mk-acc="${key}"><span class="comp-card-title">${title}</span><span class="mk-acc-sum">${sum}</span><span class="mk-acc-arrow">▾</span></button>
          <div class="comp-card-body">${body}</div>
        </div>`;
    return sec('style', '🖼 สไตล์หน้ากาก', piEsc(styleName), `<div class="pi-style-grid mk-style-grid" id="mkStyleGrid">${tiles}</div>
            <div class="pi-pager" id="mkPager">${Array.from({ length: pages }, (_, p) => `<button type="button" class="pi-page-btn${p === page ? ' active' : ''}" data-mk-goto="${p}">${p + 1}</button>`).join('')}</div>
            ${mkStyleParts(o.style, o, g0, 'x').anims.length && !o.bg.url ? `<div class="comp-field-row"><span class="comp-field-label">ลวดลายขยับช้าๆ</span><label class="cwc-switch" title="ปิดไว้ ลวดลายจะหยุดนิ่ง"><input type="checkbox" id="mkAnim" ${w.maskAnim !== false ? 'checked' : ''}><span class="cwc-switch-slider"></span></label></div>` : ''}`)
      + sec('layout', '📐 การจัดวาง', `${o.side === 'left' ? 'ซ้าย' : 'ขวา'} · ${o.game} · ${o.camOn ? o.cam : 'ไม่มีกล้อง'}`, `
            <div class="mk-grid2">
              <label class="mk-mini"><span>แผงด้านข้าง</span><select class="cwc-select" id="mkSide">${opt([['right', 'ด้านขวา'], ['left', 'ด้านซ้าย']], o.side)}</select></label>
              <label class="mk-mini"><span>จอเกม</span><select class="cwc-select" id="mkGame">${opt([['16:9', '16:9'], ['4:3', '4:3']], o.game)}</select></label>
            </div>
            <div class="comp-field-row"><span class="comp-field-label">ช่องเว็บแคม</span><label class="cwc-switch"><input type="checkbox" id="mkCamOn" ${o.camOn ? 'checked' : ''}><span class="cwc-switch-slider"></span></label>
              <span id="mkCamRow" style="${o.camOn ? '' : 'display:none;'}"><select class="cwc-select" id="mkCam" title="ช่องกล้อง">${opt([['1:1', '1:1'], ['4:3', '4:3'], ['16:9', '16:9']], o.cam)}</select></span></div>
            <div class="mk-row"><span class="mk-lab">ความสูงช่องแชท</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="mkChatH" min="15" max="100" value="${o.chatH}"><span class="cwc-slider-val">${o.chatH}%</span></div>
              <button type="button" class="mk-small-btn" id="mkChatReset" title="สูงเต็มพื้นที่"${o.chatH < 100 || o.chatY ? '' : ' disabled'}>↺</button></div>
            <div class="mk-row" id="mkChatYRow" style="${o.chatH < 100 ? '' : 'display:none;'}"><span class="mk-lab">ตำแหน่งช่องแชท</span><span class="mk-lab">บน</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="mkChatY" min="0" max="1000" value="${o.chatY}"></div><span class="mk-lab">ล่าง</span></div>`)
      + sec('badge', '🏷 ป้ายข้อความ', o.badgeOn ? (o.bblank ? 'ป้ายว่าง' : piEsc(o.btext || MK_BADGE_TEXT[o.style] || 'LIVE')) : 'ปิด', `
            <div class="comp-field-row"><span class="comp-field-label">แสดงป้าย</span><label class="cwc-switch"><input type="checkbox" id="mkBadgeOn" ${o.badgeOn ? 'checked' : ''}><span class="cwc-switch-slider"></span></label></div>
            <div id="mkBadgeBox" style="${o.badgeOn ? '' : 'display:none;'}">
              <div class="mk-row"><input type="text" class="cwc-input" id="mkBadgeText" data-i18n-own maxlength="80" value="${piEsc(o.bblank ? '' : (o.btext || MK_BADGE_TEXT[o.style] || 'LIVE'))}" placeholder="ป้ายว่าง" title="ข้อความบนป้าย ลบให้ว่าง ป้ายจะเป็นช่องเปล่า"><button type="button" class="mk-small-btn" id="mkBadgeTextReset" style="flex:none;white-space:nowrap;width:auto;padding:0 10px;" title="ใช้คำเดิมของสไตล์"${w.maskBadgeText != null || w.maskBadgeBlank ? '' : ' disabled'}>คำเดิม</button><button type="button" class="mk-small-btn" id="mkBadgeReset" title="กลับตำแหน่งเดิม">↺</button></div>
              <div class="comp-field-row"><span class="comp-field-label">ข้อความยาวเลื่อนวิ่งช้าๆ</span><label class="cwc-switch" title="ปิดไว้ ข้อความยาวจะย่อให้พอดีกรอบ"><input type="checkbox" id="mkBadgeMarquee" ${o.marquee ? 'checked' : ''}><span class="cwc-switch-slider"></span></label></div>
              ${mkXY('mkBadgeX', 'mkBadgeY', o.bx == null ? bd.x : o.bx, o.by == null ? bd.y : o.by)}
              ${mkTextCtl('mkB', o.bts, o.bts.color || '#ffffff', 'ตามสไตล์')}
            </div>
            ${(MK_WORDS[o.style] || []).length ? `<div class="mk-words" id="mkWords"><div class="mk-picked-lab">คำอื่นในสไตล์นี้ · เว้นว่างไว้ จะไม่แสดงคำนั้น</div>
              ${MK_WORDS[o.style].map(([k, n, d]) => `<div class="mk-row"><span class="mk-lab mk-word-lab">${n}</span><input type="text" class="cwc-input" data-mk-word="${k}" data-i18n-own maxlength="30" value="${piEsc(o.words[k] == null ? d : o.words[k])}" placeholder="ไม่แสดง"><button type="button" class="mk-small-btn" data-mk-word-reset="${k}" title="กลับคำเดิม"${o.words[k] == null ? ' disabled' : ''}>↺</button></div>`).join('')}
              <div class="mk-picked-lab">รูปแบบคำเหล่านี้</div>${mkTextCtl('mkW', o.wts, o.wts.color || '#ffffff', 'ตามป้าย')}</div>` : ''}`)
      + sec('icons', '✨ ไอคอนตกแต่ง', picked.length ? `${picked.length} ไอคอน` : 'ยังไม่มี', `
            <div class="mk-tabs" id="mkIconTabs">${MK_ICON_TABS.map(([k, n]) => `<button type="button" class="mk-tab${MK_UI.tab === k ? ' active' : ''}" data-mk-tab="${k}">${n}</button>`).join('')}</div>
            <div class="mk-icons" id="mkIcons">${MK_ICONS.map(ic => `<button type="button" class="mk-icon-chip${o.icons[ic[0]] ? ' active' : ''}" data-mk-icon="${ic[0]}" data-mk-cat="${ic[3]}" title="${ic[1]}" style="${ic[3] === MK_UI.tab ? '' : 'display:none;'}">${mkIconSvg(ic, 20)}</button>`).join('')}</div>
            <div class="mk-row"><span class="mk-lab">สีทุกไอคอน</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="mkIconColor" value="${o.iconColor}"></div>
              <span class="mk-lab">ขนาด</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="mkIconSize" min="16" max="160" value="${o.iconSize}"><span class="cwc-slider-val" id="mkIconSizeVal">${o.iconSize}px</span></div></div>
            ${picked.length ? `<div class="mk-picked-lab">ใส่แล้ว · กดเลือกเพื่อย้ายตำแหน่ง</div>
            <div class="mk-picked" id="mkIconPicked">${picked.map(ic => `<button type="button" class="mk-pick${ic[0] === MK_UI.edit ? ' active' : ''}" data-mk-pick="${ic[0]}" title="${ic[1]}">${mkIconSvg(ic, 18, o.icons[ic[0]].color || o.iconColor)}</button>`).join('')}</div>
            <div class="mk-edit" id="mkIconEdit"><div class="mk-row"><span class="mk-edit-name">${ed ? mkIconSvg(ed, 16, o.icons[ed[0]].color || o.iconColor) + ' ' + ed[1] : ''}</span>
                ${ed ? `<span class="mk-lab">สีไอคอนนี้</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="mkIconOwnColor" data-mk-k="${ed[0]}" value="${o.icons[ed[0]].color || o.iconColor}"></div>
                <button type="button" class="mk-small-btn" id="mkIconOwnReset" data-mk-k="${ed[0]}" title="ใช้สีเดียวกับทุกไอคอน"${o.icons[ed[0]].color ? '' : ' disabled'}>↺</button>` : ''}
                <button type="button" class="mk-small-btn" id="mkIconDel" title="เอาออก">✕</button></div>
              ${ed ? mkXY('mkIconX', 'mkIconY', o.icons[ed[0]].x, o.icons[ed[0]].y, `data-mk-k="${ed[0]}"`) : ''}
              ${ed ? `<div class="mk-row"><input type="text" class="cwc-input" id="mkIconText" data-i18n-own data-mk-k="${ed[0]}" maxlength="40" value="${piEsc(o.icons[ed[0]].text || '')}" placeholder="ข้อความข้างไอคอน ไม่ใส่ก็ได้">
                <div class="mk-seg" id="mkIconPos">${MK_TEXT_POS.map(([v, n]) => `<button type="button" class="mk-seg-btn${(o.icons[ed[0]].pos || 'right') === v ? ' active' : ''}" data-mk-pos="${v}">${n}</button>`).join('')}</div></div>` : ''}
              ${ed && String(o.icons[ed[0]].text || '').trim() ? (() => { const q = o.icons[ed[0]], st = q.tOwn ? mkIconTextStyle(o, q) : { ...o.its };
                return `<button type="button" class="mk-sub${MK_UI.itxt ? ' open' : ''}" id="mkI1Btn"><span>🔤 ข้อความของไอคอนนี้${q.tOwn ? ' · ปรับเอง' : ''}</span><span class="mk-acc-arrow">▾</span></button>
              <div id="mkI1Wrap" data-mk-k="${ed[0]}" style="${MK_UI.itxt ? '' : 'display:none;'}">${mkTextCtl('mkI1', st, st.color, '', `<div class="mk-row"><span class="mk-lab">ขนาด</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="mkI1Size" min="10" max="120" value="${st.size}"><span class="cwc-slider-val">${st.size}px</span></div></div>`)}
                <div class="mk-row"><button type="button" class="mk-small-btn" id="mkI1Reset"${q.tOwn ? '' : ' disabled'}>↺ ใช้แบบเดียวกับทุกไอคอน</button></div></div>`; })() : ''}</div>
            ${picked.some(([k]) => String(o.icons[k].text || '').trim()) ? `<button type="button" class="mk-sub${MK_UI.txt ? ' open' : ''}" id="mkTTxtBtn"><span>🔤 รูปแบบข้อความทุกไอคอน</span><span class="mk-acc-arrow">▾</span></button>
            <div id="mkTTxtWrap" style="${MK_UI.txt ? '' : 'display:none;'}">${mkTextCtl('mkT', o.its, o.its.color, '', `<div class="mk-row"><span class="mk-lab">ขนาด</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="mkTSize" min="10" max="120" value="${o.its.size}"><span class="cwc-slider-val">${o.its.size}px</span></div></div>`)}</div>` : ''}` : '<div class="pi-hint">กดไอคอนเพื่อใส่ลงในหน้ากาก กดซ้ำเพื่อเอาออก</div>'}`)
      + sec('bg', '🌄 ภาพพื้นหลัง', o.bg.url ? 'ภาพของคุณ' : 'ตามสไตล์', `
            <div class="mk-row"><button type="button" class="mk-small-btn mk-bg-pick" id="mkBgPick">📂 เลือกภาพจากเครื่อง</button>${o.bg.url ? `<button type="button" class="mk-small-btn" id="mkBgClear" title="กลับไปใช้พื้นหลังของสไตล์">🗑 ลบภาพ</button>` : ''}</div>
            ${o.bg.url ? `<div class="mk-row"><span class="mk-lab">ซูม</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="mkBgZoom" min="100" max="400" value="${Math.round(o.bg.zoom)}"><span class="cwc-slider-val" id="mkBgZoomVal">${Math.round(o.bg.zoom)}%</span></div>
              <button type="button" class="mk-small-btn" id="mkBgReset" title="ซูมและตำแหน่งตั้งต้น">↺</button></div>
            ${mkXY('mkBgX', 'mkBgY', o.bg.x, o.bg.y)}` : `<div class="pi-hint">ภาพจะแทนพื้นหลังของสไตล์ เส้นกรอบ ป้ายข้อความ และไอคอนยังอยู่เหมือนเดิม</div>`}`)
      + sec('tone', '🎨 โทนสี', `<span class="mk-dot" style="background:${o.a1}"></span><span class="mk-dot" style="background:${o.a2}"></span><span class="mk-dot" style="background:${o.base}"></span>`, `
            <div class="mk-tones" id="mkTones">${sw}</div>
            <div class="mk-row mk-colors">
              <label class="mk-mini"><span>สีหลัก</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="mkA1" value="${o.a1}"></div></label>
              <label class="mk-mini"><span>สีรอง</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="mkA2" value="${o.a2}"></div></label>
              <label class="mk-mini"><span>สีพื้นกรอบ</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="mkBase" value="${o.base}"></div></label>
              <button type="button" class="mk-small-btn" id="mkResetTone" title="ใช้สีตั้งต้นของสไตล์">↺</button>
            </div>`)
      + sec('spots', '📍 ตำแหน่งช่องบนจอ', sp.game ? `${sp.game.w} × ${sp.game.h}` : '', `
            ${line('จอเกม', sp.game)}${line('กล้อง', sp.cam)}${line('พื้นที่แชท / วิดเจ็ต', sp.chat)}${line('พื้นที่ข้อความ', sp.strip)}
            <div class="pi-hint">ช่องจอเกมและช่องกล้องเป็นช่องทะลุ ใน OBS ให้วาง Browser Source ของหน้านี้ไว้บนสุด แล้ววางเกมและกล้องไว้ด้านล่าง ใช้ตัวเลขนี้จัดให้อยู่ใต้ช่องพอดี ในหน้านี้หน้ากากที่เพิ่มใหม่จะอยู่เลเยอร์ล่างสุดให้เอง แชทและวิดเจ็ตอื่นจึงขึ้นทับบนแผงได้ ป้ายบอกช่องเห็นเฉพาะในหน้านี้ ไม่ขึ้นบนจอ OBS</div>`);
  }
  function mkBindSettings(w, redraw, save) {
    const commit = (panel) => { redraw(); save(); if (panel) renderWidgetCustomizerPanel(w.id); };
    const $ = (id) => document.getElementById(id);
    document.querySelectorAll('#mkStyleGrid [data-mk-style]').forEach(b => b.addEventListener('click', () => {
      if (w.maskStyle !== b.dataset.mkStyle) { w.maskStyle = b.dataset.mkStyle; delete w.maskBase; }   // the frame colour follows the new style
      commit(true);
    }));
    document.querySelectorAll('#mkPager [data-mk-goto]').forEach(b => b.addEventListener('click', () => {
      document.querySelectorAll('#mkStyleGrid [data-mk-style]').forEach(t => { t.style.display = t.dataset.mkPage === b.dataset.mkGoto ? '' : 'none'; });
      document.querySelectorAll('#mkPager .pi-page-btn').forEach(x => x.classList.toggle('active', x === b));
    }));
    const sel = (id, key) => $(id)?.addEventListener('change', (e) => { w[key] = e.target.value; commit(true); });
    sel('mkSide', 'maskSide'); sel('mkGame', 'maskGame'); sel('mkCam', 'maskCam');
    $('mkCamOn')?.addEventListener('change', (e) => { w.maskCamOn = !!e.target.checked; commit(true); });
    // sliders and typing redraw at most once a frame, and save when let go
    let raf = 0; const live = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; redraw(); }); };
    document.querySelectorAll('[data-mk-acc]').forEach(b => b.addEventListener('click', () => {
      const k = b.dataset.mkAcc; MK_UI.open = MK_UI.open === k ? '' : k;
      document.querySelectorAll('.mk-sec').forEach(x => x.classList.toggle('open', x.dataset.mkSec === MK_UI.open));
    }));
    const showVal = (el) => { const v = el.parentElement?.querySelector('.cwc-slider-val'); if (v) v.textContent = (Number(el.value) / 10).toFixed(1) + '%'; };
    $('mkBadgeOn')?.addEventListener('change', (e) => { w.maskBadgeOn = !!e.target.checked; commit(true); });
    $('mkBadgeText')?.addEventListener('input', (e) => { w.maskBadgeText = e.target.value.slice(0, 80); w.maskBadgeBlank = !w.maskBadgeText.trim(); live(); });
    $('mkBadgeMarquee')?.addEventListener('change', (e) => { w.maskBadgeMarquee = !!e.target.checked; commit(false); });
    $('mkAnim')?.addEventListener('change', (e) => { w.maskAnim = !!e.target.checked; commit(false); });
    // background picture: pick a file, import it into the app, keep its size for the zoom / X / Y sums
    $('mkBgPick')?.addEventListener('click', (ev) => {
      const doc = ev.currentTarget.ownerDocument, en = !!(window.BP3I18N && window.BP3I18N.lang === 'en');
      const picker = doc.createElement('input'); picker.type = 'file'; picker.accept = 'image/*'; picker.hidden = true; doc.body.append(picker);
      picker.onchange = async () => {
        try {
          const file = picker.files[0]; if (!file) return;
          if (!file.type.startsWith('image/')) throw Error(en ? 'Please choose a picture file' : 'กรุณาเลือกไฟล์รูปภาพ');
          const res = await fetch('/api/playroom/import', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'X-Filename': encodeURIComponent(file.name) }, body: file });
          const out = await res.json();
          if (!res.ok || !out.url) throw Error(out.error || (en ? 'Could not load the picture' : 'โหลดภาพไม่สำเร็จ'));
          const size = await new Promise((ok) => { const im = new Image(); im.onload = () => ok([im.naturalWidth, im.naturalHeight]); im.onerror = () => ok([0, 0]); im.src = out.url; });
          if (!size[0]) throw Error(en ? 'This picture cannot be shown' : 'ภาพนี้แสดงผลไม่ได้');
          Object.assign(w, { maskBgImg: out.url, maskBgW: size[0], maskBgH: size[1], maskBgZoom: 100, maskBgX: 500, maskBgY: 500 });
          commit(true);
        } catch (err) { compToast(err.message, '', 'err'); } finally { picker.remove(); }
      };
      picker.click();
    });
    $('mkBgClear')?.addEventListener('click', () => { ['maskBgImg', 'maskBgW', 'maskBgH', 'maskBgZoom', 'maskBgX', 'maskBgY'].forEach(k => delete w[k]); commit(true); });
    $('mkBgReset')?.addEventListener('click', () => { Object.assign(w, { maskBgZoom: 100, maskBgX: 500, maskBgY: 500 }); commit(true); });
    $('mkBgZoom')?.addEventListener('input', (e) => { w.maskBgZoom = Number(e.target.value); const v = $('mkBgZoomVal'); if (v) v.textContent = e.target.value + '%'; live(); });
    $('mkBgZoom')?.addEventListener('change', () => save());
    [['mkBgX', 'maskBgX'], ['mkBgY', 'maskBgY']].forEach(([id, key]) => {
      $(id)?.addEventListener('input', (e) => { w[key] = Number(e.target.value); showVal(e.target); live(); });
      $(id)?.addEventListener('change', () => save());
    });
    document.querySelectorAll('[data-mk-word]').forEach(inp => {
      inp.addEventListener('input', () => { w.maskWords = { ...(w.maskWords || {}), [inp.dataset.mkWord]: inp.value.slice(0, 30) }; const r = document.querySelector(`[data-mk-word-reset="${inp.dataset.mkWord}"]`); if (r) r.disabled = false; live(); });
      inp.addEventListener('change', () => save());
    });
    document.querySelectorAll('[data-mk-word-reset]').forEach(b => b.addEventListener('click', () => {
      const m = { ...(w.maskWords || {}) }; delete m[b.dataset.mkWordReset]; w.maskWords = m; commit(true);
    }));
    $('mkBadgeText')?.addEventListener('change', () => { const r = $('mkBadgeTextReset'); if (r) r.disabled = false; save(); });
    $('mkBadgeTextReset')?.addEventListener('click', () => { delete w.maskBadgeText; delete w.maskBadgeBlank; commit(true); });
    // chat area: shorter, then moved between the top and the bottom of its room
    $('mkChatH')?.addEventListener('input', (e) => { w.maskChatH = Number(e.target.value); e.target.parentElement.querySelector('.cwc-slider-val').textContent = e.target.value + '%';
      const r = $('mkChatYRow'); if (r) r.style.display = w.maskChatH < 100 ? '' : 'none'; const b = $('mkChatReset'); if (b) b.disabled = false; live(); });
    $('mkChatH')?.addEventListener('change', () => save());
    $('mkChatY')?.addEventListener('input', (e) => { w.maskChatY = Number(e.target.value); const b = $('mkChatReset'); if (b) b.disabled = false; live(); });
    $('mkChatY')?.addEventListener('change', () => save());
    $('mkChatReset')?.addEventListener('click', () => { delete w.maskChatH; delete w.maskChatY; commit(true); });
    [['mkBadgeX', 'maskBadgeX'], ['mkBadgeY', 'maskBadgeY']].forEach(([id, key]) => {
      $(id)?.addEventListener('input', (e) => { w[key] = Number(e.target.value); showVal(e.target); live(); });
      $(id)?.addEventListener('change', () => save());
    });
    $('mkBadgeReset')?.addEventListener('click', () => { delete w.maskBadgeX; delete w.maskBadgeY; commit(true); });
    document.querySelectorAll('#mkIconTabs [data-mk-tab]').forEach(b => b.addEventListener('click', () => {
      MK_UI.tab = b.dataset.mkTab;
      document.querySelectorAll('#mkIconTabs .mk-tab').forEach(x => x.classList.toggle('active', x === b));
      document.querySelectorAll('#mkIcons [data-mk-icon]').forEach(x => { x.style.display = x.dataset.mkCat === MK_UI.tab ? '' : 'none'; });
    }));
    document.querySelectorAll('#mkIcons [data-mk-icon]').forEach(b => b.addEventListener('click', () => {
      const k = b.dataset.mkIcon, cur = mkIconList(w.maskIcons);
      if (cur[k]) delete cur[k];
      else {   // a newly ticked icon starts in the text area under the game, or under the label when there is none
        const W0 = Math.round(Number(w.width) || 1920), H0 = Math.round(Number(w.height) || 1080), g0 = mkGeo(mkOpts(w), W0, H0), n = Object.keys(cur).length;
        const sz = Math.max(16, Math.min(160, Number(w.maskIconSize) || 44)) * g0.s + 16 * g0.s;
        const x = g0.strip ? g0.strip.x + 40 * g0.s + (n % 12) * sz : g0.panel.x + 40 * g0.s + (n % 5) * sz;
        const y = g0.strip ? g0.strip.y + g0.strip.h - 40 * g0.s - Math.floor(n / 12) * sz : g0.panel.y + 150 * g0.s + Math.floor(n / 5) * sz;
        cur[k] = { x: Math.round(Math.min(W0, x) / W0 * 1000), y: Math.round(Math.min(H0, y) / H0 * 1000) };
        MK_UI.edit = k;
      }
      w.maskIcons = cur; commit(true);
    }));
    document.querySelectorAll('#mkIconPicked [data-mk-pick]').forEach(b => b.addEventListener('click', () => { MK_UI.edit = b.dataset.mkPick; commit(true); }));
    $('mkIconDel')?.addEventListener('click', () => { const cur = mkIconList(w.maskIcons); delete cur[MK_UI.edit]; w.maskIcons = cur; MK_UI.edit = ''; commit(true); });
    [['mkIconX', 'x'], ['mkIconY', 'y']].forEach(([id, axis]) => {
      $(id)?.addEventListener('input', (e) => { const k = e.target.dataset.mkK, cur = mkIconList(w.maskIcons); if (!cur[k]) return; cur[k][axis] = Number(e.target.value); w.maskIcons = cur; showVal(e.target); live(); });
      $(id)?.addEventListener('change', () => save());
    });
    $('mkIconColor')?.addEventListener('input', (e) => { w.maskIconColor = e.target.value; live(); });
    $('mkIconColor')?.addEventListener('change', () => commit(true));
    // one icon's own colour: only the chosen icon changes
    $('mkIconOwnColor')?.addEventListener('input', (e) => { const k = e.target.dataset.mkK, cur = mkIconList(w.maskIcons); if (!cur[k]) return; cur[k].color = e.target.value; w.maskIcons = cur; live(); });
    $('mkIconOwnColor')?.addEventListener('change', () => commit(true));
    $('mkIconOwnReset')?.addEventListener('click', (e) => { const k = e.currentTarget.dataset.mkK, cur = mkIconList(w.maskIcons); if (!cur[k]) return; delete cur[k].color; w.maskIcons = cur; commit(true); });
    $('mkIconSize')?.addEventListener('input', (e) => { w.maskIconSize = Number(e.target.value); const v = $('mkIconSizeVal'); if (v) v.textContent = e.target.value + 'px'; live(); });
    $('mkIconSize')?.addEventListener('change', () => save());
    document.querySelectorAll('#mkTones [data-mk-tone]').forEach(b => b.addEventListener('click', () => { const t = MK_TONES[Number(b.dataset.mkTone)]; w.maskA1 = t[0]; w.maskA2 = t[1]; commit(true); }));
    [['mkA1', 'maskA1'], ['mkA2', 'maskA2'], ['mkBase', 'maskBase']].forEach(([id, key]) => {
      $(id)?.addEventListener('input', (e) => { w[key] = e.target.value; live(); });
      $(id)?.addEventListener('change', () => commit(true));
    });
    $('mkResetTone')?.addEventListener('click', () => { delete w.maskA1; delete w.maskA2; delete w.maskBase; commit(true); });
    // text look: label (mkB -> maskBadge...) and icon captions (mkT -> maskIT...)
    mkBindText(w, 'mkB', 'maskBadge', commit, live, save); mkBindText(w, 'mkT', 'maskIT', commit, live, save);
    mkBindText(w, 'mkW', 'maskWord', commit, live, save);
    // one icon's caption look: any change makes it this icon's own (the rest still follows the shared look)
    const i1 = $('mkI1Wrap'), i1k = i1 && i1.dataset.mkK;
    if (i1k && w.maskIcons && w.maskIcons[i1k]) {
      const q = w.maskIcons[i1k];
      const mine = () => { if (!q.tOwn) { q.tOwn = true; const r = $('mkI1Reset'); if (r) r.disabled = false; } };
      i1.addEventListener('input', mine, true); i1.addEventListener('change', mine, true);
      mkBindText(q, 'mkI1', 't', commit, live, save);
      $('mkI1Size')?.addEventListener('input', (e) => { q.tSize = Number(e.target.value); e.target.parentElement.querySelector('.cwc-slider-val').textContent = e.target.value + 'px'; live(); });
      $('mkI1Size')?.addEventListener('change', () => save());
      $('mkI1Reset')?.addEventListener('click', () => { Object.keys(q).filter(k => /^t[A-Z]/.test(k)).forEach(k => delete q[k]); commit(true); });
    }
    $('mkI1Btn')?.addEventListener('click', (e) => {
      MK_UI.itxt = !MK_UI.itxt; e.currentTarget.classList.toggle('open', MK_UI.itxt);
      const b = $('mkI1Wrap'); if (b) b.style.display = MK_UI.itxt ? '' : 'none';
    });
    $('mkTSize')?.addEventListener('input', (e) => { w.maskITSize = Number(e.target.value); e.target.parentElement.querySelector('.cwc-slider-val').textContent = e.target.value + 'px'; live(); });
    $('mkTSize')?.addEventListener('change', () => save());
    // an icon's caption: typing redraws; the caption style controls appear once the first caption exists
    $('mkIconText')?.addEventListener('input', (e) => {
      const k = e.target.dataset.mkK, cur = mkIconList(w.maskIcons); if (!cur[k]) return;
      cur[k].text = e.target.value.slice(0, 40); if (!cur[k].text) delete cur[k].text; w.maskIcons = cur; live();
    });
    $('mkIconText')?.addEventListener('change', () => {
      const had = !!document.getElementById('mkTTxt'), has = Object.values(mkIconList(w.maskIcons)).some(q => String(q.text || '').trim());
      if (had !== has) { if (has) MK_UI.txt = true; commit(true); } else save();   // the first caption opens its look controls
    });
    $('mkTTxtBtn')?.addEventListener('click', (e) => {
      MK_UI.txt = !MK_UI.txt; e.currentTarget.classList.toggle('open', MK_UI.txt);
      const b = $('mkTTxtWrap'); if (b) b.style.display = MK_UI.txt ? '' : 'none';
    });
    document.querySelectorAll('#mkIconPos [data-mk-pos]').forEach(b => b.addEventListener('click', () => {
      const cur = mkIconList(w.maskIcons); if (!cur[MK_UI.edit]) return;
      cur[MK_UI.edit].pos = b.dataset.mkPos; w.maskIcons = cur;
      document.querySelectorAll('#mkIconPos .mk-seg-btn').forEach(x => x.classList.toggle('active', x === b)); commit(false);
    }));
  }
  // ══ Goal (type goal_bar, v3.124) ══
  // A bar towards a goal: donations (EasyDonate / Hiwdo) or subscribers (Twitch / Kick subs, YouTube members).
  // The server keeps running totals for each source (/api/goal-counts, goal_counts.json); each widget keeps the
  // totals from the moment its goal started (goalBase), so it counts what came in since then, even while OBS was
  // closed. Alert tests and demos never count. 20 bar styles; the only motion is the fill sliding once to a new total.
  const GL_STYLES = [
    ['neon', 'นีออน'], ['glass', 'กระจกใส'], ['candy', 'ลูกกวาด'], ['pixel', 'พิกเซลเกม'], ['esports', 'อีสปอร์ต'], ['minimal', 'มินิมอล'],
    ['gold', 'หรูหราทอง'], ['battery', 'แบตเตอรี่'], ['hp', 'หลอดเลือด RPG'], ['led', 'บล็อก LED'], ['cyber', 'ไซเบอร์พังก์'], ['liquid', 'ของเหลว'],
    ['sakura', 'ซากุระ'], ['comic', 'การ์ตูนป๊อป'], ['galaxy', 'กาแล็กซี่'], ['thermo', 'เทอร์โมมิเตอร์'], ['heart', 'หัวใจคาวาอี้'], ['racing', 'ธงแข่งรถ'],
    ['rainbow', 'สายรุ้ง'], ['slab', 'การ์ดตัวเลข'],
    ['chrome', 'โครเมียม'], ['wood', 'ลายไม้'], ['lava', 'ลาวา'], ['ice', 'น้ำแข็ง'], ['matcha', 'มัทฉะ'], ['retro', 'เรโทร 80s'],
    ['terminal', 'เทอร์มินัล'], ['blueprint', 'พิมพ์เขียว'], ['bubble', 'ฟองสบู่'], ['segment', 'สิบช่อง'], ['ruler', 'ไม้บรรทัด'], ['paper', 'สมุดโน้ต'],
    ['highlight', 'ปากกาเน้นข้อความ'], ['ribbon', 'ริบบิ้น'], ['capsule', 'แคปซูล'], ['knob', 'สไลเดอร์'], ['outline', 'เส้นขอบลายทาง'], ['halloween', 'ฮาโลวีน'],
    ['snow', 'หิมะคริสต์มาส'], ['ocean', 'คลื่นทะเล'], ['fire', 'เปลวไฟ'], ['arrow', 'ลูกศรพุ่ง'], ['steampunk', 'สตีมพังก์'], ['jelly', 'เยลลี่'],
    ['coffee', 'ลาเต้'], ['holo', 'โฮโลแกรม'], ['film', 'ฟิล์มหนัง'], ['vapor', 'เวเปอร์เวฟ'], ['bamboo', 'ไม้ไผ่'], ['thai', 'ลายไทย'],
    ['stars', 'ดาวเรียง'], ['coins', 'เหรียญทอง'], ['hud', 'จอ HUD'], ['chalk', 'กระดานชอล์ก'], ['sticker', 'สติกเกอร์'], ['cloud', 'ปุยเมฆ']
  ];
  const GL_PER_PAGE = 6;
  // each style's own colours: bar start, bar end, track, text
  const GL_TONE = {
    neon: ['#22d3ee', '#e040fb', '#0b0d1a', '#ffffff'], glass: ['#7dd3fc', '#c4b5fd', '#ffffff', '#ffffff'], candy: ['#fb7185', '#fbbf24', '#ffffff', '#ffffff'],
    pixel: ['#22c55e', '#a3e635', '#1b1033', '#ffffff'], esports: ['#38bdf8', '#f43f5e', '#0f172a', '#ffffff'], minimal: ['#ffffff', '#cbd5e1', '#374151', '#ffffff'],
    gold: ['#f5c542', '#b8860b', '#121735', '#fde68a'], battery: ['#22c55e', '#84cc16', '#0f172a', '#ffffff'], hp: ['#ef4444', '#f97316', '#2a0a0a', '#ffffff'],
    led: ['#22d3ee', '#3b82f6', '#0b1220', '#e0f2fe'], cyber: ['#fde047', '#ec4899', '#0d0d12', '#fde047'], liquid: ['#38bdf8', '#6366f1', '#0c1a2e', '#ffffff'],
    sakura: ['#f472b6', '#fbcfe8', '#fff1f5', '#ffffff'], comic: ['#ef4444', '#facc15', '#ffffff', '#ffffff'], galaxy: ['#a78bfa', '#22d3ee', '#0b0820', '#ffffff'],
    thermo: ['#ef4444', '#f59e0b', '#f1f5f9', '#ffffff'], heart: ['#f472b6', '#fb7185', '#fff1f5', '#ffffff'], racing: ['#ef4444', '#b91c1c', '#18181b', '#ffffff'],
    rainbow: ['#ef4444', '#8b5cf6', '#111827', '#ffffff'], slab: ['#8b5cf6', '#ec4899', '#1e1b4b', '#ffffff'],
    chrome: ['#cbd5e1', '#64748b', '#1f2937', '#ffffff'], wood: ['#f59e0b', '#84cc16', '#7c4a24', '#fff7ed'], lava: ['#dc2626', '#fb923c', '#1c1917', '#fed7aa'],
    ice: ['#7dd3fc', '#0284c7', '#0c2a3f', '#f0f9ff'], matcha: ['#86efac', '#4d7c0f', '#f7f3e3', '#65a30d'], retro: ['#fde047', '#a855f7', '#1e1b4b', '#fdf4ff'],
    terminal: ['#22c55e', '#14532d', '#020617', '#86efac'], blueprint: ['#ffffff', '#bfdbfe', '#1d4ed8', '#ffffff'], bubble: ['#67e8f9', '#a78bfa', '#0e2a3a', '#ffffff'],
    segment: ['#f97316', '#ec4899', '#1f2937', '#ffffff'], ruler: ['#facc15', '#f59e0b', '#1f2937', '#ffffff'], paper: ['#2563eb', '#7c3aed', '#fffdf5', '#1f2937'],
    highlight: ['#fde047', '#facc15', '#ffffff', '#ffffff'], ribbon: ['#f43f5e', '#be123c', '#4c0519', '#ffffff'], capsule: ['#a3e635', '#16a34a', '#be123c', '#ffffff'],
    knob: ['#6366f1', '#06b6d4', '#1e293b', '#ffffff'], outline: ['#f472b6', '#c084fc', '#ffffff', '#ffffff'], halloween: ['#f97316', '#fb923c', '#3b0764', '#fed7aa'],
    snow: ['#ef4444', '#16a34a', '#0f3b2e', '#ffffff'], ocean: ['#22d3ee', '#0369a1', '#082f49', '#ffffff'], fire: ['#f59e0b', '#ef4444', '#1c0a00', '#fff7ed'],
    arrow: ['#a3e635', '#22c55e', '#14281d', '#ffffff'], steampunk: ['#14b8a6', '#0f766e', '#292524', '#fde68a'], jelly: ['#e879f9', '#a21caf', '#3b0a45', '#ffffff'],
    coffee: ['#a16207', '#713f12', '#292524', '#fef3c7'], holo: ['#f0abfc', '#93c5fd', '#111827', '#ffffff'], film: ['#f59e0b', '#ef4444', '#0a0a0a', '#ffffff'],
    vapor: ['#f472b6', '#8b5cf6', '#120326', '#fdf2f8'], bamboo: ['#84cc16', '#65a30d', '#1a2e05', '#ecfccb'], thai: ['#dc2626', '#f59e0b', '#1c0a0a', '#fde68a'],
    stars: ['#fde047', '#f59e0b', '#475569', '#ffffff'], coins: ['#fcd34d', '#b45309', '#3f3f46', '#ffffff'], hud: ['#22d3ee', '#a5f3fc', '#04131a', '#a5f3fc'],
    chalk: ['#ffffff', '#fde68a', '#1f3b2c', '#ffffff'], sticker: ['#38bdf8', '#a78bfa', '#1e293b', '#ffffff'], cloud: ['#93c5fd', '#c4b5fd', '#dbeafe', '#3b82f6']
  };
  const GL_SRC = { donate: [['easydonate', 'EasyDonate'], ['hiwdo', 'Hiwdo'], ['men9ch', 'men9ch']], subs: [['twitch', 'Twitch ซับ'], ['kick', 'Kick ซับ'], ['youtube', 'YouTube สมาชิก']] };
  // where the goal name and the summary (amount so far / goal, then the percent) sit, and how they line up
  const GL_POS = [['above', 'บนหลอด'], ['inside', 'ในหลอด'], ['below', 'ใต้หลอด']];
  const GL_ALIGN = [['left', 'ซ้าย'], ['center', 'กลาง'], ['right', 'ขวา']];
  const GL_DEF = { donate: { title: 'เป้าหมายโดเนท', titleEn: 'Donation goal', unit: '฿', unitEn: '฿', before: true, target: 5000 }, subs: { title: 'เป้าหมายซับ', titleEn: 'Sub goal', unit: 'ซับ', unitEn: 'subs', before: false, target: 100 } };
  const GL = { counts: null, ver: 0 }, GL_REG = new Map(), GL_UI = { open: 'goal' };
  let glFetching = null;
  function glFetch() {
    if (glFetching) return glFetching;
    glFetching = fetch('/api/goal-counts', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(d => {
      if (d && typeof d === 'object' && !Array.isArray(d)) { GL.counts = d; GL.ver++; }
    }).catch(() => {}).finally(() => { glFetching = null; });
    return glFetching;
  }
  const glSnap = () => { const b = {}; Object.keys(GL.counts || {}).forEach(k => { b[k] = Number(GL.counts[k]) || 0; }); return b; };
  function glOpts(w) {
    const num = (v, d, lo, hi) => { const n = Number(v); return Number.isFinite(n) && v !== '' && v != null ? Math.min(hi, Math.max(lo, n)) : d; };
    const kind = w.goalKind === 'subs' ? 'subs' : 'donate', D = GL_DEF[kind];
    const style = GL_STYLES.some(x => x[0] === w.goalStyle) ? w.goalStyle : 'neon', t = GL_TONE[style];
    const src = {}; GL_SRC[kind].forEach(([k]) => { src[k] = k === 'men9ch' ? !!(w.goalSrc && w.goalSrc.men9ch === true) : !(w.goalSrc && w.goalSrc[k] === false); });
    // men9ch (the owner's own site, only on the PC with men9ch.enable): the site's goal sets the target, its latest
    // total is added as it is, and slips still waiting for approval show grey
    const gc = GL.counts || {}, m9 = kind === 'donate' && src.men9ch && gc.men9ch_on === 1 && gc.men9ch_goal === 1 && Number(gc.men9ch_target) > 0;
    return {
      kind, style, src, gifts: w.goalGifts !== false,
      target: m9 ? Number(gc.men9ch_target) : num(w.goalTarget, D.target, 1, 1e9), start: m9 ? 0 : num(w.goalStart, 0, 0, 1e9),
      m9, pend: m9 ? Math.max(0, Number(gc.men9ch_pending) || 0) : 0,
      base: w.goalBase && typeof w.goalBase === 'object' ? w.goalBase : null,
      title: String(w.goalTitle ?? elW(D.title, D.titleEn)).slice(0, 60), unit: String(w.goalUnit ?? elW(D.unit, D.unitEn)).slice(0, 12),
      before: typeof w.goalUnitBefore === 'boolean' ? w.goalUnitBefore : D.before,
      doneText: String(w.goalDoneText ?? elW('ครบเป้าแล้ว 🎉', 'Goal reached 🎉')).slice(0, 40),
      showTitle: w.goalShowTitle !== false, showNums: w.goalShowNums !== false, showPct: w.goalShowPct !== false, showShine: w.goalShowShine !== false,
      titlePos: GL_POS.some(x => x[0] === w.goalTitlePos) ? w.goalTitlePos : 'above', titleAlign: GL_ALIGN.some(x => x[0] === w.goalTitleAlign) ? w.goalTitleAlign : 'left',
      sumPos: GL_POS.some(x => x[0] === w.goalSumPos) ? w.goalSumPos : 'above', sumAlign: GL_ALIGN.some(x => x[0] === w.goalSumAlign) ? w.goalSumAlign : 'right',
      barH: num(w.goalBarH, 26, 6, 120), size: num(w.goalSize, 22, 10, 80),
      a1: dgSafeColor(w.goalA1, t[0]), a2: dgSafeColor(w.goalA2, t[1]), track: dgSafeColor(w.goalTrack, t[2]),
      ts: mkTextStyle(w, 'goal', 'Kanit', t[3])
    };
  }
  // what came in since the goal started, from the chosen sources, plus the starting amount
  function glAmount(o, counts) {
    const c = counts || {}, b = o.base || c;
    const d = (k) => Math.max(0, (Number(c[k]) || 0) - (Number(b[k]) || 0));
    let n = 0;
    if (o.kind === 'donate') { if (o.src.easydonate) n += d('easydonate'); if (o.src.hiwdo) n += d('hiwdo'); if (o.m9) n += Math.max(0, Number(c.men9ch_raised) || 0); }
    else ['twitch', 'kick', 'youtube'].forEach(p => { if (o.src[p]) { n += d(p + '_sub'); if (o.gifts) n += d(p + '_gift'); } });
    return Math.round((o.start + n) * 100) / 100;
  }
  const glFmt = (n) => Number(n || 0).toLocaleString('en-US', { maximumFractionDigits: 2 });
  const glNum = (o, n) => !o.unit.trim() ? glFmt(n) : o.before ? o.unit + glFmt(n) : glFmt(n) + ' ' + o.unit;
  const glPct = (o, cur) => Math.max(0, Math.min(100, cur / o.target * 100));
  function glTextCss(o) {
    const ts = o.ts;
    let c = `font-family:'${ts.font}',Kanit,sans-serif;font-size:${o.size}px;color:${ts.color};`;
    if (ts.stroke) c += `-webkit-text-stroke:${ts.sw * 2}px ${ts.sc};paint-order:stroke fill;`;
    if (ts.shadow) c += `text-shadow:0 2px ${ts.sb}px ${ts.shc};`;
    return c;
  }
  // money still waiting for the owner's approval on men9ch: drawn as the style's own fill in grey, under the real
  // fill and reaching past it by the waiting amount, so it keeps the look of the chosen style (owner's wish)
  function glPendHtml(o, pct) {
    if (!o.pend || pct >= 100) return '';
    const w = Math.min(100, pct + o.pend / o.target * 100);
    return w > pct ? `<div class="gl-fill gl-pend" data-pend="${o.pend}" style="width:${w.toFixed(2)}%"></div>` : '';
  }
  const GL_STAR = `--gl-star:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M12 1.5l3.2 6.6 7.3 1-5.3 5.1 1.3 7.2L12 18l-6.5 3.4 1.3-7.2L1.5 9.1l7.3-1z'/%3E%3C/svg%3E");`.replace(/"/g, '&quot;');
  const glKey = (o, cur) => `${cur}|${o.pend}|${o.target}`;
  function glBoxHtml(o, cur) {
    const pct = glPct(o, cur), done = cur >= o.target, E = piEsc;
    const title = o.showTitle && o.title.trim() ? `<span class="gl-title">${E(o.title)}</span>` : '';
    // summary: how much so far out of how much (a unit after the number is written once, at the end), then the percent
    const numTxt = o.unit.trim() && !o.before ? `${glFmt(cur)} / ${glFmt(o.target)} ${o.unit}` : `${glNum(o, cur)} / ${glNum(o, o.target)}`;
    const sum = o.showNums || o.showPct ? `<span class="gl-sum">${o.showNums ? `<span class="gl-nums">${E(numTxt)}</span>` : ''}`
      + `${o.showPct ? `<span class="gl-pct">${E(done && o.doneText.trim() ? o.doneText : Math.floor(pct) + '%')}</span>` : ''}</span>` : '';
    const row = (pos, cls) => {   // three slots (left / centre / right) so the name and the summary can each line up on their own
      const slot = { left: '', center: '', right: '' };
      if (title && o.titlePos === pos) slot[o.titleAlign] += title;
      if (sum && o.sumPos === pos) slot[o.sumAlign] += sum;
      return slot.left || slot.center || slot.right ? `<div class="gl-row ${cls}"><span class="gl-sl">${slot.left}</span><span class="gl-sc">${slot.center}</span><span class="gl-sr">${slot.right}</span></div>` : '';
    };
    const inside = row('inside', 'gl-in');
    const body = row('above', 'gl-head') + `<div class="gl-track${inside ? ' gl-has-in' : ''}">${glPendHtml(o, pct)}<div class="gl-fill" data-w="${pct.toFixed(2)}%" style="width:${pct.toFixed(2)}%">${o.showShine ? '<div class="gl-shine"></div>' : ''}</div>${inside}</div>` + row('below', 'gl-foot');
    return `<div data-i18n-skip class="gl-box gl-s-${o.style}${done ? ' gl-done' : ''}" style="--a1:${o.a1};--a2:${o.a2};--tr:${o.track};--bh:${o.barH}px;${o.style === 'stars' ? GL_STAR : ''}${glTextCss(o)}">${body}</div>`;
  }
  function glRender(w) {
    GL_REG.set(String(w.id), w);
    const o = glOpts(w);
    ensureWebFont(o.ts.font);
    if (!GL.counts && !glRender.asked) { glRender.asked = true; glFetch().then(glRefresh); }
    // a goal with no starting point yet starts now (set once, in the editor)
    if (!w.goalBase && GL.counts && document.getElementById('composerCanvasStage')) { w.goalBase = glSnap(); setTimeout(() => { try { saveState(); } catch (_) {} }, 0); }
    const cur = glAmount(o, GL.counts);
    return `<div class="composer-widget-inner widget-type-goal-bar gl-host" data-gl="${piEsc(String(w.id))}" data-gl-cur="${glKey(o, cur)}">${glBoxHtml(o, cur)}</div>`;
  }
  // new totals: each bar slides from its old width to the new one (once), and its words are rewritten
  function glRefresh() {
    document.querySelectorAll('.gl-host[data-gl]').forEach(h => {
      const w = GL_REG.get(h.dataset.gl); if (!w) return;
      const o = glOpts(w);
      if (!w.goalBase && GL.counts && document.getElementById('composerCanvasStage')) { w.goalBase = glSnap(); try { saveState(); } catch (_) {} }
      const cur = glAmount(o, GL.counts);
      if (glKey(o, cur) === h.dataset.glCur) return;
      const t = document.createElement('div'); t.innerHTML = glBoxHtml(o, cur);
      const nb = t.firstElementChild, ob = h.querySelector('.gl-box'), of = ob && ob.querySelector('.gl-fill:not(.gl-pend)'), nf = nb.querySelector('.gl-fill:not(.gl-pend)');
      if (of && nf) nf.style.width = of.style.width;
      if (ob) ob.replaceWith(nb); else h.appendChild(nb);
      h.dataset.glCur = glKey(o, cur);
      if (of && nf) requestAnimationFrame(() => requestAnimationFrame(() => { nf.style.width = nf.dataset.w; }));
      const now = document.getElementById('glNow');
      if (now && now.dataset.gl === h.dataset.gl) now.textContent = glNowText(o, cur);
    });
  }
  window.addEventListener('bp3:remote-event', (e) => {
    const ev = e.detail && e.detail.event;
    if ((ev === 'EVENT_ALERT' || ev === 'GOAL_UPDATE') && document.querySelector('.gl-host')) setTimeout(() => glFetch().then(glRefresh), 300);   // the server counted it before passing it on (GOAL_UPDATE: the men9ch goal or its waiting slips changed)
  });
  setInterval(() => { if (document.querySelector('.gl-host')) glFetch().then(glRefresh); }, 30000);
  const glNowText = (o, cur) => `${elW('ตอนนี้', 'Now')} ${glNum(o, cur)} / ${glNum(o, o.target)} · ${Math.floor(glPct(o, cur))}%`;
  // men9ch picked: say where the target comes from, or what is missing (connect first / make a goal on the site)
  function glM9Note(o) {
    const gc = GL.counts || {};
    if (o.kind !== 'donate' || !o.src.men9ch || gc.men9ch_on !== 1) return '';
    const fmt = (n) => '฿' + glFmt(n);
    if (o.m9) return `<div class="pi-hint gl-m9-note" data-gl-m9="goal"><span>ใช้เป้าหมายจากเว็บ men9ch</span> ${fmt(gc.men9ch_target)} · <span>ยอดบนเว็บ</span> ${fmt(gc.men9ch_raised)}${o.pend ? ` · <span>รออนุมัติ</span> ${fmt(o.pend)}` : ''}<br><span>บวกยอดจากช่องทางอื่นที่ติ๊กไว้ ยอดที่รออนุมัติแสดงเป็นสีเทา</span></div>`;
    const btn = `<button type="button" class="mk-small-btn" id="glM9Refresh">🔄 รีเฟรชหาเป้าหมาย</button>`;
    if (!('men9ch_goal' in gc)) return `<div class="pi-hint gl-m9-note" data-gl-m9="off" style="color:#fbbf24">เชื่อม men9ch ในหน้าตั้งค่าแจ้งเตือนก่อน</div>`;
    return `<div class="mk-row gl-m9-note" data-gl-m9="nogoal"><span class="pi-hint" style="color:#fbbf24">ยังไม่มีเป้าหมายบนเว็บ men9ch ไปสร้างเป้าหมายที่เว็บก่อน แล้วกดรีเฟรชหาเป้าหมาย</span>${btn}</div>`;
  }
  function glSettingsHtml(w) {
    const o = glOpts(w), cur = glAmount(o, GL.counts), E = piEsc;
    const page = Math.floor(GL_STYLES.findIndex(x => x[0] === o.style) / GL_PER_PAGE), pages = Math.ceil(GL_STYLES.length / GL_PER_PAGE);
    const tiles = GL_STYLES.map(([id, name], i) => {
      const so = glOpts({ ...w, goalStyle: id, goalA1: o.style === id ? w.goalA1 : undefined, goalA2: o.style === id ? w.goalA2 : undefined, goalTrack: o.style === id ? w.goalTrack : undefined,
        goalColor: undefined, goalTitlePos: 'above', goalTitleAlign: 'left', goalSumPos: 'above', goalSumAlign: 'right', goalSize: 13, goalBarH: 14, goalShowTitle: true, goalShowNums: false, goalShowPct: true, goalShowShine: false, goalStroke: false, goalShadow: false });
      return `
              <button type="button" class="pi-style-tile gl-style-tile${o.style === id ? ' active' : ''}" data-gl-style="${id}" data-gl-page="${Math.floor(i / GL_PER_PAGE)}" style="${Math.floor(i / GL_PER_PAGE) === page ? '' : 'display:none;'}" title="${name}">
                <span class="gl-tile-stage">${glBoxHtml(so, so.target * 0.62)}</span>
                <span class="pi-tile-name">${name}</span>
              </button>`;
    }).join('');
    const sw = MK_TONES.map(([a, b], i) => `<button type="button" class="mk-tone${o.a1 === a && o.a2 === b ? ' active' : ''}" data-gl-tone="${i}" style="background:linear-gradient(135deg,${a},${b})" title="${a} / ${b}"></button>`).join('');
    const seg = (id, list, cur) => `<div class="mk-seg" id="${id}">${list.map(([v, n]) => `<button type="button" class="mk-seg-btn${cur === v ? ' active' : ''}" data-gl-v="${v}">${n}</button>`).join('')}</div>`;
    const chk = (attr, on, label) => `<label class="mk-chk"><input type="checkbox" ${attr} ${on ? 'checked' : ''}><span>${label}</span></label>`;
    const styleName = (GL_STYLES.find(x => x[0] === o.style) || [, ''])[1];
    const sec = (key, title, sum, body) => `
        <div class="comp-card-section mk-sec${GL_UI.open === key ? ' open' : ''}" data-gl-sec="${key}">
          <button type="button" class="comp-card-header mk-acc" data-gl-acc="${key}"><span class="comp-card-title">${title}</span><span class="mk-acc-sum">${sum}</span><span class="mk-acc-arrow">▾</span></button>
          <div class="comp-card-body">${body}</div>
        </div>`;
    return sec('goal', '🎯 เป้าหมาย', E(`${o.kind === 'donate' ? elW('โดเนท', 'Donations') : elW('ซับ', 'Subs')} · ${Math.floor(glPct(o, cur))}%`), `
            <div class="mk-tabs" id="glKind"><button type="button" class="mk-tab${o.kind === 'donate' ? ' active' : ''}" data-gl-kind="donate">💰 โดเนท</button><button type="button" class="mk-tab${o.kind === 'subs' ? ' active' : ''}" data-gl-kind="subs">⭐ ซับ / สมาชิก</button></div>
            <div class="gl-srcs">${GL_SRC[o.kind].filter(([k]) => k !== 'men9ch' || (GL.counts && GL.counts.men9ch_on === 1)).map(([k, n]) => chk(`data-gl-src="${k}"`, o.src[k], n)).join('')}</div>
            ${glM9Note(o)}
            ${o.kind === 'subs' ? `<div class="gl-srcs">${chk('id="glGifts"', o.gifts, 'นับซับของขวัญด้วย')}</div>` : ''}
            ${o.m9 ? '' : `<div class="mk-grid2">
              <label class="mk-mini"><span>เป้าหมาย</span><input type="number" class="cwc-input" id="glTarget" min="1" step="any" value="${o.target}"></label>
              <label class="mk-mini"><span>ยอดตั้งต้น</span><input type="number" class="cwc-input" id="glStart" min="0" step="any" value="${o.start}" title="ยอดที่ได้มาก่อนเริ่มนับ"></label>
            </div>`}
            <div class="mk-row gl-now"><span id="glNow" data-gl="${E(String(w.id))}">${E(glNowText(o, cur))}</span><button type="button" class="mk-small-btn gl-reset" id="glReset" title="ตั้งยอดที่นับได้กลับเป็นศูนย์">↺ เริ่มนับใหม่</button></div>
            <div class="pi-hint">นับโดเนทและซับจริงที่เข้ามาตั้งแต่เริ่มนับ แม้ตอนที่ปิด OBS อยู่ ปุ่มทดสอบแจ้งเตือนไม่ถูกนับ ยอดตั้งต้นใช้ใส่ยอดที่ได้มาก่อนแล้ว</div>`)
      + sec('style', '🖼 สไตล์หลอด', E(styleName), `<div class="pi-style-grid mk-style-grid gl-style-grid" id="glStyleGrid">${tiles}</div>
            <div class="pi-pager" id="glPager">${Array.from({ length: pages }, (_, p) => `<button type="button" class="pi-page-btn${p === page ? ' active' : ''}" data-gl-goto="${p}">${p + 1}</button>`).join('')}</div>
            <div class="mk-row"><span class="mk-lab">ความสูงหลอด</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="glBarH" min="6" max="120" value="${o.barH}"><span class="cwc-slider-val">${o.barH}px</span></div></div>
            <div class="mk-row">${chk('data-gl-show="Shine"', o.showShine, 'เงาแว๊บวิ่งบนหลอด')}</div>`)
      + sec('text', '🔤 ข้อความ', E(o.title), `
            <div class="mk-row">${chk('data-gl-show="Title"', o.showTitle, 'ชื่อ')}<input type="text" class="cwc-input" id="glTitle" data-i18n-own maxlength="60" value="${E(o.title)}" placeholder="ชื่อเป้าหมาย"></div>
            <div class="mk-row gl-place">${seg('glTitlePos', GL_POS, o.titlePos)}${seg('glTitleAlign', GL_ALIGN, o.titleAlign)}</div>
            <div class="mk-row">${chk('data-gl-show="Nums"', o.showNums, 'ยอดสรุป ได้เท่าไหร่ จากเท่าไหร่')}${chk('data-gl-show="Pct"', o.showPct, '% ต่อท้าย')}</div>
            <div class="mk-row gl-place">${seg('glSumPos', GL_POS, o.sumPos)}${seg('glSumAlign', GL_ALIGN, o.sumAlign)}</div>
            <div class="mk-row"><span class="mk-lab">หน่วย</span><input type="text" class="cwc-input gl-unit" id="glUnit" data-i18n-own maxlength="12" value="${E(o.unit)}">${chk('id="glUnitBefore"', o.before, 'วางหน้าตัวเลข')}</div>
            <div class="mk-row"><span class="mk-lab">เมื่อครบเป้า</span><input type="text" class="cwc-input" id="glDone" data-i18n-own maxlength="40" value="${E(o.doneText)}" placeholder="แสดงแทนเปอร์เซ็นต์"></div>
            ${mkTextCtl('glT', o.ts, o.ts.color, '', `<div class="mk-row"><span class="mk-lab">ขนาด</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="glSize" min="10" max="80" value="${o.size}"><span class="cwc-slider-val">${o.size}px</span></div></div>`)}`)
      + sec('tone', '🎨 สีหลอด', `<span class="mk-dot" style="background:${o.a1}"></span><span class="mk-dot" style="background:${o.a2}"></span><span class="mk-dot" style="background:${o.track}"></span>`, `
            <div class="mk-tones" id="glTones">${sw}</div>
            <div class="mk-row mk-colors">
              <label class="mk-mini"><span>สีหลอดต้น</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="glA1" value="${o.a1}"></div></label>
              <label class="mk-mini"><span>สีหลอดปลาย</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="glA2" value="${o.a2}"></div></label>
              <label class="mk-mini"><span>สีราง</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="glTrack" value="${o.track}"></div></label>
              <button type="button" class="mk-small-btn" id="glResetTone" title="ใช้สีตั้งต้นของสไตล์">↺</button>
            </div>`);
  }
  function glBindSettings(w, redraw, save) {
    const commit = (panel) => { redraw(); save(); if (panel) renderWidgetCustomizerPanel(w.id); };
    const $ = (id) => document.getElementById(id);
    let raf = 0; const live = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; redraw(); }); };
    document.querySelectorAll('[data-gl-acc]').forEach(b => b.addEventListener('click', () => {
      const k = b.dataset.glAcc; GL_UI.open = GL_UI.open === k ? '' : k;
      document.querySelectorAll('.mk-sec[data-gl-sec]').forEach(x => x.classList.toggle('open', x.dataset.glSec === GL_UI.open));
    }));
    document.querySelectorAll('#glKind [data-gl-kind]').forEach(b => b.addEventListener('click', () => {
      const k = b.dataset.glKind; if ((w.goalKind === 'subs' ? 'subs' : 'donate') === k) return;
      const old = GL_DEF[w.goalKind === 'subs' ? 'subs' : 'donate'];   // words still at the old kind's defaults follow the new kind
      if (w.goalTitle === old.title || w.goalTitle === old.titleEn) delete w.goalTitle;
      if (w.goalUnit === old.unit || w.goalUnit === old.unitEn) delete w.goalUnit;
      if (w.goalUnitBefore === old.before) delete w.goalUnitBefore;
      if (Number(w.goalTarget) === old.target) delete w.goalTarget;
      w.goalKind = k; commit(true);
    }));
    document.querySelectorAll('[data-gl-src]').forEach(b => b.addEventListener('change', () => { w.goalSrc = { ...(w.goalSrc || {}), [b.dataset.glSrc]: b.checked }; commit(true); }));
    $('glGifts')?.addEventListener('change', (e) => { w.goalGifts = e.target.checked; commit(true); });
    $('glM9Refresh')?.addEventListener('click', async (e) => {
      e.currentTarget.disabled = true;
      try { await fetch('/api/men9ch/refresh', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); } catch (_) {}
      await glFetch(); glRefresh(); renderWidgetCustomizerPanel(w.id);
    });
    [['glTarget', 'goalTarget', 1], ['glStart', 'goalStart', 0]].forEach(([id, key, lo]) => {
      $(id)?.addEventListener('input', (e) => { const n = Number(e.target.value); if (e.target.value !== '' && Number.isFinite(n) && n >= lo) { w[key] = n; live(); } });
      $(id)?.addEventListener('change', () => commit(true));
    });
    $('glReset')?.addEventListener('click', () => {
      if (!window.confirm(elW('เริ่มนับเป้าหมายนี้ใหม่จากศูนย์ใช่ไหมครับ ยอดที่นับไว้จะหายไป', 'Start this goal again from zero? What it has counted so far will be cleared.'))) return;
      glFetch().then(() => { if (GL.counts) w.goalBase = glSnap(); w.goalStart = 0; commit(true); });
    });
    document.querySelectorAll('#glStyleGrid [data-gl-style]').forEach(b => b.addEventListener('click', () => {
      if (w.goalStyle !== b.dataset.glStyle) { w.goalStyle = b.dataset.glStyle; delete w.goalA1; delete w.goalA2; delete w.goalTrack; delete w.goalColor; }   // colours follow the new style
      commit(true);
    }));
    document.querySelectorAll('#glPager [data-gl-goto]').forEach(b => b.addEventListener('click', () => {
      document.querySelectorAll('#glStyleGrid [data-gl-style]').forEach(t => { t.style.display = t.dataset.glPage === b.dataset.glGoto ? '' : 'none'; });
      document.querySelectorAll('#glPager .pi-page-btn').forEach(x => x.classList.toggle('active', x === b));
    }));
    [['glTitlePos', 'goalTitlePos'], ['glTitleAlign', 'goalTitleAlign'], ['glSumPos', 'goalSumPos'], ['glSumAlign', 'goalSumAlign']].forEach(([id, key]) => {
      document.querySelectorAll(`#${id} [data-gl-v]`).forEach(b => b.addEventListener('click', () => {
        w[key] = b.dataset.glV; document.querySelectorAll(`#${id} .mk-seg-btn`).forEach(x => x.classList.toggle('active', x === b)); commit(false);
      }));
    });
    [['glBarH', 'goalBarH'], ['glSize', 'goalSize']].forEach(([id, key]) => {
      $(id)?.addEventListener('input', (e) => { w[key] = Number(e.target.value); const v = e.target.parentElement.querySelector('.cwc-slider-val'); if (v) v.textContent = e.target.value + 'px'; live(); });
      $(id)?.addEventListener('change', () => save());
    });
    [['glTitle', 'goalTitle'], ['glUnit', 'goalUnit'], ['glDone', 'goalDoneText']].forEach(([id, key]) => {
      $(id)?.addEventListener('input', (e) => { w[key] = e.target.value; live(); });
      $(id)?.addEventListener('change', () => save());
    });
    $('glUnitBefore')?.addEventListener('change', (e) => { w.goalUnitBefore = e.target.checked; commit(false); });
    document.querySelectorAll('[data-gl-show]').forEach(b => b.addEventListener('change', () => { w['goalShow' + b.dataset.glShow] = b.checked; commit(false); }));
    mkBindText(w, 'glT', 'goal', commit, live, save);
    document.querySelectorAll('#glTones [data-gl-tone]').forEach(b => b.addEventListener('click', () => { const t = MK_TONES[Number(b.dataset.glTone)]; w.goalA1 = t[0]; w.goalA2 = t[1]; commit(true); }));
    [['glA1', 'goalA1'], ['glA2', 'goalA2'], ['glTrack', 'goalTrack']].forEach(([id, key]) => {
      $(id)?.addEventListener('input', (e) => { w[key] = e.target.value; live(); });
      $(id)?.addEventListener('change', () => commit(true));
    });
    $('glResetTone')?.addEventListener('click', () => { delete w.goalA1; delete w.goalA2; delete w.goalTrack; commit(true); });
  }
  // ══ Input Display (type input_display, v3.135) ══
  // Shows which keys, mouse buttons and controller buttons are down right now: a pressed key lights up while held,
  // so tapping fast flickers. The mouse has a circle with a line from the middle that points where the mouse moves.
  // The app reads the input (/api/input/stream, server-sent events, only the keys a widget shows). Nothing moves
  // and nothing redraws while no key is touched.
  const ID_U = 60, ID_G = 8;
  const ID_LAYOUTS = [['fps', 'FPS'], ['fps_plus', 'FPS เต็ม'], ['wasd', 'WASD'], ['arrows', 'ลูกศร'], ['mouse', 'เมาส์อย่างเดียว'], ['custom', 'จัดเอง'],
    ['pad:xbox', 'จอย Xbox'], ['pad:ps', 'จอย PlayStation'], ['pad:arcade', 'จอยอาร์เคด'], ['pad:auto', 'จอยตามที่ต่อ']];
  const ID_PADS = [['auto', 'ตามจอยที่ต่อ'], ['xbox', 'Xbox'], ['ps', 'PlayStation'], ['arcade', 'อาร์เคด']];
  const ID_SHAPES = [['square', 'เหลี่ยม'], ['rounded', 'มน'], ['round', 'กลม']];
  const ID_PRESS = [['theme', 'ตามธีม'], ['fill', 'เติมสี'], ['glow', 'เรืองแสง'], ['outline', 'ขอบสี'], ['sink', 'ยุบลง']];
  const ID_FONTS = ['Kanit', 'Orbitron', 'Russo One', 'Bungee', 'Audiowide', 'Black Ops One', 'Rajdhani', 'Teko', 'Oxanium', 'Chakra Petch', 'Press Start 2P', 'Silkscreen', 'Bebas Neue', 'Fredoka'];
  const ID_ACCENTS = ['#22d3ee', '#1f6feb', '#a78bfa', '#f472b6', '#4ade80', '#facc15', '#fb923c', '#ef4444', '#ffffff'];
  // themes: background (+ its see-through amount), key, border, text, mouse body, mouse circle, pressed colour and
  // pressed text, the press look (fill / glow / sink) and whether labels get a dark outline to read on any scene
  const ID_THEMES = [
    ['dark', 'มืด', { bg: '#0f121c', bga: 0.82, cap: '#262c3c', edge: 'rgba(255,255,255,.14)', txt: '#e5e7eb', body: '#1e2332', ring: 'rgba(255,255,255,.28)', acc: '#22d3ee', acct: '#0b0f17' }],
    ['light', 'สว่าง', { bg: '#f4f6fa', bga: 0.85, cap: '#ffffff', edge: 'rgba(15,23,42,.18)', txt: '#1f2937', body: '#e8ebf2', ring: 'rgba(15,23,42,.3)', acc: '#1f6feb', acct: '#ffffff' }],
    ['glass', 'โปร่งแสง', { bg: '#141824', bga: 0.35, cap: 'rgba(255,255,255,.1)', edge: 'rgba(255,255,255,.35)', txt: '#ffffff', body: 'rgba(255,255,255,.07)', ring: 'rgba(255,255,255,.4)', acc: '#22d3ee', acct: '#0b0f17', ts: 1 }],
    ['outline', 'เส้นขอบ', { bg: '#000000', bga: 0.25, cap: 'transparent', edge: 'rgba(255,255,255,.85)', txt: '#ffffff', body: 'transparent', ring: 'rgba(255,255,255,.7)', acc: '#22d3ee', acct: '#0b0f17', ts: 1 }],
    ['neon', 'นีออน', { bg: '#05060a', bga: 0.88, cap: '#0b0d14', edge: '#22d3ee', txt: '#67e8f9', body: '#0b0d14', ring: 'rgba(34,211,238,.5)', acc: '#22d3ee', acct: '#001018', fx: 'glow' }],
    ['cyber', 'ไซเบอร์', { bg: '#12061f', bga: 0.88, cap: '#1d0b33', edge: '#ff2bd6', txt: '#ffd1f7', body: '#1d0b33', ring: 'rgba(255,43,214,.5)', acc: '#fde047', acct: '#1d0b33', fx: 'glow' }],
    ['mecha', 'เมคคานิคอล', { bg: '#111318', bga: 0.9, cap: '#2a2e37', edge: '#3a3f4b', txt: '#f1f5f9', body: '#23262e', ring: 'rgba(255,255,255,.25)', acc: '#4ade80', acct: '#04210f', fx: 'sink', dep: '#0b0c10' }],
    ['retro', 'เรโทร', { bg: '#e9dfc7', bga: 0.92, cap: '#f7f0dc', edge: '#b3a384', txt: '#4a3b2a', body: '#efe4c8', ring: '#9c8a6a', acc: '#f97316', acct: '#ffffff', fx: 'sink', dep: '#a8977a' }],
    ['carbon', 'คาร์บอน', { bg: '#0a0a0a', bga: 0.92, cap: '#1a1a1a', edge: '#333333', txt: '#d4d4d4', body: '#141414', ring: 'rgba(255,255,255,.2)', acc: '#ef4444', acct: '#ffffff', fx: 'sink', dep: '#000000' }],
    ['gold', 'ทองคำ', { bg: '#0b0905', bga: 0.9, cap: '#17130a', edge: '#d4a64a', txt: '#f5d98b', body: '#17130a', ring: 'rgba(212,166,74,.6)', acc: '#f5c542', acct: '#1a1405', fx: 'glow' }],
    ['ocean', 'มหาสมุทร', { bg: '#061a2e', bga: 0.88, cap: '#0c2a47', edge: 'rgba(56,189,248,.4)', txt: '#bae6fd', body: '#0c2a47', ring: 'rgba(56,189,248,.5)', acc: '#38bdf8', acct: '#03243d' }],
    ['sunset', 'พระอาทิตย์ตก', { bg: '#2a0f1f', bga: 0.88, cap: '#3d1630', edge: 'rgba(251,146,60,.5)', txt: '#fed7aa', body: '#3d1630', ring: 'rgba(251,146,60,.5)', acc: '#fb923c', acct: '#2a0f1f', fx: 'glow' }],
    ['pastel', 'พาสเทล', { bg: '#fdf2f8', bga: 0.88, cap: '#ffffff', edge: '#f9a8d4', txt: '#9d4c7c', body: '#fce7f3', ring: '#f9a8d4', acc: '#f472b6', acct: '#ffffff' }],
    ['mint', 'มินต์', { bg: '#ecfdf5', bga: 0.88, cap: '#ffffff', edge: '#6ee7b7', txt: '#047857', body: '#d1fae5', ring: '#6ee7b7', acc: '#10b981', acct: '#ffffff' }],
    ['ice', 'น้ำแข็ง', { bg: '#e0f2fe', bga: 0.45, cap: 'rgba(255,255,255,.6)', edge: '#7dd3fc', txt: '#0c4a6e', body: 'rgba(255,255,255,.45)', ring: '#38bdf8', acc: '#0ea5e9', acct: '#ffffff' }],
    ['minimal', 'มินิมอล', { bg: '#000000', bga: 0, cap: 'rgba(0,0,0,.25)', edge: 'transparent', txt: '#ffffff', body: 'rgba(0,0,0,.25)', ring: 'rgba(255,255,255,.55)', acc: '#ffffff', acct: '#000000', ts: 1 }]
  ];
  // ── skins: a theme with its own drawing (ears, wings, stars, drips...) and colour sets to pick from ──
  // each colour set adds d1 / d2 (decoration colours) and g1..g4 (key colours for the many-coloured skins)
  const ID_RACE = { bg: '#111111', cap: '#1c1c1c', edge: '#333333', txt: '#e5e5e5', body: '#161616', ring: 'rgba(255,255,255,.25)', dep: '#000000', d2: '#232323' };
  const ID_SKINS = [
    ['sk_pixel', 'พิกเซลอาร์ต', { sk: 'pixel', shape: 'square', font: 'Press Start 2P', bga: 0.95 }, [
      ['blue', 'น้ำเงินคลาสสิก', { bg: '#1a2f9e', cap: '#2443c4', edge: '#a9c4ff', txt: '#ffffff', body: '#2443c4', ring: '#a9c4ff', acc: '#ffd23f', acct: '#1a2f9e', dep: '#0e1c66' }],
      ['crimson', 'แดงเข้ม', { bg: '#3a0f14', cap: '#5a1820', edge: '#e6b35a', txt: '#f7d9a0', body: '#4a141b', ring: '#e6b35a', acc: '#ff4d4d', acct: '#ffffff', dep: '#22080b' }],
      ['dungeon', 'ดันเจียน', { bg: '#0d0f14', cap: '#1b1f29', edge: '#8b93a7', txt: '#cfd6e6', body: '#151820', ring: '#8b93a7', acc: '#4fd8ff', acct: '#071018', dep: '#05060a' }],
      ['handheld', 'จอเขียว', { bg: '#2f4a1f', cap: '#4a6b2c', edge: '#b7d77a', txt: '#e4f5b8', body: '#3c5a25', ring: '#b7d77a', acc: '#e4f5b8', acct: '#2f4a1f', dep: '#1d3012' }]]],
    ['sk_stars', 'กลุ่มดาว', { sk: 'stars', bga: 0.92 }, [
      ['gold', 'ทองเที่ยงคืน', { bg: '#0b1026', cap: '#121a3a', edge: '#c9a75a', txt: '#e9d9a8', body: '#0f1630', ring: 'rgba(201,167,90,.55)', acc: '#f2c94c', acct: '#0b1026', d1: '#e9d9a8' }],
      ['redmoon', 'จันทร์แดง', { bg: '#1a0a10', cap: '#2a0f18', edge: '#c98a5a', txt: '#f3c6b0', body: '#220c14', ring: 'rgba(201,138,90,.55)', acc: '#ff6b81', acct: '#1a0a10', d1: '#f3c6b0' }],
      ['silver', 'แผนที่ดาวสีเงิน', { bg: '#eef1f7', cap: '#ffffff', edge: '#b8bfd0', txt: '#2b3550', body: '#f7f8fb', ring: '#9aa3b8', acc: '#d4a72c', acct: '#ffffff', d1: '#8a93ab' }],
      ['twilight', 'สนธยา', { bg: '#120f2e', cap: '#1d1846', edge: '#8f86d9', txt: '#d9d4ff', body: '#17133a', ring: 'rgba(143,134,217,.55)', acc: '#a5b4fc', acct: '#120f2e', d1: '#c7c2ff' }]]],
    ['sk_stained', 'กระจกสี', { sk: 'stained', pal: 1, ts: 1, bga: 0.94 }, [
      ['cathedral', 'น้ำเงินทอง', { bg: '#101a3d', cap: '#1f3a8a', g1: '#1f3a8a', g2: '#2c56b8', g3: '#a8740f', g4: '#6b2a8a', edge: '#0b0b12', txt: '#fff2c4', body: '#162455', ring: 'rgba(255,214,120,.6)', acc: '#ffd36b', acct: '#1b1205', d1: '#d9a640' }],
      ['emerald', 'มรกต', { bg: '#0b2418', cap: '#146b3a', g1: '#146b3a', g2: '#1f8f57', g3: '#a8740f', g4: '#0f4f6b', edge: '#08120c', txt: '#f4f1c8', body: '#103a24', ring: 'rgba(217,176,74,.6)', acc: '#b6f36b', acct: '#0b2418', d1: '#d9b04a' }],
      ['rose', 'กุหลาบ', { bg: '#2a0b16', cap: '#8a1838', g1: '#8a1838', g2: '#b8325a', g3: '#a8740f', g4: '#4b1f7a', edge: '#12060a', txt: '#ffe4ec', body: '#3d1020', ring: 'rgba(255,179,199,.5)', acc: '#ffb3c7', acct: '#2a0b16', d1: '#e0b050' }],
      ['dusk', 'ม่วงพลบค่ำ', { bg: '#170f33', cap: '#3b2a8a', g1: '#3b2a8a', g2: '#7a2a8a', g3: '#b8325a', g4: '#1f4f9a', edge: '#0a0718', txt: '#f3e8ff', body: '#231850', ring: 'rgba(249,168,212,.5)', acc: '#f9a8d4', acct: '#170f33', d1: '#c9a0e8' }]]],
    ['sk_jelly', 'เยลลี่', { sk: 'jelly', gloss: 'jelly', font: 'Fredoka', bga: 0.9 }, [
      ['strawberry', 'สตรอว์เบอร์รี', { bg: '#ffd6e3', cap: '#ffeef4', edge: '#f08cab', txt: '#b03a64', body: '#ffe4ed', ring: '#f08cab', acc: '#ff5c8d', acct: '#ffffff', d1: '#ffffff' }],
      ['grape', 'องุ่น', { bg: '#e3d4ff', cap: '#f4eeff', edge: '#a88be8', txt: '#5b3a9e', body: '#efe6ff', ring: '#a88be8', acc: '#9b6bff', acct: '#ffffff', d1: '#ffffff' }],
      ['muscat', 'มัสแคท', { bg: '#d6f5d6', cap: '#effcef', edge: '#7ccf86', txt: '#2f7a3a', body: '#e6fae6', ring: '#7ccf86', acc: '#4cc35e', acct: '#ffffff', d1: '#ffffff' }],
      ['soda', 'โซดา', { bg: '#d4ecff', cap: '#eef7ff', edge: '#7cb8ea', txt: '#22609a', body: '#e6f4ff', ring: '#7cb8ea', acc: '#3aa0f0', acct: '#ffffff', d1: '#ffffff' }]]],
    ['sk_liquid', 'ลิควิดกลาส', { sk: 'liquid', gloss: 'liquid', ts: 1 }, [
      ['clear', 'ใส', { bg: '#1a1f2b', bga: 0.22, cap: 'rgba(30,38,56,.2)', edge: 'rgba(255,255,255,.16)', txt: '#ffffff', body: 'rgba(30,38,56,.18)', ring: 'rgba(255,255,255,.55)', acc: '#ffffff', acct: '#0b0f17', d1: '#ffffff' }],
      ['aqua', 'อะควา', { bg: '#0f2236', bga: 0.25, cap: 'rgba(20,48,74,.22)', edge: 'rgba(255,255,255,.16)', txt: '#eaf4ff', body: 'rgba(20,48,74,.2)', ring: 'rgba(140,196,255,.6)', acc: '#8cc4ff', acct: '#06121e', d1: '#ffffff' }],
      ['frost', 'ฝ้าขาว', { bg: '#ffffff', bga: 0.3, cap: 'rgba(255,255,255,.35)', edge: 'rgba(255,255,255,.5)', txt: '#1f2937', body: 'rgba(255,255,255,.3)', ring: 'rgba(31,41,55,.4)', acc: '#1f6feb', acct: '#ffffff', d1: '#ffffff' }]]],
    ['sk_cat', 'แมวเหมียว', { sk: 'cat', font: 'Fredoka', bga: 0.94 }, [
      ['white', 'แมวขาว', { bg: '#fff4f7', cap: '#ffffff', edge: '#f3b6c8', txt: '#9a5470', body: '#fde8ef', ring: '#f3b6c8', acc: '#ff8fb1', acct: '#ffffff', d1: '#ffc2d4' }],
      ['black', 'แมวดำ', { bg: '#221c26', cap: '#2e2733', edge: '#5a4d63', txt: '#f1d9ef', body: '#2e2733', ring: 'rgba(241,217,239,.4)', acc: '#e58ad6', acct: '#221c26', d1: '#e58ad6' }],
      ['calico', 'แมวสามสี', { bg: '#fff3e4', cap: '#fffaf2', edge: '#e8b98a', txt: '#8a5a30', body: '#ffeedd', ring: '#e8b98a', acc: '#f39a4a', acct: '#ffffff', d1: '#f39a4a' }],
      ['milktea', 'ชานม', { bg: '#f3e6d6', cap: '#fbf3e9', edge: '#c9a882', txt: '#7a5638', body: '#efe0cc', ring: '#c9a882', acc: '#c48a5a', acct: '#ffffff', d1: '#d9b08c' }]]],
    ['sk_angel', 'นางฟ้า', { sk: 'angel', bga: 0.92 }, [
      ['sky', 'ฟ้าคราม', { bg: '#e4f1ff', cap: '#ffffff', edge: '#8cc4f0', txt: '#2f6ea3', body: '#f0f7ff', ring: '#8cc4f0', acc: '#4aa8f0', acct: '#ffffff', d1: '#ffffff', d2: '#7cc4ff' }],
      ['pure', 'ขาวบริสุทธิ์', { bg: '#f3f4f8', cap: '#ffffff', edge: '#b8c3d6', txt: '#4a5873', body: '#f8f9fc', ring: '#b8c3d6', acc: '#7fb2ff', acct: '#ffffff', d1: '#ffffff', d2: '#f0c64a' }],
      ['lavender', 'ลาเวนเดอร์', { bg: '#ece4ff', cap: '#ffffff', edge: '#b39ae8', txt: '#6a4fb0', body: '#f5f0ff', ring: '#b39ae8', acc: '#a07cf0', acct: '#ffffff', d1: '#ffffff', d2: '#c4a8ff' }],
      ['fallen', 'ปีกสีเงา', { bg: '#0c1424', cap: '#131e33', edge: '#3b82c4', txt: '#b9dcff', body: '#101a2c', ring: 'rgba(59,130,196,.6)', acc: '#38bdf8', acct: '#04121f', d1: '#1a2740', d2: '#38bdf8', fx: 'glow' }]]],
    ['sk_hud', 'แท็กติคอล', { sk: 'hud', shape: 'square', font: 'Chakra Petch', bga: 0.92 }, [
      ['slate', 'เทาสเลท', { bg: '#4b4f57', cap: '#5d626b', edge: '#7b818c', txt: '#e5e7eb', body: '#555a63', ring: 'rgba(255,255,255,.35)', acc: '#ff7a1a', acct: '#1a1a1a', d1: '#c9ced6' }],
      ['blackops', 'ปฏิบัติการกลางคืน', { bg: '#121417', cap: '#1c1f24', edge: '#2e333b', txt: '#c9ced6', body: '#181b20', ring: 'rgba(255,255,255,.25)', acc: '#ff7a1a', acct: '#1a1a1a', d1: '#8a919c' }],
      ['whiteout', 'หิมะ', { bg: '#e9ecf0', cap: '#f7f8fa', edge: '#b9c0ca', txt: '#3a414c', body: '#eef0f3', ring: '#9aa3ae', acc: '#ff7a1a', acct: '#ffffff', d1: '#6b7380' }],
      ['nightvision', 'กล้องมองกลางคืน', { bg: '#07140b', cap: '#0d2214', edge: '#1f5a2f', txt: '#9dff9d', body: '#0b1d11', ring: 'rgba(80,255,120,.45)', acc: '#b6ff3b', acct: '#07140b', d1: '#4dff7a', fx: 'glow' }]]],
    ['sk_choco', 'ช็อกโกแลต', { sk: 'choco', fx: 'sink', font: 'Fredoka', bga: 0.96 }, [
      ['milk', 'ช็อกนม', { bg: '#6b4226', cap: '#8a5a36', edge: '#4a2c18', txt: '#fbe8d0', body: '#7a4c2d', ring: 'rgba(251,232,208,.5)', acc: '#f6d7a8', acct: '#4a2c18', dep: '#3b2212', d1: '#3f2314' }],
      ['biscuit', 'บิสกิตเนย', { bg: '#d9a55c', cap: '#e9bd78', edge: '#a8743a', txt: '#5a3615', body: '#e0b06a', ring: '#a8743a', acc: '#7a4a22', acct: '#fbe8d0', dep: '#a8743a', d1: '#8a5a2b' }],
      ['matcha', 'มัทฉะ', { bg: '#6f8f4a', cap: '#86a85c', edge: '#4a6430', txt: '#f3f7e6', body: '#7a9a52', ring: 'rgba(243,247,230,.5)', acc: '#f3f7e6', acct: '#3f5526', dep: '#44602a', d1: '#4a6430' }],
      ['berry', 'ไวท์ช็อกสตรอว์เบอร์รี', { bg: '#fbeff0', cap: '#ffffff', edge: '#e6a7b4', txt: '#a2475c', body: '#fff5f6', ring: '#e6a7b4', acc: '#f06b8a', acct: '#ffffff', dep: '#e6c5cc', d1: '#f28aa3' }]]],
    ['sk_macaron', 'มาการง', { sk: 'macaron', pal: 1, font: 'Fredoka', bga: 0.94 }, [
      ['paris', 'ปารีส', { bg: '#fff8ef', cap: '#ffd1dc', g1: '#ffd1dc', g2: '#c9f0d8', g3: '#fff1b8', g4: '#d8d0ff', edge: '#e9cfc0', txt: '#8a5a6a', body: '#fff1f4', ring: '#e9b0c0', acc: '#ff7aa2', acct: '#ffffff', d1: '#ff9ab8', d2: '#ffe4ec' }],
      ['cotton', 'สายไหม', { bg: '#f6efff', cap: '#ffc9e8', g1: '#ffc9e8', g2: '#c9e6ff', g3: '#e6d4ff', g4: '#fff0c9', edge: '#dccbf0', txt: '#7a5a9a', body: '#fbf6ff', ring: '#c9a8ff', acc: '#b07cff', acct: '#ffffff', d1: '#c9a8ff', d2: '#ffe0f3' }],
      ['pistachio', 'พิสตาชิโอเบอร์รี', { bg: '#f1f8ec', cap: '#cdeec0', g1: '#cdeec0', g2: '#ffd0dc', g3: '#fff3c4', g4: '#d9f2e6', edge: '#c4dcb8', txt: '#4f7a42', body: '#f7fbf4', ring: '#8cc97a', acc: '#e8587a', acct: '#ffffff', d1: '#8cc97a', d2: '#e3f3d8' }],
      ['tea', 'ชายามบ่าย', { bg: '#fff6e9', cap: '#ffd8b8', g1: '#ffd8b8', g2: '#ffe9a8', g3: '#f9c6c6', g4: '#d9ecd0', edge: '#ecd2b8', txt: '#8a5a3a', body: '#fffaf2', ring: '#e8b08a', acc: '#e8763a', acct: '#ffffff', d1: '#e89a6a', d2: '#ffe9d2' }]]],
    ['sk_neon', 'นีออนซิตี้', { sk: 'neon', fx: 'glow', font: 'Orbitron', bga: 0.92 }, [
      ['night', 'เมืองยามค่ำ', { bg: '#0a0c18', cap: '#11142a', edge: '#22e4ff', txt: '#bff6ff', body: '#0e1124', ring: 'rgba(34,228,255,.45)', acc: '#ff3ec8', acct: '#0a0c18', d1: '#ff3ec8' }],
      ['acid', 'เขียวกรด', { bg: '#0a120a', cap: '#111c11', edge: '#59ff3b', txt: '#d9ffd0', body: '#0e180e', ring: 'rgba(89,255,59,.45)', acc: '#c84bff', acct: '#0a120a', d1: '#c84bff' }],
      ['yellow', 'เหลืองไซเบอร์', { bg: '#12110a', cap: '#1c1a0f', edge: '#ffe23b', txt: '#fff6c4', body: '#18160c', ring: 'rgba(255,226,59,.45)', acc: '#22e4ff', acct: '#12110a', d1: '#22e4ff' }],
      ['red', 'แดงนีออน', { bg: '#140a0d', cap: '#1f1015', edge: '#ff3b5c', txt: '#ffd0d8', body: '#1a0d11', ring: 'rgba(255,59,92,.45)', acc: '#9be7ff', acct: '#140a0d', d1: '#f2f2f2' }]]],
    ['sk_racing', 'เรซซิ่ง', { sk: 'racing', fx: 'sink', font: 'Russo One', bga: 0.95 }, [
      ['red', 'แดงสนาม', { ...ID_RACE, acc: '#ff2a2a', acct: '#ffffff' }],
      ['blue', 'น้ำเงิน GT', { ...ID_RACE, acc: '#2a8cff', acct: '#ffffff' }],
      ['lime', 'เขียวมะนาว', { ...ID_RACE, acc: '#7dff2a', acct: '#0b1405' }],
      ['stealth', 'ดำล่องหน', { ...ID_RACE, acc: '#f2f2f2', acct: '#111111' }]]]
  ];
  ID_SKINS.forEach(([id, name, base, vars]) => ID_THEMES.push([id, name, { ...vars[0][2], ...base }]));
  // ── controller skins: a pattern on the controller's own body (camo, denim, circuit board...), for Xbox, PlayStation and arcade ──
  // d1 / d2 are the pattern colours; fc colours the face button letters the way each console does
  const idPK = (bg, body, cap, edge, txt, acc, acct, d1, d2, x) => ({ bg, body, cap, edge, txt, ring: edge, acc, acct, d1, d2, ...(x || {}) });
  const ID_PAD_SKINS = [
    ['pk_camo', 'ลายพราง', { pk: 'camo', font: 'Black Ops One', bga: 0.9 }, [
      ['forest', 'ป่าทึบ', idPK('#141a12', '#4b5a33', '#2c3522', '#1c2316', '#e4ead2', '#b6e35a', '#141a12', '#2f3b22', '#7a6a43')],
      ['desert', 'ทะเลทราย', idPK('#2a2318', '#c8ad7f', '#8f7450', '#6b553a', '#fff6e2', '#ff8a3d', '#2a2318', '#a3845a', '#e3d1a8')],
      ['urban', 'ป่าคอนกรีต', idPK('#15171b', '#7c818a', '#3d4148', '#2a2d33', '#f1f3f6', '#38bdf8', '#0b1220', '#4a4f57', '#b3b8c0')],
      ['snow', 'พรางหิมะ', idPK('#1b2129', '#e9edf2', '#c3cad4', '#8d97a5', '#2a3340', '#3b82f6', '#ffffff', '#b8c1cc', '#8d97a5')]]],
    ['pk_denim', 'ยีนส์', { pk: 'denim', bga: 0.9 }, [
      ['indigo', 'อินดิโก', idPK('#0a0f1c', '#2b4a7a', '#1e3558', '#16263f', '#e8eefc', '#f59e0b', '#1a1206', '#3d6299', '#1b2f4f')],
      ['washed', 'ฟอกซีด', idPK('#0e141f', '#7f9cc4', '#4f6d99', '#3d5880', '#ffffff', '#f59e0b', '#1a1206', '#9db5d6', '#6683ab')],
      ['black', 'ยีนส์ดำ', idPK('#0a0a0c', '#2e3036', '#1f2126', '#17181c', '#e5e7eb', '#f97316', '#ffffff', '#3c3f46', '#202227')]]],
    ['pk_clear', 'ใสเห็นวงจร', { pk: 'clear', bga: 0.85 }, [
      ['smoke', 'ควันดำ', idPK('#0b0d12', 'rgba(40,46,58,.55)', 'rgba(30,34,44,.75)', 'rgba(255,255,255,.35)', '#ffffff', '#22d3ee', '#04121a', '#2dd4bf', '#94a3b8', { ts: 1 })],
      ['atomic', 'ม่วงอะตอม', idPK('#120b1c', 'rgba(126,87,194,.45)', 'rgba(90,60,150,.6)', 'rgba(216,180,254,.6)', '#ffffff', '#e879f9', '#1a0b24', '#f0abfc', '#c4b5fd', { ts: 1 })],
      ['ice', 'น้ำแข็งใส', idPK('#0a1620', 'rgba(186,230,253,.35)', 'rgba(186,230,253,.45)', 'rgba(255,255,255,.7)', '#0c4a6e', '#0ea5e9', '#ffffff', '#38bdf8', '#e0f2fe', { ts: 0 })]]],
    ['pk_twotone', 'ทูโทน', { pk: 'twotone', bga: 0.9 }, [
      ['candy', 'ฟ้าชมพู', idPK('#10121a', '#22b8e6', '#1a1d29', '#0e7fa3', '#ffffff', '#ffffff', '#111111', '#ff5fa2', '#ffffff')],
      ['lemon', 'มะนาวม่วง', idPK('#121016', '#c7e94a', '#24202c', '#7a8f2a', '#ffffff', '#ffffff', '#111111', '#8b5cf6', '#ffffff')],
      ['mono', 'ขาวดำ', idPK('#0e0f12', '#f2f3f5', '#8b9099', '#5f646d', '#ffffff', '#facc15', '#111111', '#1d1f24', '#9aa0a8')]]],
    ['pk_grip', 'กริปยาง', { pk: 'grip', fx: 'sink', bga: 0.9 }, [
      ['graphite', 'กราไฟต์', idPK('#0e1014', '#30343c', '#262a31', '#4a505b', '#e5e7eb', '#22d3ee', '#04121a', '#14161a', '#5b616c', { dep: '#0a0b0d' })],
      ['sport', 'ขาวส้มสปอร์ต', idPK('#100d0a', '#e8eaed', '#2c2f35', '#b9bec6', '#ffffff', '#f97316', '#ffffff', '#f97316', '#c2c6cc', { dep: '#8f949b' })],
      ['army', 'เขียวทหาร', idPK('#0f120c', '#4a5536', '#2f3624', '#6b7a4c', '#eef2e0', '#d9f99d', '#1a2010', '#252b1b', '#7a8a58', { dep: '#1a1f12' })]]],
    ['pk_marble', 'หินอ่อน', { pk: 'marble', bga: 0.9 }, [
      ['carrara', 'ขาวคาร์รารา', idPK('#1a1a1c', '#f1f0ec', '#ffffff', '#c9c6be', '#3a3833', '#c9a227', '#ffffff', '#9a968c', '#c9a227')],
      ['noir', 'ดำทองคำ', idPK('#0b0b0c', '#18181a', '#222225', '#3a3a3e', '#f5e6b8', '#e0b84a', '#18181a', '#d4af37', '#6b6b70')],
      ['jade', 'หยกเขียว', idPK('#0b1611', '#2f7a5a', '#1f5a42', '#5fae8a', '#eafff5', '#b8ffde', '#0b1611', '#a8e6c8', '#0f3d2b')]]],
    ['pk_galaxy', 'กาแล็กซี', { pk: 'galaxy', fx: 'glow', ts: 1, bga: 0.9 }, [
      ['nebula', 'เนบิวลา', idPK('#07061a', '#15113a', '#1d1850', '#5b4bd6', '#e9e5ff', '#c084fc', '#12062a', '#a855f7', '#22d3ee')],
      ['cosmic', 'คอสมิกพิงก์', idPK('#12061a', '#2a0f3a', '#3a1650', '#d946ef', '#ffe4fb', '#f472b6', '#1a0516', '#f472b6', '#fb923c')],
      ['deep', 'อวกาศลึก', idPK('#030712', '#0b1730', '#11214a', '#3b82f6', '#dbeafe', '#60a5fa', '#020617', '#2563eb', '#14b8a6')]]],
    ['pk_wood', 'ลายไม้', { pk: 'wood', fx: 'sink', bga: 0.9 }, [
      ['oak', 'โอ๊ก', idPK('#1a120b', '#b07a45', '#8a5a30', '#6b4423', '#fff3e0', '#fbbf24', '#3a240f', '#8a5a30', '#6b4423', { dep: '#5a3a1c' })],
      ['walnut', 'วอลนัท', idPK('#140d08', '#5e3b22', '#4a2e1a', '#3a2312', '#f5e1c8', '#f59e0b', '#2a180b', '#3f2716', '#7a5034', { dep: '#2a180b' })],
      ['birch', 'เบิร์ชขาว', idPK('#1c1a16', '#e9dcc3', '#f6efe0', '#c2ab86', '#5a4630', '#d97706', '#ffffff', '#c7b08a', '#a88b62', { dep: '#c2ab86' })]]],
    ['pk_sakura', 'ซากุระ', { pk: 'sakura', font: 'Fredoka', bga: 0.9 }, [
      ['sweet', 'ชมพูหวาน', idPK('#2a1420', '#ffe1ec', '#ffffff', '#f4a6c1', '#b4466f', '#ff6f9f', '#ffffff', '#ff9cc0', '#ffffff')],
      ['night', 'ซากุระกลางคืน', idPK('#0d0a1a', '#231a3d', '#2e2350', '#7b5fbf', '#ffe4f0', '#ff8fbf', '#1a0f24', '#ffb3d1', '#e879f9')],
      ['matcha', 'ชาเขียวซากุระ', idPK('#11180f', '#d4e8c2', '#f3faea', '#94b77a', '#3f5a2a', '#ff8fab', '#ffffff', '#ffb3c6', '#ffffff')]]],
    ['pk_flame', 'เปลวไฟ', { pk: 'flame', fx: 'glow', font: 'Russo One', bga: 0.9 }, [
      ['fire', 'ไฟแดง', idPK('#0b0606', '#1a0d0b', '#251310', '#5a1d12', '#ffe0cc', '#ff6a1a', '#1a0606', '#ff3b1a', '#ffb01a')],
      ['plasma', 'ไฟฟ้า', idPK('#050812', '#0c1226', '#121a36', '#1e3a8a', '#dbeafe', '#38bdf8', '#03101c', '#2563eb', '#67e8f9')],
      ['ghost', 'ไฟปีศาจ', idPK('#050b06', '#0b160d', '#102014', '#14532d', '#dcfce7', '#4ade80', '#031007', '#16a34a', '#bef264')]]],
    ['pk_topo', 'เส้นชั้นความสูง', { pk: 'topo', font: 'Chakra Petch', bga: 0.9 }, [
      ['sand', 'ผืนทราย', idPK('#1b1710', '#e8dcc0', '#f6efdf', '#b49e72', '#4a3c24', '#e06c2c', '#ffffff', '#a88f5e', '#c9b48a')],
      ['night', 'แผนที่กลางคืน', idPK('#070b12', '#121a26', '#1a2433', '#2d3e55', '#cfe3ff', '#5eead4', '#04131a', '#3b6e8f', '#2d4a66')],
      ['forest', 'เขาเขียว', idPK('#0c140e', '#2b4a33', '#203a28', '#4f7a5a', '#e7f5e9', '#fde047', '#1a2410', '#6e9a76', '#4a7253')]]],
    ['pk_hex', 'รังผึ้ง', { pk: 'hex', font: 'Orbitron', bga: 0.9 }, [
      ['honey', 'น้ำผึ้ง', idPK('#160f05', '#f2b632', '#2a1e0a', '#b07d14', '#fff7db', '#ffffff', '#2a1e0a', '#a8740f', '#ffe08a')],
      ['tech', 'เทคโน', idPK('#05080d', '#111925', '#182232', '#22d3ee', '#cffafe', '#22d3ee', '#04121a', '#22d3ee', '#0e7490', { fx: 'glow' })],
      ['shield', 'โล่แดง', idPK('#0d0506', '#2a0b0e', '#3a1015', '#ef4444', '#fee2e2', '#f87171', '#1a0506', '#ef4444', '#7f1d1d')]]],
    ['pk_classic', 'ปุ่มสีคลาสสิก', { pk: 'gloss', fc: 1, bga: 0.9 }, [
      ['black', 'ดำเงา', idPK('#0b0c0f', '#2a2d34', '#15171b', '#555a64', '#e5e7eb', '#ffffff', '#111111', '#ffffff', '#ffffff')],
      ['white', 'ขาวเงา', idPK('#15171b', '#f3f4f6', '#1f2228', '#c9ccd2', '#e5e7eb', '#22d3ee', '#04121a', '#ffffff', '#ffffff')],
      ['grey', 'เทาเรโทร', idPK('#121316', '#b9bcc2', '#3a3d44', '#8a8e96', '#e5e7eb', '#facc15', '#111111', '#ffffff', '#ffffff')]]],
    ['pk_chrome', 'โครเมียม', { pk: 'chrome', ts: 1, bga: 0.9 }, [
      ['silver', 'เงินขัดเงา', idPK('#0d0f12', '#9aa3ad', '#5f6873', '#dfe4ea', '#ffffff', '#22d3ee', '#04121a', '#f4f7fa', '#4b545e')],
      ['gold', 'ทองขัดเงา', idPK('#120e05', '#c79a2e', '#7a5a14', '#ffe8a3', '#fff8e1', '#ffffff', '#3a2a05', '#fff2c2', '#6b4c10')],
      ['rose', 'โรสโกลด์', idPK('#140b0c', '#d39a8f', '#8f5f58', '#ffe0d8', '#ffffff', '#ffffff', '#3a1a17', '#fff0ec', '#7a4a44')]]],
    ['pk_splash', 'สาดสี', { pk: 'splash', font: 'Bungee', bga: 0.9 }, [
      ['party', 'ปาร์ตี้', idPK('#101014', '#f5f5f5', '#1f2026', '#c8c8cc', '#ffffff', '#ff3ea5', '#ffffff', '#ff3ea5', '#22d3ee')],
      ['citrus', 'มะนาวส้ม', idPK('#0f100c', '#1d1f22', '#2a2d31', '#44474d', '#f5f5f5', '#a3e635', '#111111', '#a3e635', '#fb923c')],
      ['ink', 'หมึกจีน', idPK('#121212', '#f3efe6', '#ffffff', '#bdb6a6', '#1f1f1f', '#111111', '#ffffff', '#1f1f1f', '#e11d48')]]],
    ['pk_tiger', 'ลายเสือ', { pk: 'tiger', bga: 0.9 }, [
      ['bengal', 'เสือโคร่ง', idPK('#120a04', '#f28c28', '#2a1a0c', '#a85a12', '#fff1e0', '#ffffff', '#2a1a0c', '#1a0f06', '#ffd08a')],
      ['white', 'เสือขาว', idPK('#121316', '#f1f2f4', '#2a2c31', '#b9bdc4', '#ffffff', '#60a5fa', '#0b1220', '#1b1d22', '#d4d7dc')],
      ['neon', 'เสือนีออน', idPK('#07060d', '#14111f', '#1c1830', '#c026d3', '#fae8ff', '#e879f9', '#14111f', '#e879f9', '#22d3ee', { fx: 'glow' })]]],
    ['pk_glitch', 'กลิตช์', { pk: 'glitch', font: 'Oxanium', bga: 0.9 }, [
      ['rgb', 'แดงฟ้าเหลื่อม', idPK('#06070b', '#1a1d28', '#2a2f40', '#4a5270', '#e5e7eb', '#22d3ee', '#04121a', '#ff2bd6', '#22d3ee', { fx: 'glow' })],
      ['matrix', 'รหัสเขียว', idPK('#020803', '#0a1c0d', '#123a1a', '#1f7a3a', '#bbf7d0', '#4ade80', '#021006', '#22c55e', '#86efac', { fx: 'glow' })],
      ['vapor', 'เวเปอร์เวฟ', idPK('#140a24', '#2a1450', '#36206a', '#a78bfa', '#fdf4ff', '#f472b6', '#1a0b2e', '#f472b6', '#67e8f9', { fx: 'fill' })]]],
    ['pk_aurora', 'ออโรรา', { pk: 'aurora', bga: 0.9 }, [
      ['north', 'ขั้วโลกเหนือ', idPK('#03101a', '#0a1f33', '#0f2a44', '#2dd4bf', '#e0fffb', '#5eead4', '#03101a', '#34d399', '#818cf8', { ts: 1 })],
      ['dusk', 'ฟ้ายามเย็น', idPK('#160a14', '#2a1130', '#3a1840', '#fb923c', '#fff1e6', '#fdba74', '#1a0a10', '#fb7185', '#fbbf24', { ts: 1 })],
      ['candy', 'ลูกกวาด', idPK('#f7f2ff', '#efe7ff', '#ffffff', '#c4b5fd', '#5b3fa0', '#a855f7', '#ffffff', '#f9a8d4', '#93c5fd', { ts: 0 })]]],
    ['pk_comic', 'คอมิก', { pk: 'halftone', font: 'Bungee', bga: 0.92 }, [
      ['pop', 'ป๊อปอาร์ต', idPK('#111111', '#ffd23f', '#ffffff', '#111111', '#111111', '#ff3b3b', '#ffffff', '#ff3b3b', '#111111')],
      ['sky', 'ฟ้าการ์ตูน', idPK('#0b1220', '#38bdf8', '#ffffff', '#0b1220', '#0b1220', '#facc15', '#0b1220', '#1d4ed8', '#0b1220')],
      ['manga', 'ขาวดำมังงะ', idPK('#ffffff', '#ffffff', '#f3f3f3', '#111111', '#111111', '#111111', '#ffffff', '#111111', '#111111')]]],
    ['pk_leather', 'หนังเย็บ', { pk: 'leather', fx: 'sink', bga: 0.9 }, [
      ['vintage', 'น้ำตาลวินเทจ', idPK('#140c07', '#6b3f22', '#4a2a15', '#3a1f0e', '#f5e1c8', '#e0a050', '#2a1608', '#f0c890', '#3a1f0e', { dep: '#2a1608' })],
      ['sport', 'ดำด้ายแดง', idPK('#0b0b0c', '#222225', '#333338', '#4a4a50', '#e5e5e5', '#ef4444', '#ffffff', '#ef4444', '#0a0a0b', { dep: '#050505' })],
      ['cream', 'ครีม', idPK('#1a160f', '#e8d8b8', '#f5ead2', '#b39a6c', '#5a4528', '#a0522d', '#ffffff', '#8a5a30', '#b39a6c', { dep: '#b39a6c' })]]]
  ];
  ID_PAD_SKINS.forEach(([id, name, base, vars]) => ID_THEMES.push([id, name, { ...vars[0][2], ...base }]));
  const ID_THEME_VARS = Object.fromEntries([...ID_SKINS, ...ID_PAD_SKINS].map(s => [s[0], s[3]]));
  let ID_UID = 0;
  // a fixed pseudo-random sequence, so stars and drips stay put each time the widget is drawn again
  const idRand = (seed) => { let s = (Math.abs(Math.round(seed)) % 2147483646) + 1; return () => (s = (s * 16807) % 2147483647) / 2147483647; };
  const idStar4 = (cx, cy, s) => `M${cx} ${cy - s}Q${cx} ${cy} ${cx + s} ${cy}Q${cx} ${cy} ${cx} ${cy + s}Q${cx} ${cy} ${cx - s} ${cy}Q${cx} ${cy} ${cx} ${cy - s}Z`;
  const idSteps = (X, Y, W, H, k) => `M${X + 2 * k} ${Y}H${X + W - 2 * k}V${Y + k}H${X + W - k}V${Y + 2 * k}H${X + W}V${Y + H - 2 * k}H${X + W - k}V${Y + H - k}H${X + W - 2 * k}V${Y + H}H${X + 2 * k}V${Y + H - k}H${X + k}V${Y + H - 2 * k}H${X}V${Y + 2 * k}H${X + k}V${Y + k}H${X + 2 * k}Z`;
  const f1 = (n) => Math.round(n * 10) / 10;
  // the drawing of a skin around the background box X, Y, W, H: defs, under the background (pre), over the
  // background (mid), over the keys (post), margins top / right / bottom / left, an own background, svg style
  function idDeco(o, X, Y, W, H) {
    const d = { defs: '', pre: '', mid: '', post: '', m: [3, 3, 3, 3], bg: '', style: '' }, uid = 'idk' + (++ID_UID);
    const rnd = idRand(W * 31 + H * 17 + o.sk.length * 101);
    const S = (v) => `style="fill:var(${v})"`;
    if (o.gloss === 'jelly') {
      d.defs += `<linearGradient id="${uid}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:#fff;stop-opacity:.95"/><stop offset=".42" style="stop-color:var(--id-cap);stop-opacity:.8"/><stop offset="1" style="stop-color:var(--id-edge);stop-opacity:.55"/></linearGradient>`;
      d.style += `--id-capfill:url(#${uid}g);`;
    }
    if (o.gloss === 'liquid') {
      d.defs += `<linearGradient id="${uid}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:#fff;stop-opacity:.3"/><stop offset=".45" style="stop-color:var(--id-cap)"/><stop offset=".75" style="stop-color:var(--id-cap)"/><stop offset="1" style="stop-color:#fff;stop-opacity:.12"/></linearGradient>`
        + `<linearGradient id="${uid}r" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:#fff;stop-opacity:.95"/><stop offset=".3" style="stop-color:#fff;stop-opacity:.2"/><stop offset=".62" style="stop-color:#fff;stop-opacity:.08"/><stop offset="1" style="stop-color:#fff;stop-opacity:.6"/></linearGradient>`;
      d.style += `--id-capfill:url(#${uid}g);--id-capstroke:url(#${uid}r);`;
      d.mid += `<rect x="${X}" y="${Y}" width="${W}" height="${H}" rx="18" fill="none" style="stroke:url(#${uid}r)" stroke-width="2"/>`;
    }
    switch (o.sk) {
      case 'pixel':
        d.bg = `<path class="id-bg id-bg-line" d="${idSteps(X, Y, W, H, 6)}"/>`;
        d.mid = `<path d="${idSteps(X + 7, Y + 7, W - 14, H - 14, 4)}" fill="none" style="stroke:var(--id-edge)" stroke-width="2" opacity=".45"/>`;
        break;
      case 'stars': {
        const n = Math.max(14, Math.min(80, Math.round(W * H / 4200)));
        for (let i = 0; i < n; i++) d.mid += `<circle cx="${f1(X + 6 + rnd() * (W - 12))}" cy="${f1(Y + 6 + rnd() * (H - 12))}" r="${f1(0.6 + rnd() * 1.4)}" ${S('--id-d1')} opacity="${f1(0.3 + rnd() * 0.6)}"/>`;
        for (let c = 0; c < 2; c++) {
          let x = X + 20 + rnd() * W * 0.45 + c * W * 0.4, y = Y + 20 + rnd() * (H - 40); const pts = [];
          for (let i = 0; i < 5; i++) { pts.push([f1(x), f1(y)]); x = Math.min(X + W - 12, x + 22 + rnd() * 40); y = Math.min(Y + H - 12, Math.max(Y + 12, y + (rnd() - 0.5) * 60)); }
          d.mid += `<polyline points="${pts.map(p => p.join(',')).join(' ')}" fill="none" style="stroke:var(--id-d1)" stroke-width="1" opacity=".35"/>` + pts.map(p => `<circle cx="${p[0]}" cy="${p[1]}" r="2.2" ${S('--id-d1')} opacity=".7"/>`).join('');
        }
        d.post = `<path d="${idStar4(X + W / 2, Y, 10)}" ${S('--id-acc')}/><path d="${idStar4(X + W / 2 - 22, Y + 2, 4)}" ${S('--id-d1')} opacity=".8"/><path d="${idStar4(X + W / 2 + 22, Y + 2, 4)}" ${S('--id-d1')} opacity=".8"/>`;
        d.m = [12, 3, 3, 3];
        break;
      }
      case 'stained': {
        const cx = X + W / 2;
        d.mid = `<rect x="${X + 5}" y="${Y + 5}" width="${W - 10}" height="${H - 10}" rx="14" fill="none" style="stroke:var(--id-d1)" stroke-width="1.5" opacity=".75"/>`;
        d.post = `<path d="M${cx} ${Y - 11}L${cx + 13} ${Y}L${cx} ${Y + 11}L${cx - 13} ${Y}Z" style="fill:var(--id-d1);stroke:var(--id-edge)" stroke-width="2"/><circle cx="${cx}" cy="${Y}" r="3" style="fill:var(--id-edge)"/>`;
        d.m = [13, 3, 3, 3];
        break;
      }
      case 'jelly':
        for (let i = 0; i < 6; i++) {
          const cx = i % 2 ? X + W - 10 - rnd() * W * 0.18 : X + 10 + rnd() * W * 0.18, cy = Y + 8 + rnd() * (H - 16), r = 2.5 + rnd() * 5;
          d.mid += `<circle cx="${f1(cx)}" cy="${f1(cy)}" r="${f1(r)}" fill="#fff" fill-opacity=".3" stroke="#fff" stroke-opacity=".75" stroke-width="1.2"/>`;
        }
        d.bg = `<rect class="id-bg" x="${X}" y="${Y}" width="${W}" height="${H}" rx="26"/>`;
        break;
      case 'cat': {
        const E = Math.max(26, Math.min(58, W * 0.11)), h = E * 0.85;
        const ear = (a, flip) => {
          const t = flip ? a + E * 0.75 : a + E * 0.25, ti = flip ? a + E * 0.7 : a + E * 0.3;
          return `<path d="M${f1(a)} ${Y + 3}L${f1(t)} ${f1(Y - h)}L${f1(a + E)} ${Y + 3}Z" class="id-bg"/>`
            + `<path d="M${f1(a)} ${Y + 1}L${f1(t)} ${f1(Y - h)}L${f1(a + E)} ${Y + 1}" fill="none" style="stroke:var(--id-edge)" stroke-width="2" stroke-linejoin="round"/>`
            + `<path d="M${f1(a + E * 0.24)} ${Y + 1}L${f1(ti)} ${f1(Y - h * 0.58)}L${f1(a + E * 0.76)} ${Y + 1}Z" ${S('--id-d1')} opacity=".85"/>`;
        };
        d.pre = ear(X + W * 0.07, false) + ear(X + W * 0.93 - E, true);
        const paw = (cx, cy, s) => `<ellipse cx="${f1(cx)}" cy="${f1(cy + s * 0.35)}" rx="${f1(s * 0.6)}" ry="${f1(s * 0.48)}"/>` + [[-0.62, -0.22], [-0.22, -0.62], [0.22, -0.62], [0.62, -0.22]].map(([a, b]) => `<circle cx="${f1(cx + a * s)}" cy="${f1(cy + b * s)}" r="${f1(s * 0.22)}"/>`).join('');
        let p = ''; for (let i = 0; i < 4; i++) p += paw(X + 24 + i * 17, Y + H - 7 + (i % 2 ? -2 : 2), 4.6);
        d.mid = `<g ${S('--id-d1')} opacity=".55">${p}</g>`;
        d.m = [Math.ceil(h) + 3, 3, 3, 3];
        break;
      }
      case 'angel': {
        const L = Math.max(26, Math.min(52, H * 0.3)), cy = Y + H * 0.42;
        const wing = (sx) => {
          const x0 = sx > 0 ? X + W - 4 : X + 4; let out = '';
          for (let i = 0; i < 3; i++) {
            const l = L * (1 - i * 0.2), y0 = cy - 12 + i * 11, ty = cy - L * 0.55 + i * L * 0.42;
            out += `<path d="M${x0} ${f1(y0)}Q${f1(x0 + sx * l * 0.45)} ${f1(y0 - l * 0.3)} ${f1(x0 + sx * l)} ${f1(ty)}Q${f1(x0 + sx * l * 0.55)} ${f1(ty + l * 0.32)} ${x0} ${f1(y0 + 10)}Z"/>`;
          }
          return out;
        };
        d.pre = `<g style="fill:var(--id-d1);stroke:var(--id-edge)" stroke-width="1.6" stroke-linejoin="round">${wing(-1)}${wing(1)}</g>`;
        d.post = `<ellipse cx="${X + W / 2}" cy="${Y - 11}" rx="${f1(Math.min(58, W * 0.11))}" ry="6" fill="none" style="stroke:var(--id-d2)" stroke-width="4"/>`;
        for (let i = 0; i < 3; i++) d.mid += `<path d="${idStar4(f1(X + 18 + rnd() * (W - 36)), f1(Y + 10 + rnd() * (H - 20)), 5)}" ${S('--id-d2')} opacity=".55"/>`;
        d.m = [22, Math.ceil(L) + 2, 3, Math.ceil(L) + 2];
        break;
      }
      case 'hud': {
        const g = 8, l = 24, br = (x, y, sx, sy) => `M${x} ${y + sy * l}V${y}H${x + sx * l}`;
        d.post = `<path d="${br(X - g, Y - g, 1, 1)}${br(X + W + g, Y - g, -1, 1)}${br(X - g, Y + H + g, 1, -1)}${br(X + W + g, Y + H + g, -1, -1)}" fill="none" style="stroke:var(--id-d1)" stroke-width="3"/>`;
        let t = ''; const a = X + W * 0.18, b = X + W * 0.82;
        for (let x = a, i = 0; x <= b; x += 8, i++) t += `M${f1(x)} ${Y + H + 5}v${i % 5 ? 4 : 9}`;
        d.post += `<path d="${t}" style="stroke:var(--id-d1)" stroke-width="1.4" opacity=".7"/><path d="M${X + W / 2 - 5} ${Y + H + 17}L${X + W / 2} ${Y + H + 11}L${X + W / 2 + 5} ${Y + H + 17}Z" ${S('--id-acc')}/>`;
        d.mid = [0, 1, 2].map(i => `<rect x="${X + W - 44 + i * 11}" y="${Y + 4}" width="7" height="5" ${S(i === 2 ? '--id-acc' : '--id-d1')} opacity="${i === 2 ? 1 : 0.6}"/>`).join('');
        d.m = [11, 11, 20, 11];
        break;
      }
      case 'choco': {
        d.defs += `<clipPath id="${uid}c"><rect x="${X}" y="${Y}" width="${W}" height="${H}" rx="18"/></clipPath>`;
        let p = `M${X} ${Y}H${X + W}V${Y + 5}`, x = X + W;
        while (x > X + 10) {   // drips from right to left, none past the left edge
          const gap = 6 + rnd() * 16, s0 = x - gap * 0.2, w = Math.min(s0 - X - 2, 10 + rnd() * 16), dep = 3 + rnd() * 8;
          if (w < 4) break;
          p += `L${f1(s0)} ${Y + 5}Q${f1(s0)} ${f1(Y + 5 + dep)} ${f1(s0 - w / 2)} ${f1(Y + 5 + dep)}Q${f1(s0 - w)} ${f1(Y + 5 + dep)} ${f1(s0 - w)} ${Y + 5}`;
          x -= w + gap;
        }
        d.mid = `<path d="${p}L${X} ${Y + 5}Z" clip-path="url(#${uid}c)" ${S('--id-d1')}/>`;
        break;
      }
      case 'macaron': {
        const cx = X + W / 2;
        d.defs += `<pattern id="${uid}s" width="18" height="10" patternUnits="userSpaceOnUse"><rect width="9" height="10" style="fill:var(--id-d2)"/></pattern>`;
        d.mid = `<rect x="${X}" y="${Y}" width="${W}" height="${H}" rx="18" fill="url(#${uid}s)" opacity=".6"/>`;
        d.post = `<g style="fill:var(--id-d1)" stroke="rgba(0,0,0,.15)" stroke-width="1.2"><path d="M${cx - 4} ${Y + 3}L${cx - 13} ${Y + 17}L${cx - 6} ${Y + 15}L${cx - 3} ${Y + 21}L${cx + 1} ${Y + 4}Z"/><path d="M${cx + 4} ${Y + 3}L${cx + 13} ${Y + 17}L${cx + 6} ${Y + 15}L${cx + 3} ${Y + 21}L${cx - 1} ${Y + 4}Z"/>`
          + `<path d="M${cx} ${Y}Q${cx - 20} ${Y - 17} ${cx - 25} ${Y - 3}Q${cx - 22} ${Y + 11} ${cx} ${Y}Z"/><path d="M${cx} ${Y}Q${cx + 20} ${Y - 17} ${cx + 25} ${Y - 3}Q${cx + 22} ${Y + 11} ${cx} ${Y}Z"/><circle cx="${cx}" cy="${Y}" r="5"/></g>`;
        d.m = [15, 3, 3, 3];
        break;
      }
      case 'neon': {
        d.post = `<path d="M${X} ${Y + 44}V${Y + 18}Q${X} ${Y} ${X + 18} ${Y}H${X + 56}" fill="none" style="stroke:var(--id-edge)" stroke-width="4" stroke-linecap="round"/>`
          + `<path d="M${X + W} ${Y + H - 44}V${Y + H - 18}Q${X + W} ${Y + H} ${X + W - 18} ${Y + H}H${X + W - 56}" fill="none" style="stroke:var(--id-d1)" stroke-width="4" stroke-linecap="round"/>`
          + [0, 1, 2].map(i => `<path d="M${X + 16 + i * 12} ${Y + H + 12}h6l6 -8h-6Z" ${S('--id-d1')}/>`).join('')
          + [0, 1, 2].map(i => `<path d="M${X + W - 40 + i * 12} ${Y - 4}h6l6 -8h-6Z" ${S('--id-edge')}/>`).join('');
        d.m = [14, 3, 14, 3];
        break;
      }
      case 'racing': {
        d.defs += `<pattern id="${uid}w" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="4" height="4" style="fill:var(--id-d2)"/><rect x="4" y="4" width="4" height="4" style="fill:var(--id-d2)"/></pattern>`;
        d.mid = `<rect x="${X}" y="${Y}" width="${W}" height="${H}" rx="18" fill="url(#${uid}w)"/>`;
        const n = 12, w = 9, g = 3, x0 = X + W / 2 - (n * w + (n - 1) * g) / 2;
        for (let i = 0; i < n; i++) d.post += `<rect x="${f1(x0 + i * (w + g))}" y="${Y + 4}" width="${w}" height="5" rx="1.5" fill="${i < 6 ? '#22c55e' : i < 9 ? '#facc15' : '#ef4444'}"/>`;
        d.post += [0, 1].map(i => `<path d="M${X + 14 + i * 13} ${Y + H + 12}h7l7 -10h-7Z" ${S('--id-acc')}/><path d="M${X + W - 42 + i * 13} ${Y + H + 12}h7l7 -10h-7Z" ${S('--id-acc')}/>`).join('');
        d.m = [3, 3, 14, 3];
        break;
      }
    }
    return d;
  }
  // background, skin drawing and the keys in one picture; the view box grows to hold what a skin draws outside
  function idWrap(o, X, Y, W, H, inner, vbOverride) {
    let d = o.sk ? idDeco(o, X, Y, W, H) : null;
    // background off: only the keys, mouse and pad. The panel and every skin piece around it (ears, wings, brackets,
    // patterns) go, as the owner chose: pieces floating round the device did not look good. Gradients stay (keys use them).
    if (d && !o.bgOn) d = { ...d, pre: '', mid: '', post: '', m: [0, 0, 0, 0] };
    const m = d ? d.m : [0, 0, 0, 0];
    const vb = vbOverride || [X - m[3], Y - m[0], W + m[1] + m[3], H + m[0] + m[2]];
    const bg = !o.bgOn ? '' : (d && d.bg) || `<rect class="id-bg" x="${X}" y="${Y}" width="${W}" height="${H}" rx="18"/>`;
    return `<svg class="id-svg" viewBox="${vb.join(' ')}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg"${d && d.style ? ` style="${d.style}"` : ''}>${d && d.defs ? `<defs>${d.defs}</defs>` : ''}${d ? d.pre : ''}${bg}${d ? d.mid : ''}${inner}${d ? d.post : ''}</svg>`;
  }
  const ID_THEME = Object.fromEntries(ID_THEMES.map(t => [t[0], t[2]]));
  // rows of [label, key, width in key units]; a null key is an empty gap
  const ID_ROWS = {
    fps: [[['TAB', 'TAB', 1.5], ['Q', 'Q', 1], ['W', 'W', 1], ['E', 'E', 1], ['R', 'R', 1]],
          [['SHIFT', 'SHIFT', 1.5], ['A', 'A', 1], ['S', 'S', 1], ['D', 'D', 1], ['F', 'F', 1]],
          [['CTRL', 'CTRL', 1.5], ['SPACE', 'SPACE', 3], ['V', 'V', 1]]],
    fps_plus: [[['ESC', 'ESC', 1], ['1', '1', 1], ['2', '2', 1], ['3', '3', 1], ['4', '4', 1], ['5', '5', 1], ['6', '6', 1]],
          [['TAB', 'TAB', 1.5], ['Q', 'Q', 1], ['W', 'W', 1], ['E', 'E', 1], ['R', 'R', 1], ['T', 'T', 1]],
          [['CAPS', 'CAPS', 1.75], ['A', 'A', 1], ['S', 'S', 1], ['D', 'D', 1], ['F', 'F', 1], ['G', 'G', 1]],
          [['SHIFT', 'SHIFT', 2.25], ['Z', 'Z', 1], ['X', 'X', 1], ['C', 'C', 1], ['V', 'V', 1], ['B', 'B', 1]],
          [['CTRL', 'CTRL', 1.25], ['ALT', 'ALT', 1.25], ['SPACE', 'SPACE', 3], ['M', 'M', 1]]],
    wasd: [[[null, null, 1], ['W', 'W', 1], [null, null, 1]],
          [['A', 'A', 1], ['S', 'S', 1], ['D', 'D', 1]],
          [['SPACE', 'SPACE', 3]]],
    arrows: [[[null, null, 4.2], ['↑', 'UP', 1]],
          [['SPACE', 'SPACE', 3], [null, null, 0.2], ['←', 'LEFT', 1], ['↓', 'DOWN', 1], ['→', 'RIGHT', 1]]]
  };
  const ID = { st: { k: [], m: [], p: null, ps: {}, pl: [], pa: null }, plSig: '', es: null, sig: '', mv: [0, 0], raf: 0, wheelT: {} }, ID_REG = new Map();
  const idCol = (c, fb) => (/^#[0-9a-f]{3,8}$/i.test(String(c || '')) ? c : fb);
  // controller: each button can have its own colour (w.idBtnCol = { A: '#22c55e', ... }); the press colour stays shared
  const ID_PAD_KEYS = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'BACK', 'START', 'HOME', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'LS', 'RS', 'PAD'];
  function idBtnCols(m) {
    const out = {};
    if (m && typeof m === 'object') ID_PAD_KEYS.forEach(k => { if (/^#[0-9a-f]{6}$/i.test(String(m[k] || ''))) out[k] = m[k]; });
    return out;
  }
  // each button can also have its own look when pressed (w.idBtnFx = { A: 'pop' }) and its own press colour (w.idBtnAcc)
  const ID_BTN_FX = [['', 'ตามที่ตั้งรวม'], ['fill', 'เติมสี'], ['glow', 'เรืองแสง'], ['outline', 'ขอบสี'], ['sink', 'ยุบลง'], ['pop', 'ขยาย'], ['none', 'ไม่เปลี่ยน']];
  function idBtnFxs(m) {
    const out = {};
    if (m && typeof m === 'object') ID_PAD_KEYS.forEach(k => { if (ID_BTN_FX.some(f => f[0] && f[0] === m[k])) out[k] = m[k]; });
    return out;
  }
  // dark or light letters, whichever reads better on the button's own colour
  const idInk = (hex) => { const n = parseInt(hex.slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255; return (r * 299 + g * 587 + b * 114) / 1000 > 150 ? '#111827' : '#ffffff'; };
  function idPadOwn(svg, o) {
    const cols = o.btnCol, accs = o.btnAcc, fxs = o.btnFx;
    if (!Object.keys(cols).length && !Object.keys(accs).length && !Object.keys(fxs).length) return svg;
    return svg.replace(/<g class="(id-k|id-trig)([^"]*)" (data-pk|data-pt|data-pb|data-lv)="([^"]+)"/g, (m, cls, rest, attr, v) => {
      const key = attr === 'data-lv' ? 'LS' : attr === 'data-pk' ? v : v.toUpperCase(), col = cols[key], acc = accs[key], fx = fxs[key];
      if (!col && !acc && !fx) return m;
      const st = (col ? `--id-own:${col};--id-cap:${col};--id-txt:${idInk(col)};` : '') + (acc ? `--id-acc:${acc};--id-acct:${idInk(acc)};` : '');
      return `<g class="${cls}${rest}${col ? ' id-own' : ''}${fx ? ' id-bp id-bp-' + fx : ''}" ${attr}="${v}"${st ? ` style="${st}"` : ''}`;
    });
  }
  function idOpts(w) {
    const layout = ['fps', 'fps_plus', 'wasd', 'arrows', 'mouse', 'pad', 'custom'].includes(w.idLayout) ? w.idLayout : 'fps';
    const theme = ID_THEME[w.idStyle] ? w.idStyle : 'dark', vars = ID_THEME_VARS[theme];
    const vr = vars ? (vars.find(v => v[0] === w.idVar) || vars[0]) : null, t = vr ? { ...ID_THEME[theme], ...vr[2] } : ID_THEME[theme];
    const op = Math.min(100, Math.max(0, Number.isFinite(Number(w.idBgOp)) && w.idBgOp !== '' && w.idBgOp != null ? Number(w.idBgOp) : 100));
    const press = ID_PRESS.some(x => x[0] === w.idPress) && w.idPress !== 'theme' ? w.idPress : (t.fx || 'fill');
    return {
      layout, theme, t, press, mouse: w.idMouse !== false, line: w.idLine !== false, padLab: w.idPadLab !== false,
      pad: ID_PADS.some(x => x[0] === w.idPad) ? w.idPad : 'auto', padDev: String(w.idPadDev || ''),
      shape: ID_SHAPES.some(x => x[0] === w.idShape) ? w.idShape : (t.shape || 'rounded'),
      font: ID_FONTS.includes(w.idFont) ? w.idFont : (t.font || 'Kanit'),
      sk: t.sk || '', pk: t.pk || '', fc: !!t.fc, vari: vr ? vr[0] : '', gloss: t.gloss || '', d1: t.d1 || t.edge, d2: t.d2 || t.acc,
      pal: t.pal && !w.idCap ? [t.g1, t.g2, t.g3, t.g4] : null,
      bgOp: op, bgOn: w.idBgOn !== false, bare: w.idPadBare === true, btnCol: idBtnCols(w.idBtnCol), btnAcc: idBtnCols(w.idBtnAcc), btnFx: idBtnFxs(w.idBtnFx),
      bg: idCol(w.idBg, t.bg), bga: (w.idBg && !t.bga ? 0.85 : t.bga) * op / 100,
      cap: idCol(w.idCap, t.cap), edge: idCol(w.idEdge, t.edge), txt: idCol(w.idTxt, t.txt), body: idCol(w.idBody, t.body),
      ring: t.ring, acc: idCol(w.idAcc, t.acc), acct: idCol(w.idAccTxt, t.acct), dep: t.dep || 'rgba(0,0,0,.45)', ts: !!t.ts
    };
  }
  const idKw = (wu) => wu * ID_U + (wu - 1) * ID_G;
  // wide fonts get smaller labels so SHIFT / SPACE still fit their keys
  const ID_FONT_SCALE = { 'Press Start 2P': 0.6, 'Silkscreen': 0.78, 'Bungee': 0.84, 'Audiowide': 0.86, 'Orbitron': 0.86, 'Black Ops One': 0.9, 'Russo One': 0.92, 'Oxanium': 0.95, 'Teko': 1.15, 'Bebas Neue': 1.12, 'Rajdhani': 1.05 };
  const ID_RX = { square: 4, rounded: 10, round: 24 };
  function idKey(c, x, y, wpx, hpx, label, key, size) {
    const on = key && c.down.has(key) ? ' on' : '', rx = Math.min(ID_RX[c.o.shape], wpx / 2, hpx / 2);
    label = piEsc(String(label));
    const len = [...String(label)].length;
    const fs = Math.max(8, Math.round((len > 3 ? 17 : len > 1 ? 19 : 26) * (ID_FONT_SCALE[c.o.font] || 1) * (size || 1)));
    return `<g class="id-k${on}" data-k="${key || ''}"><rect class="id-dep" x="${x}" y="${y + 5}" width="${wpx}" height="${hpx}" rx="${rx}"/><rect class="id-cap" x="${x}" y="${y}" width="${wpx}" height="${hpx}" rx="${rx}"/><text class="id-lab" x="${x + wpx / 2}" y="${y + hpx / 2}" font-size="${fs}">${label}</text></g>`;
  }
  // keyboard block: returns [svg, width, height]
  function idKeyboard(c, layout) {
    const rows = ID_ROWS[layout]; if (!rows) return ['', 0, 0];
    let out = '', maxW = 0;
    rows.forEach((row, r) => {
      let x = 0; const y = r * (ID_U + ID_G);
      row.forEach(([label, key, wu]) => {
        const wpx = idKw(wu);
        if (key) out += idKey(c, x, y, wpx, ID_U, label, key);
        x += wpx + ID_G;
      });
      maxW = Math.max(maxW, x - ID_G);
    });
    return [out, maxW, rows.length * (ID_U + ID_G) - ID_G + 5];
  }
  // mouse: two side buttons, then the body with left / right buttons, the wheel and the movement circle
  function idMouse(c, x0, h) {
    const o = c.o, sideW = 34, bw = 150, bh = Math.max(200, h), x = x0 + sideW + 10, y = (h - bh) / 2;
    const cx = x + bw / 2, top = y + bh * 0.42, wheelW = 26;
    const on = (k) => (c.down.has(k) ? ' on' : '');
    const body = `M${x} ${y + bw / 2} A${bw / 2} ${bw / 2} 0 0 1 ${x + bw} ${y + bw / 2} L${x + bw} ${y + bh - bw / 2} A${bw / 2} ${bw / 2} 0 0 1 ${x} ${y + bh - bw / 2} Z`;
    const lb = `M${x} ${top} L${x} ${y + bw / 2} A${bw / 2} ${bw / 2} 0 0 1 ${cx - 2} ${y} L${cx - 2} ${top} Z`;
    const rb = `M${x + bw} ${top} L${x + bw} ${y + bw / 2} A${bw / 2} ${bw / 2} 0 0 0 ${cx + 2} ${y} L${cx + 2} ${top} Z`;
    const wy = y + 22, wh = top - y - 36, seg = wh / 3;
    const cr = Math.min(bw * 0.36, (y + bh - top) * 0.36), ccy = top + (y + bh - top) / 2;
    const p = c.move || [0, 0];
    const side = (k, lab, yy) => `<g class="id-k${on(k)}" data-k="${k}"><rect class="id-cap" x="${x0}" y="${yy}" width="${sideW}" height="54" rx="9"/><text class="id-lab" x="${x0 + sideW / 2}" y="${yy + 27}" font-size="${Math.round(15 * Math.min(1, ID_FONT_SCALE[o.font] || 1))}">${lab}</text></g>`;
    return [`<g class="id-mouse">
      ${side('M5', 'X2', h / 2 - 60)}${side('M4', 'X1', h / 2 + 6)}
      <path class="id-body" d="${body}"/>
      <g class="id-k${on('M1')}" data-k="M1"><path class="id-cap id-mb" d="${lb}"/></g>
      <g class="id-k${on('M2')}" data-k="M2"><path class="id-cap id-mb" d="${rb}"/></g>
      <g class="id-k id-wheel" data-k="WU"><rect class="id-cap" x="${cx - wheelW / 2}" y="${wy}" width="${wheelW}" height="${seg}" rx="8"/><path class="id-arrow" d="M${cx - 6} ${wy + seg / 2 + 3} L${cx} ${wy + seg / 2 - 4} L${cx + 6} ${wy + seg / 2 + 3}"/></g>
      <g class="id-k${on('M3')}" data-k="M3"><rect class="id-cap" x="${cx - wheelW / 2}" y="${wy + seg}" width="${wheelW}" height="${seg}" rx="6"/><path class="id-arrow" d="M${cx - 6} ${wy + seg * 1.5 - 4} H${cx + 6} M${cx - 6} ${wy + seg * 1.5} H${cx + 6} M${cx - 6} ${wy + seg * 1.5 + 4} H${cx + 6}"/></g>
      <g class="id-k id-wheel" data-k="WD"><rect class="id-cap" x="${cx - wheelW / 2}" y="${wy + seg * 2}" width="${wheelW}" height="${seg}" rx="8"/><path class="id-arrow" d="M${cx - 6} ${wy + seg * 2.5 - 3} L${cx} ${wy + seg * 2.5 + 4} L${cx + 6} ${wy + seg * 2.5 - 3}"/></g>
      <g class="id-move${c.move ? ' moving' : ''}" data-cx="${cx}" data-cy="${ccy}" data-r="${cr}">
        <circle class="id-ring" cx="${cx}" cy="${ccy}" r="${cr}"/>
        <circle class="id-ring id-ring2" cx="${cx}" cy="${ccy}" r="${cr * 0.55}"/>
        <path class="id-cross" d="M${cx - cr} ${ccy} H${cx + cr} M${cx} ${ccy - cr} V${ccy + cr}"/>
        ${o.line ? `<line class="id-line" x1="${cx}" y1="${ccy}" x2="${cx + p[0] * cr}" y2="${ccy + p[1] * cr}"/>` : ''}
        <circle class="id-dot" cx="${cx + p[0] * cr}" cy="${ccy + p[1] * cr}" r="${Math.max(5, cr * 0.13)}"/>
      </g>
    </g>`, sideW + 10 + bw, Math.max(h, bh)];
  }
  // controller, drawn in a 520 x 340 box. Every part sits inside the body: Xbox has the left stick high and the
  // d-pad low; PlayStation has the d-pad high and both sticks low with the touchpad between the halves
  // which pad a widget shows: its chosen one, or the one used last ("auto"); own names for pads are kept on this PC
  const idPadOf = (w) => { const dev = String((w && w.idPadDev) || ''); return dev ? (ID.st.ps[dev] || null) : ID.st.p; };
  const idPadNames = () => { try { return JSON.parse(localStorage.getItem('bp3_pad_names') || '{}') || {}; } catch (_) { return {}; } };
  const idPadName = (id, fallback) => { const n = idPadNames()[id]; return (n && String(n).trim()) || fallback || id; };
  // what a pad widget draws: body kind, and the button names (Xbox letters or PlayStation symbols)
  function idPadDraw(o, pad) {
    const dev = pad && pad.kind ? (pad.kind === 'xbox' ? 'xbox' : 'ps') : 'xbox';
    return o.pad === 'auto' ? [dev, dev] : o.pad === 'arcade' ? ['arcade', dev] : [o.pad, o.pad];
  }
  // arcade stick (fighting games): a lever on the left, 8 buttons in the usual two curved rows
  function idArcade(c, lab) {
    const p = c.pad, b = new Set((p && p.b) || []), ps = lab === 'ps';
    const on = (k) => (b.has(k) ? ' on' : '');
    const tv = (k) => (p ? Math.max(0, Math.min(1, Number(p[k]) || 0)) : 0);
    const btn = (k, cx, cy, r, t, attr) => `<g class="id-k${attr ? (tv(attr) > 0.5 ? ' on' : '') : on(k)}" ${attr ? `data-pb="${attr}"` : `data-pk="${k}"`}><circle class="id-cap" cx="${cx}" cy="${cy}" r="${r}"/>${t ? `<text class="id-lab id-flab" x="${cx}" y="${cy}" font-size="${t.length > 1 ? r * 0.78 : r * 0.95}">${t}</text>` : ''}</g>`;
    const [lx, ly] = idLeverXY(p), T = 36, cx = 140, cy = 192, bx = cx + lx * T, by = cy + ly * T, moved = !!(lx || ly);
    const L = ps ? ['□', '△', 'R1', 'L1', '✕', '○', 'R2', 'L2'] : ['X', 'Y', 'RB', 'LB', 'A', 'B', 'RT', 'LT'];
    return `<g class="id-pad id-arcade id-pad-${ps ? 'ps' : 'xbox'}">${c.o.bare ? '' : `<rect class="id-body" x="8" y="46" width="504" height="250" rx="30"/>${idPadSkin(c.o, ID_ARC_BODY, [8, 46, 512, 296])}`}`
      + btn('BACK', 52, 82, 10, '') + btn('HOME', 84, 82, 10, '') + btn('START', 116, 82, 10, '')
      + `<g class="id-lever" data-lever="1" data-cx="${cx}" data-cy="${cy}" data-t="${T}"><circle class="id-cap id-stick-base" cx="${cx}" cy="${cy}" r="60"/>`
      + `<circle class="id-shaft-hole" cx="${cx}" cy="${cy}" r="11"/><line class="id-shaft" x1="${cx}" y1="${cy}" x2="${bx.toFixed(1)}" y2="${by.toFixed(1)}"/>`
      + `<g class="id-k${moved ? ' on' : ''}" data-lv="1"><circle class="id-cap id-stick-top id-ball" cx="${cx}" cy="${cy}" r="25" transform="translate(${(lx * T).toFixed(1)} ${(ly * T).toFixed(1)})"/></g></g>`
      + btn('X', 282, 170, 25, L[0]) + btn('Y', 342, 152, 25, L[1]) + btn('RB', 404, 152, 25, L[2]) + btn('LB', 464, 160, 25, L[3])
      + btn('A', 272, 234, 25, L[4]) + btn('B', 332, 216, 25, L[5]) + btn('RT', 394, 216, 25, L[6], 'rt') + btn('LT', 454, 224, 25, L[7], 'lt')
      + `</g>`;
  }
  // the lever follows the d-pad (most sticks) or the left stick (sticks set to analog mode)
  function idLeverXY(p) {
    if (!p) return [0, 0];
    const b = new Set(p.b || []);
    let x = (b.has('RIGHT') ? 1 : 0) - (b.has('LEFT') ? 1 : 0), y = (b.has('DOWN') ? 1 : 0) - (b.has('UP') ? 1 : 0);
    if (!x && !y) { x = Number(p.lx) || 0; y = Number(p.ly) || 0; if (Math.hypot(x, y) < 0.3) { x = 0; y = 0; } }
    const n = Math.hypot(x, y); if (n > 1) { x /= n; y /= n; }
    return [x, y];
  }
  // a controller skin's pattern, inside the body outline (bodyD) whose box is [x0, y0, x1, y1]; drawn over the body,
  // under the buttons. Fixed pseudo-random numbers, so it looks the same every time it is drawn. Nothing moves.
  function idPadSkin(o, bodyD, box) {
    if (!o.pk) return '';
    const [x0, y0, x1, y1] = box, W = x1 - x0, H = y1 - y0, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    const uid = 'idp' + (++ID_UID), rnd = idRand(W * 7 + H * 13 + o.pk.length * 977);
    const F = (v, op) => `style="fill:var(${v})"${op != null ? ` opacity="${op}"` : ''}`;
    const K = (v, w, op) => `fill="none" style="stroke:var(${v})" stroke-width="${w}"${op != null ? ` opacity="${op}"` : ''} stroke-linecap="round" stroke-linejoin="round"`;
    const R = (a, b) => a + rnd() * (b - a);
    const blob = (bx, by, r, n, sq) => {   // a soft closed shape round bx, by
      const p = []; for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2, k = r * R(0.55, 1.1); p.push([bx + Math.cos(a) * k, by + Math.sin(a) * k * (sq || 0.8)]); }
      const mid = (a, b) => `${f1((a[0] + b[0]) / 2)} ${f1((a[1] + b[1]) / 2)}`;
      return `M${mid(p[n - 1], p[0])}` + p.map((q, i) => `Q${f1(q[0])} ${f1(q[1])} ${mid(q, p[(i + 1) % n])}`).join('') + 'Z';
    };
    let defs = '', n = 0, inn = '';
    const pat = (w, h, body) => { const id = `${uid}p${++n}`; defs += `<pattern id="${id}" width="${w}" height="${h}" patternUnits="userSpaceOnUse">${body}</pattern>`; return `url(#${id})`; };
    const grad = (tag, attrs, stops) => { const id = `${uid}g${++n}`; defs += `<${tag} id="${id}" ${attrs}>${stops.map(([at, v, op]) => `<stop offset="${at}" style="stop-color:${v.startsWith('#') ? v : `var(${v})`};stop-opacity:${op == null ? 1 : op}"/>`).join('')}</${tag}>`; return `url(#${id})`; };
    const full = (fill, op, extra) => `<rect x="${x0}" y="${y0}" width="${W}" height="${H}" fill="${fill}"${op != null ? ` opacity="${op}"` : ''}${extra || ''}/>`;
    const shine = (op) => `<ellipse cx="${cx}" cy="${f1(y0 + H * 0.2)}" rx="${f1(W * 0.42)}" ry="${f1(H * 0.17)}" fill="#fff" opacity="${op}"/>`;
    switch (o.pk) {
      case 'camo':
        for (let i = 0; i < 18; i++) inn += `<path d="${blob(R(x0, x1), R(y0, y1), R(22, 48), 7)}" ${F(i % 2 ? '--id-d1' : '--id-d2', 0.92)}/>`;
        break;
      case 'denim':
        inn = full(pat(6, 6, `<path d="M-1 1L1 -1M0 6L6 0M5 7L7 5" style="stroke:var(--id-d1)" stroke-width="1.6"/>`), 0.75)
          + full(pat(6, 6, `<path d="M-1 5L1 7M0 0L6 6M5 -1L7 1" style="stroke:var(--id-d2)" stroke-width=".8"/>`), 0.45) + shine(0.1);
        break;
      case 'clear':
        for (let i = 0; i < 10; i++) {
          let x = R(x0 + 20, x1 - 20), y = R(y0 + 20, y1 - 20), d = `M${f1(x)} ${f1(y)}`;
          for (let s = 0; s < 4; s++) { if (s % 2) y = Math.min(y1 - 8, Math.max(y0 + 8, y + R(-60, 60))); else x = Math.min(x1 - 8, Math.max(x0 + 8, x + R(-70, 70))); d += `L${f1(x)} ${f1(y)}`; }
          inn += `<path d="${d}" ${K('--id-d1', 1.6, 0.75)}/><circle cx="${f1(x)}" cy="${f1(y)}" r="3" ${F('--id-d1', 0.9)}/>`;
        }
        [[cx - 26, y0 + H * 0.62], [cx + 36, y0 + H * 0.32]].forEach(([qx, qy]) => {
          inn += `<rect x="${f1(qx - 14)}" y="${f1(qy - 10)}" width="28" height="20" rx="2" ${F('--id-d2', 0.55)}/>`;
          for (let k = 0; k < 4; k++) inn += `<path d="M${f1(qx - 9 + k * 6)} ${f1(qy - 10)}v-5M${f1(qx - 9 + k * 6)} ${f1(qy + 10)}v5" ${K('--id-d2', 1.4, 0.6)}/>`;
        });
        inn += shine(0.12);
        break;
      case 'twotone':
        inn = `<rect x="${cx}" y="${y0}" width="${f1(W / 2)}" height="${H}" ${F('--id-d1')}/><path d="M${cx} ${y0}V${y1}" ${K('--id-d2', 2, 0.35)}/>`;
        break;
      case 'grip': {
        const dots = pat(7, 7, `<circle cx="3.5" cy="3.5" r="1.7" style="fill:var(--id-d1)"/>`);
        const gy = f1(y1 - H * 0.27), gr = f1(H * 0.27);   // the two handles, bottom left and right
        [x0 + W * 0.16, x1 - W * 0.16].forEach(gx => {
          inn += `<ellipse cx="${f1(gx)}" cy="${gy}" rx="${f1(W * 0.15)}" ry="${gr}" ${F('--id-d2', 0.45)}/>`
            + `<ellipse cx="${f1(gx)}" cy="${gy}" rx="${f1(W * 0.15)}" ry="${gr}" fill="${dots}"/>`;
        });
        break;
      }
      case 'marble':
        for (let i = 0; i < 10; i++) {
          const a = R(y0, y1), b = R(y0, y1);
          inn += `<path d="M${x0 - 10} ${f1(a)}C${f1(R(x0, cx))} ${f1(R(y0, y1))} ${f1(R(cx, x1))} ${f1(R(y0, y1))} ${x1 + 10} ${f1(b)}" ${K(i < 7 ? '--id-d1' : '--id-d2', f1(R(0.8, 2.6)), i < 7 ? 0.55 : 0.75)}/>`;
        }
        inn += shine(0.08);
        break;
      case 'galaxy': {
        const g1 = grad('radialGradient', '', [[0, '--id-d1', 0.75], [1, '--id-d1', 0]]), g2 = grad('radialGradient', '', [[0, '--id-d2', 0.6], [1, '--id-d2', 0]]);
        inn = `<ellipse cx="${f1(x0 + W * 0.3)}" cy="${f1(y0 + H * 0.45)}" rx="${f1(W * 0.32)}" ry="${f1(H * 0.42)}" fill="${g1}"/>`
          + `<ellipse cx="${f1(x0 + W * 0.72)}" cy="${f1(y0 + H * 0.6)}" rx="${f1(W * 0.28)}" ry="${f1(H * 0.38)}" fill="${g2}"/>`
          + `<ellipse cx="${f1(x0 + W * 0.55)}" cy="${f1(y0 + H * 0.25)}" rx="${f1(W * 0.2)}" ry="${f1(H * 0.2)}" fill="${g1}" opacity=".7"/>`;
        for (let i = 0; i < 46; i++) inn += `<circle cx="${f1(R(x0, x1))}" cy="${f1(R(y0, y1))}" r="${f1(R(0.5, 1.6))}" fill="#fff" opacity="${f1(R(0.35, 0.95))}"/>`;
        for (let i = 0; i < 4; i++) inn += `<path d="${idStar4(f1(R(x0 + 30, x1 - 30)), f1(R(y0 + 20, y1 - 30)), 5)}" fill="#fff" opacity=".85"/>`;
        break;
      }
      case 'wood': {
        const kx = x0 + W * R(0.25, 0.75), ky = y0 + H * R(0.3, 0.7);
        for (let i = 0; i <= 24; i++) {
          const by = y0 + i * H / 24; let d = '';
          for (let x = x0 - 10; x <= x1 + 10; x += 20) {
            const pull = Math.exp(-((x - kx) ** 2) / 1800) * Math.sign(by - ky || 1) * Math.max(0, 22 - Math.abs(by - ky) * 0.3);
            d += `${x === x0 - 10 ? 'M' : 'L'}${f1(x)} ${f1(by + Math.sin(x / 70 + i * 0.7) * 3 + pull)}`;
          }
          inn += `<path d="${d}" ${K(i % 3 ? '--id-d1' : '--id-d2', f1(R(1, 2.4)), 0.5)}/>`;
        }
        for (let k = 1; k <= 3; k++) inn += `<ellipse cx="${f1(kx)}" cy="${f1(ky)}" rx="${k * 7}" ry="${k * 4}" ${K('--id-d2', 1.6, 0.6)}/>`;
        break;
      }
      case 'sakura': {
        const flower = (fx, fy, s, rot) => `<g transform="translate(${f1(fx)} ${f1(fy)}) rotate(${f1(rot)})">` + [0, 1, 2, 3, 4].map(k => `<ellipse cx="0" cy="${f1(-s * 0.55)}" rx="${f1(s * 0.34)}" ry="${f1(s * 0.55)}" transform="rotate(${k * 72})" ${F('--id-d1', 0.9)}/>`).join('') + `<circle r="${f1(s * 0.22)}" ${F('--id-d2')}/></g>`;
        for (let i = 0; i < 9; i++) inn += flower(R(x0 + 10, x1 - 10), R(y0 + 10, y1 - 10), R(10, 20), R(0, 72));
        for (let i = 0; i < 12; i++) { const px = f1(R(x0, x1)), py = f1(R(y0, y1)); inn += `<ellipse cx="${px}" cy="${py}" rx="3" ry="5.5" transform="rotate(${f1(R(0, 180))} ${px} ${py})" ${F('--id-d1', 0.6)}/>`; }
        break;
      }
      case 'flame': {
        const tongues = (scale, v, op) => {
          let d = `M${x0} ${y1}`, x = x0 - 10;
          while (x < x1) {
            const w = Math.min(R(34, 58), x1 + 10 - x), h = H * R(0.3, 0.6) * scale, tx = x + w * R(0.35, 0.75);
            d += `C${f1(x + w * 0.1)} ${f1(y1 - h * 0.5)} ${f1(tx - w * 0.35)} ${f1(y1 - h * 0.7)} ${f1(tx)} ${f1(y1 - h)}C${f1(tx + w * 0.05)} ${f1(y1 - h * 0.55)} ${f1(x + w * 0.95)} ${f1(y1 - h * 0.4)} ${f1(x + w)} ${y1}`;
            x += w * 0.8;
          }
          return `<path d="${d}Z" ${F(v, op)}/>`;
        };
        inn = tongues(1, '--id-d1', 0.85) + tongues(0.6, '--id-d2', 0.9);
        break;
      }
      case 'topo':
        [[x0 + W * 0.3, y0 + H * 0.55], [x0 + W * 0.74, y0 + H * 0.4]].forEach(([tx, ty]) => {
          const nz = Array.from({ length: 10 }, () => R(-1, 1));
          for (let k = 1; k <= 9; k++) {
            const r = 10 + k * 15, p = nz.map((z, i) => { const a = i / 10 * Math.PI * 2, rr = r * (1 + 0.18 * z); return [tx + Math.cos(a) * rr, ty + Math.sin(a) * rr * 0.75]; });
            const mid = (a, b) => `${f1((a[0] + b[0]) / 2)} ${f1((a[1] + b[1]) / 2)}`;
            inn += `<path d="M${mid(p[9], p[0])}${p.map((q, i) => `Q${f1(q[0])} ${f1(q[1])} ${mid(q, p[(i + 1) % 10])}`).join('')}Z" ${K(k % 3 ? '--id-d1' : '--id-d2', k % 3 ? 1.3 : 2.2, 0.6)}/>`;
          }
        });
        break;
      case 'hex': {
        const s = 12, w = f1(Math.sqrt(3) * s);
        inn = full(pat(w, s * 3, `<path d="M0 ${s / 2}L${f1(w / 2)} 0L${w} ${s / 2}V${s * 1.5}L${f1(w / 2)} ${s * 2}L0 ${s * 1.5}ZM${f1(w / 2)} ${s * 2}V${s * 3}" fill="none" style="stroke:var(--id-d1)" stroke-width="1.4"/>`), 0.5)
          + `<ellipse cx="${cx}" cy="${cy}" rx="${f1(W * 0.35)}" ry="${f1(H * 0.35)}" fill="${grad('radialGradient', '', [[0, '--id-d2', 0.45], [1, '--id-d2', 0]])}"/>`;
        break;
      }
      case 'gloss':
        inn = shine(0.09);
        break;
      case 'chrome':
        inn = full(grad('linearGradient', 'x1="0" y1="0" x2="1" y2="1"', [[0, '--id-d2'], [0.22, '--id-d1'], [0.42, '--id-d2'], [0.6, '--id-d1'], [0.82, '--id-d2'], [1, '--id-d1']]), 0.7)
          + `<path d="M${f1(x0 + W * 0.12)} ${f1(y0 + H * 0.12)}Q${cx} ${f1(y0 - H * 0.02)} ${f1(x1 - W * 0.12)} ${f1(y0 + H * 0.12)}" ${K('--id-d1', 5, 0.55)}/>`;
        break;
      case 'splash':
        for (let i = 0; i < 8; i++) {
          const sx = R(x0 + 20, x1 - 20), sy = R(y0 + 20, y1 - 20), r = R(20, 38), v = i % 2 ? '--id-d2' : '--id-d1';
          inn += `<path d="${blob(sx, sy, r, 11, 1)}" ${F(v, 0.9)}/>`;
          for (let k = 0; k < 6; k++) { const a = R(0, Math.PI * 2), dd = r * R(1.25, 2); inn += `<circle cx="${f1(Math.min(x1, Math.max(x0, sx + Math.cos(a) * dd)))}" cy="${f1(Math.min(y1, Math.max(y0, sy + Math.sin(a) * dd)))}" r="${f1(R(1.5, 4.5))}" ${F(v, 0.9)}/>`; }
        }
        break;
      case 'tiger':
        for (let i = 0; i < 20; i++) {
          const side = i % 3, len = R(40, 105), th = R(6, 14);
          const [sx, sy, dx, dy] = side === 0 ? [x0 - 4, R(y0, y1), 1, R(-0.35, 0.35)] : side === 1 ? [x1 + 4, R(y0, y1), -1, R(-0.35, 0.35)] : [R(x0, x1), y0 - 4, R(-0.3, 0.3), 1];
          const nx = -dy, ny = dx, ex = Math.min(x1 + 4, Math.max(x0 - 4, sx + dx * len)), ey = Math.min(y1 + 4, Math.max(y0 - 4, sy + dy * len)), mx = sx + dx * len * 0.5, my = sy + dy * len * 0.5;
          inn += `<path d="M${f1(sx + nx * th / 2)} ${f1(sy + ny * th / 2)}Q${f1(mx + nx * th * 0.7)} ${f1(my + ny * th * 0.7)} ${f1(ex)} ${f1(ey)}Q${f1(mx - nx * th * 0.2)} ${f1(my - ny * th * 0.2)} ${f1(sx - nx * th / 2)} ${f1(sy - ny * th / 2)}Z" ${F('--id-d1', 0.95)}/>`;
        }
        break;
      case 'glitch':
        inn = full(pat(4, 4, `<rect width="4" height="1.2" style="fill:var(--id-d2)"/>`), 0.14);
        for (let i = 0; i < 28; i++) inn += `<rect x="${f1(R(x0, x1 - 30))}" y="${f1(R(y0, y1))}" width="${f1(R(10, 70))}" height="${f1(R(3, 9))}" ${F(i % 2 ? '--id-d2' : '--id-d1', f1(R(0.4, 0.85)))}/>`;
        break;
      case 'aurora': {
        const g = grad('linearGradient', 'x1="0" y1="0" x2="1" y2="0"', [[0, '--id-d1', 0], [0.3, '--id-d1', 0.8], [0.65, '--id-d2', 0.8], [1, '--id-d2', 0]]);
        for (let k = 0; k < 3; k++) {
          const base = y0 + H * (0.22 + k * 0.2), amp = R(10, 22), ph = R(0, 6), th = R(18, 30); let top = '', bot = '';
          for (let x = x0 - 10; x <= x1 + 10; x += 20) { const yy = base + Math.sin(x / 60 + ph) * amp; top += `${top ? 'L' : 'M'}${f1(x)} ${f1(yy)}`; bot = `L${f1(x)} ${f1(yy + th + Math.sin(x / 45 + ph) * 6)}` + bot; }
          inn += `<path d="${top}${bot}Z" fill="${g}" opacity="${f1(0.75 - k * 0.15)}"/>`;
        }
        break;
      }
      case 'halftone': {
        const g = grad('linearGradient', 'x1="0" y1="0" x2="1" y2="1"', [[0, '#ffffff', 0], [1, '#ffffff', 1]]);
        defs += `<mask id="${uid}m"><rect x="${x0}" y="${y0}" width="${W}" height="${H}" fill="${g}"/></mask>`;
        inn = full(pat(10, 10, `<circle cx="5" cy="5" r="2.8" style="fill:var(--id-d1)"/>`), 0.75, ` mask="url(#${uid}m)"`);
        break;
      }
      case 'leather':
        inn = full(pat(5, 5, `<circle cx="1.5" cy="1.5" r=".8" style="fill:var(--id-d2)"/><circle cx="4" cy="3.6" r=".6" style="fill:var(--id-d2)"/>`), 0.35)
          + `<path d="${bodyD}" transform="translate(${cx} ${cy}) scale(.92) translate(${-cx} ${-cy})" ${K('--id-d2', 4, 0.35)}/>`
          + `<path d="${bodyD}" transform="translate(${cx} ${cy}) scale(.92) translate(${-cx} ${-cy})" ${K('--id-d1', 2)} stroke-dasharray="7 5"/>`;
        break;
    }
    return `<g class="id-pskin" pointer-events="none"><defs><clipPath id="${uid}c"><path d="${bodyD}"/></clipPath>${defs}</defs><g clip-path="url(#${uid}c)">${inn}</g><path class="id-body-line" d="${bodyD}"/></g>`;
  }
  const ID_ARC_BODY = 'M38 46H482Q512 46 512 76V266Q512 296 482 296H38Q8 296 8 266V76Q8 46 38 46Z';
  const ID_PAD_BODY = 'M122 72 C84 72 58 92 47 130 C30 190 20 258 31 298 C42 334 94 340 120 312 C142 288 160 268 192 266 L328 266 C360 268 378 288 400 312 C426 340 478 334 489 298 C500 258 490 190 473 130 C462 92 436 72 398 72 Z';
  function idPad(c, kind) {
    const ps = kind === 'ps', p = c.pad, b = new Set((p && p.b) || []);
    const on = (k) => (b.has(k) ? ' on' : '');
    const btn = (k, cx, cy, r, lab) => `<g class="id-k${on(k)}" data-pk="${k}"><circle class="id-cap" cx="${cx}" cy="${cy}" r="${r}"/>${lab ? `<text class="id-lab id-flab" x="${cx}" y="${cy}" font-size="${r * 0.95}">${lab}</text>` : ''}</g>`;
    const rect = (k, x, y, w, h, rx, lab, fs) => `<g class="id-k${on(k)}" data-pk="${k}"><rect class="id-cap" x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}"/>${lab ? `<text class="id-lab" x="${x + w / 2}" y="${y + h / 2}" font-size="${fs || 12}">${lab}</text>` : ''}</g>`;
    const tv = (k) => (p ? Math.max(0, Math.min(1, Number(p[k]) || 0)) : 0);
    const trig = (k, x, lab) => `<g class="id-trig${tv(k) > 0.05 ? ' on' : ''}" data-pt="${k}"><rect class="id-cap" x="${x}" y="8" width="70" height="34" rx="9"/><rect class="id-fill" x="${x}" y="8" width="${Math.round(70 * tv(k))}" height="34" rx="9"/><text class="id-lab" x="${x + 35}" y="25" font-size="14">${lab}</text></g>`;
    const stick = (k, cx, cy, r) => {
      const t = r * 0.42, sx = p ? (Number(p[k + 'x']) || 0) * t : 0, sy = p ? (Number(p[k + 'y']) || 0) * t : 0, pk = k === 'l' ? 'LS' : 'RS';
      return `<g class="id-stick" data-ps="${k}" data-t="${t}"><circle class="id-cap id-stick-base" cx="${cx}" cy="${cy}" r="${r}"/><g class="id-k${on(pk)}" data-pk="${pk}"><circle class="id-cap id-stick-top" cx="${cx}" cy="${cy}" r="${r * 0.56}" transform="translate(${sx.toFixed(1)} ${sy.toFixed(1)})"/></g></g>`;
    };
    const dpad = (cx, cy) => {
      const a = 13, l = 27;   // arm half-width and length: the cross spans 2 * (a + l) = 80
      const e = a + 3, f = a + l + 3;   // one cross-shaped base under the four arms
      return `<path class="id-dpad-base" d="M${cx - e} ${cy - f} H${cx + e} V${cy - e} H${cx + f} V${cy + e} H${cx + e} V${cy + f} H${cx - e} V${cy + e} H${cx - f} V${cy - e} H${cx - e} Z"/>`
        + rect('UP', cx - a, cy - a - l, 2 * a, l, 5) + rect('DOWN', cx - a, cy + a, 2 * a, l, 5) + rect('LEFT', cx - a - l, cy - a, l, 2 * a, 5) + rect('RIGHT', cx + a, cy - a, l, 2 * a, 5);
    };
    const face = (cx, cy) => ps
      ? btn('Y', cx, cy - 33, 16, '△') + btn('B', cx + 33, cy, 16, '○') + btn('A', cx, cy + 33, 16, '✕') + btn('X', cx - 33, cy, 16, '□')
      : btn('Y', cx, cy - 33, 16, 'Y') + btn('B', cx + 33, cy, 16, 'B') + btn('A', cx, cy + 33, 16, 'A') + btn('X', cx - 33, cy, 16, 'X');
    const parts = ps
      ? dpad(128, 152) + face(392, 152) + stick('l', 196, 222, 34) + stick('r', 324, 222, 34)
        + rect('PAD', 204, 88, 112, 62, 12) + rect('BACK', 176, 96, 16, 30, 7) + rect('START', 328, 96, 16, 30, 7) + btn('HOME', 260, 178, 12, '')
      : stick('l', 132, 142, 36) + dpad(196, 214) + face(388, 142) + stick('r', 324, 214, 34)
        + btn('BACK', 230, 140, 11, '') + btn('START', 290, 140, 11, '') + btn('HOME', 260, 102, 16, '');
    const bump = (k, x, lab) => rect(k, x, 52, 90, 16, 8, lab, 11);
    return `<g class="id-pad id-pad-${ps ? 'ps' : 'xbox'}">${trig('lt', 95, ps ? 'L2' : 'LT')}${trig('rt', 355, ps ? 'R2' : 'RT')}${bump('LB', 85, ps ? 'L1' : 'LB')}${bump('RB', 345, ps ? 'R1' : 'RB')}${c.o.bare ? '' : `<path class="id-body" d="${ID_PAD_BODY}"/>${idPadSkin(c.o, ID_PAD_BODY, [20, 72, 500, 340])}`}${parts}</g>`;
  }
  // ── own layout ("จัดเอง"): keys anywhere at any size, plus the mouse block, made in input_layout_editor.html ──
  // w.idCustom = { keys: [{ k, l, x, y, w, h }], mouse: { x, y, s } | null }; coordinates in the same units as the presets
  const ID_KEY_NAMES = ['ESC', 'TAB', 'CAPS', 'SHIFT', 'CTRL', 'ALT', 'SPACE', 'ENTER', 'BACK', 'UP', 'DOWN', 'LEFT', 'RIGHT',
    ...'ABCDEFGHIJKLMNOPQRSTUVWXYZ', ...'1234567890', ...Array.from({ length: 12 }, (_, i) => 'F' + (i + 1)), 'M1', 'M2', 'M3', 'M4', 'M5', 'WU', 'WD'];
  const ID_KEY_LABEL = { UP: '↑', DOWN: '↓', LEFT: '←', RIGHT: '→', M1: 'L', M2: 'R', M3: 'M', M4: 'X1', M5: 'X2', WU: '▲', WD: '▼', BACK: '⌫' };
  const idClean = (cu) => {
    const num = (v, lo, hi, d) => { const n = Number(v); return Number.isFinite(n) ? Math.min(hi, Math.max(lo, Math.round(n))) : d; };
    const keys = (Array.isArray(cu && cu.keys) ? cu.keys : []).filter(k => k && ID_KEY_NAMES.includes(k.k)).slice(0, 120)
      .map(k => ({ k: k.k, l: String(k.l == null ? (ID_KEY_LABEL[k.k] || k.k) : k.l).slice(0, 12), x: num(k.x, -4000, 4000, 0), y: num(k.y, -4000, 4000, 0), w: num(k.w, 20, 1200, 60), h: num(k.h, 20, 600, 60) }));
    const m = cu && cu.mouse;
    return { keys, mouse: m ? { x: num(m.x, -4000, 4000, 0), y: num(m.y, -4000, 4000, 0), s: Math.min(3, Math.max(0.3, Number(m.s) || 1)) } : null };
  };
  // a preset turned into an own layout, so the editor can start from what the widget shows now
  function idPresetCustom(layout, withMouse) {
    const keys = [], rows = ID_ROWS[layout] || [];
    rows.forEach((row, r) => { let x = 0; row.forEach(([label, key, wu]) => { const wpx = idKw(wu); if (key) keys.push({ k: key, l: label, x, y: r * (ID_U + ID_G), w: wpx, h: ID_U }); x += wpx + ID_G; }); });
    const W = keys.reduce((a, k) => Math.max(a, k.x + k.w), 0), H = keys.reduce((a, k) => Math.max(a, k.y + k.h), 0);
    return idClean({ keys, mouse: withMouse || layout === 'mouse' ? { x: W ? W + 18 : 0, y: Math.round(Math.min(0, (H - 200) / 2)), s: 1 } : null });
  }
  const ID_MOUSE_W = 194, ID_MOUSE_H = 200;
  function idCustomBox(cu) {
    const r = [];
    cu.keys.forEach(k => r.push([k.x, k.y, k.x + k.w, k.y + k.h + 5]));
    if (cu.mouse) r.push([cu.mouse.x, cu.mouse.y, cu.mouse.x + ID_MOUSE_W * cu.mouse.s, cu.mouse.y + ID_MOUSE_H * cu.mouse.s]);
    if (!r.length) return [0, 0, 200, 120];
    const x0 = Math.min(...r.map(b => b[0])), y0 = Math.min(...r.map(b => b[1]));
    return [x0, y0, Math.max(...r.map(b => b[2])) - x0, Math.max(...r.map(b => b[3])) - y0];
  }
  function idCustomInner(c, cu) {
    let out = '';
    cu.keys.forEach(k => { out += idKey(c, k.x, k.y, k.w, k.h, k.l, k.k, Math.max(0.5, Math.min(2.2, Math.min(k.w, k.h) / ID_U))); });
    if (cu.mouse) out += `<g transform="translate(${cu.mouse.x} ${cu.mouse.y}) scale(${cu.mouse.s})">${idMouse(c, 0, ID_MOUSE_H)[0]}</g>`;
    return out;
  }
  const idCustomUsesMouse = (cu) => !!cu.mouse || cu.keys.some(k => /^(M\d|WU|WD)$/.test(k.k));
  function idSvg(w, demo, vbOverride) {
    const o = idOpts(w);
    const c = demo ? { o, down: new Set(demo.down), pad: demo.pad, move: demo.move } : { o, down: new Set([...ID.st.k, ...ID.st.m]), pad: idPadOf(w) };
    const layout = demo && demo.layout ? demo.layout : o.layout;
    let inner = '', W = 0, H = 0;
    if (layout === 'custom') {
      const cu = idClean(w.idCustom), b = idCustomBox(cu), P = 14;   // the background is the widget's real size, also inside the editor's bigger frame
      return idWrap(o, b[0] - P, b[1] - P, b[2] + P * 2, b[3] + P * 2, idCustomInner(c, cu), vbOverride);
    }
    if (layout === 'pad') {
      const [kind, lab] = idPadDraw(o, c.pad);
      inner = idPadOwn(kind === 'arcade' ? idArcade(c, lab) : idPad(c, kind), o); W = 520; H = 340;
      if (o.bare) {   // buttons only: the frame hugs the buttons instead of the controller's body
        const [x0, y0, bw, bh] = kind === 'arcade' ? [30, 60, 470, 212] : [74, 0, 378, 268];
        inner = `<g transform="translate(${-x0} ${-y0})">${inner}</g>`; W = bw; H = bh;
      }
    } else {
      const kb = layout === 'mouse' ? ['', 0, 0] : idKeyboard(c, layout);
      inner = kb[0]; W = kb[1]; H = kb[2];
      if (layout === 'mouse' || o.mouse || (demo && demo.layout)) {
        const mh = Math.max(H, 200), x0 = W ? W + 18 : 0;
        if (H < mh) { inner = `<g transform="translate(0 ${(mh - H) / 2})">${inner}</g>`; H = mh; }
        const m = idMouse(c, x0, H); inner += m[0]; W = x0 + m[1];
      }
    }
    const P = 14;
    return idWrap(o, -P, -P, W + P * 2, H + P * 2, inner);
  }
  // the look goes on the host as CSS variables, so every theme and every own colour needs no extra CSS
  function idHostAttrs(o) {
    const v = { '--id-bg': o.bg, '--id-bga': o.bga.toFixed(3), '--id-cap': o.cap, '--id-edge': o.edge, '--id-txt': o.txt, '--id-body': o.body, '--id-ring': o.ring,
      '--id-acc': o.acc, '--id-acct': o.acct, '--id-dep': o.dep, '--id-font': `'${o.font}', 'Kanit', 'Segoe UI', sans-serif`, '--id-d1': o.d1, '--id-d2': o.d2 };
    if (o.pal) o.pal.forEach((g, i) => { v['--id-g' + (i + 1)] = g; });
    const cls = `id-s-${o.theme} id-p-${o.press}${o.ts ? ' id-ts' : ''}${o.press === 'sink' ? ' id-depth' : ''}${o.layout === 'pad' && !o.padLab ? ' id-nolab' : ''}${o.sk ? ' id-sk id-sk-' + o.sk : ''}${o.pk ? ' id-pk id-pk-' + o.pk : ''}${o.fc ? ' id-fc' : ''}${o.gloss ? ' id-gloss-' + o.gloss : ''}${o.pal ? ' id-pal' : ''}`;
    return [cls, Object.entries(v).map(([k, x]) => `${k}:${x}`).join(';').replace(/"/g, '&quot;')];
  }
  function idRender(w) {
    const o = idOpts(w);
    ID_REG.set(String(w.id), w);
    ensureWebFont(o.font);
    setTimeout(idConnect, 0);
    const [cls, style] = idHostAttrs(o);
    return `<div class="composer-widget-inner widget-type-input-display id-host ${cls}${o.layout === 'pad' && !idPadOf(w) ? ' id-nopad' : ''}" data-id-w="${piEsc(String(w.id))}" data-id-layout="${o.layout}" data-id-drawn="${o.layout === 'pad' ? idPadDraw(o, idPadOf(w)).join(':') : ''}" data-id-mouse="${o.layout === 'custom' ? (idCustomUsesMouse(idClean(w.idCustom)) ? 1 : 0) : o.layout === 'mouse' || (o.mouse && o.layout !== 'pad') ? 1 : 0}" style="${style}">${idSvg(w)}</div>`;
  }
  // bridge for the layout editor window (same app, opened from this widget's settings)
  window.BP3InputDisplay = {
    keyNames: ID_KEY_NAMES.slice(), keyLabels: { ...ID_KEY_LABEL }, mouseSize: [ID_MOUSE_W, ID_MOUSE_H],
    // the editor page draws with its own copy of this file: it hands in the widget it loaded from the saved layout
    use(w) { if (w && w.id != null) ID_REG.set(String(w.id), w); },
    // a small still picture of a widget as it is now (the editor's "which widget" list)
    thumb(w) { const [cls, style] = idHostAttrs(idOpts(w)); return `<span class="widget-type-input-display id-host-demo ${cls}" style="${style}">${idSvg(w, { down: [] })}</span>`; },
    // the own layout to start from: the one made before, else what the widget shows now
    startCustom(w) {
      const cu = idClean(w && w.idCustom);
      if (cu.keys.length || cu.mouse) return cu;
      const o = idOpts(w || {});
      return idPresetCustom(o.layout === 'custom' || o.layout === 'pad' ? 'fps' : o.layout, o.layout === 'mouse' || (o.mouse && o.layout !== 'pad'));
    },
    get(id) { const w = ID_REG.get(String(id)); return w ? JSON.parse(JSON.stringify({ id: w.id, title: w.title, idCustom: idClean(w.idCustom), idFont: idOpts(w).font })) : null; },
    preset(name, withMouse) { return name === 'empty' ? { keys: [], mouse: null } : idPresetCustom(name, withMouse); },
    box(cu) { return idCustomBox(idClean(cu)); },
    // the widget drawn with a draft layout, in a fixed frame so it does not jump while things are dragged
    preview(id, cu, vb) {
      const w = ID_REG.get(String(id)); if (!w) return '';
      const tw = { ...w, idLayout: 'custom', idCustom: idClean(cu) }, [cls, style] = idHostAttrs(idOpts(tw));
      return `<div class="widget-type-input-display id-host-demo ${cls}" style="${style}">${idSvg(tw, { down: [] }, vb)}</div>`;
    },
  };
  // the editor saved a widget on the server: the open Composer takes the same change, so its next save keeps it
  try {
    new BroadcastChannel('bp3_system_channel').addEventListener('message', (e) => {
      const m = e.data;
      if (!m || m.event !== 'INPUT_DISPLAY_PATCH' || !composerInitialized || !m.fields) return;
      let hit = null;
      (state.pages || []).forEach(pg => (pg.widgets || []).forEach(w => { if (String(w.id) === String(m.id) && w.type === 'input_display') hit = w; }));
      if (!hit) return;
      if (m.fields.idLayout === 'custom') hit.idLayout = 'custom';
      if (m.fields.idCustom) hit.idCustom = idClean(m.fields.idCustom);
      try { renderCanvasWidgets(); } catch (_) {}
      try { if (state.selectedWidgetId === hit.id && document.querySelector('[data-id-sec]')) renderWidgetCustomizerPanel(hit.id); } catch (_) {}
    });
  } catch (_) {}
  function idOpenEditor(w) {
    if (!w.idCustom || !idClean(w.idCustom).keys.length && !w.idCustom.mouse) {
      const o = idOpts(w);
      w.idCustom = idPresetCustom(o.layout === 'custom' || o.layout === 'pad' ? 'fps' : o.layout, o.layout === 'mouse' || (o.mouse && o.layout !== 'pad'));
    }
    w.idLayout = 'custom';
    try { renderCanvasWidgets(); saveState(); } catch (_) {}
    const win = window.open('/input_layout_editor.html?w=' + encodeURIComponent(String(w.id)), 'bp3_input_layout', 'width=1360,height=880,menubar=no,toolbar=no,status=no,resizable=yes');
    try { win && win.focus(); } catch (_) {}
  }
  // one stream per page, asking only for the keys the widgets on this page show. Only widgets that are really on screen
  // count: the main window and tool windows also hold a hidden Composer canvas, and a stream each there used up the
  // browser's 6 connections to the app, so other requests (the alert page list) waited forever (v3.152 fix).
  function idConnect() {
    const hosts = [...document.querySelectorAll('.id-host')].filter(h => { const r = h.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
    const keys = new Set(); let mouse = false, pad = false;
    hosts.forEach(h => {
      h.querySelectorAll('[data-k]').forEach(g => { const k = g.dataset.k; if (k && !/^(M\d|WU|WD)$/.test(k)) keys.add(k); });
      if (h.dataset.idMouse === '1') mouse = true;
      if (h.dataset.idLayout === 'pad') pad = true;
    });
    const sig = hosts.length ? [...keys].sort().join(',') + '|' + mouse + '|' + pad : '';
    if (sig === ID.sig) return;
    ID.sig = sig;
    if (ID.es) { try { ID.es.close(); } catch (_) {} ID.es = null; }
    if (!sig || typeof EventSource === 'undefined' || !/^https?:$/.test(location.protocol)) return;
    const es = new EventSource(`/api/input/stream?keys=${encodeURIComponent([...keys].join(','))}&mouse=${mouse ? 1 : 0}&pad=${pad ? 1 : 0}`);
    es.onmessage = (e) => { try { idApply(JSON.parse(e.data)); } catch (_) {} };
    ID.es = es;
  }
  setInterval(idConnect, 3000);
  function idApply(d) {
    const old = ID.st, hasPads = d.p !== undefined;
    const st = { k: d.k || [], m: d.m || [], p: hasPads ? d.p : old.p, ps: d.ps || (hasPads ? {} : old.ps), pl: d.pl || (hasPads ? [] : old.pl), pa: hasPads ? (d.pa || null) : old.pa };
    ID.st = st;
    const down = new Set([...st.k, ...st.m]);
    // pads plugged in or out: the open settings list them, so draw them again
    const plSig = JSON.stringify(st.pl);
    if (plSig !== ID.plSig) { ID.plSig = plSig; if (ID_UI.wid && document.getElementById('idPadDev')) { try { renderWidgetCustomizerPanel(ID_UI.wid); } catch (_) {} } }
    document.querySelectorAll('[data-pad-row]').forEach(r => r.classList.toggle('active', r.dataset.padRow === st.pa));
    document.querySelectorAll('.id-host').forEach(h => {
      h.querySelectorAll('g.id-k[data-k]').forEach(g => { const k = g.dataset.k; if (k === 'WU' || k === 'WD') return; g.classList.toggle('on', down.has(k)); });
      if (h.dataset.idLayout === 'pad') {
        const w = ID_REG.get(h.dataset.idW), p = w ? idPadOf(w) : st.p, b = new Set((p && p.b) || []);
        // a different kind of pad in use: Xbox and PlayStation pads look different, so draw it again
        if (w) { const dr = idPadDraw(idOpts(w), p).join(':'); if (dr !== h.dataset.idDrawn) { h.dataset.idDrawn = dr; h.innerHTML = idSvg(w); } }
        h.classList.toggle('id-nopad', !p);
        h.querySelectorAll('g[data-pk]').forEach(g => g.classList.toggle('on', b.has(g.dataset.pk)));
        h.querySelectorAll('g[data-pt]').forEach(g => { const v = p ? Number(p[g.dataset.pt]) || 0 : 0; const f = g.querySelector('.id-fill'); if (f) f.setAttribute('width', String(Math.round(70 * v))); g.classList.toggle('on', v > 0.05); });
        h.querySelectorAll('g[data-pb]').forEach(g => g.classList.toggle('on', p ? (Number(p[g.dataset.pb]) || 0) > 0.5 : false));
        h.querySelectorAll('g[data-lever]').forEach(g => {
          const [x, y] = idLeverXY(p), T = Number(g.dataset.t) || 36, cx = Number(g.dataset.cx), cy = Number(g.dataset.cy);
          const ball = g.querySelector('.id-ball'), sh = g.querySelector('.id-shaft'), k = g.querySelector('[data-lv]');
          if (ball) ball.setAttribute('transform', `translate(${(x * T).toFixed(1)} ${(y * T).toFixed(1)})`);
          if (sh) { sh.setAttribute('x2', (cx + x * T).toFixed(1)); sh.setAttribute('y2', (cy + y * T).toFixed(1)); }
          if (k) k.classList.toggle('on', !!(x || y));
        });
        h.querySelectorAll('g[data-ps]').forEach(g => { const s = g.dataset.ps, x = p ? Number(p[s + 'x']) || 0 : 0, y = p ? Number(p[s + 'y']) || 0 : 0; const t = g.querySelector('.id-stick-top'), tr = Number(g.dataset.t) || 16; if (t) t.setAttribute('transform', `translate(${(x * tr).toFixed(1)} ${(y * tr).toFixed(1)})`); });
      }
    });
    if (d.w) {
      const k = d.w > 0 ? 'WU' : 'WD';
      document.querySelectorAll(`.id-host g.id-k[data-k="${k}"]`).forEach(g => g.classList.add('on'));
      clearTimeout(ID.wheelT[k]);
      ID.wheelT[k] = setTimeout(() => document.querySelectorAll(`.id-host g.id-k[data-k="${k}"]`).forEach(g => g.classList.remove('on')), 140);
    }
    if (d.mv) { ID.mv[0] += d.mv[0]; ID.mv[1] += d.mv[1]; if (!ID.raf) { ID.t = 0; ID.raf = requestAnimationFrame(idMoveTick); } }
  }
  // the dot and its line lean the way the mouse moves, then settle back to the middle; no frames once it is still
  function idMoveTick(now) {
    ID.raf = 0;
    const t = now || performance.now(), dt = Math.min(100, ID.t ? t - ID.t : 16); ID.t = t;
    const [vx, vy] = ID.mv, len = Math.hypot(vx, vy);
    document.querySelectorAll('.id-host .id-move').forEach(g => {
      const cx = Number(g.dataset.cx), cy = Number(g.dataset.cy), r = Number(g.dataset.r) * 0.8;
      const k = len ? Math.tanh(len / 40) * r / len : 0, x = cx + vx * k, y = cy + vy * k;
      const dot = g.querySelector('.id-dot'), ln = g.querySelector('.id-line');
      if (dot) { dot.setAttribute('cx', x.toFixed(1)); dot.setAttribute('cy', y.toFixed(1)); }
      if (ln) { ln.setAttribute('x2', x.toFixed(1)); ln.setAttribute('y2', y.toFixed(1)); }
      g.classList.toggle('moving', len > 0.5);
    });
    const keep = Math.exp(-dt / 200);   // the lean fades over about half a second once the mouse stops
    ID.mv = [vx * keep, vy * keep];
    if (len > 0.5) ID.raf = requestAnimationFrame(idMoveTick);
    else { ID.mv = [0, 0]; ID.t = 0; if (len) ID.raf = requestAnimationFrame(idMoveTick); }
  }
  const ID_UI = { open: 'layout' };
  // reading keys inside games that run as administrator: one switch for the whole app, kept by the backend
  const ID_ADMIN_TXT = {
    off: 'ปิดอยู่ ปุ่มในเกมที่เปิดแบบ Administrator จะไม่ติด',
    wait: 'เปิดอยู่ ตัวอ่านปุ่มจะเริ่มเมื่อ widget นี้แสดงบนจอ Windows จะถามสิทธิ์ครั้งแรกหลังเปิด BP3',
    starting: 'รอกดยืนยันสิทธิ์ในหน้าต่างของ Windows',
    running: 'ตัวอ่านปุ่มทำงานอยู่ อ่านปุ่มในเกมที่เปิดแบบ Administrator ได้แล้ว',
    declined: 'Windows ไม่ได้รับอนุญาต เอาติ๊กออกแล้วติ๊กใหม่เพื่อขออีกครั้ง',
    failed: 'เปิดตัวอ่านปุ่มไม่สำเร็จ เอาติ๊กออกแล้วติ๊กใหม่เพื่อลองอีกครั้ง',
    admin: 'BP3 เปิดแบบ Administrator อยู่แล้ว อ่านปุ่มในเกมได้เลย',
  };
  function idAdminText(st) {
    if (!st || !st.on) return ID_ADMIN_TXT.off;
    return st.state === 'off' ? ID_ADMIN_TXT.wait : (ID_ADMIN_TXT[st.state] || ID_ADMIN_TXT.wait);
  }
  function idAdminShow(st) {
    ID_UI.admin = st;
    const box = document.getElementById('idAdmin'), el = document.getElementById('idAdminSt');
    if (box) box.checked = !!st.on;
    if (el) el.textContent = idAdminText(st);
    clearTimeout(ID_UI.adminPoll);
    if (st.on && st.state === 'starting' && el) ID_UI.adminPoll = setTimeout(idAdminLoad, 1000);
  }
  function idAdminLoad() {
    fetch('/api/input/admin', { cache: 'no-store' }).then(r => r.json()).then(st => { if (st && !st.error) idAdminShow(st); }).catch(() => {});
  }
  const ID_DEMO_KB = { layout: 'wasd', down: ['W', 'M1'], move: [0.55, -0.4] };
  const ID_DEMO_PAD = { layout: 'pad', down: [], pad: { kind: 'xbox', b: ['A', 'RB'], lt: 0, rt: 0.7, lx: 0.6, ly: -0.4, rx: 0, ry: 0 } };
  // which pad this widget shows, and own names for the pads plugged in (press a button: its row lights up)
  function idPadDevHtml(w, o) {
    const E = piEsc, list = ID.st.pl || [], own = idPadNames();
    const opts = `<option value="" ${o.padDev ? '' : 'selected'}>อัตโนมัติ: ตัวที่กดล่าสุด</option>`
      + list.map(d => `<option value="${E(d.id)}" ${o.padDev === d.id ? 'selected' : ''}>${E(idPadName(d.id, d.name))}</option>`).join('')
      + (o.padDev && !list.some(d => d.id === o.padDev) ? `<option value="${E(o.padDev)}" selected>${E(idPadName(o.padDev, o.padDev))}</option>` : '');
    const rows = list.map(d => `<label class="id-pad-row${d.id === ID.st.pa ? ' active' : ''}" data-pad-row="${E(d.id)}"><span class="id-pad-dot"></span><input type="text" class="cwc-input" data-pad-name="${E(d.id)}" value="${E(own[d.id] || '')}" placeholder="${E(d.name)}" maxlength="40"></label>`).join('');
    return `<div class="mk-row"><span class="mk-lab">จอยที่ใช้</span><select class="cwc-select" id="idPadDev">${opts}</select></div>
            ${o.padDev && !list.some(d => d.id === o.padDev) ? '<div class="pi-hint">จอยที่เลือกไว้ไม่ได้เสียบอยู่</div>' : ''}
            <div class="id-pad-names"><div class="mk-lab">ตั้งชื่อจอย</div>
            ${rows || '<div class="pi-hint">ยังไม่เจอจอยที่เสียบอยู่ เสียบจอยแล้วรายชื่อจะขึ้นเอง</div>'}
            ${rows ? '<div class="pi-hint">กดปุ่มบนจอยตัวไหน แถวของตัวนั้นจะมีจุดติดสี ชื่อที่ตั้งเก็บไว้ในเครื่องนี้</div>' : ''}</div>`;
  }
  // the buttons of the controller in use, with the names printed on them
  function idBtnList(w, o) {
    const [kind, lab] = idPadDraw(o, idPadOf(w)), ps = lab === 'ps';
    const face = ps ? [['Y', '△'], ['B', '○'], ['A', '✕'], ['X', '□']] : [['Y', 'Y'], ['B', 'B'], ['A', 'A'], ['X', 'X']];
    const sh = ps ? [['LB', 'L1'], ['RB', 'R1'], ['LT', 'L2'], ['RT', 'R2']] : [['LB', 'LB'], ['RB', 'RB'], ['LT', 'LT'], ['RT', 'RT']];
    const menu = ps ? [['BACK', 'Create'], ['START', 'Options'], ['HOME', 'PS']] : [['BACK', 'View'], ['START', 'Menu'], ['HOME', 'Xbox']];
    if (kind === 'arcade') return [...face, ...sh, ...menu, ['LS', 'คันโยก']];
    return [...face, ...sh, ['UP', '↑'], ['DOWN', '↓'], ['LEFT', '←'], ['RIGHT', '→'], ['LS', 'L3'], ['RS', 'R3'], ...menu, ...(ps ? [['PAD', 'ทัชแพด']] : [])];
  }
  const ID_BTN_CLASSIC = { xbox: { A: '#22c55e', B: '#ef4444', X: '#3b82f6', Y: '#eab308' }, ps: { A: '#60a5fa', B: '#f87171', X: '#f472b6', Y: '#34d399' },
    arcade: { X: '#ef4444', Y: '#f97316', RB: '#eab308', LB: '#22c55e', A: '#3b82f6', B: '#8b5cf6', RT: '#ec4899', LT: '#14b8a6' } };
  function idBtnColHtml(w, o) {
    const hex = (c) => (/^#[0-9a-f]{6}$/i.test(c) ? c : '#262c3c');
    const list = idBtnList(w, o), sel = list.some(x => x[0] === ID_UI.bp) ? ID_UI.bp : list[0][0];
    const cells = list.map(([k, n]) => `<label class="id-bc${o.btnCol[k] ? ' set' : ''}" title="${piEsc(n)}"><span class="id-bc-n">${piEsc(n)}</span>`
      + `<span class="cwc-color-wrap"><input type="color" class="cwc-color-pick" data-id-bc="${k}" value="${hex(o.btnCol[k] || o.cap)}"></span>`
      + (o.btnCol[k] ? `<button type="button" class="id-bc-x" data-id-bc-x="${k}" title="ใช้สีปุ่มปกติ">×</button>` : '') + `</label>`).join('');
    return `<div class="mk-lab id-bc-lab">สีแต่ละปุ่ม</div><div class="id-bcs" id="idBtnCols">${cells}</div>
            <div class="mk-row"><button type="button" class="mk-small-btn" id="idBtnClassic">🎮 สีปุ่มแบบคลาสสิก</button><button type="button" class="mk-small-btn" id="idBtnClear">↺ ล้างสีทุกปุ่ม</button></div>
            <div class="mk-lab id-bc-lab">ตอนกดแต่ละปุ่ม</div>
            <div class="mk-row"><span class="mk-lab">ปุ่ม</span><select class="cwc-select" id="idBpKey">${list.map(([k, n]) => `<option value="${k}" ${k === sel ? 'selected' : ''}>${piEsc(n)}${o.btnFx[k] || o.btnAcc[k] ? ' •' : ''}</option>`).join('')}</select></div>
            <div class="mk-row"><span class="mk-lab">ท่าตอนกด</span><select class="cwc-select" id="idBpFx">${ID_BTN_FX.map(([v, n]) => `<option value="${v}" ${(o.btnFx[sel] || '') === v ? 'selected' : ''}>${n}</option>`).join('')}</select></div>
            <div class="mk-row mk-colors"><label class="mk-mini"><span>สีตอนกดของปุ่มนี้</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="idBpAcc" value="${hex(o.btnAcc[sel] || o.acc)}"></div></label>
              ${o.btnAcc[sel] ? '<button type="button" class="mk-small-btn" id="idBpAccX">ใช้สีตอนกดรวม</button>' : ''}</div>
            ${Object.keys(o.btnFx).length || Object.keys(o.btnAcc).length ? '<div class="mk-row"><button type="button" class="mk-small-btn" id="idBpClear">↺ ล้างท่าตอนกดทุกปุ่ม</button></div>' : ''}`;
  }
  function idSettingsHtml(w) {
    const o = idOpts(w), E = piEsc;
    ID_UI.wid = w.id;
    const seg = (id, list, cur) => `<div class="mk-seg id-seg" id="${id}">${list.map(([v, n]) => `<button type="button" class="mk-seg-btn${cur === v ? ' active' : ''}" data-id-v="${v}">${n}</button>`).join('')}</div>`;
    const chk = (id, on, label) => `<label class="mk-chk"><input type="checkbox" id="${id}" ${on ? 'checked' : ''}><span>${label}</span></label>`;
    const layoutVal = o.layout === 'pad' ? 'pad:' + o.pad : o.layout;
    const layoutName = (ID_LAYOUTS.find(x => x[0] === layoutVal) || [, ''])[1];
    const vars = ID_THEME_VARS[o.theme] || null, varName = vars ? (vars.find(v => v[0] === o.vari) || vars[0])[1] : '';
    const themeName = (ID_THEMES.find(x => x[0] === o.theme) || [, ''])[1] + (varName ? ' · ' + varName : '');
    const demo = o.layout === 'pad' ? { ...ID_DEMO_PAD, pad: { ...ID_DEMO_PAD.pad, kind: o.pad === 'ps' ? 'ps' : 'xbox' } } : ID_DEMO_KB;   // arcade tiles use Xbox names
    // each tile shows the theme with this widget's own shape, press look and font, and the theme's own colours
    // skins show their own font and key shape, and the colour set in use on the current one
    const tile = ([id, name]) => {
      const b = ID_THEME[id], tw = { ...w, idStyle: id, idVar: id === o.theme ? o.vari : undefined, idAcc: undefined, idAccTxt: undefined, idCap: undefined, idTxt: undefined, idEdge: undefined, idBody: undefined, idBg: undefined, idBgOp: 100 };
      if (b.font) { tw.idFont = undefined; ensureWebFont(b.font); }
      if (b.shape) tw.idShape = undefined;
      const [cls, style] = idHostAttrs(idOpts(tw));
      return `<button type="button" class="pi-style-tile id-theme-tile${o.theme === id ? ' active' : ''}" data-id-theme="${id}" title="${name}">
                <span class="id-tile-stage"><span class="widget-type-input-display id-host-demo ${cls}" style="${style}">${idSvg(tw, demo)}</span></span>
                <span class="pi-tile-name">${name}</span>
              </button>`;
    };
    // controller skins draw on the controller's body, so they are offered on the controller layout only
    const tiles = ID_THEMES.filter(t => !t[2].sk && !t[2].pk).map(tile).join('')
      + (o.layout === 'pad' ? `<div class="id-grid-head">สกินจอย</div>` + ID_THEMES.filter(t => t[2].pk).map(tile).join('') : '')
      + `<div class="id-grid-head">สกินลวดลาย</div>` + ID_THEMES.filter(t => t[2].sk).map(tile).join('');
    const varRow = vars ? `<div class="mk-lab id-var-lab">สีของลวดลาย</div><div class="id-vars" id="idVars">${vars.map(([v, n, c]) => {
      const t = { ...ID_THEME[o.theme], ...c };
      return `<button type="button" class="id-var${o.vari === v ? ' active' : ''}" data-id-var="${v}"><span class="id-var-sw" style="background:linear-gradient(90deg,${t.bg} 0 34%,${t.g1 || t.cap} 34% 67%,${t.acc} 67%)"></span><span>${n}</span></button>`;
    }).join('')}</div>` : '';
    const sw = ID_ACCENTS.map(c => `<button type="button" class="mk-tone${o.acc.toLowerCase() === c ? ' active' : ''}" data-id-acc="${c}" style="background:${c}" title="${c}"></button>`).join('');
    const hex = (c, fb) => (/^#[0-9a-f]{6}$/i.test(c) ? c : fb);
    const pick = (id, label, val, fb) => `<label class="mk-mini"><span>${label}</span><div class="cwc-color-wrap"><input type="color" class="cwc-color-pick" id="${id}" value="${hex(val, fb)}"></div></label>`;
    const fonts = ID_FONTS.map(f => `<option value="${f}" ${o.font === f ? 'selected' : ''} style="font-family:'${f}'">${f}</option>`).join('');
    const sec = (key, title, sum, body) => `
        <div class="comp-card-section mk-sec${ID_UI.open === key ? ' open' : ''}" data-id-sec="${key}">
          <button type="button" class="comp-card-header mk-acc" data-id-acc-sec="${key}"><span class="comp-card-title">${title}</span><span class="mk-acc-sum">${sum}</span><span class="mk-acc-arrow">▾</span></button>
          <div class="comp-card-body">${body}</div>
        </div>`;
    return sec('layout', '⌨️ ปุ่มที่แสดง', E(layoutName), `
            ${seg('idLayout', ID_LAYOUTS, layoutVal)}
            ${o.layout === 'pad' ? idPadDevHtml(w, o) : `<button type="button" class="mk-small-btn id-open-editor" id="idOpenEditor">🧩 เปิดหน้าจัดปุ่มเอง</button>`}
            ${o.layout === 'pad' || o.layout === 'mouse' || o.layout === 'custom' ? '' : `<div class="mk-row">${chk('idMouse', o.mouse, 'แสดงเมาส์')}</div>`}
            ${o.layout === 'pad' ? `<div class="mk-row">${chk('idPadBare', o.bare, 'ปุ่มล้วน ไม่มีตัวจอย')}</div><div class="mk-row">${chk('idPadLab', !o.padLab, 'ซ่อนตัวอักษรบนปุ่มจอย')}</div>` : ''}
            ${o.layout !== 'pad' ? `<div class="mk-row">${chk('idLine', o.line, 'วงกลมทิศทางเมาส์มีเส้นชี้')}</div>` : ''}
            <div class="pi-hint">ปุ่มติดสีตอนกดค้าง กดรัวก็กระพริบตาม ส่งเฉพาะปุ่มที่อยู่บน widget และไม่บันทึกสิ่งที่พิมพ์ เกมที่มีระบบกันโกงบางเกมอาจไม่ให้โปรแกรมเห็นปุ่มขณะเล่น</div>
            ${o.layout !== 'pad' ? `<div class="mk-row">${chk('idAdmin', ID_UI.admin ? ID_UI.admin.on : true, 'อ่านปุ่มในเกมที่เปิดแบบ Administrator')}</div><div class="pi-hint id-admin-st" id="idAdminSt">${idAdminText(ID_UI.admin)}</div>` : ''}`)
      + sec('theme', '🖼 ธีม', E(themeName), `<div class="pi-style-grid id-theme-grid" id="idThemes">${tiles}</div>${varRow}`)
      + sec('look', '🎨 สีและรูปทรง', `<span class="mk-dot" style="background:${o.acc}"></span><span class="mk-dot" style="background:${o.cap}"></span>`, `
            <div class="mk-row"><span class="mk-lab">ทรงปุ่ม</span>${seg('idShape', ID_SHAPES, o.shape)}</div>
            <div class="mk-row"><span class="mk-lab">ตอนกด</span>${seg('idPress', ID_PRESS, ID_PRESS.some(x => x[0] === w.idPress) ? w.idPress : 'theme')}</div>
            <div class="mk-row"><span class="mk-lab">ฟอนต์</span><select class="cwc-select" id="idFont">${fonts}</select></div>
            <div class="mk-tones" id="idAccs">${sw}</div>
            <div class="mk-row mk-colors id-colors">
              ${pick('idAcc', 'สีตอนกด', o.acc, '#22d3ee')}${pick('idAccTxt', 'ตัวอักษรตอนกด', o.acct, '#0b0f17')}
              ${pick('idCap', 'สีปุ่ม', o.cap, '#262c3c')}${pick('idTxt', 'สีตัวอักษร', o.txt, '#e5e7eb')}
              ${pick('idEdge', 'สีขอบ', o.edge, '#3a3f4b')}${pick('idBody', 'สีตัวเมาส์และจอย', o.body, '#1e2332')}
              ${o.bgOn ? pick('idBg', 'สีพื้นหลัง', o.bg, '#0f121c') : ''}
              <button type="button" class="mk-small-btn" id="idResetCol" title="ใช้สีของธีม">↺</button>
            </div>
            ${o.layout === 'pad' ? idBtnColHtml(w, o) : ''}
            <div class="mk-row">${chk('idBgOn', o.bgOn, 'แสดงฉากหลัง')}</div>
            ${o.bgOn ? `<div class="mk-row"><span class="mk-lab">ความทึบพื้นหลัง</span><div class="cwc-slider-wrap"><input type="range" class="cwc-slider" id="idBgOp" min="0" max="100" value="${o.bgOp}"><span class="cwc-slider-val">${o.bgOp}%</span></div></div>` : ''}`);
  }
  const ID_COLS = [['idAcc', 'idAcc'], ['idAccTxt', 'idAccTxt'], ['idCap', 'idCap'], ['idTxt', 'idTxt'], ['idEdge', 'idEdge'], ['idBody', 'idBody'], ['idBg', 'idBg']];
  function idBindSettings(w, redraw, save) {
    const commit = (panel) => { redraw(); save(); if (panel) renderWidgetCustomizerPanel(w.id); };
    let raf = 0; const live = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; redraw(); }); };
    document.querySelectorAll('[data-id-acc-sec]').forEach(b => b.addEventListener('click', () => {
      const k = b.dataset.idAccSec; ID_UI.open = ID_UI.open === k ? '' : k;
      document.querySelectorAll('.mk-sec[data-id-sec]').forEach(x => x.classList.toggle('open', x.dataset.idSec === ID_UI.open));
    }));
    document.querySelectorAll('#idLayout [data-id-v]').forEach(b => b.addEventListener('click', () => {
      const [lay, pad] = b.dataset.idV.split(':');
      if (lay === 'custom' && !w.idCustom) { idOpenEditor(w); renderWidgetCustomizerPanel(w.id); return; }   // nothing made yet: start from what it shows now
      w.idLayout = lay; if (pad) w.idPad = pad; commit(true);
    }));
    document.getElementById('idPadDev')?.addEventListener('change', (e) => { if (e.target.value) w.idPadDev = e.target.value; else delete w.idPadDev; commit(true); });
    document.querySelectorAll('[data-pad-name]').forEach(inp => inp.addEventListener('change', () => {
      const all = idPadNames(), v = inp.value.trim().slice(0, 40);
      if (v) all[inp.dataset.padName] = v; else delete all[inp.dataset.padName];
      try { localStorage.setItem('bp3_pad_names', JSON.stringify(all)); } catch (_) {}
      const sel = document.getElementById('idPadDev'), opt = sel && [...sel.options].find(x => x.value === inp.dataset.padName);
      if (opt) opt.textContent = v || inp.placeholder;
    }));
    document.getElementById('idOpenEditor')?.addEventListener('click', () => { idOpenEditor(w); renderWidgetCustomizerPanel(w.id); });
    [['idShape', 'idShape', true], ['idPress', 'idPress', false]].forEach(([id, key, panel]) => {
      document.querySelectorAll(`#${id} [data-id-v]`).forEach(b => b.addEventListener('click', () => {
        w[key] = b.dataset.idV; document.querySelectorAll(`#${id} .mk-seg-btn`).forEach(x => x.classList.toggle('active', x === b)); commit(panel);
      }));
    });
    document.querySelectorAll('#idThemes [data-id-theme]').forEach(b => b.addEventListener('click', () => {
      if (w.idStyle !== b.dataset.idTheme) {   // colours follow the new theme; a skin also brings its own font and key shape
        w.idStyle = b.dataset.idTheme; delete w.idVar; ID_COLS.forEach(([, k]) => delete w[k]);
        const t = ID_THEME[w.idStyle]; if (t.font) delete w.idFont; if (t.shape) delete w.idShape;
      }
      commit(true);
    }));
    document.querySelectorAll('#idVars [data-id-var]').forEach(b => b.addEventListener('click', () => {
      w.idVar = b.dataset.idVar; ID_COLS.forEach(([, k]) => delete w[k]); commit(true);
    }));
    document.getElementById('idFont')?.addEventListener('change', (e) => { w.idFont = e.target.value; commit(true); });
    document.getElementById('idMouse')?.addEventListener('change', (e) => { w.idMouse = e.target.checked; commit(false); });
    document.getElementById('idLine')?.addEventListener('change', (e) => { w.idLine = e.target.checked; commit(false); });
    if (document.getElementById('idAdmin')) idAdminLoad();
    document.getElementById('idAdmin')?.addEventListener('change', (e) => {
      const on = e.target.checked;
      idAdminShow({ on, state: on ? 'starting' : 'off' });
      fetch('/api/input/admin', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on }) })
        .then(r => r.json()).then(st => { if (st && !st.error) idAdminShow(st); }).catch(() => {});
    });
    document.getElementById('idBgOn')?.addEventListener('change', (e) => { if (e.target.checked) delete w.idBgOn; else w.idBgOn = false; commit(true); });
    document.getElementById('idPadLab')?.addEventListener('change', (e) => { if (e.target.checked) w.idPadLab = false; else delete w.idPadLab; commit(false); });
    document.getElementById('idPadBare')?.addEventListener('change', (e) => { if (e.target.checked) w.idPadBare = true; else delete w.idPadBare; commit(false); });
    const setBtnCols = (m) => { const c = idBtnCols(m); if (Object.keys(c).length) w.idBtnCol = c; else delete w.idBtnCol; };
    document.querySelectorAll('#idBtnCols [data-id-bc]').forEach(inp => {
      inp.addEventListener('input', () => { setBtnCols({ ...(w.idBtnCol || {}), [inp.dataset.idBc]: inp.value }); live(); });
      inp.addEventListener('change', () => { setBtnCols({ ...(w.idBtnCol || {}), [inp.dataset.idBc]: inp.value }); commit(true); });
    });
    document.querySelectorAll('#idBtnCols [data-id-bc-x]').forEach(b => b.addEventListener('click', (e) => {
      e.preventDefault(); const m = { ...(w.idBtnCol || {}) }; delete m[b.dataset.idBcX]; setBtnCols(m); commit(true);
    }));
    document.getElementById('idBtnClassic')?.addEventListener('click', () => {
      const o = idOpts(w), kind = idPadDraw(o, idPadOf(w))[0] === 'arcade' ? 'arcade' : idPadDraw(o, idPadOf(w))[1];
      setBtnCols({ ...(w.idBtnCol || {}), ...ID_BTN_CLASSIC[kind] }); commit(true);
    });
    document.getElementById('idBtnClear')?.addEventListener('click', () => { delete w.idBtnCol; commit(true); });
    const bpKey = () => document.getElementById('idBpKey')?.value;
    const setMap = (name, clean, k, v) => { const m = { ...(w[name] || {}) }; if (v) m[k] = v; else delete m[k]; const c = clean(m); if (Object.keys(c).length) w[name] = c; else delete w[name]; };
    document.getElementById('idBpKey')?.addEventListener('change', (e) => { ID_UI.bp = e.target.value; renderWidgetCustomizerPanel(w.id); });
    document.getElementById('idBpFx')?.addEventListener('change', (e) => { ID_UI.bp = bpKey(); setMap('idBtnFx', idBtnFxs, bpKey(), e.target.value); commit(true); });
    document.getElementById('idBpAcc')?.addEventListener('input', (e) => { setMap('idBtnAcc', idBtnCols, bpKey(), e.target.value); live(); });
    document.getElementById('idBpAcc')?.addEventListener('change', (e) => { ID_UI.bp = bpKey(); setMap('idBtnAcc', idBtnCols, bpKey(), e.target.value); commit(true); });
    document.getElementById('idBpAccX')?.addEventListener('click', () => { ID_UI.bp = bpKey(); setMap('idBtnAcc', idBtnCols, bpKey(), ''); commit(true); });
    document.getElementById('idBpClear')?.addEventListener('click', () => { delete w.idBtnFx; delete w.idBtnAcc; commit(true); });
    document.querySelectorAll('#idAccs [data-id-acc]').forEach(b => b.addEventListener('click', () => { w.idAcc = b.dataset.idAcc; commit(true); }));
    ID_COLS.forEach(([id, key]) => {
      const el = document.getElementById(id);
      el?.addEventListener('input', (e) => { w[key] = e.target.value; live(); });
      el?.addEventListener('change', () => commit(true));
    });
    document.getElementById('idResetCol')?.addEventListener('click', () => { ID_COLS.forEach(([, k]) => delete w[k]); commit(true); });
    const op = document.getElementById('idBgOp');
    op?.addEventListener('input', (e) => { w.idBgOp = Number(e.target.value); const v = e.target.parentElement.querySelector('.cwc-slider-val'); if (v) v.textContent = e.target.value + '%'; live(); });
    op?.addEventListener('change', () => save());
  }
  function updateClockWidget(el,w,now=new Date()){
    if(!w)return;
          const hasStyle = (w.clockMode || (w.clockStyle && w.clockStyle !== 'none' ? 'style' : 'theme')) === 'style';
          if (hasStyle && w.clockStyle && w.clockStyle !== 'none') {
            if (String(w.clockStyle).startsWith('nx-')) { updateNxClock(el, w, now); return; }
            const h = String(now.getHours()).padStart(2, '0');
            const m = String(now.getMinutes()).padStart(2, '0');
            const s = String(now.getSeconds()).padStart(2, '0');
            const yr = now.getFullYear();
            const mo = String(now.getMonth() + 1).padStart(2, '0');
            const dy = String(now.getDate()).padStart(2, '0');
            const dotTime = el.querySelector('.dot-time');
            if (dotTime) {
              if (w.clockStyle === 'dot1') dotTime.textContent = `${h}:${m}`;
              else if (w.clockStyle === 'dot2') dotTime.textContent = `${yr}.${mo}.${dy} ${h}:${m}`;
              else dotTime.textContent = `${dy}.${mo}.${yr} ${h}:${m}`;
            }
            const ltTime = el.querySelector('.lt-time');
            if (ltTime) ltTime.innerHTML = `${h}<span class="lt-colon">:</span>${m}`;
            const ltSec = el.querySelector('.lt-sec');
            if (ltSec) ltSec.textContent = s;
            const fpsTime = el.querySelector('.fps-time');
            if (fpsTime) fpsTime.innerHTML = `${h}<span class="fps-colon">:</span>${m}<span class="fps-colon">:</span>${s}`;
            const ccOc = el.querySelector('.cc-oc');
            if (ccOc) {
              const colorNum = parseInt((w.clockStyle || '').replace(/[^0-9]/g, '')) || 1;
              const colors = CC_COLOR_SCHEMES[colorNum] || CC_COLOR_SCHEMES[1];
              const deg = 6 * (now.getSeconds() + now.getMilliseconds() / 1000);
              const phase = Math.floor(now.getMinutes()) % 2;
              const [active, inactive] = phase === 0 ? colors : [colors[1], colors[0]];
              ccOc.style.background = `conic-gradient(${active} 0deg ${deg}deg, ${inactive} ${deg}deg 360deg)`;
            }
            const ccT1 = el.querySelector('.cc-t1');
            if (ccT1) ccT1.textContent = `${h}:${m}`;
            const ccT2 = el.querySelector('.cc-t2');
            if (ccT2 && (w.clockStyle || '').startsWith('ccsec')) ccT2.textContent = s;
          } else {
            const h = String(now.getHours()).padStart(2, '0');
            const m = String(now.getMinutes()).padStart(2, '0');
            const s = String(now.getSeconds()).padStart(2, '0');
            let timeStr = `${h}:${m}`;
            if (w.clockFormat === 'HH:MM:SS') timeStr = `${h}:${m}:${s}`;
            else if (w.clockFormat === '12') {
              let hrs = now.getHours();
              const ampm = hrs >= 12 ? 'PM' : 'AM';
              hrs = hrs % 12 || 12;
              timeStr = w.showSeconds === false ? `${hrs}:${m} ${ampm}` : `${hrs}:${m}:${s} ${ampm}`;
            }
            const timeEl = el.querySelector('.clock-time');
            if (timeEl) timeEl.textContent = timeStr;
            const dateEl = el.querySelector('.clock-date');
            if (dateEl && (w.showDate ?? w.show_date)) {
              dateEl.textContent = formatClockDate(now, w.dateFormat || w.date_format || 'short', w.dateLang || w.date_lang || 'th');
            }
          }

  }
  window.BP3UpdateClock=updateClockWidget;

  function formatClockDate(now, fmt = 'short', lang = 'th') {
    const isEn = lang === 'en';
    const month = now.getMonth();
    const day = now.getDate();
    const year = now.getFullYear();
    const dayName = isEn ? EN_DAYS_SHORT[now.getDay()] : THAI_DAYS_SHORT[now.getDay()];
    const dayNameLong = isEn ? EN_DAYS_LONG[now.getDay()] : THAI_DAYS_LONG[now.getDay()];

    if (fmt === 'long') {
      const mLong = isEn ? EN_MONTHS_LONG[month] : THAI_MONTHS_LONG[month];
      const yr = isEn ? year : year + 543;
      return `${dayNameLong} ${day} ${mLong} ${yr}`;
    } else if (fmt === 'iso') {
      return `${year}-${String(month+1).padStart(2,'0')}-${String(day).padStart(2,'0')}`;
    } else if (fmt === 'weekday') {
      const mShort = isEn ? EN_MONTHS_SHORT[month] : THAI_MONTHS_SHORT[month];
      const yr = isEn ? year : String(year+543).slice(-2);
      return `${dayName} ${day} ${mShort} ${yr}`;
    }
    // short
    const mShort = isEn ? EN_MONTHS_SHORT[month] : THAI_MONTHS_SHORT[month];
    const yr = isEn ? year : String(year+543).slice(-2);
    return `${day} ${mShort} ${yr}`;
  }

  // Ensure scoped stylesheet for all 80 chat themes exists in head
  function ensureChatThemesStyleSheet() {
    let styleTag = document.getElementById('composer-chat-themes-styles');
    if (!styleTag) {
      styleTag = document.createElement('style');
      styleTag.id = 'composer-chat-themes-styles';
      document.head.appendChild(styleTag);
    }
    const allThemes = window.CWC_ALL_THEMES || [];
    if (!allThemes.length || styleTag.dataset.loaded === 'true') return;

    let cssText = `
      /* Base rule for chat messages to seamlessly adopt theme CSS variables */
      :is(.composer-widget, .widget).type-chat :is(.msg, .cwc-msg-item, .chat-line),
      :is(.composer-widget, .widget)[class*="theme-"] :is(.msg, .cwc-msg-item, .chat-line) {
        background: var(--box-bg, rgba(30, 31, 34, 0.85)) !important;
        border: var(--box-border, none) !important;
        border-radius: var(--box-radius, 8px) !important;
        box-shadow: var(--box-shadow, none) !important;
        color: var(--text-color, #ffffff);
        text-shadow: var(--text-shadow, none);
        padding: 8px 14px;
        box-sizing: border-box;
        transition: all 0.2s ease;
      }
    `;

    allThemes.forEach(t => {
      if (!t.css) return;
      const tid = t.id || t.key;
      const scoped = t.css
        .replace(/:root\b/g, `:is(.composer-widget, .widget).theme-${tid}, :is(.composer-widget, .widget)[data-theme="${tid}"]`)
        .replace(/(^|[\s,;{}])\.msg([:\s\.\-_\[{]|$)/g, `$1:is(.composer-widget, .widget).theme-${tid} :is(.msg, .cwc-msg-item, .chat-line)$2`)
        .replace(/(^|[\s,;{}])\.chat-line([:\s\.\-_\[{]|$)/g, `$1:is(.composer-widget, .widget).theme-${tid} :is(.msg, .cwc-msg-item, .chat-line)$2`);
      cssText += '\n' + scoped;
    });

    styleTag.textContent = cssText;
    styleTag.dataset.loaded = 'true';
  }

  function renderClockStyleHtml(w, now) {
    const style = w.clockStyle || w.clock_style || 'none';
    const h = String(now.getHours()).padStart(2, '0');
    const m = String(now.getMinutes()).padStart(2, '0');
    const s = String(now.getSeconds()).padStart(2, '0');
    const yr = now.getFullYear();
    const mo = String(now.getMonth() + 1).padStart(2, '0');
    const dy = String(now.getDate()).padStart(2, '0');
    const op = w.styleOpacity ?? w.style_opacity ?? 1.0;
    if (style.startsWith('nx-') && NX_CLOCK_SIZES[style]) return renderNxClock(w, now, op);

    if (style === 'dot1' || style === 'dot2' || style === 'dot3') {
      let timeText = `${h}:${m}`;
      let waitChar = '▼';
      if (style === 'dot2') timeText = `${yr}.${mo}.${dy} ${h}:${m}`;
      else if (style === 'dot3') { timeText = `${dy}.${mo}.${yr} ${h}:${m}`; waitChar = '●'; }
      return `
        <div class="composer-widget-inner widget-type-clock clock-style-set clock-style-${style}" style="opacity:${op}; justify-content:center; align-items:center;">
          <div class="dot-outbox">
            <div class="dot-inbox">
              <span class="dot-time">${timeText}</span>
              <span class="dot-wait">${waitChar}</span>
            </div>
          </div>
        </div>
      `;
    }

    if (style.startsWith('cc')) {
      const colorNum = parseInt(style.replace(/[^0-9]/g, '')) || 1;
      const variant = style.startsWith('ccdate') ? 'date' :
                      style.startsWith('cclive') ? 'live' :
                      style.startsWith('ccsec') ? 'sec' : 'normal';
      const colors = CC_COLOR_SCHEMES[colorNum] || CC_COLOR_SCHEMES[1];
      const ms = now.getMilliseconds();
      const deg = 6 * (now.getSeconds() + ms / 1000);
      const phase = Math.floor(now.getMinutes()) % 2;
      const [active, inactive] = phase === 0 ? colors : [colors[1], colors[0]];

      let extra = '';
      if (variant === 'date') {
        extra = `<div class="cc-t2">${mo}/${dy} ${CC_DAY_NAMES[now.getDay()]}</div>`;
      } else if (variant === 'live') {
        extra = `<div class="cc-live">LIVE</div>`;
      } else if (variant === 'sec') {
        extra = `<div class="cc-t2">${s}</div>`;
      }

      return `
        <div class="composer-widget-inner widget-type-clock clock-style-set clock-style-${style}" style="opacity:${op}; justify-content:center; align-items:center;">
          <div class="cc-main" style="width:140px; height:140px;">
            <div class="cc-oc" style="background:conic-gradient(${active} 0deg ${deg}deg, ${inactive} ${deg}deg 360deg);"></div>
            <div class="cc-ic"></div>
            <div class="cc-t1">${h}:${m}</div>
            ${extra}
          </div>
        </div>
      `;
    }

    if (style.startsWith('lt')) {
      let ltInner = '';
      if (style === 'lt1') {
        ltInner = `<div class="lt-live">LIVE</div><div class="lt-time">${h}<span class="lt-colon">:</span>${m}</div><div class="lt-date">${mo}/${dy} ${CC_DAY_NAMES[now.getDay()]}</div>`;
      } else if (style === 'lt2') {
        ltInner = `<div class="lt-time">${h}<span class="lt-colon">:</span>${m}</div><div class="lt-date">${mo}/${dy} ${CC_DAY_NAMES[now.getDay()]}</div>`;
      } else if (style === 'lt3') {
        ltInner = `<div class="lt-time">${h}<span class="lt-colon">:</span>${m}</div>`;
      } else if (style === 'lt4') {
        ltInner = `<div class="lt-time">${h}<span class="lt-colon">:</span>${m}</div><span class="lt-sec">${s}</span>`;
      } else if (style === 'lt5') {
        ltInner = `<div class="lt-time">${h}<span class="lt-colon">:</span>${m}</div><span class="lt-bolt-svg"><svg viewBox="0 0 20 30" style="width:14px; height:20px; fill:#ff0055;"><polygon points="12.4 0 1 18 9.2 18 7.617 30 19 12 10.8 12 12.4 0"/></svg></span><span class="lt-live-inline" style="font-size:18px; letter-spacing:4px; font-weight:700; color:#ff0055;">LIVE</span>`;
      }
      return `
        <div class="composer-widget-inner widget-type-clock clock-style-set clock-style-${style}" style="opacity:${op}; justify-content:center; align-items:center;">
          <div class="lt-nowtime">${ltInner}</div>
        </div>
      `;
    }

    if (style.startsWith('fps')) {
      const fpsNum = parseInt(style.replace(/[^0-9]/g, '')) || 2;
      return `
        <div class="composer-widget-inner widget-type-clock clock-style-set clock-style-${style}" style="opacity:${op}; justify-content:center; align-items:center;">
          <div class="fps-overlay">
            <div class="fps-svg">${FPS_SVGS[fpsNum] || FPS_SVGS[2]}</div>
            <div class="fps-time">${h}<span class="fps-colon">:</span>${m}<span class="fps-colon">:</span>${s}</div>
          </div>
        </div>
      `;
    }

    return `
      <div class="composer-widget-inner widget-type-clock" style="opacity:${op};">
        <div class="clock-time">${h}:${m}</div>
      </div>
    `;
  }

  // Hidden in-page Composer (main app window): preview chat iframes wait until it is shown.
  function legacyChatShouldWait() {
    const win = document.getElementById('win-composer');
    const stage = document.getElementById('composerCanvasStage');
    return !!win && !!stage && stage.getClientRects().length === 0;
  }
  function activateWaitingLegacyChats() {
    if (legacyChatShouldWait()) return;
    document.querySelectorAll('iframe[data-legacy-chat][data-src]').forEach(frame => {
      const wid = String(frame.id || '').replace(/^legacyChat_/, '');
      const widget = (getActivePage()?.widgets || []).find(x => String(x.id) === wid);
      if (widget) frame.addEventListener('load', () => frame.contentWindow?.postMessage({type:'bp3-chat-widget', widget}, location.origin), {once:true});
      frame.src = frame.dataset.src;
      frame.removeAttribute('data-src');
    });
  }

  // Render Inner HTML according to Widget Type
  // Google Fonts offered for text (same list as the chat widget); a chosen font is loaded on demand,
  // in the Composer and on the OBS page alike
  // English gaming-style fonts (Latin letters only; Thai falls back to Kanit)
  const BP3_GAMING_FONTS = ['Orbitron', 'Audiowide', 'Russo One', 'Bungee', 'Bungee Inline', 'Black Ops One', 'Teko', 'Rajdhani', 'Exo 2',
    'Oxanium', 'Michroma', 'Silkscreen', 'VT323', 'Righteous', 'Turret Road'];
  const BP3_WEB_FONTS = ['Kanit', 'Noto Sans Thai Looped', 'Sarabun', 'Prompt', 'Mitr', 'Chonburi', 'Mali', 'Bai Jamjuree', 'Krub', 'Taviraj',
    'Pattaya', 'Itim', 'Pridi', 'Athiti', 'Chakra Petch', 'Kavivanar', 'Charmonman', 'Sriracha', 'KoHo', 'Fahkwang', 'Roboto', 'Inter', 'Outfit',
    'Fredoka', 'Bebas Neue', 'Montserrat', 'Poppins', 'Open Sans', 'Press Start 2P'].concat(BP3_GAMING_FONTS);
  function ensureWebFont(family) {
    try {
      if (!family || !BP3_WEB_FONTS.includes(family) || !document.head) return;
      const id = 'bp3font-' + family.replace(/[^a-z0-9]/gi, '-');
      if (document.getElementById(id)) return;
      const link = document.createElement('link');
      link.id = id; link.rel = 'stylesheet';
      link.href = 'https://fonts.googleapis.com/css2?family=' + family.replace(/ /g, '+') + ':wght@300;400;500;600;700&display=swap';
      document.head.appendChild(link);
    } catch (_) {}
  }
  window.BP3EnsureWebFont = ensureWebFont;
  // text animations, the same motions as the alert widget's "ระหว่างแสดง" list (event_alert.js). One round of the
  // motion, then still until the next round ("ต่อเนื่อง" = back to back). OBS repeats it; the Composer canvas plays it
  // 3 times only (no endless animation in the editor).
  const TEXT_ANIMS = {
    wave:   { period: 1.2, ease: 'ease-in-out', perChar: true, frames: [[0, 'none'], [30, 'translateY(-0.18em)'], [60, 'none'], [100, 'none']] },
    bounce: { period: 1.2, ease: 'ease-out', frames: [[0, 'none'], [20, 'translateY(-0.28em)'], [40, 'none'], [55, 'translateY(-0.1em)'], [70, 'none'], [100, 'none']] },
    shake:  { period: 1.5, ease: 'linear', frames: [[0, 'none'], [4, 'translateX(-0.06em) rotate(-1deg)'], [8, 'translateX(0.06em) rotate(1deg)'], [12, 'translateX(-0.05em)'],
              [16, 'translateX(0.05em)'], [20, 'translateX(-0.03em)'], [24, 'translateX(0.03em)'], [28, 'translateX(-0.01em)'], [36, 'none'], [100, 'none']] },
    float:  { period: 2.4, ease: 'ease-in-out', frames: [[0, 'translateY(0)'], [50, 'translateY(-0.12em)'], [100, 'translateY(0)']] },
    pulse:  { period: 1.2, ease: 'ease-in-out', frames: [[0, 'none'], [50, 'scale(1.08)'], [100, 'none']] },
    wiggle: { period: 1.2, ease: 'ease-in-out', frames: [[0, 'none'], [20, 'rotate(-4deg)'], [40, 'rotate(4deg)'], [60, 'rotate(-2deg)'], [80, 'rotate(1deg)'], [100, 'none']] }
  };
  function textAnimStyle(w) {
    const anim = w.textAnim || w.text_anim || 'none';
    const def = TEXT_ANIMS[anim];
    if (!def) return null;
    const every = Math.min(60, Math.max(def.period, Number(w.textAnimEvery ?? w.text_anim_every) || def.period));
    const name = 'bp3tx-' + anim + '-' + String(every).replace('.', '_');
    const k = def.period / every;   // the motion keeps its own speed; the rest of the round stays still
    const frames = def.frames.map(([at, t]) => `${(at * k).toFixed(2)}% { transform: ${t}; }`).join(' ') + (k < 1 ? ' 100% { transform: none; }' : '');
    const sel = def.perChar ? `.bp3-tx-ch.${name}` : `.bp3-tx-anim.${name}`;
    return {
      name, perChar: !!def.perChar,
      css: `@keyframes ${name} { ${frames} } ${sel} { display: inline-block; animation: ${name} ${every}s ${def.ease} infinite; } #composerCanvasStage ${sel} { animation-iteration-count: 3; }`
    };
  }
  window.BP3TextAnimStyle = textAnimStyle;
  // the announcement bar's background: its colour with the chosen see-through amount (textBgOpacity 0..1, default solid)
  function textBgCss(color, opacity) {
    const a = Math.max(0, Math.min(1, Number(opacity ?? 1)));
    const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(color || '').trim());
    if (a >= 0.999 || !m) return color;
    const h = m[1].length === 3 ? m[1].replace(/./g, (c) => c + c) : m[1];
    return `rgba(${parseInt(h.slice(0, 2), 16)},${parseInt(h.slice(2, 4), 16)},${parseInt(h.slice(4, 6), 16)},${+a.toFixed(2)})`;
  }
  // grapheme-safe split for the per-letter wave (Thai vowels and tone marks stay with their letter)
  function textGraphemes(str) {
    try { if (window.Intl && Intl.Segmenter) return Array.from(new Intl.Segmenter('th', { granularity: 'grapheme' }).segment(str), (x) => x.segment); } catch (_) {}
    return Array.from(str);
  }
  window.BP3TextGraphemes = textGraphemes;

  function renderWidgetInnerHtml(w) {
    if (w.type === 'chat') {
      const chatSrc = `/legacy-chat.html?id=${encodeURIComponent(w.id)}&p=${encodeURIComponent(getActivePage()?.id || '')}`;
      // In the main app window the in-page Composer is usually hidden (it opens as its own window): do not run a
      // full chat overlay page in a hidden iframe until the Composer is actually shown (it kept polling and grew memory).
      const srcAttr = legacyChatShouldWait() ? `data-src="${chatSrc}"` : `src="${chatSrc}"`;
      return `<iframe data-legacy-chat="true" id="legacyChat_${w.id}" ${srcAttr} style="border:0;width:100%;height:100%;background:transparent;pointer-events:none"></iframe>`;
      const mode = w.chatMode || 'default';
      const theme = w.chatTheme || 'default';

      if (mode === 'danmaku') {
        return `<div class="composer-widget-inner widget-type-chat widget-danmaku-layer" id="widget-danmaku-feed-${w.id}" style="background:transparent;overflow:hidden;position:absolute;inset:0;"></div>`;
      }
      if (mode === 'balloon') {
        return `<div class="composer-widget-inner widget-type-chat" id="widget-balloon-feed-${w.id}" style="background:transparent;display:flex;flex-direction:column;gap:12px;padding:12px;overflow:hidden;"></div>`;
      }
      if (mode === 'character') {
        return `<div class="composer-widget-inner widget-type-chat" id="widget-character-feed-${w.id}" style="background:transparent;position:relative;display:flex;align-items:flex-end;padding:12px;visibility:hidden;"></div>`;
      }

      // Default or Theme with Full Scoped CSS Themes and Live Typography Sync
      const fFam = w.fontFamily || 'Kanit';
      const fSz = w.fontSize || 15;
      const fClr = w.fontColor || '#ffffff';
      const fWeight = w.fontWeight || '600';
      const uClr = w.usernameColor || '#38bdf8';
      const hex = w.bgColor || '#1e1f22';
      const r = parseInt(hex.slice(1, 3), 16) || 30;
      const g = parseInt(hex.slice(3, 5), 16) || 31;
      const b = parseInt(hex.slice(5, 7), 16) || 34;
      const bgOp = w.bgOpacity ?? 0.85;
      const radius = w.boxRadius ?? 8;
      const pad = w.boxPadding ?? 6;
      const isTheme = mode === 'theme';
      const boxEnabled = w.boxEnabled !== false;

      let boxStyle = '';
      if (isTheme && !w.customBoxStyle) {
        boxStyle = ''; // Let theme variables take full effect
      } else if (boxEnabled) {
        boxStyle = `background:rgba(${r}, ${g}, ${b}, ${bgOp}); border-radius:${radius}px; padding:${pad}px 12px;`;
        if (w.boxWidth === 'full') boxStyle += ' width:100%;';
        if (w.boxBorder) boxStyle += ` border:${w.boxBorderWidth || 2}px solid ${w.boxBorderColor || 'rgba(255,255,255,0.2)'};`;
        if (w.boxGlow) boxStyle += ` box-shadow:0 0 12px ${w.boxGlowColor || '#a855f7'};`;
        else if (w.boxShadow) boxStyle += ' box-shadow:0 4px 12px rgba(0,0,0,0.3);';
      } else {
        boxStyle = 'background:transparent; padding:2px 0;';
      }

      const strokeCss = w.textStroke ? `-webkit-text-stroke:${w.textStrokeWidth || 1.5}px ${w.strokeColor || '#000000'}; paint-order:stroke fill;` : '';
      const shadowCss = w.textShadow ? `text-shadow:0 1px ${w.textShadowBlur ?? 3}px ${w.textShadowColor || '#000000'};` : '';
      const alignCss = w.align === 'center' ? 'center' : (w.align === 'right' ? 'flex-end' : 'flex-start');
      const dir = w.direction === 'top' ? 'column' : 'column-reverse';
      const justify = w.direction === 'top' ? 'flex-start' : 'flex-end';
      const spacing = w.msgSpacing ?? 6;

      // Container Background Box: transparent by default unless user enables it
      let containerStyle = 'background:transparent !important; border:none !important; padding:0;';
      if (w.containerBgEnabled) {
        const cHex = w.containerBgColor || '#0a0e1a';
        const cr = parseInt(cHex.slice(1, 3), 16) || 10;
        const cg = parseInt(cHex.slice(3, 5), 16) || 14;
        const cb = parseInt(cHex.slice(5, 7), 16) || 26;
        const cOp = (w.containerBgOpacity !== undefined) ? w.containerBgOpacity : 0.75;
        const cRadius = (w.containerRadius !== undefined) ? w.containerRadius : 8;
        containerStyle = `background:rgba(${cr}, ${cg}, ${cb}, ${cOp}) !important; border-radius:${cRadius}px; padding:8px;`;
        if (w.containerBorder) {
          containerStyle += ` border:${w.containerBorderWidth || 1}px solid ${w.containerBorderColor || 'rgba(255,255,255,0.2)'} !important;`;
        }
      }

      return `
        <div class="composer-widget-inner widget-type-chat theme-${theme}" style="${containerStyle}">
          <div id="widget-chat-feed-${w.id}" style="width:100%; height:100%; overflow-y:auto; overflow-x:hidden; display:flex; flex-direction:${dir}; justify-content:${justify}; gap:${spacing}px; padding:6px;">
          </div>
        </div>
      `;
    }

    if (w.type === 'popup_info') return renderPopupInfo(w);
    if (w.type === 'event_list') return renderEventList(w);
    if (w.type === 'mask') return renderMask(w);
    if (w.type === 'goal_bar') return glRender(w);
    if (w.type === 'input_display') return idRender(w);

    if (w.type === 'clock') {
      const now = new Date();
      const hasStyle = (w.clockMode || (w.clockStyle && w.clockStyle !== 'none' ? 'style' : 'theme')) === 'style';
      if (hasStyle && w.clockStyle && w.clockStyle !== 'none') {
        return renderClockStyleHtml(w, now);
      }

      // Theme Mode (Default / 32 Themes)
      const h = String(now.getHours()).padStart(2, '0');
      const m = String(now.getMinutes()).padStart(2, '0');
      const s = String(now.getSeconds()).padStart(2, '0');
      let timeStr = `${h}:${m}`;
      if (w.clockFormat === 'HH:MM:SS') {
        timeStr = `${h}:${m}:${s}`;
      } else if (w.clockFormat === '12') {
        let hrs = now.getHours();
        const ampm = hrs >= 12 ? 'PM' : 'AM';
        hrs = hrs % 12 || 12;
        timeStr = w.showSeconds === false ? `${hrs}:${m} ${ampm}` : `${hrs}:${m}:${s} ${ampm}`;
      }

      const theme = w.clockTheme || w.clock_theme || 'default';
      const fsz = w.fontSize || w.font_size || 28;
      const clr = w.timeColor || w.time_color || w.fontColor || '';
      const op = w.themeOpacity ?? w.theme_opacity ?? 1.0;
      const showDate = w.showDate ?? w.show_date ?? false;
      const dateStr = showDate ? formatClockDate(now, w.dateFormat || w.date_format || 'short', w.dateLang || w.date_lang || 'th') : '';
      const dateFsz = w.dateFontSize || w.date_font_size || 14;
      const dateClr = w.dateColor || w.date_color || '#cccccc';

      return `
        <div class="composer-widget-inner widget-type-clock clock-theme-${theme}" style="opacity:${op}; font-size:${fsz}px; flex-direction:column; gap:2px; justify-content:center; align-items:center;">
          <div class="clock-time" style="${clr ? 'color:' + clr + ';' : ''}">${timeStr}</div>
          ${showDate ? `<div class="clock-date" style="color:${dateClr}; font-size:${dateFsz}px;">${dateStr}</div>` : ''}
        </div>
      `;
    }

    if (w.type === 'text') {
      const isTicker = w.textMode === 'ticker';
      const fsz = w.fontSize || 18;
      const clr = w.fontColor || '#ffffff';
      const bgEnabled = w.bgEnabled !== false;
      const bg = bgEnabled ? textBgCss(w.bgColor || '#141923', w.textBgOpacity) : 'transparent';
      const text = w.text || 'ข้อความประกาศบนหน้าจอไลฟ์สตรีม ยินดีต้อนรับทุกคนครับ!';
      
      const strokeW = w.textStrokeWidth ?? (w.textStroke ? 2 : 0);
      const strokeCss = strokeW > 0 ? `-webkit-text-stroke:${strokeW}px ${w.strokeColor || '#000000'}; paint-order:stroke fill;` : '';
      
      const shadowB = w.textShadowBlur ?? (w.textShadow ? 3 : 0);
      const shadowCss = shadowB > 0 ? `text-shadow:0 1px ${shadowB}px ${w.textShadowColor || '#000000'};` : '';
      
      const fFam = w.fontFamily || 'Kanit';
      ensureWebFont(fFam);
      const anim = isTicker ? null : textAnimStyle(w);   // the marquee already moves: no letter animation on top of it
      const escTx = (v) => String(v).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
      const shown = !anim ? text : anim.perChar
        ? `<style>${anim.css}</style>` + textGraphemes(String(text)).map((g, i) => /^\s+$/.test(g) ? g : `<span class="bp3-tx-ch ${anim.name}" style="animation-delay:${(i * 0.05).toFixed(2)}s">${escTx(g)}</span>`).join('')
        : `<style>${anim.css}</style><span class="bp3-tx-anim ${anim.name}">${text}</span>`;
      const dur = w.marqueeSpeed || 15;
      const vAlign = w.vAlign || 'center';
      const justifyVal = vAlign === 'top' ? 'flex-start' : (vAlign === 'bottom' ? 'flex-end' : 'center');

      if (isTicker) {
        return `
          <div class="composer-widget-inner widget-type-text widget-text-ticker" style="font-family:'${fFam}',sans-serif;font-weight:${w.fontWeight || '600'}; font-size:${fsz}px; color:${clr}; background:${bg}; ${strokeCss} ${shadowCss}; --marquee-duration:${dur}s; --marquee-top:${vAlign==='top'?'0%':vAlign==='bottom'?'100%':'50%'}; --marquee-shift-y:${vAlign==='top'?'0%':vAlign==='bottom'?'-100%':'-50%'}; display:flex; flex-direction:column; justify-content:${justifyVal};">
            <span>${shown}</span>
          </div>
        `;
      }

      return `
        <div class="composer-widget-inner widget-type-text" style="font-family:'${fFam}',sans-serif;font-weight:${w.fontWeight || '600'}; font-size:${fsz}px; color:${clr}; background:${bg}; ${strokeCss} ${shadowCss}; display:flex; flex-direction:column; justify-content:${justifyVal}; text-align:center;">
          <span>${shown}</span>
        </div>
      `;
    }

    if (w.type === 'replie') {
      return `<div class="composer-widget-inner" style="background:transparent;border:none;"><div data-live-replie="true" id="liveReplie_${w.id}" style="display:none;"></div></div>`;
    }

    if (w.type === 'character') {
      const charImg = w.imageUrl || './assets/dock_offline_character.png';
      const charName = w.characterName || 'Replie';
      return `
        <div class="composer-widget-inner widget-type-character" id="compInnerChar_${w.id}" style="position:relative; display:flex; flex-direction:column; align-items:center; justify-content:center; width:100%; height:100%;">
          <div class="char-bubble-container" id="compCharBubble_${w.id}" style="display:none; position:absolute; bottom:calc(100% - 10px); left:50%; transform:translateX(-50%); background:rgba(15,23,42,0.95); border:1.5px solid #38bdf8; border-radius:12px; padding:6px 14px; font-size:12px; font-weight:600; color:#fff; white-space:nowrap; box-shadow:0 4px 20px rgba(0,0,0,0.5); z-index:30; pointer-events:none; transition:opacity 0.3s ease;">
            <span class="char-bubble-text" id="compCharBubbleText_${w.id}">สวัสดีครับทุกคน!</span>
          </div>
          <img class="widget-character-img" id="compCharImg_${w.id}" src="${charImg}" alt="Character" draggable="false" style="pointer-events:none; -webkit-user-drag:none; transition:transform 0.25s ease;" onerror="this.src='https://api.dicebear.com/7.x/bottts/svg?seed=Replie1'">
          <div class="widget-character-name" id="compCharName_${w.id}">${charName}</div>
        </div>
      `;
    }

    if (w.type === 'webcam') {
      return `
        <div class="composer-widget-inner widget-type-webcam" style="background:transparent !important; border:none !important;">
          <div class="webcam-frame" style="--wc-border-width:${w.borderWidth ?? w.webcam_border_width ?? 4}px;width:100%; height:100%; background:transparent !important;"></div>
        </div>
      `;
    }

    if (w.type === 'ask') {
      const liveAsk = window._liveAskState || {};
      const isAskActive = liveAsk && liveAsk.active === true && (liveAsk.phase === 'voting' || liveAsk.phase === 'ended');
      const q = liveAsk.question || w.askQuestion || '';
      const choices = liveAsk.choices || [];

      const choicesHtml = choices.map(c => `
        <div style="background:rgba(255,255,255,0.05); border-radius:6px; padding:6px 10px; position:relative; overflow:hidden;">
          <div style="position:absolute; inset:0; width:${c.pct}%; background:${c.color || '#38bdf8'}; opacity:0.25; border-radius:6px; transition:width 0.4s ease;"></div>
          <div style="position:relative; z-index:1; display:flex; justify-content:space-between; font-size:12px; font-weight:600; color:#ffffff;">
            <span>${c.label}: ${c.text}</span>
            <span style="color:${c.color || '#38bdf8'}; font-weight:700;">${c.pct}% (${c.votes || 0})</span>
          </div>
        </div>
      `).join('');

      return `
        <div class="composer-widget-inner widget-type-ask" id="compInnerAsk_${w.id}" style="background:transparent !important; border:none !important; width:100%; height:100%; overflow:hidden; display:flex; flex-direction:column; justify-content:center; pointer-events:none;">
          <!-- Standby: hidden. Only displays during active poll -->
          <div class="ask-panel" id="compAskPanel_${w.id}" style="${isAskActive ? 'display:block;' : 'display:none;'} background:rgba(15, 23, 42, 0.92); border:1.5px solid rgba(56, 189, 248, 0.35); border-radius:12px; padding:12px 16px; box-shadow:0 8px 30px rgba(0,0,0,0.5); pointer-events:auto;">
            <div style="font-weight:700; font-size:14px; color:#38bdf8; margin-bottom:8px; display:flex; justify-content:space-between; align-items:center;">
              <span id="compAskQ_${w.id}">📊 ${q}</span>
              <span id="compAskTimer_${w.id}" style="font-size:11px; color:#94a3b8; background:rgba(255,255,255,0.08); padding:2px 8px; border-radius:4px;">⏱</span>
            </div>
            <div id="compAskChoicesList_${w.id}" style="display:flex; flex-direction:column; gap:6px;">
              ${choicesHtml}
            </div>
          </div>
        </div>
      `;
    }

    if (w.type === 'giveaway') {
      return ''; // Legacy presentation mounts in the existing widget-inner.
    }

    if (w.type === 'playroom') {
      return `
        <div class="composer-widget-inner widget-type-playroom" id="compInnerPlayroom_${w.id}" style="background:transparent !important; border:none !important; width:100%; height:100%; overflow:hidden; position:relative; display:flex; align-items:center; justify-content:center;">
          <!-- Active Playroom Media Stage -->
          <div class="playroom-stage" id="compPlayroomStage_${w.id}" style="display:none; width:100%; height:100%; position:absolute; inset:0; z-index:10; flex-direction:column; align-items:center; justify-content:center;">
            <div class="playroom-clip-card" id="compPlayroomCard_${w.id}" style="background:rgba(15,23,42,0.95); border:2px solid #a855f7; border-radius:16px; padding:16px 22px; box-shadow:0 12px 40px rgba(0,0,0,0.8); text-align:center; max-width:92%; transition:transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);">
              <div style="font-size:36px; margin-bottom:4px;">🎮</div>
              <div class="playroom-clip-title" id="compPlayroomTitle_${w.id}" style="font-size:16px; font-weight:800; color:#c084fc; margin-bottom:4px;">เซียมซี: ดวงมหาเฮง</div>
              <div id="compPlayroomTag_${w.id}" style="font-size:11px; color:#cbd5e1; background:rgba(255,255,255,0.08); padding:3px 10px; border-radius:20px; display:inline-block;">คำสั่ง !fortune</div>
              <div style="margin-top:12px; height:4px; background:rgba(255,255,255,0.1); border-radius:2px; overflow:hidden;">
                <div id="compPlayroomBar_${w.id}" style="height:100%; width:100%; background:linear-gradient(90deg, #a855f7, #ec4899); transition:width linear;"></div>
              </div>
            </div>
          </div>
          <!-- Idle Waiting Banner (Hidden on Standby) -->
          <div class="playroom-idle-banner" id="compPlayroomIdle_${w.id}" style="display:none !important;"></div>
        </div>
      `;
    }

    if(w.type==='avatar' || w.type==='donate_goal')return '<div class="composer-widget-inner" style="width:100%;height:100%;position:relative;pointer-events:none"></div>';
    if (w.type === 'goal') {
      const current = w.goalCurrent ?? 0;
      const target = w.goalTarget ?? 1000;
      const pct = Math.min(100, Math.round((current / (target || 1)) * 100));
      const title = w.goalTitle || 'เป้าหมายผู้ติดตาม';
      const unit = w.goalUnit || 'คน';

      return `
        <div class="composer-widget-inner widget-type-goal">
          <div class="widget-goal-header">
            <span>${title}</span>
            <span style="color:#ec4899;">${current} / ${target} ${unit}</span>
          </div>
          <div class="widget-goal-bar-track">
            <div class="widget-goal-bar-fill" style="width:${pct}%;"></div>
          </div>
        </div>
      `;
    }

    if (w.type === 'viewer') {
      const iconSize = w.iconSize ?? w.viewer_icon_size ?? 20;
      const showIcon = (w.showIcon ?? w.viewer_show_icon) !== false;
      const mode = w.viewerMode || 'both';
      const count = window.BP3ViewerPreview?.count(w) ?? 0;
      const fFam = w.fontFamily || 'Kanit';
      const fsz = w.fontSize || 18;
      const clr = w.fontColor || '#ffffff';
      const strokeCss = w.textStroke ? `-webkit-text-stroke:${w.textStrokeWidth ?? 2}px ${w.strokeColor || '#000000'}; paint-order:stroke fill;` : '';
      const shadowCss = w.textShadow ? `text-shadow:0 1px ${w.textShadowBlur ?? 3}px ${w.textShadowColor || '#000000'};` : '';

      const wantTotal = (mode === 'total' || mode === 'both');
      const wantPerPlat = (mode === 'per_platform' || mode === 'both');

      let totalHtml = '';
      if (wantTotal) {
        totalHtml = `<span class="viewer-total">${showIcon ? peopleIconSpan(iconSize) : ''}<span class="viewer-ticker" style="font-family:'${fFam}',sans-serif;font-weight:${w.fontWeight || '600'}; font-size:${fsz}px; color:${clr}; ${strokeCss} ${shadowCss}"></span></span>`;
      }

      let chipsHtml = '';
      if (wantPerPlat) {
        const activePlats = ['youtube','twitch','tiktok','kick','soop','mylive'];
        chipsHtml = activePlats.map(plat => `
          <span class="viewer-chip" data-platform="${plat}" style="display:${(window.BP3ConnectedPlatforms || []).includes(plat)?'inline-flex':'none'};font-family:'${fFam}',sans-serif; font-size:${Math.round(fsz * 0.9)}px; color:${clr}; ${strokeCss} ${shadowCss}">
            ${showIcon ? getPlatformIconHtml(plat, iconSize) : ''}
            <span class="viewer-ticker" data-platform-ticker="${plat}" style="font-family:'${fFam}',sans-serif; font-size:${Math.round(fsz * 0.9)}px; color:${clr}; ${strokeCss} ${shadowCss}"></span>
          </span>
        `).join('');
      }

      return `
        <div class="composer-widget-inner widget-type-viewer viewer-theme-${w.viewerTheme || 'default'} viewer-align-${w.viewerAlign || 'left'} viewer-direction-${w.viewerDirection || 'horizontal'}" style="background:transparent !important; border:none !important;display:flex;width:100%;height:100%;">
          ${totalHtml}
          ${chipsHtml}
        </div>
      `;
    }

    if (w.type === 'randomizer') {
      return `
        <div class="composer-widget-inner widget-type-randomizer" id="compInnerRandomizer_${w.id}" style="background:transparent !important; border:none !important; width:100%; height:100%; overflow:hidden; display:flex; align-items:center; justify-content:center; pointer-events:none;">
          <!-- Standby: completely transparent. Only reveals card during active spin -->
          <div class="randomizer-card-box" id="compRandomizerCard_${w.id}" style="display:none; background:rgba(2, 6, 23, 0.95); border:2px solid #1e293b; border-radius:18px; padding:20px 32px; text-align:center; box-shadow:0 12px 40px rgba(0,0,0,0.8); pointer-events:auto; min-width:320px;">
            <div style="font-size:12px; color:#94a3b8; font-weight:700; text-transform:uppercase; letter-spacing:1px; margin-bottom:6px;">🎲 QUICK RANDOMIZER</div>
            <div id="compRandomizerResult_${w.id}" style="font-size:28px; font-weight:800; color:#38bdf8; text-shadow:0 0 16px rgba(56,189,248,0.5); margin-bottom:8px;"></div>
            <div id="compRandomizerHint_${w.id}" style="font-size:11.5px; color:#cbd5e1; background:rgba(255,255,255,0.06); padding:4px 12px; border-radius:20px; display:inline-block;">สุ่มสำเร็จ 🎉</div>
          </div>
        </div>
      `;
    }

    if (w.type === 'event_alert') {
      return `<div class="composer-widget-inner widget-type-event-alert" id="widget-event-alert-${w.id}" style="background:transparent !important; border:none !important; position:relative; overflow:hidden; width:100%; height:100%;"></div>`;
    }

    if (w.type === 'emote_party') {
      return `
        <div class="composer-widget-inner widget-type-emote-party" id="widget-emote-party-${w.id}" style="background:transparent !important; border:none !important; position:relative; overflow:hidden; width:100%; height:100%;"></div>
      `;
    }

    if (w.type === 'image') {
      if (w.imageUrl) {
        return `
          <div class="composer-widget-inner widget-type-image" style="background:transparent !important; border:none !important; width:100%; height:100%;">
            <img src="${w.imageUrl}" draggable="false" style="width:100%; height:100%; object-fit:${w.fitMode || 'cover'}; pointer-events:none; -webkit-user-drag:none; display:block;" onerror="this.style.display='none';">
          </div>
        `;
      }
      return `
        <div class="composer-widget-inner widget-type-image" style="background:transparent !important; border:none !important; width:100%; height:100%;"></div>
      `;
    }

    if (w.type === 'video') {
      if (w.videoUrl) {
        return `
          <div class="composer-widget-inner widget-type-video" style="background:transparent !important; border:none !important; width:100%; height:100%;">
            <video src="${w.videoUrl}" autoplay loop muted playsinline style="width:100%; height:100%; object-fit:${w.fitMode || 'cover'}; pointer-events:none; background:transparent; display:block;"></video>
          </div>
        `;
      }
      return `
        <div class="composer-widget-inner widget-type-video" style="background:transparent !important; border:none !important; width:100%; height:100%;"></div>
      `;
    }

    if (w.type === 'alert') {
      if (w.url) {
        return `
          <div class="composer-widget-inner widget-type-alert" style="background:transparent !important; border:none !important; width:100%; height:100%;">
            <iframe src="${w.url}" allow="autoplay; fullscreen" referrerpolicy="no-referrer" style="width:100%; height:100%; border:none; background:transparent; pointer-events:none;"></iframe>
          </div>
        `;
      }
      return `
        <div class="composer-widget-inner widget-type-alert" style="background:transparent !important; border:none !important; width:100%; height:100%;"></div>
      `;
    }

    if (w.type === 'now_playing') {
      const isTrans = w.npTransparent === true;
      const bgStyle = isTrans ? 'background:transparent !important;' : `background:rgba(${(w.npBgColor || '#1a1a2e').replace('#','').match(/.{2}/g).map(n=>parseInt(n,16)).join(',')},${w.npBgOpacity ?? 0.85});`;
      const artRadius = w.npArtRadius ?? 6;
      const artSize = w.npArtSize ?? 48;
      const radius = w.npRadius ?? 8;
      const accent = w.npAccentColor || '#1db954';
      const textClr = w.npTextColor || '#ffffff';
      const fontSize = w.npFontSize || 14;
      const artistFontSize = w.npArtistFontSize || 12;
      const timeFontSize = w.npTimeFontSize || 10;
      const styleName = w.npStyle || 'flat';
      const showArt = w.npShowArt !== false;
      const showProgress = w.npShowProgress !== false;

      const songTitle = '';
      const artistName = '';

      return `
        <div class="composer-widget-inner widget-type-now-playing" style="visibility:hidden;--np-accent:${accent}; position:relative; ${bgStyle} border-radius:${radius}px; padding:8px 12px; display:flex !important; flex-direction:row !important; align-items:center !important; gap:12px; width:100%; height:100%; box-sizing:border-box; overflow:hidden;">
          <div class="np-style-overlay np-style-${styleName}" style="position:absolute; inset:0; pointer-events:none; border-radius:${radius}px;"></div>
          ${showArt ? `
            <div class="np-art" style="width:${artSize}px; height:${artSize}px; min-width:${artSize}px; max-width:${artSize}px; border-radius:${artRadius}px; background:rgba(255,255,255,0.1); overflow:hidden; flex-shrink:0; display:flex; align-items:center; justify-content:center; font-size:22px; z-index:1;">
              ${w.thumbnailUrl ? `<img src="${w.thumbnailUrl}" style="width:100%; height:100%; object-fit:cover; display:block;">` : `🎵`}
            </div>
          ` : ''}
          <div class="np-info" style="flex:1; min-width:0; overflow:hidden; display:flex; flex-direction:column; justify-content:center; gap:2px; z-index:1;">
            <div class="np-title-wrap" style="overflow:hidden; white-space:nowrap; position:relative;">
              <span class="np-title-text" style="display:inline-block; font-weight:600; font-size:${fontSize}px; color:${textClr}; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:100%;">${songTitle}</span>
            </div>
            <div class="np-artist" style="font-size:${artistFontSize}px; color:rgba(255,255,255,0.7); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${artistName}</div>
            ${showProgress ? `
              <div class="np-progress-row" style="display:flex; align-items:center; gap:6px; margin-top:4px; width:100%;">
                <span style="font-size:${timeFontSize}px; color:rgba(255,255,255,0.5); min-width:28px;" data-np-position>0:00</span>
                <div style="flex:1; height:4px; background:rgba(255,255,255,0.18); border-radius:2px; overflow:hidden;">
                  <div style="width:0%; height:100%; background:${accent}; border-radius:2px;"></div>
                </div>
                <span style="font-size:${timeFontSize}px; color:rgba(255,255,255,0.5); min-width:28px; text-align:right;" data-np-duration>0:00</span>
              </div>
            ` : ''}
          </div>
        </div>
      `;
    }

    return `
      <div class="composer-widget-inner" style="align-items:center; justify-content:center; background:transparent; border:none;">
        <span>${w.title}</span>
      </div>
    `;
  }

  // Select Widget (Does NOT open or close drawer automatically)
  function selectWidget(widgetId) {
    state.selectedWidgetId = widgetId;
    document.querySelectorAll('.composer-widget').forEach(el => {
      el.classList.toggle('selected', el.dataset.id === widgetId);
    });
    renderLayersList();
    updateTransformInspector();

    // If Left Drawer is ALREADY open, smoothly update customizer to the newly selected widget
    const leftPanel = document.getElementById('composerSidebarLeft');
    if (widgetId && leftPanel && !leftPanel.classList.contains('collapsed')) {
      renderWidgetCustomizerPanel(widgetId);
    }
  }

  // Helper to get all active window contexts where Composer UI or cursor may be active
  function getActiveComposerWindows() {
    const list = [window];
    if (typeof window._popoutWindows === 'object' && window._popoutWindows) {
      const pop = window._popoutWindows['composer'];
      if (pop && !pop.closed && !list.includes(pop)) {
        list.push(pop);
      }
    }
    return list;
  }

  // Start Dragging Widget (Multi-window aware)
  function startDrag(e, widget) {
    if (widget.locked || widget.noDrag || isFullscreenWidget(widget)) {
      selectWidget(widget.id);
      return;
    }
    e.stopPropagation();
    if (e.cancelable) e.preventDefault();
    selectWidget(widget.id);

    state.isDragging = true;
    state.dragStartMouseX = e.clientX;
    state.dragStartMouseY = e.clientY;
    state.dragStartWidgetX = widget.x;
    state.dragStartWidgetY = widget.y;

    const targetWin = e.view || (e.target && e.target.ownerDocument && e.target.ownerDocument.defaultView) || window;
    const wins = getActiveComposerWindows();
    if (!wins.includes(targetWin)) wins.push(targetWin);

    state.activeDragWindows = wins;
    wins.forEach(w => {
      try {
        w.addEventListener('mousemove', onMouseMove);
        w.addEventListener('mouseup', onMouseUp);
      } catch (err) {}
    });
  }

  // Start Resizing Widget
  function startResize(e, widget, handle) {
    if (widget.locked || widget.noResize || isFullscreenWidget(widget)) return;
    e.stopPropagation();
    if (e.cancelable) e.preventDefault();
    selectWidget(widget.id);

    state.isResizing = true;
    state.activeResizeHandle = handle;
    state.resizeScaleMode = !!e.altKey && !NO_CONTENT_SCALE.has(widget.type);
    state.dragStartScale = contentScaleOf(widget);
    state.dragStartMouseX = e.clientX;
    state.dragStartMouseY = e.clientY;
    state.dragStartWidgetX = widget.x;
    state.dragStartWidgetY = widget.y;
    state.dragStartWidgetW = widget.width;
    state.dragStartWidgetH = widget.height;

    const targetWin = e.view || (e.target && e.target.ownerDocument && e.target.ownerDocument.defaultView) || window;
    const wins = getActiveComposerWindows();
    if (!wins.includes(targetWin)) wins.push(targetWin);

    state.activeDragWindows = wins;
    wins.forEach(w => {
      try {
        w.addEventListener('mousemove', onMouseMove);
        w.addEventListener('mouseup', onMouseUp);
      } catch (err) {}
    });
  }

  // ---- Whole-widget scaling (Alt + drag a handle): frame AND content grow/shrink together, aspect ratio kept ----
  const NO_CONTENT_SCALE = new Set(['chat']);
  function contentScaleOf(w) {
    const s = Number(w && w.contentScale);
    return (s > 0 && isFinite(s) && !NO_CONTENT_SCALE.has(w.type) && !isFullscreenWidget(w)) ? s : 1;
  }
  // the content is laid out at (frame / scale) and magnified by CSS, so it looks identical, just bigger or smaller
  function applyContentScale(el, w) {
    const inner = el && el.querySelector(':scope > .widget-inner');
    if (!inner) return;
    const s = contentScaleOf(w);
    if (s === 1) {inner.style.width = ''; inner.style.height = ''; inner.style.transform = ''; inner.style.transformOrigin = ''; return;}
    inner.style.width = (w.width / s) + 'px';
    inner.style.height = (w.height / s) + 'px';
    inner.style.transformOrigin = '0 0';
    inner.style.transform = 'scale(' + s + ')';
  }

  // ---- Smart snap: pull the dragged widget onto canvas edges / canvas centre / other widgets, with red guide lines ----
  const SNAP_PX = 8; // pull distance in screen pixels
  function snapTargets(widget) {
    const xs = [{v: 0, k: 'edge'}, {v: CANVAS_WIDTH / 2, k: 'center'}, {v: CANVAS_WIDTH, k: 'edge'}];
    const ys = [{v: 0, k: 'edge'}, {v: CANVAS_HEIGHT / 2, k: 'center'}, {v: CANVAS_HEIGHT, k: 'edge'}];
    const page = getActivePage();
    ((page && page.widgets) || []).forEach(o => {
      if (!o || o.id === widget.id || o.hidden || isFullscreenWidget(o)) return;
      xs.push({v: o.x, k: 'widget'}, {v: o.x + o.width / 2, k: 'widget'}, {v: o.x + o.width, k: 'widget'});
      ys.push({v: o.y, k: 'widget'}, {v: o.y + o.height / 2, k: 'widget'}, {v: o.y + o.height, k: 'widget'});
    });
    return {xs, ys};
  }
  function bestSnap(values, targets, thr) {
    let best = null;
    values.forEach(v => targets.forEach(tg => {
      const d = tg.v - v;
      if (Math.abs(d) <= thr && (!best || Math.abs(d) < Math.abs(best.d))) best = {d, tg};
    }));
    return best;
  }
  function guideLabel(axis, tg) {
    if (tg.k === 'center') return axis === 'x' ? 'กึ่งกลางจอ ซ้าย-ขวา' : 'กึ่งกลางจอ บน-ล่าง';
    if (tg.k === 'edge') return 'ขอบจอ';
    return 'ตรงกับวิดเจ็ตอื่น';
  }
  function clearSnapGuides() {
    const stage = document.getElementById('composerCanvasStage');
    if (stage) stage.querySelectorAll(':scope > .comp-snap-guide').forEach(n => n.remove());
  }
  function drawSnapGuides(xHits, yHits, zoom) {
    const stage = document.getElementById('composerCanvasStage');
    if (!stage) return;
    clearSnapGuides();
    const th = Math.max(1, 2 / zoom), fs = Math.round(12 / zoom), pad = Math.round(4 / zoom);
    const mk = (axis, hit) => {
      const line = document.createElement('div');
      line.className = 'comp-snap-guide';
      const base = 'position:absolute;z-index:100000;pointer-events:none;background:#ff2b3d;box-shadow:0 0 ' + Math.round(6 / zoom) + 'px rgba(255,43,61,.9);';
      if (axis === 'x') line.style.cssText = base + 'left:' + (hit.v - th / 2) + 'px;top:0;width:' + th + 'px;height:100%;';
      else line.style.cssText = base + 'top:' + (hit.v - th / 2) + 'px;left:0;height:' + th + 'px;width:100%;';
      const tag = document.createElement('span');
      tag.textContent = guideLabel(axis, hit);
      tag.style.cssText = 'position:absolute;white-space:nowrap;background:#ff2b3d;color:#fff;font:700 ' + fs + 'px/1.2 sans-serif;padding:' + pad + 'px ' + (pad * 2) + 'px;border-radius:' + pad + 'px;' + (axis === 'x' ? 'top:' + pad * 2 + 'px;left:' + pad * 2 + 'px;' : 'left:' + pad * 2 + 'px;top:' + pad * 2 + 'px;');
      line.appendChild(tag);
      stage.appendChild(line);
    };
    const seen = new Set();
    xHits.forEach(h => {const key = 'x' + Math.round(h.v); if (!seen.has(key)) {seen.add(key); mk('x', h);}});
    yHits.forEach(h => {const key = 'y' + Math.round(h.v); if (!seen.has(key)) {seen.add(key); mk('y', h);}});
  }
  // every target that the given coordinates currently sit on (so e.g. "centre" and "edge of another widget" can both light up)
  function hitsFor(values, targets) {
    const out = [];
    targets.forEach(tg => {if (values.some(v => Math.abs(v - tg.v) < 0.75)) out.push(tg);});
    return out;
  }

  // Mouse Move for Drag & Resize
  function onMouseMove(e) {
    const widget = getSelectedWidget();
    if (!widget) return;

    const zoom = (state.zoom > 2 ? state.zoom / 100 : (state.zoom || 0.45));
    const deltaX = (e.clientX - state.dragStartMouseX) / zoom;
    const deltaY = (e.clientY - state.dragStartMouseY) / zoom;

    if (state.isDragging) {
      let newX = Math.round(state.dragStartWidgetX + deltaX);
      let newY = Math.round(state.dragStartWidgetY + deltaY);

      let guideX = [], guideY = [];
      if (state.snapGuides) {
        const tg = snapTargets(widget), thr = SNAP_PX / zoom;
        const sx = bestSnap([newX, newX + widget.width / 2, newX + widget.width], tg.xs, thr);
        const sy = bestSnap([newY, newY + widget.height / 2, newY + widget.height], tg.ys, thr);
        if (sx) newX = Math.round(newX + sx.d);
        if (sy) newY = Math.round(newY + sy.d);
        newX = Math.max(0, Math.min(CANVAS_WIDTH - widget.width, newX));
        newY = Math.max(0, Math.min(CANVAS_HEIGHT - widget.height, newY));
        guideX = hitsFor([newX, newX + widget.width / 2, newX + widget.width], tg.xs);
        guideY = hitsFor([newY, newY + widget.height / 2, newY + widget.height], tg.ys);
      }

      // Clamp strictly within canvas boundary
      newX = Math.max(0, Math.min(CANVAS_WIDTH - widget.width, newX));
      newY = Math.max(0, Math.min(CANVAS_HEIGHT - widget.height, newY));
      if (state.snapGuides) drawSnapGuides(guideX, guideY, zoom); else clearSnapGuides();

      widget.x = newX;
      widget.y = newY;
    } else if (state.isResizing && state.resizeScaleMode) {
      const h = state.activeResizeHandle;
      const sw = state.dragStartWidgetW, sh = state.dragStartWidgetH, sx0 = state.dragStartWidgetX, sy0 = state.dragStartWidgetY, s0 = state.dragStartScale || 1;
      const dxEff = h.includes('e') ? deltaX : (h.includes('w') ? -deltaX : 0);
      const dyEff = h.includes('s') ? deltaY : (h.includes('n') ? -deltaY : 0);
      const kx = (sw + dxEff) / sw, ky = (sh + dyEff) / sh;
      let k = h.length === 2 ? (Math.abs(kx - 1) >= Math.abs(ky - 1) ? kx : ky) : (dxEff ? kx : ky);
      const availW = h.includes('w') ? sx0 + sw : CANVAS_WIDTH - sx0;
      const availH = h.includes('n') ? sy0 + sh : CANVAS_HEIGHT - sy0;
      const kMin = Math.max(50 / sw, 30 / sh, 0.1 / s0);
      const kMax = Math.max(kMin, Math.min(availW / sw, availH / sh, 10 / s0));
      k = Math.max(kMin, Math.min(kMax, k));
      const newW = Math.round(sw * k), newH = Math.round(sh * k);
      widget.width = newW;
      widget.height = newH;
      widget.x = h.includes('w') ? sx0 + sw - newW : sx0;
      widget.y = h.includes('n') ? sy0 + sh - newH : sy0;
      widget.contentScale = Math.round(s0 * (newW / sw) * 1000) / 1000;
      clearSnapGuides();
    } else if (state.isResizing) {
      const handle = state.activeResizeHandle;
      let newX = state.dragStartWidgetX;
      let newY = state.dragStartWidgetY;
      let newW = state.dragStartWidgetW;
      let newH = state.dragStartWidgetH;

      if (handle.includes('e')) {
        const maxW = CANVAS_WIDTH - newX;
        newW = Math.max(50, Math.min(maxW, state.dragStartWidgetW + deltaX));
      }
      if (handle.includes('s')) {
        const maxH = CANVAS_HEIGHT - newY;
        newH = Math.max(30, Math.min(maxH, state.dragStartWidgetH + deltaY));
      }
      if (handle.includes('w')) {
        const rightEdge = state.dragStartWidgetX + state.dragStartWidgetW;
        let potentialX = state.dragStartWidgetX + deltaX;
        potentialX = Math.max(0, potentialX);
        let potentialW = rightEdge - potentialX;
        if (potentialW < 50) {
          potentialW = 50;
          potentialX = rightEdge - 50;
        }
        newW = potentialW;
        newX = potentialX;
      }
      if (handle.includes('n')) {
        const bottomEdge = state.dragStartWidgetY + state.dragStartWidgetH;
        let potentialY = state.dragStartWidgetY + deltaY;
        potentialY = Math.max(0, potentialY);
        let potentialH = bottomEdge - potentialY;
        if (potentialH < 30) {
          potentialH = 30;
          potentialY = bottomEdge - 30;
        }
        newH = potentialH;
        newY = potentialY;
      }

      let rGuideX = [], rGuideY = [];
      if (state.snapGuides) {
        const tg = snapTargets(widget), thr = SNAP_PX / zoom;
        if (handle.includes('e')) {const s = bestSnap([newX + newW], tg.xs, thr); if (s) newW = Math.max(50, newW + s.d);}
        if (handle.includes('w')) {const s = bestSnap([newX], tg.xs, thr); if (s && newW - s.d >= 50) {newX += s.d; newW -= s.d;}}
        if (handle.includes('s')) {const s = bestSnap([newY + newH], tg.ys, thr); if (s) newH = Math.max(30, newH + s.d);}
        if (handle.includes('n')) {const s = bestSnap([newY], tg.ys, thr); if (s && newH - s.d >= 30) {newY += s.d; newH -= s.d;}}
        newX = Math.round(newX); newY = Math.round(newY); newW = Math.round(newW); newH = Math.round(newH);
        const edgesX = [], edgesY = [];
        if (handle.includes('e')) edgesX.push(newX + newW);
        if (handle.includes('w')) edgesX.push(newX);
        if (handle.includes('s')) edgesY.push(newY + newH);
        if (handle.includes('n')) edgesY.push(newY);
        rGuideX = hitsFor(edgesX, tg.xs); rGuideY = hitsFor(edgesY, tg.ys);
      }

      // Final boundary clamp: widget must NEVER overflow canvas boundaries in any direction
      newX = Math.max(0, Math.min(CANVAS_WIDTH - 50, newX));
      newY = Math.max(0, Math.min(CANVAS_HEIGHT - 30, newY));
      newW = Math.max(50, Math.min(CANVAS_WIDTH - newX, newW));
      newH = Math.max(30, Math.min(CANVAS_HEIGHT - newY, newH));

      widget.x = newX;
      widget.y = newY;
      widget.width = newW;
      widget.height = newH;
      if (state.snapGuides) drawSnapGuides(rGuideX, rGuideY, zoom); else clearSnapGuides();
    }

    const el = document.getElementById(`widget-${widget.id}`);
    if (el) {
      el.style.left = `${widget.x}px`;
      el.style.top = `${widget.y}px`;
      el.style.width = `${widget.width}px`;
      el.style.height = `${widget.height}px`;
      applyContentScale(el, widget);

      // Update badge position dynamically (flip beneath widget frame if at the very top of canvas)
      const isDanmakuFull = widget.isDanmaku || widget.chatMode === 'danmaku';
      const isAtTop = (!isDanmakuFull && widget.y < 26);
      el.classList.toggle('badge-at-bottom', isAtTop);
      const badge = el.querySelector('.composer-widget-badge');
      if (badge) {
        badge.classList.toggle('badge-bottom', isAtTop);
        badge.innerHTML = `<span>${getWidgetIcon(widget.type)}</span> <span>${widget.title}</span> <span style="opacity:0.75; font-size:10px;">${widget.width}×${widget.height}</span> <button type="button" class="btn-widget-gear" title="ตั้งค่าวิดเจ็ต" style="background:transparent; border:none; cursor:pointer; font-size:12px; margin-left:6px; padding:0 2px; color:#ffffff;">⚙️</button>`;
        const btnGear = badge.querySelector('.btn-widget-gear');
        if (btnGear) {
          btnGear.addEventListener('mousedown', (ev) => ev.stopPropagation());
          btnGear.addEventListener('click', (ev) => {
            ev.stopPropagation();
            openWidgetSettings(widget.id);
          });
        }
      }
    }

    updateTransformInspector();
  }

  // Mouse Up
  function onMouseUp() {
    if (state.isDragging || state.isResizing) {
      state.isDragging = false;
      state.isResizing = false;
      state.activeResizeHandle = null;
      state.resizeScaleMode = false;
      clearSnapGuides();
      state.suppressCanvasDeselectUntil = Date.now() + 200;

      const wins = state.activeDragWindows || getActiveComposerWindows();
      wins.forEach(w => {
        try {
          w.removeEventListener('mousemove', onMouseMove);
          w.removeEventListener('mouseup', onMouseUp);
        } catch (err) {}
      });
      state.activeDragWindows = null;
      saveState();
    }
  }

  // Move Layer by one step: dir = -1 (ขึ้นบน / bring forward), dir = +1 (ลงล่าง / send backward)
  function moveLayerByOne(id, dir) {
    const page = getActivePage();
    if (!page || !page.widgets || page.widgets.length <= 1) return;

    // Sort descending by z (index 0 is topmost with highest z)
    const sorted = [...page.widgets].sort((a, b) => (b.z || 0) - (a.z || 0));
    const idx = sorted.findIndex(w => w.id === id);
    if (idx < 0) return;

    const targetIdx = idx + dir;
    if (targetIdx < 0 || targetIdx >= sorted.length) {
      if (window.showToast) {
        window.showToast(dir < 0 ? 'เลเยอร์อยู่บนสุดแล้ว' : 'เลเยอร์อยู่ล่างสุดแล้ว');
      }
      return;
    }

    // Swap positions
    const temp = sorted[idx];
    sorted[idx] = sorted[targetIdx];
    sorted[targetIdx] = temp;

    // Reassign z values: index 0 gets highest z
    const total = sorted.length;
    sorted.forEach((w, i) => {
      w.z = total - i;
    });

    renderCanvasWidgets();
    renderLayersList();
    saveState();

    if (window.showToast) {
      window.showToast(dir < 0 ? 'สลับ Layer ขึ้นบน ⬆️ (Ctrl+[)' : 'สลับ Layer ลงล่าง ⬇️ (Ctrl+])');
    }
  }

  // Keyboard Shortcuts
  function handleKeyDown(e) {
    if (!state.selectedWidgetId) return;
    if (e.target?.closest?.('input,textarea,select,[contenteditable="true"],[role="combobox"]')) return;

    const widget = getSelectedWidget();
    if (!widget) return;

    const isCtrl = e.ctrlKey || e.metaKey;

    if (e.key === 'Delete' || e.key === 'Backspace') {
      e.preventDefault();
      deleteSelectedWidget();
    } else if (e.key === 'd' && isCtrl) {
      e.preventDefault();
      duplicateWidget(widget.id);
    } else if (isCtrl && (e.key === '[' || e.code === 'BracketLeft')) {
      e.preventDefault();
      moveLayerByOne(widget.id, -1); // สลับ layer ขึ้นบน
    } else if (isCtrl && (e.key === ']' || e.code === 'BracketRight')) {
      e.preventDefault();
      moveLayerByOne(widget.id, +1); // สลับ layer ลงล่าง
    } else if (e.key.startsWith('Arrow') && !widget.locked && !widget.noDrag && !widget.isDanmaku) {
      e.preventDefault();
      const step = e.shiftKey ? 10 : 1;
      if (e.key === 'ArrowLeft') widget.x -= step;
      if (e.key === 'ArrowRight') widget.x += step;
      if (e.key === 'ArrowUp') widget.y -= step;
      if (e.key === 'ArrowDown') widget.y += step;
      widget.x = Math.max(0, Math.min(CANVAS_WIDTH - widget.width, widget.x));
      widget.y = Math.max(0, Math.min(CANVAS_HEIGHT - widget.height, widget.y));
      renderCanvasWidgets();
      updateTransformInspector();
      saveState();
    }
  }

  // Show Duplicate Confirmation Modal (Zero GPU Lockup)
  function showComposerConfirmModal({ title, message, confirmText, cancelText, onConfirm }) {
    const modal = document.getElementById('composerConfirmModal');
    if (!modal) {
      if (confirm(message)) onConfirm();
      return;
    }
    const titleEl = document.getElementById('composerConfirmTitle');
    const msgEl = document.getElementById('composerConfirmMsg');
    const okBtn = document.getElementById('btnComposerConfirmOk');
    const cancelBtn = document.getElementById('btnComposerConfirmCancel');

    if (titleEl) titleEl.textContent = title || 'วิดเจ็ตนี้มีอยู่ในหน้าจอแล้ว';
    if (msgEl) msgEl.textContent = message || 'หน้าจอนี้มีวิดเจ็ตนี้อยู่แล้ว คุณต้องการเพิ่มซ้ำอีกอันหรือไม่?';
    if (okBtn) okBtn.textContent = confirmText || '➕ ยืนยันเพิ่มซ้ำ';
    if (cancelBtn) cancelBtn.textContent = cancelText || 'ยกเลิก';

    modal.style.display = 'flex';

    const cleanup = () => {
      modal.style.display = 'none';
      okBtn.removeEventListener('click', handleOk);
      cancelBtn.removeEventListener('click', handleCancel);
    };

    const handleOk = () => {
      cleanup();
      if (typeof onConfirm === 'function') onConfirm();
    };

    const handleCancel = () => {
      cleanup();
    };

    okBtn.addEventListener('click', handleOk, { once: true });
    cancelBtn.addEventListener('click', handleCancel, { once: true });
  }

  // Check if widget exists before adding, warn if duplicate
  function checkAndAddWidget(type, chatMode = null) {
    const page = getActivePage();
    if (!page) return;

    let exists = false;
    let widgetName = '';
    if (type === 'chat') {
      const mode = chatMode || 'default';
      const names = {
        default: 'กล่องแชทมาตรฐาน',
        danmaku: 'แชทลอยหน้าจอ ดันมากุ',
        balloon: 'บอลลูนแชท',
        character: 'แชทตัวละคร'
      };
      widgetName = names[mode] || 'กล่องแชท';
      exists = page.widgets.some(w => w.type === 'chat' && (w.chatMode || 'default') === mode);
    } else {
      const names = {
        clock: 'นาฬิกาสตรีม',
        text: 'แถบข้อความประกาศ',
        character: 'ตัวละครพูด Replie',
        webcam: 'กรอบกล้องเว็บแคม',
        goal: 'เป้าหมายผู้ติดตาม',
        viewer: 'ตัวนับยอดผู้ชมสด',
        image: 'กรอบรูปภาพ',
        video: 'วิดีโอลูป',
        alert: 'เบราว์เซอร์ URL',
        now_playing: 'เพลงที่กำลังเล่น',
        popup_info: 'Popup Info',
        event_list: 'Event List',
        mask: 'MASK',
        goal_bar: 'Goal',
        input_display: 'Input Display',
        emote_party: 'ปาร์ตี้อีโมทลอย',
        event_alert: 'แจ้งเตือนอีเวนต์'
      };
      widgetName = names[type] || 'วิดเจ็ตนี้';
      exists = page.widgets.some(w => w.type === type);
    }

    if (exists) {
      showComposerConfirmModal({
        title: 'วิดเจ็ตนี้มีอยู่ในหน้าจอแล้ว',
        message: `หน้าจอนี้มี "${widgetName}" อยู่แล้ว คุณต้องการเพิ่มซ้ำอีกอันหรือไม่?`,
        confirmText: '➕ ยืนยันเพิ่มซ้ำ',
        cancelText: 'ยกเลิก',
        onConfirm: () => {
          addWidget(type, chatMode);
        }
      });
    } else {
      addWidget(type, chatMode);
    }
  }

  // Add a new Widget to canvas
  // Alert pages: with more than one, a new alert widget first asks which page of alerts it shows.
  async function alertPagesNow() {
    const EAx = window.BP3EventAlert; if (!EAx || !EAx.pages) return [];
    // the latest list, but never wait long: a slow or stuck request must not swallow the click (it did in v3.151)
    try { await Promise.race([EAx.reloadConfig(), new Promise(r => setTimeout(r, 1500))]); } catch (_) {}
    try { return EAx.pages() || []; } catch (_) { return []; }
  }
  function pickAlertPage(list, onPick) {
    const old = document.getElementById('composerAlertPagePick'); if (old) old.remove();
    const ov = document.createElement('div'); ov.className = 'composer-confirm-overlay'; ov.id = 'composerAlertPagePick'; ov.style.display = 'flex';
    const box = document.createElement('div'); box.className = 'composer-confirm-box';
    const icon = document.createElement('div'); icon.className = 'composer-confirm-icon'; icon.textContent = '🔔';
    const title = document.createElement('div'); title.className = 'composer-confirm-title'; title.textContent = 'ใช้แจ้งเตือนหน้าไหน';
    const msg = document.createElement('div'); msg.className = 'composer-confirm-message'; msg.textContent = 'วิดเจ็ตนี้จะขึ้นแจ้งเตือนและเล่นเสียงตามหน้าที่เลือก เปลี่ยนภายหลังได้ที่การตั้งค่าวิดเจ็ต';
    const acts = document.createElement('div'); acts.className = 'composer-confirm-actions'; acts.style.flexWrap = 'wrap';
    const close = () => ov.remove();
    list.forEach(pg => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'btn-comp-demo-action'; b.textContent = pg.name; b.dataset.pickAlertPage = pg.id || 'main';
      b.addEventListener('click', () => { close(); onPick(pg.id || ''); });
      acts.append(b);
    });
    const cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'composer-btn-confirm-cancel'; cancel.textContent = 'ยกเลิก'; cancel.addEventListener('click', close);
    acts.append(cancel);
    box.append(icon, title, msg, acts); ov.append(box);
    ov.addEventListener('click', (e) => { if (e.target === ov) close(); });
    // same place as the Composer's own confirm box (inside the Composer window); on the page body it sat behind the window
    const host = document.getElementById('composerConfirmModal')?.parentElement || document.getElementById('win-composer') || document.body;
    host.append(ov);
  }

  function addWidget(type, chatMode = null, extra = null) {
    if(type==='character')type='replie';
    const page = getActivePage();
    if (!page) return;
    if (type === 'event_alert' && !extra) {
      alertPagesNow().then(list => {
        if (list.length > 1) pickAlertPage(list, id => addWidget(type, chatMode, { alertPage: id }));
        else addWidget(type, chatMode, { alertPage: '' });
      }).catch(() => addWidget(type, chatMode, { alertPage: '' }));
      return;
    }

    const presets = {
      chat: {
        title: 'กล่องแชทมาตรฐาน',
        width: 440,
        height: 600,
        chatMode: chatMode || 'default',
        chatTheme: 'default',
        fontSize: 15,
        fontColor: '#ffffff',
        bgColor: '#1e1f22',
        bgOpacity: 0.85,
        boxRadius: 8,
        containerBgEnabled: false,
        containerBgColor: '#0a0e1a',
        containerBgOpacity: 0.75,
        containerRadius: 8,
        animation: 'slide',
        exitAnimation: 'auto',
        autoHide: false,
        hideAfter: 8
      },
      clock: { title: 'นาฬิกาสตรีม', width: 280, height: 80, clockTheme: 'cyberpunk', clockFormat: '24', showSeconds: true, fontSize: 26, fontColor: '#38bdf8' },
      text: { title: 'แถบข้อความประกาศ', width: 800, height: 50, text: 'ข้อความสตรีมสดใหม่ ยินดีต้อนรับทุกคนครับ!', textMode: 'ticker', fontSize: 18, fontColor: '#ffffff' },
      character: { title: 'ตัวละครพูด Replie', width: 340, height: 420, characterName: 'Replie', imageUrl: './assets/dock_offline_character.png' },
      webcam: { title: 'กรอบกล้องเว็บแคม', width: 480, height: 270, ratio: '16:9', borderColor: '#5865f2', borderWidth: 4, borderRadius: 8, glow: true, showStreamerName: true, streamerName: 'Streamer LIVE' },
      avatar: {title:'PNG Avatar',width:320,height:400,avatar_preset:'man',avatar_mode:'tts'},
      donate_goal: {title:'เป้าหมายโดเนต',width:420,height:120,dg_goal_amount:1000,dg_goal_title:'เป้าหมายโดเนต',dg_theme:'neon'},
      goal: { title: 'เป้าหมายผู้ติดตาม', width: 420, height: 80, goalTitle: 'เป้าหมายผู้ติดตาม', goalCurrent: 0, goalTarget: 1000, goalUnit: 'คน' },
      viewer: { title: 'ตัวนับยอดผู้ชมสด', width: 240, height: 55, viewerTheme: 'pill', mockViewerCount: 0 },
      image: { title: 'กรอบรูปภาพแบนเนอร์', width: 340, height: 200, fitMode: 'contain' },
      video: { title: 'วิดีโอลูป', width: 480, height: 270, loop: true },
      alert: { title: 'เบราว์เซอร์ URL', width: 400, height: 300, alertUrl: 'https://overlay.example.com' },
      now_playing: { title: 'เพลงที่กำลังเล่น', width: 340, height: 75, songTitle: '', artist: '', npSource: 'auto', np_source: 'auto' },
      mask: { title: 'MASK', width: 1920, height: 1080, isFullScreen: true, maskStyle: 'techwhite', maskSide: 'right', maskGame: '16:9', maskCam: '1:1' },
      input_display: { title: 'Input Display', width: 640, height: 240, idLayout: 'fps', idStyle: 'dark' },
      goal_bar: { title: 'Goal', width: 640, height: 120, goalKind: 'donate', goalStyle: 'neon', goalShadow: true, goalShadowB: 4 },
      event_list: { title: 'Event List', width: 520, height: 320, elMode: 'recent', elCount: 5, elStyle: 'glass', elLayout: 'vertical', elShow: 'always', elTitleOn: true, elTitle: 'ขอบคุณผู้สนับสนุน' },
      popup_info: { title: 'Popup Info', width: 1100, height: 64, piMessages: PI_DEFAULT_MESSAGES(), piStyle: 'pop', piLabelMode: 'text', piClock: 'time', piDuration: 15, piAnimIn: 'slide-up', piAnimOut: 'slide-down', piAlign: 'left', piStartAll: true, piProgress: true },
      event_alert: { title: 'แจ้งเตือนอีเวนต์', width: CANVAS_WIDTH, height: CANVAS_HEIGHT, x: 0, y: 0 },
      emote_party: { title: 'ปาร์ตี้อีโมทลอย (Emote Party)', width: CANVAS_WIDTH, height: CANVAS_HEIGHT, isFullScreen: true, noDrag: true, noResize: true },
      ask: { title: 'โพลสำรวจความคิดเห็น (ASK)', width: CANVAS_WIDTH, height: CANVAS_HEIGHT, isFullScreen: true, noDrag: true, noResize: true, askQuestion: 'สตรีมวันนี้ เล่นเกมอะไรต่อดีครับ?', askChoices: ['Valorant', 'ROV / Garena'] },
      giveaway: { title: 'สุ่มแจกรางวัล (Giveaway)', width: CANVAS_WIDTH, height: CANVAS_HEIGHT, isFullScreen: true, noDrag: true, noResize: true, code: '#join' },
      replie: { title: 'Replie ข้อความ / ภาพ / Combo', width: CANVAS_WIDTH, height: CANVAS_HEIGHT, isFullScreen: true, noDrag: true, noResize: true, characterName: 'Replie', imageUrl: './assets/dock_offline_character.png' },
      randomizer: { title: 'สุ่มด่วน (Quick Randomizer)', width: CANVAS_WIDTH, height: CANVAS_HEIGHT, isFullScreen: true, noDrag: true, noResize: true },
      playroom: { title: 'Playroom Studio มินิเกม', width: 480, height: 320 }
    };

    const preset = { ...(presets[type] || { title: 'วิดเจ็ตใหม่', width: 300, height: 200 }), ...(extra || {}) };
    if (type === 'popup_info') { const kept = piRemembered(); if (kept) preset.piMessages = kept; }

    if (type === 'chat') {
      const mode = chatMode || 'default';
      preset.chatMode = mode;
      if (mode === 'danmaku') {
        preset.title = 'แชทลอยหน้าจอ ดันมากุ';
        preset.width = CANVAS_WIDTH;
        preset.height = CANVAS_HEIGHT;
        preset.isDanmaku = true;
        preset.noResize = true;
        preset.noDrag = true;
        preset.fontSize = 24;
        preset.fontColor = '#ffffff';
        preset.textStroke = false;
        preset.textStrokeWidth = 2;
        preset.strokeColor = '#000000';
        preset.textShadow = true;
        preset.textShadowBlur = 3;
        preset.textShadowColor = 'rgba(0,0,0,0.6)';
        preset.speed = 6;
        preset.slider_zone = 'middle';
      } else if (mode === 'balloon') {
        preset.title = 'บอลลูนแชท';
        preset.width = 460;
        preset.height = 480;
        preset.balloonBg = '#ffffff';
        preset.balloonTextColor = '#0f172a';
        preset.balloonRadius = 14;
        preset.balloonOpacity = 0.95;
        preset.fontSize = 15;
      } else if (mode === 'character') {
        preset.title = 'แชทตัวละคร';
        preset.width = 480;
        preset.height = 480;
        preset.characterName = 'Replie';
        preset.imageUrl = './assets/dock_offline_character.png';
        preset.charBubbleBg = 'rgba(255,255,255,0.96)';
        preset.charTextColor = '#0f172a';
        preset.charFontSize = 15;
      } else {
        preset.title = 'กล่องแชทมาตรฐาน';
      }
    }

    const isFull = isFullscreenWidget(preset) || (type === 'chat' && chatMode === 'danmaku');
    const newWidget = {
      id: `w-${type}-${Date.now()}`,
      type: type,
      title: preset.title,
      x: isFull ? 0 : Math.round(CANVAS_WIDTH / 2 - preset.width / 2),
      y: isFull ? 0 : Math.round(CANVAS_HEIGHT / 2 - preset.height / 2),
      width: isFull ? CANVAS_WIDTH : preset.width,
      height: isFull ? CANVAS_HEIGHT : preset.height,
      z: page.widgets.length + 1,
      opacity: 1,
      locked: false,
      hidden: false,
      noDrag: isFull,
      noResize: isFull,
      isFullScreen: isFull,
      text: preset.text || '',
      ...preset
    };
    if (isFull) {
      newWidget.x = 0;
      newWidget.y = 0;
      newWidget.width = CANVAS_WIDTH;
      newWidget.height = CANVAS_HEIGHT;
      newWidget.noDrag = true;
      newWidget.noResize = true;
      newWidget.isFullScreen = true;
    }

    // a mask is the frame everything else sits on: it goes to the bottom layer
    if (type === 'mask') { page.widgets.forEach(x => { x.z = (Number(x.z) || 1) + 1; }); newWidget.z = 1; }
    // a new goal starts counting now: its starting point is the running totals at this moment
    if (type === 'goal_bar') glFetch().then(() => { if (GL.counts && !newWidget.goalBase) { newWidget.goalBase = glSnap(); saveState(); } });
    page.widgets.push(newWidget);
    renderCanvasWidgets();
    selectWidget(newWidget.id);
    saveState();

    // Visual Flash & Temporary Indicator
    setTimeout(() => {
      const el = document.getElementById(`widget-${newWidget.id}`);
      if (el) {
        el.classList.add('composer-widget-flash-highlight');
        const ind = document.createElement('div');
        ind.className = 'composer-widget-new-indicator';
        ind.textContent = `✨ เพิ่ม${preset.title}แล้ว`;
        el.appendChild(ind);
        setTimeout(() => {
          el.classList.remove('composer-widget-flash-highlight');
          ind.remove();
        }, 2200);

        // Center within outer scroll if not danmaku
        const outer = document.getElementById('composerCanvasOuter');
        if (outer && !preset.isDanmaku) {
          const zoom = (state.zoom || 45) / 100;
          const targetX = newWidget.x * zoom;
          const targetY = newWidget.y * zoom;
          outer.scrollTo({
            left: Math.max(0, targetX - outer.clientWidth / 2 + (newWidget.width * zoom) / 2),
            top: Math.max(0, targetY - outer.clientHeight / 2 + (newWidget.height * zoom) / 2),
            behavior: 'smooth'
          });
        }
      }
    }, 50);

    if (window.showToast) {
      const elEmpty = type === 'event_list' && !(EL_DATA.loaded && EL_DATA.recent.some(r => !r.sample));
      window.showToast(elEmpty ? 'เพิ่ม Event List แล้ว จะขึ้นบนจอ OBS เมื่อมีอีเวนต์จริงเข้ามา' : `เพิ่ม${preset.title}บนหน้าจอแล้ว`);
    }
  }

  // Duplicate Widget
  function duplicateWidget(id) {
    const page = getActivePage();
    if (!page) return;
    const orig = page.widgets.find(w => w.id === id);
    if (!orig) return;

    const newWidget = JSON.parse(JSON.stringify(orig));
    newWidget.id = `w-${orig.type}-${Date.now()}`;
    newWidget.title = `${orig.title} คัดลอก`;
    if (!newWidget.isDanmaku && newWidget.chatMode !== 'danmaku') {
      newWidget.x += 30;
      newWidget.y += 30;
      newWidget.x = Math.max(0, Math.min(CANVAS_WIDTH - newWidget.width, newWidget.x));
      newWidget.y = Math.max(0, Math.min(CANVAS_HEIGHT - newWidget.height, newWidget.y));
    }
    newWidget.z = page.widgets.length + 1;

    page.widgets.push(newWidget);
    renderCanvasWidgets();
    selectWidget(newWidget.id);
    saveState();
  }

  // Delete a widget by id
  function deleteWidget(id) {
    const page = getActivePage();
    if (!page || !id) return;

    const idx = page.widgets.findIndex(w => w.id === id);
    // a locked widget stays: every way to delete (Delete key, layer bin, right-click menu) comes through here
    if (idx !== -1 && page.widgets[idx].locked) {
      if (window.showToast) window.showToast('วิดเจ็ตนี้ล็อคอยู่ ปลดล็อคก่อนจึงจะลบได้');
      return;
    }
    if (idx !== -1) {
      const removed = page.widgets.splice(idx, 1)[0];
      if (removed && removed.type === 'popup_info') piRemember(removed);
      const body = document.getElementById('composerCustomizerBody');
      const showingIt = body && body.dataset.widgetId === String(id);
      if (state.selectedWidgetId === id) state.selectedWidgetId = null;
      if (showingIt) closeWidgetSettingsPanel();   // its settings go with it (any widget type)
      renderCanvasWidgets();
      renderLayersList();
      updateTransformInspector();
      saveState();

      if (window.showToast) {
        window.showToast(`ลบ${removed.title}เรียบร้อยแล้ว`);
      }
    }
  }

  // left settings panel back to how it starts: closed and empty (a Popup Info still bar on OBS stops with it)
  function closeWidgetSettingsPanel() {
    const body = document.getElementById('composerCustomizerBody');
    if (body) { body.innerHTML = ''; delete body.dataset.widgetId; }
    const leftPanel = document.getElementById('composerSidebarLeft');
    const expandBtn = document.getElementById('btnExpandCustPanel');
    if (leftPanel) leftPanel.classList.add('collapsed');
    if (expandBtn) expandBtn.classList.remove('visible');
  }

  // Delete selected widget
  function deleteSelectedWidget() {
    deleteWidget(state.selectedWidgetId);
  }

  // Render Layers List
  function renderLayersList() {
    const list = document.getElementById('composerLayersList');
    if (!list) return;

    const page = getActivePage();
    if (!page) {
      list.innerHTML = '<div style="font-size:11.5px; color:var(--dc-text-muted); padding:10px;">ไม่มีวิดเจ็ต</div>';
      return;
    }

    const previousScroll=list.scrollTop;
    list.innerHTML = '';
    const sorted = [...page.widgets].filter(w => !['ask', 'replie', 'randomizer'].includes(w.type)).sort((a, b) => (b.z || 0) - (a.z || 0));
    const countEl = document.getElementById('composerLayerCount');
    if (countEl) countEl.textContent = `${sorted.length} เลเยอร์`;

    // SVG Icons
    const svgSettings = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>`;
    const svgEye = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path><circle cx="12" cy="12" r="3"></circle></svg>`;
    const svgEyeOff = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#f43f5e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"></path><line x1="1" y1="1" x2="23" y2="23"></line></svg>`;
    const svgLock = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path></svg>`;
    const svgUnlock = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0 1 9.9-1"></path></svg>`;
    const svgTrash = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>`;

    sorted.forEach((w,index) => {
      const item = document.createElement('div');
      item.className = `composer-layer-item ${w.id === state.selectedWidgetId ? 'active' : ''}`;
      item.dataset.id = w.id;
      item.draggable = true;

      item.innerHTML = `
        <div class="composer-layer-main"><div class="composer-layer-handle" title="คลิกค้างเพื่อลากสลับลำดับเลเยอร์">⠿</div>
        <span class="composer-layer-icon">${getWidgetIcon(w.type)}</span>
        <span class="composer-layer-name"></span>
        </div>
        <div class="composer-layer-actions">
          <div class="composer-layer-order-controls">
            <button type="button" class="composer-btn-layer-action" data-action="move-up" title="เลื่อน Layer ขึ้น" aria-label="เลื่อน Layer ขึ้น" ${index===0?'disabled':''}>▲</button>
            <button type="button" class="composer-btn-layer-action" data-action="move-down" title="เลื่อน Layer ลง" aria-label="เลื่อน Layer ลง" ${index===sorted.length-1?'disabled':''}>▼</button>
          </div>
          <button type="button" class="composer-btn-layer-action" data-action="toggle-hide" title="${w.hidden ? 'แสดง' : 'ซ่อน'}">
            ${w.hidden ? svgEyeOff : svgEye}
          </button>
          <button type="button" class="composer-btn-layer-action btn-layer-setting" data-action="setting" data-layer-id="${w.id}" title="ตั้งค่าวิดเจ็ต">
            ${svgSettings}
          </button>
          <button type="button" class="composer-btn-layer-action" data-action="toggle-lock" title="${w.locked ? 'ปลดล็อค' : 'ล็อค'}">
            ${w.locked ? svgLock : svgUnlock}
          </button>
          <button type="button" class="composer-btn-layer-action btn-layer-delete${w.locked ? ' is-locked' : ''}" data-action="delete" title="${w.locked ? 'ล็อคอยู่ ปลดล็อคก่อนจึงจะลบได้' : 'ลบวิดเจ็ต'}"${w.locked ? ' aria-disabled="true" style="opacity:.35;cursor:not-allowed"' : ''}>
            ${svgTrash}
          </button>
        </div>
      `;

      const title=item.querySelector('.composer-layer-name');title.textContent=w.title || w.type;title.title=w.title || w.type;
      // Drag & Drop Reordering
      item.addEventListener('dragstart', (e) => {
        e.dataTransfer.setData('text/plain', w.id);
        item.classList.add('dragging');
      });

      item.addEventListener('dragover', (e) => {
        e.preventDefault();
        const rect = item.getBoundingClientRect();
        const midY = rect.top + rect.height / 2;
        if (e.clientY < midY) {
          item.classList.add('drag-over-top');
          item.classList.remove('drag-over-bottom');
        } else {
          item.classList.add('drag-over-bottom');
          item.classList.remove('drag-over-top');
        }
      });

      item.addEventListener('dragleave', () => {
        item.classList.remove('drag-over-top', 'drag-over-bottom');
      });

      item.addEventListener('drop', (e) => {
        e.preventDefault();
        item.classList.remove('drag-over-top', 'drag-over-bottom');
        const srcId = e.dataTransfer.getData('text/plain');
        const targetId = w.id;
        if (!srcId || srcId === targetId) return;

        const ordered=[...page.widgets].sort((a,b)=>(b.z || 0)-(a.z || 0));
        const srcIdx=ordered.findIndex(x=>x.id===srcId);if(srcIdx<0)return;
        const [moved]=ordered.splice(srcIdx,1);
        const targetIdx=ordered.findIndex(x=>x.id===targetId);if(targetIdx<0)return;
        const rect=item.getBoundingClientRect(),insertAfter=e.clientY>=rect.top+rect.height/2;
        ordered.splice(targetIdx+(insertAfter?1:0),0,moved);
        ordered.forEach((widget,index)=>{widget.z=ordered.length-index;});
        page.widgets=ordered.reverse();

        renderCanvasWidgets();
        renderLayersList();
        saveState();
        if (window.showToast) window.showToast(`✨ สลับลำดับเลเยอร์ ${moved.title} เรียบร้อยแล้ว`);
      });

      item.addEventListener('dragend', () => {
        document.querySelectorAll('.composer-layer-item').forEach(el => {
          el.classList.remove('dragging', 'drag-over-top', 'drag-over-bottom');
        });
      });

      item.addEventListener('click', (e) => {
        const actionBtn = e.target.closest('.composer-btn-layer-action');
        if (actionBtn) {
          e.stopPropagation();
          if(actionBtn.disabled)return;
          const act = actionBtn.dataset.action;
          if(act==='move-up' || act==='move-down'){moveLayerByOne(w.id,act==='move-up'?-1:1);return;}
          if (act === 'toggle-hide') {
            w.hidden = !w.hidden;
            renderCanvasWidgets();
            renderLayersList();
            saveState();
          } else if (act === 'toggle-lock') {
            w.locked = !w.locked;
            renderCanvasWidgets();
            renderLayersList();
            saveState();
          } else if (act === 'setting') {
            selectWidget(w.id);
            openWidgetSettings(w.id);
          } else if (act === 'delete') {
            deleteWidget(w.id);
          }
        } else {
          selectWidget(w.id);
        }
      });

      list.appendChild(item);
    });
    list.scrollTop=previousScroll;
  }

  // Align Widget
  function alignWidget(direction) {
    const widget = getSelectedWidget();
    if (!widget || widget.locked || isFullscreenWidget(widget)) return;

    if (direction === 'left') widget.x = 0;
    if (direction === 'center') widget.x = Math.round(CANVAS_WIDTH / 2 - widget.width / 2);
    if (direction === 'right') widget.x = CANVAS_WIDTH - widget.width;
    if (direction === 'top') widget.y = 0;
    if (direction === 'middle') widget.y = Math.round(CANVAS_HEIGHT / 2 - widget.height / 2);
    if (direction === 'bottom') widget.y = CANVAS_HEIGHT - widget.height;

    widget.x = Math.max(0, Math.min(CANVAS_WIDTH - widget.width, widget.x));
    widget.y = Math.max(0, Math.min(CANVAS_HEIGHT - widget.height, widget.y));

    renderCanvasWidgets();
    updateTransformInspector();
    saveState();
  }

  // Update Transform Inspector
  function updateTransformInspector() {
    const widget = getSelectedWidget();
    const inpX = document.getElementById('compPropX');
    const inpY = document.getElementById('compPropY');
    const inpW = document.getElementById('compPropW');
    const inpH = document.getElementById('compPropH');
    const inpOp = document.getElementById('compPropOp');
    const inpSc = document.getElementById('compPropScale');

    if (!widget) {
      if (inpSc) {inpSc.value = '-'; inpSc.disabled = true;}
      if (inpX) { inpX.value = '-'; inpX.disabled = false; }
      if (inpY) { inpY.value = '-'; inpY.disabled = false; }
      if (inpW) { inpW.value = '-'; inpW.disabled = false; }
      if (inpH) { inpH.value = '-'; inpH.disabled = false; }
      if (inpOp) inpOp.value = '100%';
      return;
    }

    const isFull = isFullscreenWidget(widget);
    if (inpSc) {inpSc.value = Math.round(contentScaleOf(widget) * 100); inpSc.disabled = isFull || NO_CONTENT_SCALE.has(widget.type);}
    if (inpX) { inpX.value = isFull ? 0 : widget.x; inpX.disabled = isFull; }
    if (inpY) { inpY.value = isFull ? 0 : widget.y; inpY.disabled = isFull; }
    if (inpW) { inpW.value = isFull ? CANVAS_WIDTH : widget.width; inpW.disabled = isFull; }
    if (inpH) { inpH.value = isFull ? CANVAS_HEIGHT : widget.height; inpH.disabled = isFull; }
    if (inpOp) inpOp.value = isFull ? `${Math.round((widget.opacity ?? 1) * 100)}% - ล็อคเต็มจอ (1920×1080)` : `${Math.round((widget.opacity ?? 1) * 100)}%`;
  }

  // Open Left Widget Customizer Drawer
  function openWidgetSettings(widgetId) {
    if (!widgetId) return;
    state.selectedWidgetId = widgetId;
    state.customizerManuallyCollapsed = false;
    renderCanvasWidgets();
    renderLayersList();
    updateTransformInspector();
    renderWidgetCustomizerPanel(widgetId);

    const leftPanel = document.getElementById('composerSidebarLeft');
    const expandBtn = document.getElementById('btnExpandCustPanel');
    if (leftPanel) leftPanel.classList.remove('collapsed');
    if (expandBtn) expandBtn.classList.remove('visible');
  }

  const openWidgetCustomizer = openWidgetSettings;
  // alert pages added, renamed or removed in the alert settings window: an open alert widget panel redraws its page
  // dropdown at once (the Composer stays open)
  window.addEventListener('bp3:alert-pages', () => {
    const w = getSelectedWidget();
    if (w && w.type === 'event_alert' && document.getElementById('btnCompOpenAlertStudio')) renderWidgetCustomizerPanel(w.id);
  });

  // Setup Canvas Events with flicker-free deselect, Ctrl+Wheel Zoom, and Overlapping Context Menu
  function setupCanvasEvents() {
    const viewport = document.getElementById('composerViewport');
    const stage = document.getElementById('composerCanvasStage');
    if (!viewport || !stage) return;

    // Suppress deselect when clicking a widget
    viewport.addEventListener('click', (e) => {
      if (Date.now() < (state.suppressCanvasDeselectUntil || 0)) return;
      if (e.target.id === 'composerViewport' || e.target.id === 'composerCanvasStage' || e.target.id === 'composerCanvasOuter') {
        selectWidget(null);
      }
    });

    // Spacebar Canvas Panning & Double-Spacebar Reset (Photoshop / Figma style)
    let isSpacebarDown = false;
    let isPanningCanvas = false;
    let panStartX = 0;
    let panStartY = 0;
    let panStartScrollLeft = 0;
    let panStartScrollTop = 0;
    let lastSpacebarPressTime = 0;

    function bindSpacebarPanning(winTarget) {
      if (!winTarget || winTarget.__bpSpacebarPanningBound) return;
      winTarget.__bpSpacebarPanningBound = true;

      winTarget.addEventListener('keydown', (e) => {
        const activeTag = winTarget.document?.activeElement ? winTarget.document.activeElement.tagName.toLowerCase() : '';
        if (activeTag === 'input' || activeTag === 'textarea' || activeTag === 'select' || winTarget.document?.activeElement?.isContentEditable) return;

        if (e.code === 'Space' && !e.repeat) {
          const now = Date.now();
          if (now - lastSpacebarPressTime < 350) {
            e.preventDefault();
            autoFitCanvas();
            const vp = document.getElementById('composerViewport');
            if (vp) {
              vp.scrollLeft = (vp.scrollWidth - vp.clientWidth) / 2;
              vp.scrollTop = (vp.scrollHeight - vp.clientHeight) / 2;
            }
            if (window.showToast) window.showToast('🎯 พอดีจอ & จัดกึ่งกลางผ้าใบ (Double Spacebar)');
            lastSpacebarPressTime = 0;
            return;
          }
          lastSpacebarPressTime = now;
          isSpacebarDown = true;
          const vp = document.getElementById('composerViewport');
          if (vp) vp.style.cursor = 'grab';
        }
      });

      winTarget.addEventListener('keyup', (e) => {
        if (e.code === 'Space') {
          isSpacebarDown = false;
          isPanningCanvas = false;
          const vp = document.getElementById('composerViewport');
          if (vp) vp.style.cursor = '';
        }
      });

      winTarget.addEventListener('mousemove', (e) => {
        if (isPanningCanvas && isSpacebarDown) {
          const vp = document.getElementById('composerViewport');
          if (vp) {
            const dx = e.clientX - panStartX;
            const dy = e.clientY - panStartY;
            vp.scrollLeft = panStartScrollLeft - dx;
            vp.scrollTop = panStartScrollTop - dy;
            e.preventDefault();
          }
        }
      });

      winTarget.addEventListener('mouseup', () => {
        if (isPanningCanvas) {
          isPanningCanvas = false;
          const vp = document.getElementById('composerViewport');
          if (vp) vp.style.cursor = isSpacebarDown ? 'grab' : '';
        }
      });
    }

    bindSpacebarPanning(window);

    viewport.addEventListener('mousedown', (e) => {
      if (isSpacebarDown) {
        isPanningCanvas = true;
        panStartX = e.clientX;
        panStartY = e.clientY;
        panStartScrollLeft = viewport.scrollLeft;
        panStartScrollTop = viewport.scrollTop;
        viewport.style.cursor = 'grabbing';
        e.preventDefault();
        e.stopPropagation();
      }
    });

    // Ctrl + Mouse Wheel Canvas Zoom
    viewport.addEventListener('wheel', (e) => {
      if (e.ctrlKey) {
        e.preventDefault();
        const delta = e.deltaY < 0 ? 0.05 : -0.05;
        const currentZoom = state.zoom || 0.45;
        const newZoom = Math.min(1.5, Math.max(0.2, currentZoom + delta));
        setZoom(newZoom);
      }
    }, { passive: false });

    // Right-Click Context Menu on Canvas Stage
    const hideContextMenu = () => {
      const existing = document.getElementById('composerContextMenu');
      if (existing) existing.remove();
    };

    document.addEventListener('click', (e) => {
      if (!e.target.closest('#composerContextMenu')) {
        hideContextMenu();
      }
    });

    stage.addEventListener('contextmenu', (e) => {
      e.preventDefault();
      e.stopPropagation();
      hideContextMenu();

      const page = getActivePage();
      if (!page || !page.widgets || page.widgets.length === 0) return;

      const rect = stage.getBoundingClientRect();
      const scale = state.zoom > 2 ? state.zoom / 100 : (state.zoom || 0.45);
      const canvasX = (e.clientX - rect.left) / scale;
      const canvasY = (e.clientY - rect.top) / scale;

      // Find all widgets at this coordinate (Fullscreen widgets cover [0, 0, CANVAS_WIDTH, CANVAS_HEIGHT])
      const widgetsAtPoint = page.widgets.filter(w => {
        if (isFullscreenWidget(w)) {
          return canvasX >= 0 && canvasX <= CANVAS_WIDTH && canvasY >= 0 && canvasY <= CANVAS_HEIGHT;
        }
        return canvasX >= w.x && canvasX <= (w.x + w.width) &&
               canvasY >= w.y && canvasY <= (w.y + w.height);
      }).sort((a, b) => (b.z || 0) - (a.z || 0));

      if (widgetsAtPoint.length === 0) return;

      const menu = document.createElement('div');
      menu.id = 'composerContextMenu';
      menu.className = 'composer-context-menu';
      menu.style.left = `${e.clientX + 4}px`;
      menu.style.top = `${e.clientY + 4}px`;

      let menuHtml = `
        <div class="composer-ctx-header">
          <span>📦 วิดเจ็ตที่จุดนี้</span>
          <span style="color:#38bdf8; font-weight:700;">${widgetsAtPoint.length} เลเยอร์</span>
        </div>
        <div class="composer-ctx-list">
      `;

      widgetsAtPoint.forEach(targetW => {
        menuHtml += `
          <div class="composer-ctx-widget-row" data-widget-id="${targetW.id}">
            <div class="composer-ctx-widget-info">
              <span class="composer-ctx-widget-icon">${getWidgetIcon(targetW.type)}</span>
              <span class="composer-ctx-widget-title">${targetW.title}</span>
            </div>
            <span class="composer-ctx-arrow">▶</span>
            <div class="composer-ctx-flyout-menu">
              <div class="composer-ctx-action" data-action="setting">⚙️ ตั้งค่าวิดเจ็ต</div>
              <div class="composer-ctx-action" data-action="duplicate">📋 ทำซ้ำ</div>
              <div class="composer-ctx-action" data-action="toggle-hide">${targetW.hidden ? '👁️‍🗨️ แสดงวิดเจ็ต' : '👁️ ซ่อนวิดเจ็ต'}</div>
              <div class="composer-ctx-action" data-action="toggle-lock">${targetW.locked ? '🔓 ปลดล็อควิดเจ็ต' : '🔒 ล็อควิดเจ็ต'}</div>
              <div class="composer-ctx-divider"></div>
              <div class="composer-ctx-action danger${targetW.locked ? ' is-locked' : ''}" data-action="delete"${targetW.locked ? ' aria-disabled="true" title="ล็อคอยู่ ปลดล็อคก่อนจึงจะลบได้" style="opacity:.4;cursor:not-allowed"' : ''}>🗑️ ลบวิดเจ็ต</div>
            </div>
          </div>
        `;
      });

      menuHtml += `</div>`;
      menu.innerHTML = menuHtml;
      document.body.appendChild(menu);

      // Bind flyout actions
      menu.querySelectorAll('.composer-ctx-widget-row').forEach(row => {
        const wid = row.dataset.widgetId;
        const targetW = page.widgets.find(w => w.id === wid);
        if (!targetW) return;

        row.querySelectorAll('.composer-ctx-action').forEach(actBtn => {
          actBtn.addEventListener('click', (ev) => {
            ev.stopPropagation();
            hideContextMenu();
            const action = actBtn.dataset.action;
            if (action === 'setting') {
              selectWidget(targetW.id);
              openWidgetSettings(targetW.id);
            } else if (action === 'duplicate') {
              duplicateWidget(targetW.id);
            } else if (action === 'toggle-hide') {
              targetW.hidden = !targetW.hidden;
              renderCanvasWidgets();
              renderLayersList();
              saveState();
            } else if (action === 'toggle-lock') {
              targetW.locked = !targetW.locked;
              renderCanvasWidgets();
              renderLayersList();
              saveState();
            } else if (action === 'delete') {
              deleteWidget(targetW.id);
            }
          });
        });
      });
    });
  }

  // Render Left Customizer Panel with all settings for the selected widget
  function renderWidgetCustomizerPanel(id) {
    const studioRoot=window.document.getElementById('win-composer');
    if(!studioRoot)return;
    const document=new Proxy(studioRoot.ownerDocument,{get(target,key){
      if(key==='getElementById')return id=>studioRoot.querySelector('#'+CSS.escape(id));
      if(key==='querySelector')return selector=>studioRoot.querySelector(selector);
      if(key==='querySelectorAll')return selector=>studioRoot.querySelectorAll(selector);
      const value=Reflect.get(target,key,target);return typeof value==='function'?value.bind(target):value;
    }});

    let demoHtml = '';
    let specificHtml = '';
    const page = getActivePage();
    if (!page) return;
    const w = page.widgets.find(x => x.id === id);
    if (!w) { closeWidgetSettingsPanel(); return; }   // deleted, or on another page: no settings left behind

    const iconEl = document.getElementById('compCustIcon');
    const titleEl = document.getElementById('compCustTitle');
    const typeEl = document.getElementById('compCustType');
    const bodyEl = document.getElementById('composerCustomizerBody');
    if (!bodyEl) return;
    const settingsChanged=bodyEl.dataset.widgetId!==String(id);bodyEl.dataset.widgetId=String(id);

    let dispTitle = w.title;
    let dispType = 'การปรับแต่งวิดเจ็ต';
    if (w.type === 'chat') {
      const mode = w.chatMode || 'default';
      if (mode === 'danmaku') {
        dispTitle = 'แชทลอยหน้าจอ ดันมากุ';
        dispType = 'วิดเจ็ตแชทลอยหน้าจอแบบ Danmaku';
      } else if (mode === 'balloon') {
        dispTitle = 'บอลลูนแชท';
        dispType = 'วิดเจ็ตแชทสไตล์บอลลูนคำพูด';
      } else if (mode === 'character') {
        dispTitle = 'แชทตัวละคร';
        dispType = 'วิดเจ็ตแชทพร้อมตัวละครสนทนา';
      } else {
        dispTitle = 'กล่องแชทมาตรฐาน';
        dispType = 'วิดเจ็ตกล่องแชทสด';
      }
    } else {
      const typeNames = {
        clock: 'วิดเจ็ตนาฬิกาสตรีม',
        text: 'วิดเจ็ตแถบข้อความประกาศ',
        webcam: 'วิดเจ็ตกรอบเว็บแคม',
        goal: 'วิดเจ็ตเป้าหมายยอดผู้ติดตาม',
        viewer: 'วิดเจ็ตตัวนับยอดผู้ชมสด',
        character: 'วิดเจ็ตตัวละครพูด Replie',
        image: 'วิดเจ็ตกรอบรูปภาพแบนเนอร์',
        video: 'วิดเจ็ตวิดีโอลูป',
        alert: 'วิดเจ็ตเบราว์เซอร์ URL ภายนอก',
        now_playing: 'วิดเจ็ตเพลงที่กำลังเล่น',
        popup_info: 'วิดเจ็ต Popup Info',
        event_list: 'วิดเจ็ต Event List',
        mask: 'วิดเจ็ต MASK หน้ากากจอ',
        goal_bar: 'วิดเจ็ต Goal เป้าหมาย',
        input_display: 'วิดเจ็ต Input Display',
        emote_party: 'วิดเจ็ตปาร์ตี้อีโมทลอย',
        event_alert: 'วิดเจ็ตแจ้งเตือนอีเวนต์'
      };
      dispType = typeNames[w.type] || 'การปรับแต่งวิดเจ็ต';
    }

    if (iconEl) iconEl.textContent = getWidgetIcon(w.type);
    if (titleEl) titleEl.textContent = dispTitle;
    if (typeEl) typeEl.textContent = dispType;

    // Helper binder for inputs
    const bindField = (elId, key, type = 'text', suffix = '') => {
      const el = document.getElementById(elId);
      if (!el) return;
      const handler = () => {
        if (type === 'checkbox') {
          w[key] = el.checked;
        } else if (type === 'number') {
          w[key] = parseFloat(el.value);
          const lbl = document.getElementById(elId + 'Val');
          if (lbl) lbl.textContent = el.value + suffix;
        } else if (type === 'opacity') {
          w[key] = parseFloat(el.value) / 100;
          const lbl = document.getElementById(elId + 'Val');
          if (lbl) lbl.textContent = el.value + '%';
        } else {
          w[key] = el.value;
        }
        renderCanvasWidgets();
        renderLayersList();
        updateTransformInspector();
        saveState();
      };
      el.addEventListener('input', handler);
      el.addEventListener('change', handler);
    };

    // Build Demo Action Bar HTML with interactive custom input and live test
    if (w.type === 'chat') {
      const mode = w.chatMode || 'default';
      if (mode === 'danmaku') {
        demoHtml = `
          <div class="comp-demo-section" style="background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.25); border-radius:8px; padding:10px; margin-bottom:12px;">
            <div class="comp-demo-header" style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
              <span class="comp-demo-title" style="font-size:12.5px; font-weight:700; color:#38bdf8;">⚡ ทดสอบกระสุนดันมากุบนจอ</span>
              <span style="font-size:11px; color:#94a3b8;">วิ่งบนจอตามโซน</span>
            </div>
            <div style="display:flex; gap:6px; margin-bottom:8px;">
              <input type="text" class="cwc-input-text" id="compChatDemoInput" placeholder="พิมพ์ข้อความกระสุนที่นี่..." style="flex:1; padding:6px 10px; font-size:12px; background:#111215; border:1px solid rgba(255,255,255,0.12); border-radius:6px; color:#ffffff;">
              <button type="button" class="btn-comp-demo-action" id="btnCompChatDemoSend" style="padding:6px 14px; font-weight:700; background:#3b82f6; color:#ffffff;">ส่ง</button>
            </div>
            <div class="comp-demo-actions" style="display:flex; gap:6px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoDanmakuLoop" style="flex:1;">▶ เล่นกระสุนดันมากุสด</button>
              <button type="button" class="btn-comp-demo-action" id="btnDemoDanmakuSingle" style="flex:1;">⚡ ปล่อย 1 ข้อความ</button>
              <button type="button" class="btn-comp-demo-action" id="btnDemoChatClear" style="padding:6px 10px;" title="ล้างข้อความทั้งหมด">🧹</button>
            </div>
          </div>
        `;
      } else if (mode === 'balloon') {
        demoHtml = `
          <div class="comp-demo-section" style="background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.25); border-radius:8px; padding:10px; margin-bottom:12px;">
            <div class="comp-demo-header" style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
              <span class="comp-demo-title" style="font-size:12.5px; font-weight:700; color:#38bdf8;">💬 ทดสอบบอลลูนคำพูด</span>
              <span style="font-size:11px; color:#94a3b8;">บอลลูนเด้งสด</span>
            </div>
            <div style="display:flex; gap:6px; margin-bottom:8px;">
              <input type="text" class="cwc-input-text" id="compChatDemoInput" placeholder="พิมพ์ข้อความบอลลูน..." style="flex:1; padding:6px 10px; font-size:12px; background:#111215; border:1px solid rgba(255,255,255,0.12); border-radius:6px; color:#ffffff;">
              <button type="button" class="btn-comp-demo-action" id="btnCompChatDemoSend" style="padding:6px 14px; font-weight:700; background:#3b82f6; color:#ffffff;">ส่ง</button>
            </div>
            <div class="comp-demo-actions" style="display:flex; gap:6px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoBalloonSingle" style="flex:1;">💬 ส่งบอลลูน 1 ข้อความ</button>
              <button type="button" class="btn-comp-demo-action" id="btnDemoChatClear" style="padding:6px 10px;" title="ล้างข้อความทั้งหมด">🧹</button>
            </div>
          </div>
        `;
      } else if (mode === 'character') {
        demoHtml = `
          <div class="comp-demo-section" style="background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.25); border-radius:8px; padding:10px; margin-bottom:12px;">
            <div class="comp-demo-header" style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
              <span class="comp-demo-title" style="font-size:12.5px; font-weight:700; color:#38bdf8;">🎭 ทดสอบบทพูดตัวละคร</span>
              <span style="font-size:11px; color:#94a3b8;">ตัวละครขยับพร้อมคำพูด</span>
            </div>
            <div style="display:flex; gap:6px; margin-bottom:8px;">
              <input type="text" class="cwc-input-text" id="compChatDemoInput" placeholder="พิมพ์ให้ตัวละครพูด..." style="flex:1; padding:6px 10px; font-size:12px; background:#111215; border:1px solid rgba(255,255,255,0.12); border-radius:6px; color:#ffffff;">
              <button type="button" class="btn-comp-demo-action" id="btnCompChatDemoSend" style="padding:6px 14px; font-weight:700; background:#3b82f6; color:#ffffff;">ส่ง</button>
            </div>
            <div class="comp-demo-actions">
              <button type="button" class="btn-comp-demo-action" id="btnDemoCharTalk" style="width:100%;">▶ สุ่มบทพูดตัวละครสด</button>
            </div>
          </div>
        `;
      } else {
        demoHtml = `
          <div class="comp-demo-section" style="background:rgba(56,189,248,0.08); border:1px solid rgba(56,189,248,0.25); border-radius:8px; padding:10px; margin-bottom:12px;">
            <div class="comp-demo-header" style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
              <span class="comp-demo-title" style="font-size:12.5px; font-weight:700; color:#38bdf8;">🎮 ทดสอบจำลองส่งข้อความแชท</span>
              <span style="font-size:11px; color:#94a3b8;">พิมพ์ส่งข้อความขึ้นจอสด</span>
            </div>
            <div style="display:flex; gap:6px; margin-bottom:8px;">
              <input type="text" class="cwc-input-text" id="compChatDemoInput" placeholder="พิมพ์ข้อความทดสอบที่นี่..." style="flex:1; padding:6px 10px; font-size:12px; background:#111215; border:1px solid rgba(255,255,255,0.12); border-radius:6px; color:#ffffff;">
              <button type="button" class="btn-comp-demo-action" id="btnCompChatDemoSend" style="padding:6px 14px; font-weight:700; background:#3b82f6; color:#ffffff;">ส่ง</button>
            </div>
            <div class="comp-demo-actions" style="display:flex; gap:6px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoChatLoop" style="flex:1;">▶ เล่นแชทต่อเนื่อง</button>
              <button type="button" class="btn-comp-demo-action" id="btnDemoChatSingle" style="flex:1;">➕ สุ่ม 1 ข้อความ</button>
              <button type="button" class="btn-comp-demo-action" id="btnDemoChatClear" style="padding:6px 10px;" title="ล้างข้อความทั้งหมด">🧹</button>
            </div>
          </div>
        `;
      }
    } else if (w.type === 'clock') {
      demoHtml = `
        <div class="comp-demo-section">
          <div class="comp-demo-header">
            <span class="comp-demo-title">🕒 ทดสอบสลับรูปแบบเวลา</span>
            <span style="font-size:11px; color:#94a3b8;">นาฬิกาเดินสด</span>
          </div>
          <div class="comp-demo-actions">
            <button type="button" class="btn-comp-demo-action" id="btnDemoClockToggle">🕒 สลับ 12 / 24 ชม.</button>
            <button type="button" class="btn-comp-demo-action" id="btnDemoClockSecs">⏱️ สลับแสดงวินาที</button>
          </div>
        </div>
      `;
    } else if (w.type === 'text') {
      demoHtml = `
        <div class="comp-demo-section">
          <div class="comp-demo-header">
            <span class="comp-demo-title">🔤 ทดสอบตัววิ่ง Marquee</span>
            <span style="font-size:11px; color:#94a3b8;">ข้อความเลื่อนวิ่งสด</span>
          </div>
          <div class="comp-demo-actions">
            <button type="button" class="btn-comp-demo-action" id="btnDemoTextTicker">▶ สลับโหมดตัววิ่ง</button>
          </div>
        </div>
      `;
    } else if (w.type === 'webcam') {
      demoHtml = '';
    } else if (w.type === 'goal') {
      demoHtml = `
        <div class="comp-demo-section">
          <div class="comp-demo-header">
            <span class="comp-demo-title">🎯 ทดสอบยอดเป้าหมาย</span>
            <span style="font-size:11px; color:#94a3b8;">หลอดเพิ่มแบบอนิเมชัน</span>
          </div>
          <div class="comp-demo-actions">
            <button type="button" class="btn-comp-demo-action" id="btnDemoGoalPlus">🎉 จำลองผู้ติดตามใหม่ (+50)</button>
            <button type="button" class="btn-comp-demo-action" id="btnDemoGoalReset">🔄 รีเซ็ตยอด</button>
          </div>
        </div>
      `;
    } else if (w.type === 'viewer') {
      demoHtml = `
        <div class="comp-demo-section">
          <div class="comp-demo-header">
            <span class="comp-demo-title">👥 ทดสอบตัวนับยอดผู้ชมสด</span>
            <span style="font-size:11px; color:#94a3b8;">อนิเมชันตัวเลขหมุนนุ่มนวล</span>
          </div>
          <div class="comp-demo-actions" style="display:flex; gap:6px;">
            <button type="button" class="btn-comp-demo-action" id="btnDemoViewerRandom" style="flex:1;">🎲 สุ่มยอดคนดู</button>
            <button type="button" class="btn-comp-demo-action" id="btnDemoViewerAdd" style="flex:1;">📈 เพิ่ม +50 คน</button>
            <button type="button" class="btn-comp-demo-action" id="btnDemoViewerSub" style="flex:1;">📉 ลด -30 คน</button>
            <button type="button" class="btn-comp-demo-action" id="btnViewerUseLive">↩ กลับไปใช้ยอดจริง</button>
          </div>
        </div>
      `;
    } else if (w.type === 'ask') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">📊 การตั้งค่าโพลสำรวจ (ASK)</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row" style="flex-direction:column; align-items:flex-start;">
              <span class="comp-field-label" style="margin-bottom:4px;">หัวข้อคำถาม</span>
              <input type="text" class="cwc-input" id="compAskQuestion" value="${w.askQuestion || 'โหวตเลือกอะไรดีในสตรีมนี้?'}" style="width:100%;">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">รูปแบบ Layout</span>
              <select class="cwc-select" id="compAskLayout">
                <option value="vright" ${(w.askLayout || 'vright') === 'vright' ? 'selected' : ''}>แถวเดี่ยวแนวตั้ง (Right / Tower)</option>
                <option value="hband" ${(w.askLayout || 'vright') === 'hband' ? 'selected' : ''}>แถบแนวนอนยาว (Horizontal Band)</option>
                <option value="minimal" ${(w.askLayout || 'vright') === 'minimal' ? 'selected' : ''}>การ์ดมินิมอล (Card Minimal)</option>
              </select>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">การนับถอยหลัง</span>
              <select class="cwc-select" id="compAskCountdownStyle">
                <option value="text" ${(w.askCountdownStyle || 'text') === 'text' ? 'selected' : ''}>แสดงเวลาตัวเลข</option>
                <option value="bar" ${(w.askCountdownStyle || 'text') === 'bar' ? 'selected' : ''}>แถบหลอดเวลาวิ่ง</option>
              </select>
            </div>
            <div style="margin-top:10px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoAskVote" style="width:100%; padding:8px; font-weight:700;">📊 จำลองคะแนนโหวตสด</button>
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'giveaway') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🎁 การตั้งค่าสุ่มแจกรางวัล (Giveaway)</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row">
              <span class="comp-field-label">เวลานับถอยหลัง (วินาที)</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compGiveawayDuration" min="10" max="120" value="${w.giveawayDuration || 30}">
                <span class="cwc-slider-val" id="compGiveawayDurationVal">${w.giveawayDuration || 30}s</span>
              </div>
            </div>
            <div style="margin-top:10px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoGiveawayDraw" style="width:100%; padding:8px; font-weight:700;">🎁 ทดสอบเริ่มสุ่มแจกรางวัล</button>
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'playroom') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🎮 การตั้งค่า Playroom Interactive</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row" style="flex-direction:column; align-items:flex-start;">
              <span class="comp-field-label" style="margin-bottom:4px;">URL ของ Playroom</span>
              <input type="text" class="cwc-input" id="compPlayroomUrl" value="${w.playroomUrl || 'http://127.0.0.1:8080/playroom-widget'}" style="width:100%;">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">เปิดใช้งาน Chroma Key</span>
              <label class="cwc-switch">
                <input type="checkbox" id="compPlayroomCkEnabled" ${w.ckEnabled ? 'checked' : ''}>
                <span class="cwc-switch-slider"></span>
              </label>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีฉากเขียวที่ตัดออก (Chroma)</span>
              <div class="cwc-color-wrap">
                <input type="color" class="cwc-color-pick" id="compPlayroomCkColor" value="${w.ckColor || '#00ff00'}">
              </div>
            </div>
          </div>
        </div>
      `;

    } else if (w.type === 'emote_party') {
      demoHtml = `
        <div class="comp-demo-section">
          <div class="comp-demo-header">
            <span class="comp-demo-title">🎉 ทดสอบปาร์ตี้อีโมทสด</span>
            <span style="font-size:11px; color:#94a3b8;">พุ่งลอยบนจอสด</span>
          </div>
          <div class="comp-demo-actions">
            <button type="button" class="btn-comp-demo-action" id="btnDemoEmoteParty">🎉 ปล่อยอีโมททดสอบ</button>
          </div>
        </div>
      `;
    } else if (w.type === 'now_playing') {
      demoHtml = `
        <div class="comp-demo-section">
          <div class="comp-demo-header">
            <span class="comp-demo-title">🎵 ทดสอบเพลงที่กำลังเล่น</span>
            <span style="font-size:11px; color:#94a3b8;">เปลี่ยนเพลงสด</span>
          </div>
          <div class="comp-demo-actions">
            <button type="button" class="btn-comp-demo-action" id="btnDemoNowPlayingNext">🎵 จำลองเพลงถัดไป</button>
          </div>
        </div>
      `;
    }

    // ==========================================
    // 1. CHAT WIDGET CUSTOMIZER (INTEGRATED FULL CHAT WIDGET CUSTOMIZER ACCORDIONS)
    // ==========================================
    if (w.type === 'chat') {
      const mode = w.chatMode || 'default';

      // Helper function for full categorized accordion sections
      function renderFullChatAccordionSections(w) {
        const fonts = BP3_WEB_FONTS.slice();

        let fontOpts = fonts.map(f => `<option value="${f}" ${(w.fontFamily || 'Kanit') === f ? 'selected' : ''}>${f}</option>`).join('');

        return `
          <!-- SECTION 1: LAYOUT & STRUCTURE -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">📐 การจัดวาง & สไตล์โครงสร้าง</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">รูปแบบการจัดวาง:</span>
                <select class="cwc-select" id="cwcLayout">
                  <option value="compact" ${(w.layout || 'compact') === 'compact' ? 'selected' : ''}>ข้อความกระชับติดกัน</option>
                  <option value="bubble" ${w.layout === 'bubble' ? 'selected' : ''}>บอลลูนแยกกล่องชัดเจน</option>
                  <option value="stacked" ${w.layout==='stacked'?'selected':''}>ชื่ออยู่เหนือข้อความ</option>
                  <option value="inline_no_logo" ${w.layout==='inline_no_logo'?'selected':''}>บรรทัดเดียว ไม่แสดงโลโก้</option>
                  <option value="stacked_no_logo" ${w.layout==='stacked_no_logo'?'selected':''}>สองบรรทัด ไม่แสดงโลโก้</option>
                  <option value="message_only" ${w.layout==='message_only'?'selected':''}>แสดงเฉพาะข้อความ</option>
                  <option value="inline" ${w.layout === 'inline' ? 'selected' : ''}>ชื่อและข้อความบรรทัดเดียว</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ทิศทางข้อความ:</span>
                <select class="cwc-select" id="cwcDirection">
                  <option value="bottom-up" ${(w.direction || 'bottom-up') === 'bottom-up' ? 'selected' : ''}>ข้อความใหม่ดันจากล่างขึ้นบน</option>
                  <option value="top-down" ${w.direction === 'top-down' ? 'selected' : ''}>ข้อความใหม่ไหลจากบนลงล่าง</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">จัดตำแหน่งชิด:</span>
                <select class="cwc-select" id="cwcAlign">
                  <option value="left" ${(w.align || 'left') === 'left' ? 'selected' : ''}>ชิดซ้าย</option>
                  <option value="center" ${w.align === 'center' ? 'selected' : ''}>กึ่งกลาง</option>
                  <option value="right" ${w.align === 'right' ? 'selected' : ''}>ชิดขวา</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ระยะห่างระหว่างข้อความ:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcMsgSpacing" min="2" max="24" step="1" value="${w.msgSpacing ?? 6}">
                  <span class="cwc-slider-val" id="cwcMsgSpacingVal">${w.msgSpacing ?? 6}px</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">จำนวนข้อความสูงสุด:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcMaxMessages" min="5" max="50" step="1" value="${w.maxMessages || 15}">
                  <span class="cwc-slider-val" id="cwcMaxMessagesVal">${w.maxMessages || 15}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- SECTION 2: TYPOGRAPHY & FONT -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">✍️ ฟอนต์ & ขนาดตัวอักษร</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">ตระกูลฟอนต์:</span>
                <select class="cwc-select" id="cwcFontFamily">
                  ${fontOpts}
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ขนาดตัวอักษร:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcFontSize" min="11" max="36" step="1" value="${w.fontSize || 15}">
                  <span class="cwc-slider-val" id="cwcFontSizeVal">${w.fontSize || 15}px</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ความหนาตัวอักษร:</span>
                <select class="cwc-select" id="cwcFontWeight">
                  <option value="300" ${w.fontWeight === '300' ? 'selected' : ''}>300 บางเบา</option>
                  <option value="400" ${(w.fontWeight || '500') === '400' ? 'selected' : ''}>400 ปกติ</option>
                  <option value="500" ${(w.fontWeight || '500') === '500' ? 'selected' : ''}>500 ปานกลาง</option>
                  <option value="600" ${w.fontWeight === '600' ? 'selected' : ''}>600 หนาแน่น</option>
                  <option value="700" ${w.fontWeight === '700' ? 'selected' : ''}>700 หนาพิเศษ</option>
                  <option value="900" ${w.fontWeight === '900' ? 'selected' : ''}>900 หนาที่สุด</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีชื่อผู้ส่ง:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcUsernameColor" value="${w.usernameColor || '#38bdf8'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีข้อความแชท:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcMessageColor" value="${w.fontColor || '#ffffff'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">เส้นขอบตัวอักษร:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcTextStroke" ${w.textStroke ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row" id="cwcTextStrokeWidthRow" style="display:${w.textStroke ? 'flex' : 'none'};">
                <span class="cwc-label">ความหนาขอบตัวอักษร:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcTextStrokeWidth" min="1" max="5" step="0.5" value="${w.textStrokeWidth || 1.5}">
                  <span class="cwc-slider-val" id="cwcTextStrokeWidthVal">${w.textStrokeWidth || 1.5}px</span>
                </div>
              </div>
              <div class="cwc-row" id="cwcTextStrokeColorRow" style="display:${w.textStroke ? 'flex' : 'none'};">
                <span class="cwc-label">สีขอบตัวอักษร:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcTextStrokeColor" value="${w.strokeColor || '#000000'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">เงาตัวอักษร:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcTextShadow" ${w.textShadow !== false ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row" id="cwcTextShadowBlurRow" style="display:${w.textShadow !== false ? 'flex' : 'none'};">
                <span class="cwc-label">ระยะเบลอเงา:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcTextShadowBlur" min="0" max="12" step="1" value="${w.textShadowBlur ?? 3}">
                  <span class="cwc-slider-val" id="cwcTextShadowBlurVal">${w.textShadowBlur ?? 3}px</span>
                </div>
              </div>
              <div class="cwc-row" id="cwcTextShadowColorRow" style="display:${w.textShadow !== false ? 'flex' : 'none'};">
                <span class="cwc-label">สีเงาตัวอักษร:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcTextShadowColor" value="${w.textShadowColor || '#000000'}">
                </div>
              </div>
            </div>
          </div>

          <!-- SECTION 3: MESSAGE BOX & BUBBLE (กล่องข้อความแต่ละอัน) -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">💬 กล่องข้อความ & บับเบิล</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">เปิดใช้งานกล่องข้อความ:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcBoxEnabled" ${w.boxEnabled !== false ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ความกว้างกล่อง:</span>
                <select class="cwc-select" id="cwcBoxWidth">
                  <option value="fit" ${(w.boxWidth || 'fit') === 'fit' ? 'selected' : ''}>พอดีเนื้อหาข้อความ</option>
                  <option value="full" ${w.boxWidth === 'full' ? 'selected' : ''}>เต็มความกว้างแถว</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีพื้นหลังกล่องข้อความ:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcBgColor" value="${w.bgColor || '#1e1f22'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ความโปร่งใสกล่องข้อความ:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcBgOpacity" min="0" max="100" step="5" value="${Math.round((w.bgOpacity ?? 0.85) * 100)}">
                  <span class="cwc-slider-val" id="cwcBgOpacityVal">${Math.round((w.bgOpacity ?? 0.85) * 100)}%</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ความโค้งมนมุมกล่อง:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcBoxRadius" min="0" max="28" step="1" value="${w.boxRadius ?? 8}">
                  <span class="cwc-slider-val" id="cwcBoxRadiusVal">${w.boxRadius ?? 8}px</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ระยะขอบภายใน:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcBoxPadding" min="4" max="24" step="1" value="${w.boxPadding || 10}">
                  <span class="cwc-slider-val" id="cwcBoxPaddingVal">${w.boxPadding || 10}px</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">เส้นขอบกล่องข้อความ:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcBoxBorder" ${w.boxBorder ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row" id="cwcBoxBorderWidthRow" style="display:${w.boxBorder ? 'flex' : 'none'};">
                <span class="cwc-label">ความหนาเส้นขอบ:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcBoxBorderWidth" min="1" max="6" step="1" value="${w.boxBorderWidth || 1}">
                  <span class="cwc-slider-val" id="cwcBoxBorderWidthVal">${w.boxBorderWidth || 1}px</span>
                </div>
              </div>
              <div class="cwc-row" id="cwcBoxBorderColorRow" style="display:${w.boxBorder ? 'flex' : 'none'};">
                <span class="cwc-label">สีเส้นขอบ:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcBoxBorderColor" value="${w.boxBorderColor || '#38bdf8'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">เงากล่องข้อความ:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcBoxShadow" ${w.boxShadow !== false ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">เรืองแสงนีออนรอบกล่อง:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcBoxGlow" ${w.boxGlow ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row" id="cwcBoxGlowColorRow" style="display:${w.boxGlow ? 'flex' : 'none'};">
                <span class="cwc-label">สีเรืองแสง:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcBoxGlowColor" value="${w.boxGlowColor || '#38bdf8'}">
                </div>
              </div>
            </div>
          </div>

          <!-- SECTION: CHAT CONTAINER BOX (กล่องพื้นหลังรวมของแชท) -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">🖼 กล่องพื้นหลังแชท (Container Box)</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">เปิดใช้งานกล่องพื้นหลัง:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="compChatContainerBgEnabled" ${w.containerBgEnabled ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div id="compChatContainerSettingsWrap" style="display:${w.containerBgEnabled ? 'block' : 'none'};">
                <div class="cwc-row">
                  <span class="cwc-label">สีพื้นหลังกล่อง:</span>
                  <div class="cwc-color-wrap">
                    <input type="color" class="cwc-color-pick" id="compChatContainerBgColor" value="${w.containerBgColor || '#0a0e1a'}">
                  </div>
                </div>
                <div class="cwc-row">
                  <span class="cwc-label">ความโปร่งใสกล่อง:</span>
                  <div class="cwc-slider-wrap">
                    <input type="range" class="cwc-slider" id="compChatContainerBgOpacity" min="0" max="100" step="5" value="${Math.round(((w.containerBgOpacity !== undefined) ? w.containerBgOpacity : 0.75) * 100)}">
                    <span class="cwc-slider-val" id="compChatContainerBgOpacityVal">${Math.round(((w.containerBgOpacity !== undefined) ? w.containerBgOpacity : 0.75) * 100)}%</span>
                  </div>
                </div>
                <div class="cwc-row">
                  <span class="cwc-label">ความโค้งมนของกล่อง:</span>
                  <div class="cwc-slider-wrap">
                    <input type="range" class="cwc-slider" id="compChatContainerRadius" min="0" max="32" step="1" value="${(w.containerRadius !== undefined) ? w.containerRadius : 8}">
                    <span class="cwc-slider-val" id="compChatContainerRadiusVal">${(w.containerRadius !== undefined) ? w.containerRadius : 8}px</span>
                  </div>
                </div>
                <div class="cwc-row">
                  <span class="cwc-label">เส้นขอบกล่อง:</span>
                  <label class="cwc-switch">
                    <input type="checkbox" id="compChatContainerBorder" ${w.containerBorder ? 'checked' : ''}>
                    <span class="cwc-switch-slider"></span>
                  </label>
                </div>
                <div class="cwc-row" id="compChatContainerBorderWidthRow" style="display:${w.containerBorder ? 'flex' : 'none'};">
                  <span class="cwc-label">ความหนาขอบกล่อง:</span>
                  <div class="cwc-slider-wrap">
                    <input type="range" class="cwc-slider" id="compChatContainerBorderWidth" min="1" max="6" step="1" value="${w.containerBorderWidth || 1}">
                    <span class="cwc-slider-val" id="compChatContainerBorderWidthVal">${w.containerBorderWidth || 1}px</span>
                  </div>
                </div>
                <div class="cwc-row" id="compChatContainerBorderColorRow" style="display:${w.containerBorder ? 'flex' : 'none'};">
                  <span class="cwc-label">สีเส้นขอบกล่อง:</span>
                  <div class="cwc-color-wrap">
                    <input type="color" class="cwc-color-pick" id="compChatContainerBorderColor" value="${w.containerBorderColor || '#38bdf8'}">
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- SECTION 4: ANIMATIONS & AUTO-HIDE -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">✨ แอนิเมชัน & ซ่อนข้อความ</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">แอนิเมชันขาเข้า (Anim In):</span>
                <select class="cwc-select" id="compChatAnimIn">
                  <option value="slide" ${(w.animation || w.animIn || 'slide') === 'slide' ? 'selected' : ''}>เลื่อนเข้า (Slide)</option>
                  <option value="fade" ${(w.animation || w.animIn) === 'fade' ? 'selected' : ''}>ค่อยๆ ปรากฏ (Fade)</option>
                  <option value="pop" ${(w.animation || w.animIn) === 'pop' ? 'selected' : ''}>เด้งขยาย (Pop)</option>
                  <option value="bounce" ${(w.animation || w.animIn) === 'bounce' ? 'selected' : ''}>กระเด้ง (Bounce)</option>
                  <option value="none" ${(w.animation || w.animIn) === 'none' ? 'selected' : ''}>ไม่มีแอนิเมชัน (None)</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">แอนิเมชันขาออก (Anim Out):</span>
                <select class="cwc-select" id="compChatAnimOut">
                  <option value="auto" ${(w.exitAnimation || w.animOut || 'auto') === 'auto' ? 'selected' : ''}>ตามขาเข้า (Auto)</option>
                  <option value="fade" ${(w.exitAnimation || w.animOut) === 'fade' ? 'selected' : ''}>ค่อยๆ จางหาย (Fade)</option>
                  <option value="slide-left" ${(w.exitAnimation || w.animOut) === 'slide-left' ? 'selected' : ''}>เลื่อนออกซ้าย (Slide Left)</option>
                  <option value="slide-right" ${(w.exitAnimation || w.animOut) === 'slide-right' ? 'selected' : ''}>เลื่อนออกขวา (Slide Right)</option>
                  <option value="slide-up" ${(w.exitAnimation || w.animOut) === 'slide-up' ? 'selected' : ''}>เลื่อนขึ้นบน (Slide Up)</option>
                  <option value="slide-down" ${(w.exitAnimation || w.animOut) === 'slide-down' ? 'selected' : ''}>เลื่อนลงล่าง (Slide Down)</option>
                  <option value="none" ${(w.exitAnimation || w.animOut) === 'none' ? 'selected' : ''}>หายทันที (None)</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ซ่อนข้อความอัตโนมัติ:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="compChatAutoHide" ${w.autoHide ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row" id="compChatHideAfterRow" style="display:${w.autoHide ? 'flex' : 'none'};">
                <span class="cwc-label">ระยะเวลาก่อนซ่อนข้อความ:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="compChatHideAfter" min="2" max="60" step="1" value="${w.hideAfter || 8}">
                  <span class="cwc-slider-val" id="compChatHideAfterVal">${w.hideAfter || 8} วินาที</span>
                </div>
              </div>
            </div>
          </div>
        `;
      }

      if (mode === 'danmaku') {
        specificHtml = `
          <!-- DANMAKU CONTROLS -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">⚡ ตั้งค่ากระสุนดันมากุ</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">ความเร็วการวิ่ง:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcSliderDuration" min="3" max="15" step="0.5" value="${w.speed || 6}">
                  <span class="cwc-slider-val" id="cwcSliderDurationVal">${w.speed || 6}s</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ความสูงแต่ละเลน:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcSliderLaneHeight" min="25" max="70" step="1" value="${w.laneHeight || 40}">
                  <span class="cwc-slider-val" id="cwcSliderLaneHeightVal">${w.laneHeight || 40}px</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ตำแหน่งการแสดงผล:</span>
                <select class="cwc-select" id="cwcSliderZone">
                  <option value="full" ${['full','all'].includes(w.slider_zone || 'middle') ? 'selected' : ''}>เต็มหน้าจอ</option>
                  <option value="top50" ${['top','top50'].includes(w.slider_zone) ? 'selected' : ''}>ครึ่งบน</option>
                  <option value="middle" ${(w.slider_zone || 'middle') === 'middle' ? 'selected' : ''}>ตรงกลาง</option>
                  <option value="bottom50" ${['bottom','bottom50'].includes(w.slider_zone) ? 'selected' : ''}>ครึ่งล่าง</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ขนาดฟอนต์ดันมากุ:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcSliderFontSize" min="16" max="48" step="1" value="${w.fontSize || 24}">
                  <span class="cwc-slider-val" id="cwcSliderFontSizeVal">${w.fontSize || 24}px</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีตัวอักษรดันมากุ:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcSliderTextColor" value="${w.fontColor || '#ffffff'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">เส้นขอบตัวอักษรดันมากุ:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcSliderTextStroke" ${w.textStroke ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row" id="cwcSliderStrokeWidthRow" style="display:${w.textStroke ? 'flex' : 'none'};">
                <span class="cwc-label">ความหนาเส้นขอบ:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcSliderStrokeWidth" min="1" max="6" step="1" value="${w.textStrokeWidth || 2}">
                  <span class="cwc-slider-val" id="cwcSliderStrokeWidthVal">${w.textStrokeWidth ?? 2}px</span>
                </div>
              </div>
              <div class="cwc-row" id="cwcSliderStrokeColorRow" style="display:${w.textStroke ? 'flex' : 'none'};">
                <span class="cwc-label">สีเส้นขอบ:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcSliderStrokeColor" value="${w.strokeColor || '#000000'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">เงาตัวอักษรดันมากุ:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcSliderTextShadow" ${w.textShadow !== false ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">แสดงโลโก้ข้างข้อความ:</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="cwcSliderShowLogo" ${w.showLogo !== false ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
            </div>
          </div>
        `;
      } else if (mode === 'balloon') {
        specificHtml = `
          <!-- BALLOON CONTROLS -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">💬 ตั้งค่าบอลลูนคำพูด</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">ความโปร่งใสบอลลูน:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcBalloonOpacity" min="10" max="100" step="5" value="${Math.round((w.balloonOpacity ?? 0.95) * 100)}">
                  <span class="cwc-slider-val" id="cwcBalloonOpacityVal">${Math.round((w.balloonOpacity ?? 0.95) * 100)}%</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ขนาดฟอนต์บอลลูน:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcBalloonFontSize" min="14" max="36" step="1" value="${w.fontSize || 15}">
                  <span class="cwc-slider-val" id="cwcBalloonFontSizeVal">${w.fontSize || 15}px</span>
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีตัวอักษรบอลลูน:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcBalloonTextColor" value="${w.balloonTextColor || '#0f172a'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีพื้นหลังบอลลูน:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcBalloonBg" value="${w.balloonBg || '#ffffff'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ความโค้งมนมุมบอลลูน:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcBalloonRadius" min="6" max="32" step="1" value="${w.balloonRadius ?? 14}">
                  <span class="cwc-slider-val" id="cwcBalloonRadiusVal">${w.balloonRadius ?? 14}px</span>
                </div>
              </div>
            </div>
          </div>
        `;
      } else if (mode === 'character') {
        specificHtml = `
          <!-- CHARACTER TALK CONTROLS -->
          <div class="cwc-section">
            <div class="cwc-section-header">
              <span class="cwc-section-title">🎭 ตั้งค่าตัวละครพูด</span>
              <span class="cwc-section-toggle">▼</span>
            </div>
            <div class="cwc-section-body">
              <div class="cwc-row">
                <span class="cwc-label">ชื่อตัวละคร:</span>
                <input type="text" class="cwc-input-text" id="cwcCharName" value="${w.characterName || 'Replie'}" style="flex:1; padding:6px 10px; font-size:12px; background:#111215; border:1px solid rgba(255,255,255,0.12); border-radius:6px; color:#ffffff;">
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ตำแหน่งตัวละคร:</span>
                <select class="cwc-select" id="cwcCharAlign">
                  <option value="left" ${(w.charAlign || 'left') === 'left' ? 'selected' : ''}>ตัวละครอยู่ฝั่งซ้าย</option>
                  <option value="right" ${(w.charAlign || 'left') === 'right' ? 'selected' : ''}>ตัวละครอยู่ฝั่งขวา</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">รูปภาพตัวละคร:</span>
                <select class="cwc-select" id="cwcCharAvatar">
                  <option value="./assets/dock_offline_character.png" ${(w.imageUrl || '').includes('dock_offline_character') ? 'selected' : ''}>Replie คลาสสิก</option>
                  <option value="./assets/character_cheer.png" ${(w.imageUrl || '').includes('character_cheer') ? 'selected' : ''}>Replie เชียร์สดใส</option>
                  <option value="./assets/character_game.png" ${(w.imageUrl || '').includes('character_game') ? 'selected' : ''}>Replie เล่นเกม</option>
                </select>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีพื้นหลังกล่องพูด:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcCharBubbleBg" value="${w.charBubbleBg || '#ffffff'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">สีตัวอักษร:</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="cwcCharTextColor" value="${w.charTextColor || '#0f172a'}">
                </div>
              </div>
              <div class="cwc-row">
                <span class="cwc-label">ขนาดตัวอักษร:</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="cwcCharFontSize" min="12" max="28" step="1" value="${w.charFontSize || 15}">
                  <span class="cwc-slider-val" id="cwcCharFontSizeVal">${w.charFontSize || 15}px</span>
                </div>
              </div>
            </div>
          </div>
        `;
      } else {
        // Mode: Default (Standard & Theme modes)
        const currentSubTab = w.chatMode === 'theme' ? 'theme' : 'standard';
        specificHtml = `
          <div class="cwc-mode-segmented-bar">
            <button type="button" class="cwc-mode-tab-btn ${currentSubTab === 'standard' ? 'active' : ''}" id="tabSubStandard">⚙️ Default</button>
            <button type="button" class="cwc-mode-tab-btn ${currentSubTab === 'theme' ? 'active' : ''}" id="tabSubTheme">🎨 Theme</button>
          </div>
        `;

        if (currentSubTab === 'standard') {
          specificHtml += renderFullChatAccordionSections(w);
        } else {
          // 80 Themes Grid with Pagination
          const allThemes = window.CWC_ALL_THEMES || [];
          const pageNum = state.chatThemePage || 1;
          const pageSize = 8;
          const totalPages = Math.ceil(allThemes.length / pageSize) || 10;
          const startIdx = (pageNum - 1) * pageSize;
          const currentThemes = allThemes.slice(startIdx, startIdx + pageSize);

          let themeCardsHtml = '';
          currentThemes.forEach(t => {
            const themeId = t.id || t.key;
            const isSel = (w.chatTheme || 'default') === themeId;
            themeCardsHtml += `
              <div class="cwc-preset-card ${isSel ? 'active' : ''}" data-chat-theme="${themeId}" style="border:1.5px solid ${isSel ? '#38bdf8' : 'rgba(255,255,255,0.1)'}; border-radius:8px; padding:8px 10px; cursor:pointer; background:${isSel ? 'rgba(56,189,248,0.12)' : 'rgba(255,255,255,0.03)'}; transition:all 0.15s ease;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                  <span style="font-weight:700; font-size:12px; color:${isSel ? '#38bdf8' : '#ffffff'};">${t.name.replace(/\s*\([^)]*[ก-๙][^)]*\)/g,'')}</span>
                  <span style="font-size:10px; background:rgba(255,255,255,0.08); padding:1px 6px; border-radius:4px; color:#94a3b8;">${t.badge || ''}</span>
                </div>
                <div style="font-size:11px; color:#cbd5e1; line-height:1.3; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;"></div>
              </div>
            `;
          });

          specificHtml += `
            <div class="cwc-section">
              <div class="cwc-section-header">
                <span class="cwc-section-title">🎨 รูปแบบธีมสำเร็จรูป (100 ธีม)</span>
                <span class="cwc-section-toggle">▼</span>
              </div>
              <div class="cwc-section-body">
                <div class="cwc-presets-grid" id="cwcPresetsGrid" style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:10px;">
                  ${themeCardsHtml}
                </div>
                <div class="cwc-pagination" style="display:flex; justify-content:space-between; align-items:center; padding:8px 10px; background:rgba(0,0,0,0.3); border-radius:6px; margin-top:8px;">
                  <button type="button" class="cwc-page-btn" id="compBtnThemePrev" style="padding:5px 12px; font-size:12px; font-weight:600; background:#22252a; border:1px solid rgba(255,255,255,0.15); border-radius:4px; color:#ffffff; cursor:pointer;" ${pageNum <= 1 ? 'disabled style="opacity:0.4; cursor:not-allowed;"' : ''}>◀ ก่อนหน้า</button>
                  <span class="cwc-page-indicator" id="compThemePageIndicator" style="font-size:12px; font-weight:700; color:#38bdf8;">หน้า ${pageNum} / ${totalPages}</span>
                  <button type="button" class="cwc-page-btn" id="compBtnThemeNext" style="padding:5px 12px; font-size:12px; font-weight:600; background:#22252a; border:1px solid rgba(255,255,255,0.15); border-radius:4px; color:#ffffff; cursor:pointer;" ${pageNum >= totalPages ? 'disabled style="opacity:0.4; cursor:not-allowed;"' : ''}>ถัดไป ▶</button>
                </div>
              </div>
            </div>
          `;

          // Also include the full 4 accordion sections below theme grid so user can fine-tune!
          specificHtml += renderFullChatAccordionSections(w);
        }
      }
    }
    else if (w.type === 'clock') {
      const clockMode = w.clockMode || (w.clockStyle && w.clockStyle !== 'none' ? 'style' : 'theme');
      const curTheme = w.clockTheme || w.clock_theme || 'default';
      const curStyle = w.clockStyle || w.clock_style || 'dot1';
      const curFormat = w.clockFormat || w.clock_format || 'HH:MM';
      const themeOp = Math.round((w.themeOpacity ?? w.theme_opacity ?? 1.0) * 100);
      const styleOp = Math.round((w.styleOpacity ?? w.style_opacity ?? 1.0) * 100);

      const clockThemesList = [
        { id: 'default', name: 'Default (ขาวมาตรฐาน)' },
        { id: 'neon', name: 'Neon (นีออนฟ้า-น้ำเงิน)' },
        { id: 'cyberpunk', name: 'Cyberpunk (ชมพู-เขียว)' },
        { id: 'digital', name: 'Digital (เขียวเทอมินอล)' },
        { id: 'digital-red', name: 'Digital Red (แดงดิจิทัล)' },
        { id: 'digital-amber', name: 'Digital Amber (เหลืองดิจิทัล)' },
        { id: 'glass', name: 'Glass (กระจกฝ้า)' },
        { id: 'sakura', name: 'Sakura (ชมพูซากุระ)' },
        { id: 'gold', name: 'Gold (ทองหรูหรา)' },
        { id: 'retro', name: 'Retro (เรโทรคลาสสิก)' },
        { id: 'pipboy', name: 'Pip-Boy (เขียว Fallout)' },
        { id: 'minimal', name: 'Minimal (เรียบหรู)' },
        { id: 'outline', name: 'Outline (โปร่งใสขอบขาว)' },
        { id: 'shadow', name: 'Shadow (เงาดำเข้ม)' },
        { id: 'matrix', name: 'Matrix (เขียวเมทริกซ์)' },
        { id: 'vaporwave', name: 'Vaporwave (ชมพู-ฟ้า)' },
        { id: 'fire', name: 'Fire (ส้ม-แดงไฟ)' },
        { id: 'ice', name: 'Ice (ฟ้าเยือกแข็ง)' },
        { id: 'royal', name: 'Royal (ทอง-น้ำเงินเข้ม)' },
        { id: 'sunset', name: 'Sunset (ส้ม-ชมพู)' },
        { id: 'hologram', name: 'Hologram (ฟ้า-ชมพูโฮโลแกรม)' },
        { id: 'led', name: 'LED (แดง)' },
        { id: 'led-green', name: 'LED Green (เขียว)' },
        { id: 'led-blue', name: 'LED Blue (ฟ้า)' },
        { id: 'aqua', name: 'Aqua (ฟ้าน้ำทะเล)' },
        { id: 'coral', name: 'Coral (ส้มปะการัง)' },
        { id: 'mint', name: 'Mint (เขียวมิ้นต์)' },
        { id: 'lavender', name: 'Lavender (ม่วงลาเวนเดอร์)' },
        { id: 'bronze', name: 'Bronze (บรอนซ์)' },
        { id: 'platinum', name: 'Platinum (แพลตตินัม)' },
        { id: 'neon-purple', name: 'Neon Purple (ม่วงนีออน)' },
        { id: 'pixel-rpg', name: 'Pixel RPG (พิกเซลย้อนยุค)' }
      ];

      specificHtml = `
        <div class="cwc-mode-segmented-bar" style="margin-bottom:12px;">
          <button type="button" class="cwc-mode-tab-btn ${clockMode === 'theme' ? 'active' : ''}" id="tabClockTheme">🎨 Theme (32 ธีม)</button>
          <button type="button" class="cwc-mode-tab-btn ${clockMode === 'style' ? 'active' : ''}" id="tabClockStyle">⚙ Style (สไตล์พิเศษ)</button>
        </div>

        <!-- THEME SECTION -->
        <div id="compClockThemeSection" style="${clockMode === 'theme' ? 'display:block;' : 'display:none;'}">
          <div class="comp-card-section">
            <div class="comp-card-header"><span class="comp-card-title">🎨 รูปแบบธีมสำเร็จรูป (32 ธีม)</span></div>
            <div class="comp-card-body">
              <div class="comp-field-row">
                <span class="comp-field-label">เลือกธีม</span>
                <select class="cwc-select" id="compClockTheme">
                  ${clockThemesList.map(t => `<option value="${t.id}" ${curTheme === t.id ? 'selected' : ''}>${t.name}</option>`).join('')}
                </select>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">รูปแบบเวลา</span>
                <select class="cwc-select" id="compClockFormat">
                  <option value="HH:MM" ${curFormat === 'HH:MM' ? 'selected' : ''}>HH:MM (เช่น 19:30)</option>
                  <option value="HH:MM:SS" ${curFormat === 'HH:MM:SS' ? 'selected' : ''}>HH:MM:SS (เช่น 19:30:45)</option>
                </select>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">ขนาด Font เวลา</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="compClockFontSize" min="14" max="96" value="${w.fontSize || 28}">
                  <span class="cwc-slider-val" id="compClockFontSizeVal">${w.fontSize || 28}px</span>
                </div>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">สีตัวเลขอักษรเวลา</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="compClockTimeColor" value="${w.timeColor || '#ffffff'}">
                </div>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">ความโปร่งใส Opacity</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="compClockThemeOpacity" min="10" max="100" value="${themeOp}">
                  <span class="cwc-slider-val" id="compClockThemeOpacityVal">${themeOp}%</span>
                </div>
              </div>
            </div>
          </div>

          <!-- DATE SETTINGS -->
          <div class="comp-card-section" style="margin-top:10px;">
            <div class="comp-card-header"><span class="comp-card-title">📅 การตั้งค่าวันที่</span></div>
            <div class="comp-card-body">
              <div class="comp-field-row">
                <span class="comp-field-label">เปิดแสดงวันที่</span>
                <label class="cwc-switch">
                  <input type="checkbox" id="compClockShowDate" ${w.showDate ? 'checked' : ''}>
                  <span class="cwc-switch-slider"></span>
                </label>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">ภาษาแสดงวันที่</span>
                <select class="cwc-select" id="compClockDateLang">
                  <option value="th" ${(w.dateLang || 'th') === 'th' ? 'selected' : ''}>ภาษาไทย (3 ส.ค. 69)</option>
                  <option value="en" ${(w.dateLang || 'th') === 'en' ? 'selected' : ''}>English (3 Aug 2026)</option>
                </select>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">รูปแบบวันที่</span>
                <select class="cwc-select" id="compClockDateFormat">
                  <option value="short" ${(w.dateFormat || 'short') === 'short' ? 'selected' : ''}>แบบสั้น (3 ส.ค. 69 / 3 Aug 26)</option>
                  <option value="long" ${(w.dateFormat || 'short') === 'long' ? 'selected' : ''}>แบบยาว (วันจันทร์ 3 สิงหาคม 2569)</option>
                  <option value="iso" ${(w.dateFormat || 'short') === 'iso' ? 'selected' : ''}>ISO (2026-08-03)</option>
                  <option value="weekday" ${(w.dateFormat || 'short') === 'weekday' ? 'selected' : ''}>วัน + วันที่ (จ. 3 ส.ค. 69)</option>
                </select>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">ขนาด Font วันที่</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="compClockDateFontSize" min="10" max="48" value="${w.dateFontSize || 14}">
                  <span class="cwc-slider-val" id="compClockDateFontSizeVal">${w.dateFontSize || 14}px</span>
                </div>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">สีตัวอักษรวันที่</span>
                <div class="cwc-color-wrap">
                  <input type="color" class="cwc-color-pick" id="compClockDateColor" value="${w.dateColor || '#cccccc'}">
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- STYLE SECTION -->
        <div id="compClockStyleSection" style="${clockMode === 'style' ? 'display:block;' : 'display:none;'}">
          <div class="comp-card-section">
            <div class="comp-card-header"><span class="comp-card-title">⚙ สไตล์พิเศษจาก Version 2</span></div>
            <div class="comp-card-body">
              <div class="comp-field-row">
                <span class="comp-field-label">เลือก Style</span>
                <select class="cwc-select" id="compClockStyle">
                  <optgroup label="✨ ดีไซน์ใหม่">
                    <option value="nx-digital" ${curStyle === 'nx-digital' ? 'selected' : ''}>ตัวเลขดิจิทัล</option>
                    <option value="nx-analog" ${curStyle === 'nx-analog' ? 'selected' : ''}>นาฬิกาเข็ม</option>
                    <option value="nx-flip" ${curStyle === 'nx-flip' ? 'selected' : ''}>ป้ายพลิก</option>
                    <option value="nx-calendar" ${curStyle === 'nx-calendar' ? 'selected' : ''}>ปฏิทินฉีก</option>
                    <option value="nx-dayline" ${curStyle === 'nx-dayline' ? 'selected' : ''}>แถบเวลาทั้งวัน</option>
                    <option value="nx-binary" ${curStyle === 'nx-binary' ? 'selected' : ''}>ไบนารี</option>
                    <option value="nx-rings" ${curStyle === 'nx-rings' ? 'selected' : ''}>วงแหวน 3 ชั้น</option>
                    <option value="nx-sky" ${curStyle === 'nx-sky' ? 'selected' : ''}>ฟ้ากลางวันกลางคืน</option>
                    <option value="nx-terminal" ${curStyle === 'nx-terminal' ? 'selected' : ''}>เทอร์มินัล</option>
                    <option value="nx-note" ${curStyle === 'nx-note' ? 'selected' : ''}>กระดาษโน้ต</option>
                    <option value="nx-stack" ${curStyle === 'nx-stack' ? 'selected' : ''}>ตัวเลขซ้อน</option>
                  </optgroup>
                  <optgroup label="🎨 ดีไซน์ใหม่ ชุดที่ 2">
                    <option value="nx-neonsign" ${curStyle === 'nx-neonsign' ? 'selected' : ''}>ป้ายไฟนีออน</option>
                    <option value="nx-pill" ${curStyle === 'nx-pill' ? 'selected' : ''}>แคปซูล</option>
                    <option value="nx-polaroid" ${curStyle === 'nx-polaroid' ? 'selected' : ''}>รูปโพลารอยด์</option>
                    <option value="nx-lcdwatch" ${curStyle === 'nx-lcdwatch' ? 'selected' : ''}>นาฬิกาข้อมือดิจิทัล</option>
                    <option value="nx-wood" ${curStyle === 'nx-wood' ? 'selected' : ''}>ป้ายไม้</option>
                    <option value="nx-glasscard" ${curStyle === 'nx-glasscard' ? 'selected' : ''}>การ์ดใส</option>
                    <option value="nx-ticket" ${curStyle === 'nx-ticket' ? 'selected' : ''}>ตั๋วเข้างาน</option>
                    <option value="nx-line" ${curStyle === 'nx-line' ? 'selected' : ''}>เส้นบางมินิมอล</option>
                    <option value="nx-dial" ${curStyle === 'nx-dial' ? 'selected' : ''}>หน้าปัดสีส้ม</option>
                    <option value="nx-progress" ${curStyle === 'nx-progress' ? 'selected' : ''}>แถบความคืบหน้า</option>
                    <option value="nx-pixel" ${curStyle === 'nx-pixel' ? 'selected' : ''}>กล่องเกม 8 บิต</option>
                    <option value="nx-chalk" ${curStyle === 'nx-chalk' ? 'selected' : ''}>กระดานดำ</option>
                    <option value="nx-badge" ${curStyle === 'nx-badge' ? 'selected' : ''}>เหรียญตรา</option>
                    <option value="nx-tv" ${curStyle === 'nx-tv' ? 'selected' : ''}>ทีวีโบราณ</option>
                    <option value="nx-split" ${curStyle === 'nx-split' ? 'selected' : ''}>สองสีแบ่งครึ่ง</option>
                    <option value="nx-bubble" ${curStyle === 'nx-bubble' ? 'selected' : ''}>ฟองคำพูด</option>
                    <option value="nx-gold" ${curStyle === 'nx-gold' ? 'selected' : ''}>ดำทองหรูหรา</option>
                    <option value="nx-thai" ${curStyle === 'nx-thai' ? 'selected' : ''}>เลขไทย</option>
                    <option value="nx-ampm" ${curStyle === 'nx-ampm' ? 'selected' : ''}>12 ชั่วโมง AM/PM</option>
                    <option value="nx-scoreboard" ${curStyle === 'nx-scoreboard' ? 'selected' : ''}>ป้ายคะแนนสนาม</option>
                  </optgroup>
                  <optgroup label="⏱ Dot Clock (ตัวเลข + จุดนับวินาที)">
                    <option value="dot1" ${curStyle === 'dot1' ? 'selected' : ''}>Dot 1 — HH:MM + ◯</option>
                    <option value="dot2" ${curStyle === 'dot2' ? 'selected' : ''}>Dot 2 — YYYY.MM.DD HH:MM + ◯</option>
                    <option value="dot3" ${curStyle === 'dot3' ? 'selected' : ''}>Dot 3 — DD.MM.YYYY HH:MM + ◎</option>
                  </optgroup>
                  <optgroup label="⭕ Circle Clock (วงแหวนเรืองแสงหมุนตามวินาที)">
                    <option value="cc1" ${curStyle === 'cc1' ? 'selected' : ''}>Circle Normal — ดำ/แดง</option>
                    <option value="cc2" ${curStyle === 'cc2' ? 'selected' : ''}>Circle Normal — ฟ้า/เหลือง</option>
                    <option value="cc3" ${curStyle === 'cc3' ? 'selected' : ''}>Circle Normal — เขียว</option>
                    <option value="cc4" ${curStyle === 'cc4' ? 'selected' : ''}>Circle Normal — ส้ม/ชมพู</option>
                    <option value="cc5" ${curStyle === 'cc5' ? 'selected' : ''}>Circle Normal — ม่วง/ฟ้า</option>
                    <option value="ccdate1" ${curStyle === 'ccdate1' ? 'selected' : ''}>Circle + Date — ดำ/แดง</option>
                    <option value="ccdate2" ${curStyle === 'ccdate2' ? 'selected' : ''}>Circle + Date — ฟ้า/เหลือง</option>
                    <option value="ccdate3" ${curStyle === 'ccdate3' ? 'selected' : ''}>Circle + Date — เขียว</option>
                    <option value="ccdate4" ${curStyle === 'ccdate4' ? 'selected' : ''}>Circle + Date — ส้ม/ชมพู</option>
                    <option value="ccdate5" ${curStyle === 'ccdate5' ? 'selected' : ''}>Circle + Date — ม่วง/ฟ้า</option>
                    <option value="cclive1" ${curStyle === 'cclive1' ? 'selected' : ''}>Circle + LIVE — ดำ/แดง</option>
                    <option value="cclive2" ${curStyle === 'cclive2' ? 'selected' : ''}>Circle + LIVE — ฟ้า/เหลือง</option>
                    <option value="cclive3" ${curStyle === 'cclive3' ? 'selected' : ''}>Circle + LIVE — เขียว</option>
                    <option value="cclive4" ${curStyle === 'cclive4' ? 'selected' : ''}>Circle + LIVE — ส้ม/ชมพู</option>
                    <option value="cclive5" ${curStyle === 'cclive5' ? 'selected' : ''}>Circle + LIVE — ม่วง/ฟ้า</option>
                    <option value="ccsec1" ${curStyle === 'ccsec1' ? 'selected' : ''}>Circle + Seconds — ดำ/แดง</option>
                    <option value="ccsec2" ${curStyle === 'ccsec2' ? 'selected' : ''}>Circle + Seconds — ฟ้า/เหลือง</option>
                    <option value="ccsec3" ${curStyle === 'ccsec3' ? 'selected' : ''}>Circle + Seconds — เขียว</option>
                    <option value="ccsec4" ${curStyle === 'ccsec4' ? 'selected' : ''}>Circle + Seconds — ส้ม/ชมพู</option>
                    <option value="ccsec5" ${curStyle === 'ccsec5' ? 'selected' : ''}>Circle + Seconds — ม่วง/ฟ้า</option>
                  </optgroup>
                  <optgroup label="⚡ Clock with Live Text">
                    <option value="lt1" ${curStyle === 'lt1' ? 'selected' : ''}>Live Text 1 — LIVE + เวลา + วันที่</option>
                    <option value="lt2" ${curStyle === 'lt2' ? 'selected' : ''}>Live Text 2 — เวลา + วันที่</option>
                    <option value="lt3" ${curStyle === 'lt3' ? 'selected' : ''}>Live Text 3 — เวลา (ตรงกลาง)</option>
                    <option value="lt4" ${curStyle === 'lt4' ? 'selected' : ''}>Live Text 4 — เวลา + วินาที</option>
                    <option value="lt5" ${curStyle === 'lt5' ? 'selected' : ''}>Live Text 5 — เวลา + LIVE สายฟ้า</option>
                  </optgroup>
                  <optgroup label="🎮 FPS Clock (กรอบเรขาคณิตเกมมิ่ง)">
                    <option value="fps2" ${curStyle === 'fps2' ? 'selected' : ''}>FPS 2 — หกเหลี่ยม Hexagon</option>
                    <option value="fps3" ${curStyle === 'fps3' ? 'selected' : ''}>FPS 3 — สี่เหลี่ยมตัดมุม</option>
                    <option value="fps4" ${curStyle === 'fps4' ? 'selected' : ''}>FPS 4 — แปดเหลี่ยม Octagon</option>
                  </optgroup>
                </select>
              </div>
              <div class="comp-field-row">
                <span class="comp-field-label">ความโปร่งใส Opacity</span>
                <div class="cwc-slider-wrap">
                  <input type="range" class="cwc-slider" id="compClockStyleOpacity" min="10" max="100" value="${styleOp}">
                  <span class="cwc-slider-val" id="compClockStyleOpacityVal">${styleOp}%</span>
                </div>
              </div>
            </div>
          </div>
          ${dgSettingsHtml(w)}
        </div>
      `;
    } else if (w.type === 'text') {
      const isTicker = (w.textMode || 'ticker') === 'ticker';
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🔤 ข้อความและรูปแบบ</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row" style="flex-direction:column; align-items:flex-start;">
              <span class="comp-field-label" style="margin-bottom:4px;">ข้อความประกาศ</span>
              <textarea class="cwc-input" id="compTextInput" rows="2" style="width:100%; resize:vertical;">${w.text || ''}</textarea>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">โหมดแสดงผล</span>
              <select class="cwc-select" id="compTextMode">
                <option value="ticker" ${w.textMode === 'ticker' ? 'selected' : ''}>ตัววิ่ง Marquee สด</option>
                <option value="static" ${w.textMode !== 'ticker' ? 'selected' : ''}>ข้อความนิ่ง</option>
              </select>
            </div>
            <div class="comp-field-row" id="compTextSpeedRow" style="display:${w.textMode === 'ticker' ? 'flex' : 'none'};">
              <span class="cwc-label">ความเร็วตัววิ่ง (วินาทีต่อรอบ):</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compTextSpeed" min="5" max="60" value="${w.marqueeSpeed || 15}">
                <span class="cwc-slider-val" id="compTextSpeedVal">${w.marqueeSpeed || 15} วิ</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ขนาดฟอนต์</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compTextFontSize" min="12" max="64" value="${w.fontSize || 18}">
                <span class="cwc-slider-val" id="compTextFontSizeVal">${w.fontSize || 18}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ฟอนต์</span>
              <select class="cwc-select" id="compTextFontFamily">${BP3_WEB_FONTS.map(f => `<option value="${f}" ${(w.fontFamily || 'Kanit') === f ? 'selected' : ''}>${f}</option>`).join('')}</select>
            </div>
            <div class="comp-field-row" id="compTextAnimRow" style="display:${isTicker ? 'none' : 'flex'};">
              <span class="comp-field-label">อนิเมชันตัวหนังสือ</span>
              <select class="cwc-select" id="compTextAnim">${[['wave', 'คลื่น'], ['bounce', 'เด้ง'], ['shake', 'สั่น'], ['float', 'ค่อยๆ ลอยขึ้นลง'], ['pulse', 'ขยายเบาๆ'], ['wiggle', 'ส่าย'], ['none', 'นิ่ง']].map(([v, l]) => `<option value="${v}" ${(w.textAnim || 'none') === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
            </div>
            <div class="comp-field-row" id="compTextAnimEveryRow" style="display:${!isTicker && (w.textAnim || 'none') !== 'none' ? 'flex' : 'none'};">
              <span class="comp-field-label">จังหวะ</span>
              <select class="cwc-select" id="compTextAnimEvery">${[[0, 'ต่อเนื่อง'], [3, 'ทุก 3 วินาที'], [5, 'ทุก 5 วินาที'], [10, 'ทุก 10 วินาที'], [30, 'ทุก 30 วินาที']].map(([v, l]) => `<option value="${v}" ${Number(w.textAnimEvery || 0) === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ตำแหน่งแนวตั้ง</span>
              <div style="display:flex; gap:6px;">
                <button type="button" class="composer-btn-sub ${w.vAlign === 'top' ? 'active' : ''}" id="btnTextVAlignTop">⬆️ บน</button>
                <button type="button" class="composer-btn-sub ${(!w.vAlign || w.vAlign === 'center') ? 'active' : ''}" id="btnTextVAlignMid">↕️ กลาง</button>
                <button type="button" class="composer-btn-sub ${w.vAlign === 'bottom' ? 'active' : ''}" id="btnTextVAlignBot">⬇️ ล่าง</button>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีตัวอักษร</span>
              <input type="color" class="cwc-color-pick" id="compTextFontColor" value="${w.fontColor || '#ffffff'}">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีพื้นหลัง</span>
              <div style="display:flex; align-items:center; gap:8px;">
                <input type="color" class="cwc-color-pick" id="compTextBgColor" value="${w.bgColor || '#141923'}" ${w.bgEnabled === false ? 'disabled style="opacity:0.4;"' : ''}>
                <button type="button" class="composer-btn-sub ${w.bgEnabled === false ? 'active' : ''}" id="btnTextToggleBg">
                  ${w.bgEnabled === false ? '🚫 ไม่ใช้พื้นหลัง (ใส)' : '🎨 เปิดใช้พื้นหลัง'}
                </button>
              </div>
            </div>
            <div class="comp-field-row" id="compTextBgOpacityRow" style="display:${w.bgEnabled === false ? 'none' : 'flex'};">
              <span class="comp-field-label">ความทึบพื้นหลัง</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compTextBgOpacity" min="0" max="100" value="${Math.round(Math.max(0, Math.min(1, Number(w.textBgOpacity ?? 1))) * 100)}">
                <span class="cwc-slider-val" id="compTextBgOpacityVal">${Math.round(Math.max(0, Math.min(1, Number(w.textBgOpacity ?? 1))) * 100)}%</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ความหนาเส้นขอบ (Stroke)</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compTextStrokeWidth" min="0" max="10" value="${w.textStrokeWidth ?? 0}">
                <span class="cwc-slider-val" id="compTextStrokeWidthVal">${w.textStrokeWidth ?? 0}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีเส้นขอบ</span>
              <input type="color" class="cwc-color-pick" id="compTextStrokeColor" value="${w.strokeColor || '#000000'}">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ขนาดเงา (Shadow Blur)</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compTextShadowBlur" min="0" max="20" value="${w.textShadowBlur ?? 0}">
                <span class="cwc-slider-val" id="compTextShadowBlurVal">${w.textShadowBlur ?? 0}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีเงา</span>
              <input type="color" class="cwc-color-pick" id="compTextShadowColor" value="${w.textShadowColor || '#000000'}">
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'popup_info') {
      specificHtml = piSettingsHtml(w);
    } else if (w.type === 'event_list') {
      specificHtml = elSettingsHtml(w);
    } else if (w.type === 'mask') {
      specificHtml = mkSettingsHtml(w);
    } else if (w.type === 'goal_bar') {
      specificHtml = glSettingsHtml(w);
    } else if (w.type === 'input_display') {
      specificHtml = idSettingsHtml(w);
    } else if (w.type === 'now_playing') {
      specificHtml = `<div class="comp-card-section"><div class="comp-card-header"><span class="comp-card-title">🎵 แหล่งเพลงและรูปแบบ</span></div><div class="comp-card-body"><div class="comp-field-row"><label class="comp-field-label" for="compNpSource">จับเพลงจาก</label><select class="cwc-select" id="compNpSource"><option value="auto" ${(w.npSource || 'auto') === 'auto' ? 'selected' : ''}>ทุกแหล่งที่กำลังเล่น</option><option value="spotify" ${(w.npSource || 'auto') === 'spotify' ? 'selected' : ''}>Spotify เท่านั้น</option><option value="ytmusic" ${(w.npSource || 'auto') === 'ytmusic' ? 'selected' : ''}>YouTube Music เท่านั้น</option><option value="desktop_player" ${(w.npSource || 'auto') === 'desktop_player' ? 'selected' : ''}>เครื่องเล่นมีเดียในคอมพิวเตอร์</option></select></div><div class="comp-field-row"><label class="comp-field-label" for="compNpTheme">ธีม</label><select class="cwc-select" id="compNpTheme"><option value="custom" ${(w.npTheme || 'custom') === 'custom' ? 'selected' : ''}>กำหนดเอง</option><option value="spotify" ${(w.npTheme || 'custom') === 'spotify' ? 'selected' : ''}>Spotify (เขียวเข้ม)</option><option value="applemusic" ${(w.npTheme || 'custom') === 'applemusic' ? 'selected' : ''}>Apple Music (แดงชมพู)</option><option value="ytmusic" ${(w.npTheme || 'custom') === 'ytmusic' ? 'selected' : ''}>YouTube Music (ดำ/แดง)</option><option value="neon" ${(w.npTheme || 'custom') === 'neon' ? 'selected' : ''}>Neon (นีออนม่วง)</option><option value="glass" ${(w.npTheme || 'custom') === 'glass' ? 'selected' : ''}>Glass (กระจกโปร่ง)</option><option value="dark" ${(w.npTheme || 'custom') === 'dark' ? 'selected' : ''}>Dark (ดำล้วน)</option><option value="light" ${(w.npTheme || 'custom') === 'light' ? 'selected' : ''}>Light (ขาวสะอาด)</option><option value="retro" ${(w.npTheme || 'custom') === 'retro' ? 'selected' : ''}>Retro (ส้มย้อนยุค)</option><option value="ocean" ${(w.npTheme || 'custom') === 'ocean' ? 'selected' : ''}>Ocean (ฟ้าทะเล)</option><option value="sunset" ${(w.npTheme || 'custom') === 'sunset' ? 'selected' : ''}>Sunset (ส้มชมพวก)</option><option value="cyberpunk" ${(w.npTheme || 'custom') === 'cyberpunk' ? 'selected' : ''}>Cyberpunk (ฟ้า/ม่วงนีออน)</option><option value="aurora" ${(w.npTheme || 'custom') === 'aurora' ? 'selected' : ''}>Aurora (เขียวออโรร่า)</option><option value="lava" ${(w.npTheme || 'custom') === 'lava' ? 'selected' : ''}>Lava (แดงภูเขาไฟ)</option><option value="mint" ${(w.npTheme || 'custom') === 'mint' ? 'selected' : ''}>Mint (เขียวมิ้นต์)</option><option value="lavender" ${(w.npTheme || 'custom') === 'lavender' ? 'selected' : ''}>Lavender (ม่วงลาเวนเดอร์)</option><option value="crimson" ${(w.npTheme || 'custom') === 'crimson' ? 'selected' : ''}>Crimson (แดงเข้ม)</option><option value="gold" ${(w.npTheme || 'custom') === 'gold' ? 'selected' : ''}>Gold (ทอง)</option><option value="deepocean" ${(w.npTheme || 'custom') === 'deepocean' ? 'selected' : ''}>Deep Ocean (น้ำเงินลึก)</option><option value="forest" ${(w.npTheme || 'custom') === 'forest' ? 'selected' : ''}>Forest (เขียวป่า)</option><option value="bubblegum" ${(w.npTheme || 'custom') === 'bubblegum' ? 'selected' : ''}>Bubblegum (ชมพูหวาน)</option></select></div><div class="comp-field-row"><label class="comp-field-label" for="compNpStyle">ลวดลาย</label><select class="cwc-select" id="compNpStyle"><option value="flat" ${(w.npStyle || 'flat') === 'flat' ? 'selected' : ''}>Flat (เรียบ)</option><option value="metal" ${(w.npStyle || 'flat') === 'metal' ? 'selected' : ''}>Metal (เหล็กด้าน)</option><option value="neon" ${(w.npStyle || 'flat') === 'neon' ? 'selected' : ''}>Neon Glow (เรืองแสง)</option><option value="crt" ${(w.npStyle || 'flat') === 'crt' ? 'selected' : ''}>CRT (สแกนไลน์)</option><option value="pixel" ${(w.npStyle || 'flat') === 'pixel' ? 'selected' : ''}>Pixel (พิกเซลเกม)</option><option value="glass" ${(w.npStyle || 'flat') === 'glass' ? 'selected' : ''}>Glass (กระจกเบลอ)</option><option value="vinyl" ${(w.npStyle || 'flat') === 'vinyl' ? 'selected' : ''}>Vinyl (แผ่นเสียง)</option><option value="carbon" ${(w.npStyle || 'flat') === 'carbon' ? 'selected' : ''}>Carbon (เส้นทแยง)</option><option value="holo" ${(w.npStyle || 'flat') === 'holo' ? 'selected' : ''}>Holographic (สายรุ้ง)</option><option value="wood" ${(w.npStyle || 'flat') === 'wood' ? 'selected' : ''}>Wood (ไม้ลาย)</option><option value="cassette" ${(w.npStyle || 'flat') === 'cassette' ? 'selected' : ''}>Cassette (เทปคาสเซ็ท)</option><option value="circuit" ${(w.npStyle || 'flat') === 'circuit' ? 'selected' : ''}>Circuit Board (วงจรอิเล็กทรอนิกส์)</option><option value="camo" ${(w.npStyle || 'flat') === 'camo' ? 'selected' : ''}>Camouflage (ลายพราง)</option><option value="diamond" ${(w.npStyle || 'flat') === 'diamond' ? 'selected' : ''}>Diamond Plate (เหล็กเพชร)</option><option value="marble" ${(w.npStyle || 'flat') === 'marble' ? 'selected' : ''}>Marble (หินอ่อน)</option><option value="stripes" ${(w.npStyle || 'flat') === 'stripes' ? 'selected' : ''}>Stripes (ลายทาง)</option><option value="dots" ${(w.npStyle || 'flat') === 'dots' ? 'selected' : ''}>Dots (จุด)</option><option value="mesh" ${(w.npStyle || 'flat') === 'mesh' ? 'selected' : ''}>Gradient Mesh (ไล่เฉด)</option><option value="fire" ${(w.npStyle || 'flat') === 'fire' ? 'selected' : ''}>Fire (เปลวเพลิง)</option><option value="ice" ${(w.npStyle || 'flat') === 'ice' ? 'selected' : ''}>Ice (น้ำแข็ง)</option><option value="rainbow" ${(w.npStyle || 'flat') === 'rainbow' ? 'selected' : ''}>Rainbow (สายรุ้งเคลื่อนไหว)</option></select></div></div></div>        <!-- การ์ด 3: ฟอนต์และสี -->
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🔤 ฟอนต์และสี</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row">
              <span class="comp-field-label">ขนาดฟอนต์ชื่อเพลง</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compNpFontSize" min="8" max="40" value="${w.npFontSize || 14}">
                <span class="cwc-slider-val" id="compNpFontSizeVal">${w.npFontSize || 14}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ขนาดฟอนต์ชื่อศิลปิน</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compNpArtistFontSize" min="8" max="32" value="${w.npArtistFontSize || 12}">
                <span class="cwc-slider-val" id="compNpArtistFontSizeVal">${w.npArtistFontSize || 12}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ขนาดฟอนต์เวลา</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compNpTimeFontSize" min="6" max="24" value="${w.npTimeFontSize || 10}">
                <span class="cwc-slider-val" id="compNpTimeFontSizeVal">${w.npTimeFontSize || 10}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีข้อความ</span>
              <input type="color" class="cwc-color-pick" id="compNpTextColor" value="${w.npTextColor || '#ffffff'}">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีแถบเวลา Progress</span>
              <input type="color" class="cwc-color-pick" id="compNpAccentColor" value="${w.npAccentColor || '#1db954'}">
            </div>
          </div>
        </div>

        <!-- การ์ด 4: ตัวเลือกการแสดงผล -->
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">⚙️ ตัวเลือกการแสดงผล</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row">
              <span class="comp-field-label">แสดงภาพปกอัลบั้ม</span>
              <label class="cwc-switch">
                <input type="checkbox" id="compNpShowArt" ${w.npShowArt !== false ? 'checked' : ''}>
                <span class="cwc-switch-slider"></span>
              </label>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">แสดงแถบความคืบหน้า</span>
              <label class="cwc-switch">
                <input type="checkbox" id="compNpShowProgress" ${w.npShowProgress !== false ? 'checked' : ''}>
                <span class="cwc-switch-slider"></span>
              </label>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">เลื่อนชื่อเพลงยาว</span>
              <label class="cwc-switch">
                <input type="checkbox" id="compNpScrollTitle" ${w.npScrollTitle !== false ? 'checked' : ''}>
                <span class="cwc-switch-slider"></span>
              </label>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">โหมด Sync เวลา</span>
              <select class="cwc-select" id="compNpSyncMode">
                <option value="browser" ${(w.npSyncMode || 'browser') === 'browser' ? 'selected' : ''}>ประหยัดทรัพยากร</option>
                <option value="precise" ${w.npSyncMode === 'precise' ? 'selected' : ''}>แม่นยำสูง</option>
              </select>
            </div>
          </div>
        </div>

        <!-- การ์ด 5: กรอบและพื้นหลัง -->
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">📦 กรอบและพื้นหลัง</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row">
              <span class="comp-field-label">พื้นหลังโปร่งใส</span>
              <label class="cwc-switch">
                <input type="checkbox" id="compNpTransparent" ${w.npTransparent ? 'checked' : ''}>
                <span class="cwc-switch-slider"></span>
              </label>
            </div>
            <div class="comp-field-row" id="compNpBgColorRow" style="display:${w.npTransparent ? 'none' : 'flex'};">
              <span class="comp-field-label">สีพื้นหลัง</span>
              <input type="color" class="cwc-color-pick" id="compNpBgColor" value="${w.npBgColor || '#1a1a2e'}">
            </div>
            <div class="comp-field-row" id="compNpBgOpacityRow" style="display:${w.npTransparent ? 'none' : 'flex'};">
              <span class="comp-field-label">ความโปร่งใสพื้นหลัง</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compNpBgOpacity" min="0" max="100" step="5" value="${Math.round((w.npBgOpacity ?? 0.85) * 100)}">
                <span class="cwc-slider-val" id="compNpBgOpacityVal">${Math.round((w.npBgOpacity ?? 0.85) * 100)}%</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ความโค้งมุมกรอบ</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compNpRadius" min="0" max="24" step="1" value="${w.npRadius ?? 8}">
                <span class="cwc-slider-val" id="compNpRadiusVal">${w.npRadius ?? 8}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ความโค้งมุมปก</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compNpArtRadius" min="0" max="24" step="1" value="${w.npArtRadius ?? 6}">
                <span class="cwc-slider-val" id="compNpArtRadiusVal">${w.npArtRadius ?? 6}px</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ขนาดภาพปก</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compNpArtSize" min="24" max="120" step="4" value="${w.npArtSize ?? 48}">
                <span class="cwc-slider-val" id="compNpArtSizeVal">${w.npArtSize ?? 48}px</span>
              </div>
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'ask') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">📊 การตั้งค่าโพลสำรวจ (ASK)</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row" style="flex-direction:column; align-items:flex-start;">
              <span class="comp-field-label" style="margin-bottom:4px;">หัวข้อคำถาม</span>
              <input type="text" class="cwc-input" id="compAskQuestion" value="${w.askQuestion || 'โหวตเลือกอะไรดีในสตรีมนี้?'}" style="width:100%;">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">รูปแบบ Layout</span>
              <select class="cwc-select" id="compAskLayout">
                <option value="vright" ${(w.askLayout || 'vright') === 'vright' ? 'selected' : ''}>แถวเดี่ยวแนวตั้ง (Right / Tower)</option>
                <option value="hband" ${(w.askLayout || 'vright') === 'hband' ? 'selected' : ''}>แถบแนวนอนยาว (Horizontal Band)</option>
                <option value="minimal" ${(w.askLayout || 'vright') === 'minimal' ? 'selected' : ''}>การ์ดมินิมอล (Card Minimal)</option>
              </select>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">การนับถอยหลัง</span>
              <select class="cwc-select" id="compAskCountdownStyle">
                <option value="text" ${(w.askCountdownStyle || 'text') === 'text' ? 'selected' : ''}>แสดงเวลาตัวเลข</option>
                <option value="bar" ${(w.askCountdownStyle || 'text') === 'bar' ? 'selected' : ''}>แถบหลอดเวลาวิ่ง</option>
              </select>
            </div>
            <div style="margin-top:10px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoAskVote" style="width:100%; padding:8px; font-weight:700;">📊 จำลองคะแนนโหวตสด</button>
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'giveaway') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🎁 การตั้งค่าสุ่มแจกรางวัล (Giveaway)</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row">
              <span class="comp-field-label">เวลานับถอยหลัง (วินาที)</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compGiveawayDuration" min="10" max="120" value="${w.giveawayDuration || 30}">
                <span class="cwc-slider-val" id="compGiveawayDurationVal">${w.giveawayDuration || 30}s</span>
              </div>
            </div>
            <div style="margin-top:10px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoGiveawayDraw" style="width:100%; padding:8px; font-weight:700;">🎁 ทดสอบเริ่มสุ่มแจกรางวัล</button>
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'playroom') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🎮 การตั้งค่า Playroom Interactive</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row" style="flex-direction:column; align-items:flex-start;">
              <span class="comp-field-label" style="margin-bottom:4px;">URL ของ Playroom</span>
              <input type="text" class="cwc-input" id="compPlayroomUrl" value="${w.playroomUrl || 'http://127.0.0.1:8080/playroom-widget'}" style="width:100%;">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">เปิดใช้งาน Chroma Key</span>
              <label class="cwc-switch">
                <input type="checkbox" id="compPlayroomCkEnabled" ${w.ckEnabled ? 'checked' : ''}>
                <span class="cwc-switch-slider"></span>
              </label>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีฉากเขียวที่ตัดออก (Chroma)</span>
              <div class="cwc-color-wrap">
                <input type="color" class="cwc-color-pick" id="compPlayroomCkColor" value="${w.ckColor || '#00ff00'}">
              </div>
            </div>
          </div>
        </div>
      `;

    } else if (w.type === 'emote_party') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🎉 ตั้งค่าปาร์ตี้อีโมทลอย</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row">
              <span class="comp-field-label">รูปแบบอนิเมชัน</span>
              <select class="cwc-select" id="compEpAnimation">
                <option value="float" ${(w.epAnimation || 'float') === 'float' ? 'selected' : ''}>ลอยขึ้นนุ่มนวล</option>
                <option value="shake" ${w.epAnimation === 'shake' ? 'selected' : ''}>สั่นและหมุน</option>
                <option value="dvd" ${w.epAnimation === 'dvd' ? 'selected' : ''}>เด้งชนผนัง</option>
                <option value="drop" ${w.epAnimation === 'drop' ? 'selected' : ''}>ตกกระทบพื้น</option>
              </select>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ระยะเวลาแสดงผล</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compEpDuration" min="1" max="10" value="${w.epDuration || 4}">
                <span class="cwc-slider-val" id="compEpDurationVal">${w.epDuration || 4} วิ</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">จำนวนสูงสุดบนจอ</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compEpMaxEmotes" min="5" max="50" value="${w.epMaxEmotes || 15}">
                <span class="cwc-slider-val" id="compEpMaxEmotesVal">${w.epMaxEmotes || 15} ตัว</span>
              </div>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">ขนาดอีโมท</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compEpEmoteSize" min="24" max="96" value="${w.epEmoteSize || 48}">
                <span class="cwc-slider-val" id="compEpEmoteSizeVal">${w.epEmoteSize || 48}px</span>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    if (w.type === 'event_alert') {
      const EA = window.BP3EventAlert ? window.BP3EventAlert.KEYS : {};
      const PL = window.BP3EventAlert ? window.BP3EventAlert.PLATFORM : {};
      demoHtml = `
        <div class="comp-demo-section">
          <div class="comp-demo-header">
            <span class="comp-demo-title">🔔 ทดสอบแจ้งเตือน</span>
            <span style="font-size:11px; color:#94a3b8;">ขึ้นบน Composer และจอ OBS</span>
          </div>
          <div class="comp-demo-actions" style="flex-wrap:wrap;">
            ${Object.keys(EA).map(k => `<button type="button" class="btn-comp-demo-action" data-ea-test="${k}">${EA[k].icon} ${(PL[k.split(':')[0]] || {}).name || ''} ${EA[k].label}</button>`).join('')}
          </div>
        </div>`;
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🔔 ชั้นแจ้งเตือน</span></div>
          <div class="comp-card-body">
            <p style="font-size:12px; color:#94a3b8; margin:0 0 10px; line-height:1.5;">วิดเจ็ตนี้เป็นชั้นว่างเต็มจอ ภาพ ข้อความ เสียง และตำแหน่งของแต่ละอีเวนต์ ตั้งได้ในหน้าตั้งค่าแจ้งเตือน</p>
            ${(() => { const list = window.BP3EventAlert?.pages ? window.BP3EventAlert.pages() : []; if (list.length < 2) return ''; const curP = window.BP3EventAlert.pageOf(w); const escapeHtml = (v) => String(v).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
              return `<label style="display:flex; align-items:center; gap:8px; margin:0 0 10px; font-size:12px; color:#cbd5e1;">ใช้แจ้งเตือนหน้า <select id="compAlertPage" class="cwc-input" style="flex:1;">${list.map(pg => `<option value="${escapeHtml(pg.id)}"${pg.id === curP ? ' selected' : ''}>${escapeHtml(pg.name)}</option>`).join('')}</select></label>`; })()}
            <button type="button" class="btn-comp-demo-action" id="btnCompOpenAlertStudio" style="width:100%; justify-content:center;">⚙️ เปิดหน้าตั้งค่าแจ้งเตือน</button>
          </div>
        </div>`;
    }

    if(w.type==='replie'){specificHtml='<section class="comp-card-section"><div class="comp-card-header">Replie — Bot Commands</div><div class="comp-card-body"><p>แสดงข้อความ รูปภาพ หรือ Combo ตามคำสั่งบอต ใช้พื้นที่เต็ม Canvas และย่อขนาด Widget ไม่ได้</p><button type="button" class="btn-comp-demo-action" id="btnReplieCommands">เปิดคำสั่งและการตั้งค่า Replie</button></div></section>';demoHtml='';}
    bodyEl.innerHTML = demoHtml + specificHtml;
    bodyEl.querySelector('#btnReplieCommands')?.addEventListener('click',()=>window.openToolWindow?.('replie'));
    window.BP3LegacyControls?.mount(bodyEl,w,()=>{renderCanvasWidgets();saveState();});
    window.BP3ChatControls?.mount(bodyEl,w,()=>{renderCanvasWidgets();saveState(true);});
    if(w.type==='chat')bodyEl.addEventListener('input',event=>{if(/^cwc(Box|Bg)/.test(event.target.id))w.customBoxStyle=true;if(/^cwcTextShadow/.test(event.target.id))w.customTextShadow=true;},true);
    if(w.type==='webcam'){
      const d=bodyEl.ownerDocument,panel=d.createElement('div');panel.className='comp-card-section';const title=d.createElement('div');title.className='comp-card-header';title.textContent='กรอบกล้องเว็บแคม';panel.append(title);
      const themes=['simple-white','simple-black','rounded','glass','neon-blue','neon-pink','gold','cyberpunk','pixel','none','glow-pulse','rainbow-border','neon-flow','pulse-ring','electric','gradient-shift','bounce-border','fire-border','sparkle','game-shield','game-loading','rpg-aura','tron-line'];
      for(const [id,label,values,current] of [['compWebcamTheme','รูปแบบกรอบ',themes,w.webcamTheme || w.webcam_theme || 'simple-white'],['compWebcamRatio','สัดส่วน',['16:9','4:3','1:1','9:16'],w.ratio || w.webcamRatio || w.webcam_ratio || '16:9']]){const row=d.createElement('label');row.style.cssText='display:flex;gap:8px;align-items:center;margin:8px';row.append(label);const select=d.createElement('select');select.id=id;select.className='cwc-input';for(const value of values){const option=d.createElement('option');option.value=value;option.textContent=value;select.append(option);}select.value=current;row.append(select);panel.append(row);}
      const row=d.createElement('label');row.style.cssText='display:flex;gap:8px;align-items:center;margin:8px';row.append('ความหนาขอบ');const width=d.createElement('input');width.id='compWebcamBorderWidth';width.type='number';width.min=0;width.max=40;width.className='cwc-input';width.value=w.borderWidth ?? w.webcam_border_width ?? 4;row.append(width);panel.append(row);bodyEl.append(panel);
    }

    if(['image','video','alert'].includes(w.type)){
      const mediaDoc=bodyEl.ownerDocument,panel=mediaDoc.createElement('div');panel.className='comp-card-section';
      const title=mediaDoc.createElement('div');title.className='comp-card-header';title.textContent=w.type==='alert'?'URL เบราว์เซอร์ Overlay':'ไฟล์'+(w.type==='video'?'วิดีโอ':'รูปภาพ');panel.append(title);
      const fieldKey=w.type==='alert'?'url':w.type==='video'?'videoUrl':'imageUrl';const prefix=w.type==='alert'?'compAlert':w.type==='video'?'compVideo':'compImage';
      const url=mediaDoc.createElement('input');url.type='text';url.id=prefix+'Url';url.className='cwc-input';url.value=w[fieldKey] || w[fieldKey.replace('Url','_url')] || '';url.placeholder='URL';url.style.width='100%';panel.append(url);
      url.onchange=()=>{const value=url.value.trim();if(value){try{const parsed=new URL(value,location.href);if(!['http:','https:','data:'].includes(parsed.protocol) || (w.type==='alert' && parsed.protocol==='data:'))throw Error();}catch{window.showToast?.('URL ไม่ถูกต้อง');return;}}w[fieldKey]=value;if(w.type!=='alert')w[fieldKey.replace('Url','_url')]=value;if(w.type==='image')w.images=[];renderCanvasWidgets();saveState();};
      if(w.type!=='alert'){
        const button=mediaDoc.createElement('button');button.id='btnCompImportMedia';button.className='btn-comp-demo-action';button.textContent='เลือกไฟล์จากเครื่อง';panel.append(button);
        button.onclick=()=>{const picker=mediaDoc.createElement('input');picker.type='file';picker.accept=w.type==='video'?'video/*':'image/*';picker.hidden=true;mediaDoc.body.append(picker);picker.onchange=async()=>{try{const file=picker.files[0];if(!file)return;const expected=w.type==='video'?'video/':'image/';if(!file.type.startsWith(expected))throw Error('ชนิดไฟล์ไม่ตรงกับ Widget');const response=await fetch('/api/playroom/import',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Filename':encodeURIComponent(file.name)},body:file});const result=await response.json();if(!response.ok)throw Error(result.error);w[fieldKey]=result.url;w[fieldKey.replace('Url','_url')]=result.url;if(w.type==='image')w.images=[];url.value=result.url;renderCanvasWidgets();saveState();}catch(error){window.showToast?.(error.message);}finally{picker.remove();}};picker.click();};
        const fit=mediaDoc.createElement('select');fit.id=prefix+'Fit';fit.className='cwc-input';for(const [value,label] of [['cover','เต็มกรอบ'],['contain','แสดงครบภาพ'],['fill','ยืดตามกรอบ']]){const option=mediaDoc.createElement('option');option.value=value;option.textContent=label;fit.append(option);}fit.value=w.fitMode || 'cover';panel.append(fit);
      }
      if(w.type==='video'){
        for(const [id,key,raw,type,label,fallback] of [['compVideoCkEnabled','ckEnabled','ck_enabled','checkbox','ตัดพื้นหลังด้วยสี',false],['compVideoCkColor','ckColor','ck_color','color','สีพื้นหลัง','#00ff00'],['compVideoCkSimilarity','ckSimilarity','ck_similarity','number','ความใกล้เคียงของสี',50],['compVideoCkSmoothness','ckSmoothness','ck_smoothness','number','ความนุ่มของขอบ',30]]){
          const row=mediaDoc.createElement('label');row.style.cssText='display:flex;gap:8px;align-items:center;margin:8px';row.append(label);const input=mediaDoc.createElement('input');input.id=id;input.type=type;if(type==='checkbox')input.checked=w[key] ?? w[raw] ?? fallback;else input.value=w[key] ?? w[raw] ?? fallback;if(type==='number'){input.min=0;input.max=100;}input.onchange=()=>{w[key]=w[raw]=type==='checkbox'?input.checked:type==='number'?Math.min(100,Math.max(0,Number(input.value))):input.value;renderCanvasWidgets();saveState();};row.append(input);panel.append(row);
        }
      }
      bodyEl.append(panel);
    }


    window.BP3LegacyControls?.polish(bodyEl,w.type);
    if(settingsChanged)bodyEl.scrollTop=0;

    // the button belongs to the widget whose panel is open (not whatever is selected on the canvas right now):
    // with nothing selected it used to stay disabled and the test number stuck
    const btnViewerUseLive=document.getElementById('btnViewerUseLive');
    if(btnViewerUseLive){btnViewerUseLive.dataset.widgetId=w.id;btnViewerUseLive.addEventListener('click',()=>window.BP3ViewerPreview?.reset(w));window.BP3ViewerPreview?.mount();}

    document.getElementById('btnDemoChatClear')?.addEventListener('click',()=>window.clearChat?.());
    // Bind Demo Action Buttons
    const btnDemoChatLoop = document.getElementById('btnDemoChatLoop');
    const btnDemoChatSingle = document.getElementById('btnDemoChatSingle');
    if (btnDemoChatLoop) btnDemoChatLoop.addEventListener('click', () => ComposerDemoManager.toggleChatLoop(w, btnDemoChatLoop));
    if (btnDemoChatSingle) btnDemoChatSingle.addEventListener('click', () => ComposerDemoManager.sendChatMsg(w));

    const btnDemoDanmakuLoop = document.getElementById('btnDemoDanmakuLoop');
    const btnDemoDanmakuSingle = document.getElementById('btnDemoDanmakuSingle');
    if (btnDemoDanmakuLoop) btnDemoDanmakuLoop.addEventListener('click', () => ComposerDemoManager.toggleDanmakuLoop(w, btnDemoDanmakuLoop));
    if (btnDemoDanmakuSingle) btnDemoDanmakuSingle.addEventListener('click', () => ComposerDemoManager.sendDanmakuMsg(w));

    const btnCompChatDemoSend = document.getElementById('btnCompChatDemoSend');
    const compChatDemoInput = document.getElementById('compChatDemoInput');
    if (btnCompChatDemoSend && compChatDemoInput) {
      const sendCustom = () => {
        const val = compChatDemoInput.value.trim();
        if (!val) return;
        if (w.chatMode === 'danmaku') {
          ComposerDemoManager.sendDanmakuMsg(w, val);
        } else {
          ComposerDemoManager.sendChatMsg(w, val);
        }
        compChatDemoInput.value = '';
      };
      btnCompChatDemoSend.addEventListener('click', sendCustom);
      compChatDemoInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') sendCustom();
      });
    }

    const btnDemoBalloonSingle = document.getElementById('btnDemoBalloonSingle');
    if (btnDemoBalloonSingle) btnDemoBalloonSingle.addEventListener('click', () => ComposerDemoManager.sendBalloonMsg(w));

    const btnDemoCharTalk = document.getElementById('btnDemoCharTalk');
    if (btnDemoCharTalk) btnDemoCharTalk.addEventListener('click', () => ComposerDemoManager.triggerCharacterTalk(w));

    const btnDemoClockToggle = document.getElementById('btnDemoClockToggle');
    if (btnDemoClockToggle) {
      btnDemoClockToggle.addEventListener('click', () => {
        w.clockFormat = w.clockFormat === '12' ? '24' : '12';
        renderCanvasWidgets();
        renderWidgetCustomizerPanel(w.id);
        saveState();
      });
    }

    const btnDemoClockSecs = document.getElementById('btnDemoClockSecs');
    if (btnDemoClockSecs) {
      btnDemoClockSecs.addEventListener('click', () => {
        w.showSeconds = w.showSeconds === false ? true : false;
        renderCanvasWidgets();
        renderWidgetCustomizerPanel(w.id);
        saveState();
      });
    }

    const btnDemoTextTicker = document.getElementById('btnDemoTextTicker');
    if (btnDemoTextTicker) {
      btnDemoTextTicker.addEventListener('click', () => {
        w.textMode = w.textMode === 'ticker' ? 'static' : 'ticker';
        renderCanvasWidgets();
        renderWidgetCustomizerPanel(w.id);
        saveState();
      });
    }

    const btnDemoWebcamRec = document.getElementById('btnDemoWebcamRec');
    if (btnDemoWebcamRec) {
      btnDemoWebcamRec.addEventListener('click', () => {
        const dot = document.querySelector(`#widget-${w.id} .webcam-rec-dot`);
        if (dot) dot.style.display = dot.style.display === 'none' ? 'block' : 'none';
      });
    }

    const btnDemoWebcamAudio = document.getElementById('btnDemoWebcamAudio');
    if (btnDemoWebcamAudio) {
      btnDemoWebcamAudio.addEventListener('click', () => {
        const bars = document.querySelectorAll(`#widget-${w.id} .webcam-vu-bar`);
        bars.forEach(b => {
          b.style.height = (4 + Math.random() * 12) + 'px';
        });
      });
    }

    const btnDemoGoalPlus = document.getElementById('btnDemoGoalPlus');
    const btnDemoGoalReset = document.getElementById('btnDemoGoalReset');
    if (btnDemoGoalPlus) btnDemoGoalPlus.addEventListener('click', () => ComposerDemoManager.triggerGoalPlus(w));
    if (btnDemoGoalReset) btnDemoGoalReset.addEventListener('click', () => ComposerDemoManager.triggerGoalReset(w));

    const btnDemoViewerRandom = document.getElementById('btnDemoViewerRandom');
    const btnDemoViewerAdd = document.getElementById('btnDemoViewerAdd');
    const btnDemoViewerSub = document.getElementById('btnDemoViewerSub');
    if (btnDemoViewerRandom) btnDemoViewerRandom.addEventListener('click', () => ComposerDemoManager.triggerViewerRandom(w));
    if (btnDemoViewerAdd) btnDemoViewerAdd.addEventListener('click', () => ComposerDemoManager.triggerViewerAdd(w, 50));
    if (btnDemoViewerSub) btnDemoViewerSub.addEventListener('click', () => ComposerDemoManager.triggerViewerSub(w, 30));

    const btnDemoAskVote = document.getElementById('btnDemoAskVote');
    if (btnDemoAskVote) btnDemoAskVote.addEventListener('click', () => ComposerDemoManager.triggerAskVote(w));
    const btnDemoGiveawayDraw = document.getElementById('btnDemoGiveawayDraw');
    if (btnDemoGiveawayDraw) btnDemoGiveawayDraw.addEventListener('click', () => ComposerDemoManager.triggerGiveawayDraw(w));

    const btnDemoEmoteParty = document.getElementById('btnDemoEmoteParty');
    if (btnDemoEmoteParty) btnDemoEmoteParty.addEventListener('click', () => ComposerDemoManager.triggerEmoteParty(w));

    const btnDemoNowPlayingNext = document.getElementById('btnDemoNowPlayingNext');
    if (btnDemoNowPlayingNext) btnDemoNowPlayingNext.addEventListener('click', () => ComposerDemoManager.triggerNowPlayingNext(w));

    // Binders for specific widgets
    if (w.type === 'chat') {
      const mode = w.chatMode || 'default';
      if (mode === 'danmaku') {
        bindField('cwcSliderTextColor', 'fontColor');
        bindField('cwcSliderFontSize', 'fontSize', 'number', 'px');
        bindField('cwcSliderDuration', 'speed', 'number', ' วิ');
        bindField('cwcSliderLaneHeight','slider_lane_height','number','px');
        bindField('cwcSliderTextShadow','textShadow','checkbox');
        bindField('cwcSliderShowLogo','showLogo','checkbox');
        bindField('cwcDanmakuOpacity', 'opacity', 'opacity');
        bindField('cwcSliderZone', 'slider_zone');
        bindField('cwcSliderStrokeColor', 'strokeColor');
        bindField('cwcSliderStrokeWidth', 'textStrokeWidth', 'number', 'px');
        bindField('cwcDanmakuShadowColor', 'textShadowColor');
        const chkDanmakuStroke = document.getElementById('cwcSliderTextStroke');
        if (chkDanmakuStroke) {
          chkDanmakuStroke.addEventListener('change', () => {
            w.textStroke = chkDanmakuStroke.checked;
            renderCanvasWidgets();
            saveState();
          });
        }
      } else if (mode === 'balloon') {
        bindField('cwcBalloonBg', 'balloonBg');
        bindField('cwcBalloonTextColor', 'balloonTextColor');
        bindField('cwcBalloonRadius', 'balloonRadius', 'number', 'px');
        bindField('cwcBalloonFontSize', 'fontSize', 'number', 'px');
        bindField('cwcBalloonOpacity', 'balloonOpacity', 'opacity');
      } else if (mode === 'character') {
        bindField('cwcCharName', 'characterName');
        bindField('cwcCharAlign', 'charAlign');
        bindField('cwcCharBubbleBg', 'charBubbleBg');
        bindField('cwcCharTextColor', 'charTextColor');
        bindField('cwcCharFontSize', 'charFontSize', 'number', 'px');
      } else {
        // Mode: Default / Theme
        const tabStd = document.getElementById('tabSubStandard');
        const tabThm = document.getElementById('tabSubTheme');
        if (tabStd) tabStd.addEventListener('click', () => { w.chatMode = w.chat_mode = 'default'; w.chatSubTab = w.chat_sub_tab = state.chatSubTab = 'standard'; renderCanvasWidgets(); renderWidgetCustomizerPanel(w.id); saveState(); });
        if (tabThm) tabThm.addEventListener('click', () => { w.chatMode = w.chat_mode = 'theme'; w.chatSubTab = w.chat_sub_tab = state.chatSubTab = 'theme'; renderCanvasWidgets(); renderWidgetCustomizerPanel(w.id); saveState(); });

        const allThemes=window.CWC_ALL_THEMES || [],pageSize=8,totalPages=Math.max(1,Math.ceil(allThemes.length/pageSize));
        const grid=document.getElementById('cwcPresetsGrid'),btnPrev=document.getElementById('compBtnThemePrev'),btnNext=document.getElementById('compBtnThemeNext');
        function updateThemePage(){
          if(!grid)return;
          const page=Math.max(1,Math.min(totalPages,state.chatThemePage || 1));state.chatThemePage=page;
          while(grid.children.length<pageSize){const card=grid.ownerDocument.createElement('div');card.className='cwc-preset-card';card.innerHTML='<div style="display:flex;align-items:center"><span></span><span></span></div>';grid.append(card);}
          [...grid.children].forEach((card,index)=>{
            const theme=allThemes[(page-1)*pageSize+index];card.style.visibility=theme?'':'hidden';if(!theme){delete card.dataset.chatTheme;return;}
            const tid=theme.id || theme.key,selected=(w.chatTheme || 'default')===tid;
            card.dataset.chatTheme=tid;card.title=theme.name;card.classList.toggle('active',selected);
            card.style.borderColor=selected?'#38bdf8':'rgba(255,255,255,0.1)';card.style.background=selected?'rgba(56,189,248,0.12)':'rgba(255,255,255,0.03)';
            const labels=card.firstElementChild.children;labels[0].textContent=theme.name.replace(/\s*\([^)]*[ก-๙][^)]*\)/g,'');labels[0].style.color=selected?'#38bdf8':'#ffffff';labels[1].textContent=theme.badge || '';
          });
          document.getElementById('compThemePageIndicator').textContent=`หน้า ${page} / ${totalPages}`;
          if(btnPrev)btnPrev.disabled=page===1;if(btnNext)btnNext.disabled=page===totalPages;
        }
        grid?.addEventListener('click',event=>{
          const card=event.target.closest('[data-chat-theme]');if(!card || !grid.contains(card))return;event.stopPropagation();
          const tid=card.dataset.chatTheme;w.chatTheme=w.chat_theme=tid;w.chatMode=tid==='default'?'default':'theme';w.customBoxStyle=false;w.chatSubTab=w.chat_sub_tab=state.chatSubTab='theme';
          updateThemePage();renderCanvasWidgets();saveState();
        });
        if(btnPrev)btnPrev.addEventListener('click',event=>{event.stopPropagation();state.chatThemePage=Math.max(1,(state.chatThemePage || 1)-1);updateThemePage();});
        if(btnNext)btnNext.addEventListener('click',event=>{event.stopPropagation();state.chatThemePage=Math.min(totalPages,(state.chatThemePage || 1)+1);updateThemePage();});
        updateThemePage();

        // Section 1: Layout & Structure
        bindField('cwcLayout', 'layout');
        bindField('cwcDirection', 'direction');
        bindField('cwcAlign', 'align');
        bindField('cwcMsgSpacing', 'msgSpacing', 'number', 'px');
        bindField('cwcMaxMessages', 'maxMessages', 'number');

        // Section 2: Typography & Font
        bindField('cwcFontFamily', 'fontFamily');
        bindField('cwcFontSize', 'fontSize', 'number', 'px');
        bindField('cwcFontWeight', 'fontWeight');
        bindField('cwcUsernameColor', 'usernameColor');
        bindField('cwcMessageColor', 'fontColor');
        bindField('cwcTextStrokeWidth', 'textStrokeWidth', 'number', 'px');
        bindField('cwcTextStrokeColor', 'strokeColor');
        bindField('cwcTextShadowBlur', 'textShadowBlur', 'number', 'px');
        bindField('cwcTextShadowColor', 'textShadowColor');

        const chkStroke = document.getElementById('cwcTextStroke');
        const strokeWRow = document.getElementById('cwcStrokeWidthRow');
        const strokeCRow = document.getElementById('cwcStrokeColorRow');
        if (chkStroke) {
          chkStroke.addEventListener('change', () => {
            w.textStroke = chkStroke.checked;
            if (strokeWRow) strokeWRow.style.display = chkStroke.checked ? 'flex' : 'none';
            if (strokeCRow) strokeCRow.style.display = chkStroke.checked ? 'flex' : 'none';
            renderCanvasWidgets();
            saveState();
          });
        }

        const chkShadow = document.getElementById('cwcTextShadow');
        const shadowBRow = document.getElementById('cwcShadowBlurRow');
        const shadowCRow = document.getElementById('cwcShadowColorRow');
        if (chkShadow) {
          chkShadow.addEventListener('change', () => {
            w.textShadow = chkShadow.checked;
            if (shadowBRow) shadowBRow.style.display = chkShadow.checked ? 'flex' : 'none';
            if (shadowCRow) shadowCRow.style.display = chkShadow.checked ? 'flex' : 'none';
            renderCanvasWidgets();
            saveState();
          });
        }

        // Section 3: Message Box & Bubble
        bindField('cwcBoxWidth', 'boxWidth');
        bindField('cwcBgColor', 'bgColor');
        bindField('cwcBgOpacity', 'bgOpacity', 'opacity');
        bindField('cwcBoxRadius', 'boxRadius', 'number', 'px');
        bindField('cwcBoxPadding', 'boxPadding', 'number', 'px');
        bindField('cwcBoxBorderWidth', 'boxBorderWidth', 'number', 'px');
        bindField('cwcBoxBorderColor', 'boxBorderColor');
        bindField('cwcBoxGlowColor', 'boxGlowColor');

        const chkBoxEnabled = document.getElementById('cwcBoxEnabled');
        if (chkBoxEnabled) chkBoxEnabled.addEventListener('change', () => { w.boxEnabled = chkBoxEnabled.checked; renderCanvasWidgets(); saveState(); });

        const chkBoxBorder = document.getElementById('cwcBoxBorder');
        const boxBorderWRow = document.getElementById('cwcBoxBorderWidthRow');
        const boxBorderCRow = document.getElementById('cwcBoxBorderColorRow');
        if (chkBoxBorder) {
          chkBoxBorder.addEventListener('change', () => {
            w.boxBorder = chkBoxBorder.checked;
            if (boxBorderWRow) boxBorderWRow.style.display = chkBoxBorder.checked ? 'flex' : 'none';
            if (boxBorderCRow) boxBorderCRow.style.display = chkBoxBorder.checked ? 'flex' : 'none';
            renderCanvasWidgets();
            saveState();
          });
        }

        const chkBoxShadow = document.getElementById('cwcBoxShadow');
        if (chkBoxShadow) chkBoxShadow.addEventListener('change', () => { w.boxShadow = chkBoxShadow.checked; renderCanvasWidgets(); saveState(); });

        const chkBoxGlow = document.getElementById('cwcBoxGlow');
        const boxGlowCRow = document.getElementById('cwcBoxGlowColorRow');
        if (chkBoxGlow) {
          chkBoxGlow.addEventListener('change', () => {
            w.boxGlow = chkBoxGlow.checked;
            if (boxGlowCRow) boxGlowCRow.style.display = chkBoxGlow.checked ? 'flex' : 'none';
            renderCanvasWidgets();
            saveState();
          });
        }

        // Section: Chat Container Background Box
        const chkContainerBg = document.getElementById('compChatContainerBgEnabled');
        const wrapContainerSettings = document.getElementById('compChatContainerSettingsWrap');
        if (chkContainerBg) {
          chkContainerBg.addEventListener('change', () => {
            w.containerBgEnabled = chkContainerBg.checked;
            w.container_bg_enabled = chkContainerBg.checked;
            if (wrapContainerSettings) wrapContainerSettings.style.display = chkContainerBg.checked ? 'block' : 'none';
            renderCanvasWidgets();
            saveState();
          });
        }
        bindField('compChatContainerBgColor', 'containerBgColor');
        bindField('compChatContainerBgOpacity', 'containerBgOpacity', 'opacity');
        bindField('compChatContainerRadius', 'containerRadius', 'number', 'px');

        const chkContainerBorder = document.getElementById('compChatContainerBorder');
        const containerBorderWRow = document.getElementById('compChatContainerBorderWidthRow');
        const containerBorderCRow = document.getElementById('compChatContainerBorderColorRow');
        if (chkContainerBorder) {
          chkContainerBorder.addEventListener('change', () => {
            w.containerBorder = chkContainerBorder.checked;
            w.container_border = chkContainerBorder.checked;
            if (containerBorderWRow) containerBorderWRow.style.display = chkContainerBorder.checked ? 'flex' : 'none';
            if (containerBorderCRow) containerBorderCRow.style.display = chkContainerBorder.checked ? 'flex' : 'none';
            renderCanvasWidgets();
            saveState();
          });
        }
        bindField('compChatContainerBorderWidth', 'containerBorderWidth', 'number', 'px');
        bindField('compChatContainerBorderColor', 'containerBorderColor');

        // Section 4: Animations & Auto-Hide
        const selAnimIn = document.getElementById('compChatAnimIn');
        if (selAnimIn) {
          selAnimIn.addEventListener('change', () => {
            w.animation = selAnimIn.value;
            w.animIn = selAnimIn.value;
            w.anim_in = selAnimIn.value;
            renderCanvasWidgets();saveState();
          });
        }

        const selAnimOut = document.getElementById('compChatAnimOut');
        if (selAnimOut) {
          selAnimOut.addEventListener('change', () => {
            w.exitAnimation = selAnimOut.value;
            w.animOut = selAnimOut.value;
            w.exit_animation = selAnimOut.value;
            w.anim_out = selAnimOut.value;
            renderCanvasWidgets();saveState();
          });
        }

        const chkAutoHide = document.getElementById('compChatAutoHide');
        const hideAfterRow = document.getElementById('compChatHideAfterRow');
        if (chkAutoHide) {
          chkAutoHide.addEventListener('change', () => {
            w.autoHide = chkAutoHide.checked;
            w.auto_hide = chkAutoHide.checked;
            renderCanvasWidgets();
            if (hideAfterRow) hideAfterRow.style.display = chkAutoHide.checked ? 'flex' : 'none';
            saveState();
          });
        }
        bindField('compChatHideAfter', 'hideAfter', 'number', ' วินาที');
      }
    }
    else if (w.type === 'clock') {
      const tabClkTheme = document.getElementById('tabClockTheme');
      const tabClkStyle = document.getElementById('tabClockStyle');
      if (tabClkTheme) {
        tabClkTheme.addEventListener('click', () => {
          w.clockMode = 'theme';
          w.clock_mode = 'theme';
          renderCanvasWidgets();
          renderWidgetCustomizerPanel(w.id);
          saveState();
        });
      }
      if (tabClkStyle) {
        tabClkStyle.addEventListener('click', () => {
          w.clockMode = 'style';
          w.clock_mode = 'style';
          if (!w.clockStyle || w.clockStyle === 'none') {
            w.clockStyle = 'dot1';
            w.clock_style = 'dot1';
          }
          renderCanvasWidgets();
          renderWidgetCustomizerPanel(w.id);
          saveState();
        });
      }

      bindField('compClockTheme', 'clockTheme');
      bindField('compClockFormat', 'clockFormat');
      bindField('compClockFontSize', 'fontSize', 'number', 'px');
      bindField('compClockTimeColor', 'timeColor');
      bindField('compClockThemeOpacity', 'themeOpacity', 'opacity');

      const chkShowDate = document.getElementById('compClockShowDate');
      if (chkShowDate) {
        chkShowDate.addEventListener('change', () => {
          w.showDate = chkShowDate.checked;
          w.show_date = chkShowDate.checked;
          renderCanvasWidgets();
          saveState();
        });
      }
      bindField('compClockDateLang', 'dateLang');
      bindField('compClockDateFormat', 'dateFormat');
      bindField('compClockDateFontSize', 'dateFontSize', 'number', 'px');
      bindField('compClockDateColor', 'dateColor');

      bindField('compClockStyle', 'clockStyle');
      bindField('compClockStyleOpacity', 'styleOpacity', 'opacity');
      // digital clock options: shown only while the digital style is chosen
      document.getElementById('compClockStyle')?.addEventListener('change', (e) => {
        const box = document.getElementById('compClockDigitalBox'); if (box) box.style.display = e.target.value === 'nx-digital' ? '' : 'none';
      });
      [['compDgColor', 'dgColor'], ['compDgColor2', 'dgColor2'], ['compDgGlowColor', 'dgGlowColor'], ['compDgOutlineColor', 'dgOutlineColor'],
       ['compDgBgColor', 'dgBgColor'], ['compDgBorderColor', 'dgBorderColor']].forEach(([id, k]) => bindField(id, k));
      [['compDgGlow', 'dgGlow', '%'], ['compDgShadow', 'dgShadow', '%'], ['compDgOutline', 'dgOutline', 'px'], ['compDgGhost', 'dgGhost', '%'],
       ['compDgThick', 'dgThick', ''], ['compDgSkew', 'dgSkew', '°'], ['compDgBgOpacity', 'dgBgOpacity', '%'], ['compDgRadius', 'dgRadius', ''],
       ['compDgBorder', 'dgBorder', 'px']].forEach(([id, k, suf]) => bindField(id, k, 'number', suf));
      [['compDgGradient', 'dgGradient'], ['compDgSeconds', 'dgSeconds'], ['compDgHour12', 'dgHour12'], ['compDgBlink', 'dgBlink'],
       ['compDgBg', 'dgBg']].forEach(([id, k]) => bindField(id, k, 'checkbox'));
      document.querySelectorAll('[data-dg-preset]').forEach(btn => btn.addEventListener('click', () => {
        const pr = DG_PRESETS[Number(btn.dataset.dgPreset)]; if (!pr) return;
        Object.assign(w, DG_LOOK_BASE, pr.set);
        const o = dgOpts(w);   // show the new values in the fields without rebuilding the panel (keeps its scroll place)
        document.querySelectorAll('#compClockDigitalBox input[id^="compDg"]').forEach(inp => {
          const k = 'dg' + inp.id.slice(6), v = o[k];
          if (v === undefined) return;
          if (inp.type === 'checkbox') inp.checked = !!v; else inp.value = v;
          const lbl = document.getElementById(inp.id + 'Val'); if (lbl) lbl.textContent = v + lbl.textContent.replace(/^[-0-9.]+/, '');
        });
        renderCanvasWidgets();
        saveState();
      }));
    } else if (w.type === 'text') {
      bindField('compTextInput', 'text');
      const textModeEl = document.getElementById('compTextMode');
      const speedRow = document.getElementById('compTextSpeedRow');
      if (textModeEl) {
        textModeEl.addEventListener('change', () => {
          w.textMode = textModeEl.value;
          const ticker = w.textMode === 'ticker';
          if (speedRow) speedRow.style.display = ticker ? 'flex' : 'none';
          // text animation and its timing are for the still text only (on the marquee they showed glitches)
          const animRow = document.getElementById('compTextAnimRow'), everyRow = document.getElementById('compTextAnimEveryRow');
          if (animRow) animRow.style.display = ticker ? 'none' : 'flex';
          if (everyRow) everyRow.style.display = !ticker && (w.textAnim || 'none') !== 'none' ? 'flex' : 'none';
          renderCanvasWidgets();
          saveState();
        });
      }
      bindField('compTextSpeed', 'marqueeSpeed', 'number', ' วิ');
      bindField('compTextFontSize', 'fontSize', 'number', 'px');
      bindField('compTextFontFamily', 'fontFamily');
      document.getElementById('compTextFontFamily')?.addEventListener('change', (e) => { w.font_family = e.target.value; });
      bindField('compTextAnim', 'textAnim');
      document.getElementById('compTextAnim')?.addEventListener('change', (e) => {
        const row = document.getElementById('compTextAnimEveryRow'); if (row) row.style.display = e.target.value !== 'none' ? 'flex' : 'none';
        w.text_anim = e.target.value;
      });
      bindField('compTextAnimEvery', 'textAnimEvery', 'number');
      document.getElementById('compTextAnimEvery')?.addEventListener('change', (e) => { w.text_anim_every = Number(e.target.value); });
      bindField('compTextFontColor', 'fontColor');
      bindField('compTextBgColor', 'bgColor');
      bindField('compTextBgOpacity', 'textBgOpacity', 'opacity');   // own key: the shared bgOpacity defaults to 0.85 for every widget

      // Vertical alignment buttons
      const btnVTop = document.getElementById('btnTextVAlignTop');
      const btnVMid = document.getElementById('btnTextVAlignMid');
      const btnVBot = document.getElementById('btnTextVAlignBot');
      if (btnVTop && btnVMid && btnVBot) {
        const updateVAlign = (val) => {
          w.vAlign = val;
          btnVTop.classList.toggle('active', val === 'top');
          btnVMid.classList.toggle('active', val === 'center');
          btnVBot.classList.toggle('active', val === 'bottom');
          renderCanvasWidgets();
          saveState();
        };
        btnVTop.addEventListener('click', () => updateVAlign('top'));
        btnVMid.addEventListener('click', () => updateVAlign('center'));
        btnVBot.addEventListener('click', () => updateVAlign('bottom'));
      }

      // Background toggle
      const btnBgToggle = document.getElementById('btnTextToggleBg');
      const inpBgColor = document.getElementById('compTextBgColor');
      if (btnBgToggle) {
        btnBgToggle.addEventListener('click', () => {
          w.bgEnabled = (w.bgEnabled === false) ? true : false;
          btnBgToggle.textContent = w.bgEnabled ? '🎨 เปิดใช้พื้นหลัง' : '🚫 ไม่ใช้พื้นหลัง (ใส)';
          btnBgToggle.classList.toggle('active', !w.bgEnabled);
          if (inpBgColor) {
            inpBgColor.disabled = !w.bgEnabled;
            inpBgColor.style.opacity = w.bgEnabled ? '1' : '0.4';
          }
          const opRow = document.getElementById('compTextBgOpacityRow');
          if (opRow) opRow.style.display = w.bgEnabled ? 'flex' : 'none';
          renderCanvasWidgets();
          saveState();
        });
      }

      // Stroke controls (default 0)
      bindField('compTextStrokeWidth', 'textStrokeWidth', 'number', 'px');
      bindField('compTextStrokeColor', 'strokeColor');

      // Shadow controls (default 0)
      bindField('compTextShadowBlur', 'textShadowBlur', 'number', 'px');
      bindField('compTextShadowColor', 'textShadowColor');
    } else if (w.type === 'webcam') {
      const ratioEl = document.getElementById('compWebcamRatio');
      if (ratioEl) {
        ratioEl.addEventListener('change', () => {
          const ratio = ratioEl.value;
          w.ratio = ratio;w.webcamRatio=ratio;w.webcam_ratio=ratio;
          let newH = w.height;
          if (ratio === '16:9') newH = Math.round(w.width * 9 / 16);
          else if (ratio === '4:3') newH = Math.round(w.width * 3 / 4);
          else if (ratio === '1:1') newH = Math.round(w.width);
          else if (ratio === '9:16') newH = Math.round(w.width * 16 / 9);
          w.height = newH;
          updateTransformInspector();
          renderCanvasWidgets();
          saveState();
        });
      }
      bindField('compWebcamTheme', 'webcamTheme');
      bindField('compWebcamBorderWidth', 'borderWidth', 'number', 'px');
      bindField('compWebcamBorderColor', 'borderColor');
    } else if (w.type === 'goal') {
      bindField('compGoalTitle', 'goalTitle');
      bindField('compGoalCurrent', 'goalCurrent', 'number');
      bindField('compGoalTarget', 'goalTarget', 'number');
      bindField('compGoalUnit', 'goalUnit');
    } else if (w.type === 'viewer') {
      // Bound by BP3LegacyControls with legacy-compatible keys.
    } else if (w.type === 'replie') {
      bindField('compCharWidgetName', 'characterName');
    } else if (w.type === 'image') {

      bindField('compImageFit', 'fitMode');
    } else if (w.type === 'video') {

      bindField('compVideoFit', 'fitMode');
    } else if (w.type === 'alert') {

      const btnRefresh = document.getElementById('btnRefreshAlert');
      if (btnRefresh) {
        btnRefresh.addEventListener('click', () => {
          renderCanvasWidgets();
          if (window.showToast) window.showToast('รีเฟรชหน้าเว็บเบราว์เซอร์สำเร็จ');
        });
      }
    } else if (w.type === 'popup_info') {
      piBindSettings(w, renderCanvasWidgets, saveState);
    } else if (w.type === 'event_list') {
      elBindSettings(w, renderCanvasWidgets, saveState);
    } else if (w.type === 'mask') {
      mkBindSettings(w, renderCanvasWidgets, saveState);
    } else if (w.type === 'goal_bar') {
      glBindSettings(w, renderCanvasWidgets, saveState);
    } else if (w.type === 'input_display') {
      idBindSettings(w, renderCanvasWidgets, saveState);
    } else if (w.type === 'now_playing') {
      // 1. Source
      const selNpSource = document.getElementById('compNpSource');
      if (selNpSource) {
        selNpSource.addEventListener('change', () => {
          w.npSource = selNpSource.value;
          w.np_source = selNpSource.value;
          renderCanvasWidgets();
          saveState();
        });
      }

      // 2. Theme Presets
      const selNpTheme = document.getElementById('compNpTheme');
      if (selNpTheme) {
        selNpTheme.addEventListener('change', () => {
          const theme = selNpTheme.value;
          w.npTheme = theme;
          w.np_theme = theme;
          const npPresets = {
            spotify:    { bg:'#1ed760', accent:'#000000', text:'#0a0a0a', opacity:95, radius:12, artRadius:6 },
            applemusic: { bg:'#fc2c55', accent:'#ffffff', text:'#ffffff', opacity:90, radius:16, artRadius:8 },
            ytmusic:    { bg:'#0f0f0f', accent:'#ff0000', text:'#ffffff', opacity:90, radius:4, artRadius:2 },
            neon:       { bg:'#1a0a2e', accent:'#bf00ff', text:'#e0b3ff', opacity:85, radius:8, artRadius:6 },
            glass:      { bg:'#2a2a3e', accent:'#64c8ff', text:'#ffffff', opacity:50, radius:16, artRadius:12 },
            dark:       { bg:'#000000', accent:'#333333', text:'#cccccc', opacity:90, radius:6, artRadius:4 },
            light:      { bg:'#ffffff', accent:'#0066cc', text:'#1a1a1a', opacity:95, radius:12, artRadius:8 },
            retro:      { bg:'#2a1a00', accent:'#ff8800', text:'#ffcc66', opacity:85, radius:4, artRadius:2 },
            ocean:      { bg:'#001a33', accent:'#00bfff', text:'#cce8ff', opacity:85, radius:12, artRadius:8 },
            sunset:     { bg:'#2a0a1a', accent:'#ff6b9d', text:'#ffd6e8', opacity:85, radius:12, artRadius:8 },
            cyberpunk:  { bg:'#0a0014', accent:'#00ffff', text:'#ff00ff', opacity:90, radius:2, artRadius:2 },
            aurora:     { bg:'#001a1a', accent:'#00ffaa', text:'#aaffee', opacity:80, radius:16, artRadius:12 },
            lava:       { bg:'#1a0500', accent:'#ff4400', text:'#ffaa88', opacity:90, radius:4, artRadius:2 },
            mint:       { bg:'#00220a', accent:'#00ff88', text:'#aaffcc', opacity:85, radius:12, artRadius:8 },
            lavender:   { bg:'#1a0a2a', accent:'#aa88ff', text:'#ddccff', opacity:85, radius:16, artRadius:12 },
            crimson:    { bg:'#1a0000', accent:'#ff0044', text:'#ff88aa', opacity:90, radius:6, artRadius:4 },
            gold:       { bg:'#1a1400', accent:'#ffcc00', text:'#ffeeaa', opacity:85, radius:8, artRadius:6 },
            deepocean:  { bg:'#000a1a', accent:'#0088ff', text:'#88ccff', opacity:85, radius:12, artRadius:8 },
            forest:     { bg:'#0a1a00', accent:'#44aa00', text:'#aacc88', opacity:85, radius:8, artRadius:6 },
            bubblegum:  { bg:'#2a0a1a', accent:'#ff44aa', text:'#ffaadd', opacity:85, radius:20, artRadius:16 },
          };
          if (theme !== 'custom' && npPresets[theme]) {
            const p = npPresets[theme];
            w.npBgColor = p.bg; w.np_bg_color = p.bg;
            w.npAccentColor = p.accent; w.np_accent_color = p.accent;
            w.npTextColor = p.text; w.np_text_color = p.text;
            w.npBgOpacity = p.opacity / 100; w.np_bg_opacity = p.opacity / 100;
            w.npRadius = p.radius; w.np_radius = p.radius;
            w.npArtRadius = p.artRadius; w.np_art_radius = p.artRadius;
            w.npTransparent = false;

            // Update UI elements in drawer
            const elBg = document.getElementById('compNpBgColor'); if (elBg) elBg.value = p.bg;
            const elAcc = document.getElementById('compNpAccentColor'); if (elAcc) elAcc.value = p.accent;
            const elTxt = document.getElementById('compNpTextColor'); if (elTxt) elTxt.value = p.text;
            const elOp = document.getElementById('compNpBgOpacity'); if (elOp) elOp.value = p.opacity;
            const elOpVal = document.getElementById('compNpBgOpacityVal'); if (elOpVal) elOpVal.textContent = p.opacity + '%';
            const elRad = document.getElementById('compNpRadius'); if (elRad) elRad.value = p.radius;
            const elRadVal = document.getElementById('compNpRadiusVal'); if (elRadVal) elRadVal.textContent = p.radius + 'px';
            const elArtRad = document.getElementById('compNpArtRadius'); if (elArtRad) elArtRad.value = p.artRadius;
            const elArtRadVal = document.getElementById('compNpArtRadiusVal'); if (elArtRadVal) elArtRadVal.textContent = p.artRadius + 'px';
            const chkTr = document.getElementById('compNpTransparent'); if (chkTr) chkTr.checked = false;
            const rowBg = document.getElementById('compNpBgColorRow'); if (rowBg) rowBg.style.display = 'flex';
            const rowOp = document.getElementById('compNpBgOpacityRow'); if (rowOp) rowOp.style.display = 'flex';
          }
          renderCanvasWidgets();
          saveState();
        });
      }

      // 3. Style Pattern
      const selNpStyle = document.getElementById('compNpStyle');
      if (selNpStyle) {
        selNpStyle.addEventListener('change', () => {
          w.npStyle = selNpStyle.value;
          w.np_style = selNpStyle.value;
          renderCanvasWidgets();
          saveState();
        });
      }

      // 4. Fonts and Colors
      bindField('compNpFontSize', 'npFontSize', 'number', 'px');
      bindField('compNpArtistFontSize', 'npArtistFontSize', 'number', 'px');
      bindField('compNpTimeFontSize', 'npTimeFontSize', 'number', 'px');
      bindField('compNpTextColor', 'npTextColor');
      bindField('compNpAccentColor', 'npAccentColor');

      // 5. Display Toggles
      bindField('compNpShowArt', 'npShowArt', 'checkbox');
      bindField('compNpShowProgress', 'npShowProgress', 'checkbox');
      bindField('compNpScrollTitle', 'npScrollTitle', 'checkbox');
      bindField('compNpSyncMode', 'npSyncMode');

      // 6. Box & Background
      const chkTrans = document.getElementById('compNpTransparent');
      const bgClrRow = document.getElementById('compNpBgColorRow');
      const bgOpRow = document.getElementById('compNpBgOpacityRow');
      if (chkTrans) {
        chkTrans.addEventListener('change', () => {
          w.npTransparent = chkTrans.checked;
          if (bgClrRow) bgClrRow.style.display = chkTrans.checked ? 'none' : 'flex';
          if (bgOpRow) bgOpRow.style.display = chkTrans.checked ? 'none' : 'flex';
          renderCanvasWidgets();
          saveState();
        });
      }
      bindField('compNpBgColor', 'npBgColor');
      bindField('compNpBgOpacity', 'npBgOpacity', 'opacity');
      bindField('compNpRadius', 'npRadius', 'number', 'px');
      bindField('compNpArtRadius', 'npArtRadius', 'number', 'px');
      bindField('compNpArtSize', 'npArtSize', 'number', 'px');
    } else if (w.type === 'ask') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">📊 การตั้งค่าโพลสำรวจ (ASK)</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row" style="flex-direction:column; align-items:flex-start;">
              <span class="comp-field-label" style="margin-bottom:4px;">หัวข้อคำถาม</span>
              <input type="text" class="cwc-input" id="compAskQuestion" value="${w.askQuestion || 'โหวตเลือกอะไรดีในสตรีมนี้?'}" style="width:100%;">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">รูปแบบ Layout</span>
              <select class="cwc-select" id="compAskLayout">
                <option value="vright" ${(w.askLayout || 'vright') === 'vright' ? 'selected' : ''}>แถวเดี่ยวแนวตั้ง (Right / Tower)</option>
                <option value="hband" ${(w.askLayout || 'vright') === 'hband' ? 'selected' : ''}>แถบแนวนอนยาว (Horizontal Band)</option>
                <option value="minimal" ${(w.askLayout || 'vright') === 'minimal' ? 'selected' : ''}>การ์ดมินิมอล (Card Minimal)</option>
              </select>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">การนับถอยหลัง</span>
              <select class="cwc-select" id="compAskCountdownStyle">
                <option value="text" ${(w.askCountdownStyle || 'text') === 'text' ? 'selected' : ''}>แสดงเวลาตัวเลข</option>
                <option value="bar" ${(w.askCountdownStyle || 'text') === 'bar' ? 'selected' : ''}>แถบหลอดเวลาวิ่ง</option>
              </select>
            </div>
            <div style="margin-top:10px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoAskVote" style="width:100%; padding:8px; font-weight:700;">📊 จำลองคะแนนโหวตสด</button>
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'giveaway') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🎁 การตั้งค่าสุ่มแจกรางวัล (Giveaway)</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row">
              <span class="comp-field-label">เวลานับถอยหลัง (วินาที)</span>
              <div class="cwc-slider-wrap">
                <input type="range" class="cwc-slider" id="compGiveawayDuration" min="10" max="120" value="${w.giveawayDuration || 30}">
                <span class="cwc-slider-val" id="compGiveawayDurationVal">${w.giveawayDuration || 30}s</span>
              </div>
            </div>
            <div style="margin-top:10px;">
              <button type="button" class="btn-comp-demo-action" id="btnDemoGiveawayDraw" style="width:100%; padding:8px; font-weight:700;">🎁 ทดสอบเริ่มสุ่มแจกรางวัล</button>
            </div>
          </div>
        </div>
      `;
    } else if (w.type === 'playroom') {
      specificHtml = `
        <div class="comp-card-section">
          <div class="comp-card-header"><span class="comp-card-title">🎮 การตั้งค่า Playroom Interactive</span></div>
          <div class="comp-card-body">
            <div class="comp-field-row" style="flex-direction:column; align-items:flex-start;">
              <span class="comp-field-label" style="margin-bottom:4px;">URL ของ Playroom</span>
              <input type="text" class="cwc-input" id="compPlayroomUrl" value="${w.playroomUrl || 'http://127.0.0.1:8080/playroom-widget'}" style="width:100%;">
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">เปิดใช้งาน Chroma Key</span>
              <label class="cwc-switch">
                <input type="checkbox" id="compPlayroomCkEnabled" ${w.ckEnabled ? 'checked' : ''}>
                <span class="cwc-switch-slider"></span>
              </label>
            </div>
            <div class="comp-field-row">
              <span class="comp-field-label">สีฉากเขียวที่ตัดออก (Chroma)</span>
              <div class="cwc-color-wrap">
                <input type="color" class="cwc-color-pick" id="compPlayroomCkColor" value="${w.ckColor || '#00ff00'}">
              </div>
            </div>
          </div>
        </div>
      `;

    } else if (w.type === 'event_alert') {
      // tests from this widget play its own alert page (only widgets on that page show them)
      document.querySelectorAll('[data-ea-test]').forEach(b => b.addEventListener('click', () => window.BP3EventAlert?.test(b.dataset.eaTest, window.BP3EventAlert.pageOf(w))));
      document.getElementById('compAlertPage')?.addEventListener('change', (e) => { w.alertPage = e.target.value || ''; saveState(); });
      document.getElementById('btnCompOpenAlertStudio')?.addEventListener('click', () => { try { localStorage.setItem('bp3_alert_page_open', window.BP3EventAlert?.pageOf(w) || ''); } catch (_) {} }, true);
      document.getElementById('btnCompOpenAlertStudio')?.addEventListener('click', () => { try { (window.opener && !window.opener.closed && window.opener.openToolWindow ? window.opener : window).openToolWindow('alerts'); } catch (_) { window.openToolWindow?.('alerts'); } });
    } else if (w.type === 'emote_party') {
      bindField('compEpAnimation', 'epAnimation');
      bindField('compEpDuration', 'epDuration', 'number', ' วิ');
      bindField('compEpMaxEmotes', 'epMaxEmotes', 'number', ' ตัว');
      bindField('compEpEmoteSize', 'epEmoteSize', 'number', 'px');
    }
  }


  // Export Profile (JSON download)
  async function exportProfile() {
    let eventAlerts = null;
    try { const r = await fetch('/api/event-alerts/config', { cache: 'no-store' }); if (r.ok) eventAlerts = await r.json(); } catch (_) {}
    try {
      const data = {
        eventAlerts,
        version: '3.0.0',
        exportedAt: new Date().toISOString(),
        pages: state.pages,
        activePageId: state.activePageId,
        canvasWidth: CANVAS_WIDTH, canvasHeight: CANVAS_HEIGHT,
        legacyPlayroomTriggers: state.legacyPlayroomTriggers || [], legacyTools: state.legacyTools || {}, legacyChat: state.legacyChat || {}
      };
      const jsonStr = JSON.stringify(data, null, 2);
      const blob = new Blob([jsonStr], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `broadcast_playroom_profile_${Date.now()}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      if (window.showToast) window.showToast('ส่งออกไฟล์ Profile สำเร็จ');
    } catch (e) {
      alert('ส่งออกไม่สำเร็จ: ' + e);
    }
  }

  // Import Profile (Parse JSON & Auto-Migrate)
  async function importProfile(jsonStr) {
    try {
      const source = typeof jsonStr === 'string' ? JSON.parse(jsonStr) : jsonStr;
      const response = await fetch('/api/composer/normalize', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(source)});
      if(!response.ok) throw new Error('ไฟล์นี้ไม่ใช่ Profile ของ Composer');
      const parsed = await response.json();
      CANVAS_WIDTH = parsed.canvasWidth || 1920;CANVAS_HEIGHT = parsed.canvasHeight || 1080;
      state.pages=parsed.pages.map(page=>({...page,widgets:page.widgets.map(normalizeWidget)}));
      state.activePageId=parsed.activePageId;
      state.legacyPlayroomTriggers=parsed.legacyPlayroomTriggers || [];
      state.legacyTools=parsed.legacyTools || {}; state.legacyChat=parsed.legacyChat || {};
      if(window.applyLegacyToolData)window.applyLegacyToolData(parsed);
      if(source && source.eventAlerts && source.eventAlerts.alerts){
        // alert designs exported with the profile (images uploaded on another PC must be chosen again)
        try{const r=await fetch('/api/event-alerts/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(source.eventAlerts)});if(r.ok){window.BP3_BUS?.emit?.('EVENT_ALERT_CONFIG',{});window.BP3EventAlert?.reloadConfig?.();}}catch(_){}
      }
      renderPageTabs();renderCanvasWidgets();renderLayersList();
      if(!await saveState(true))return false;
      if(window.showToast)window.showToast('นำเข้า Profile เดิมและบันทึกแล้ว');
      return true;
    } catch(error) {
      alert('นำเข้าไฟล์ไม่สำเร็จ: '+error.message);
      return false;
    }
  }

  // Toggle Clean Preview Mode
  function togglePreviewMode() {
    const modal = document.getElementById('win-composer') || document.getElementById('composerStudioModal') || document.querySelector('.composer-window');
    if (!modal) return;
    const isPreview = modal.classList.toggle('preview-clean-mode');
    const btn = document.getElementById('btnCompPreview');
    if (btn) {
      btn.innerHTML = isPreview ? '✏️ แก้ไข' : '👁️ พรีวิว';
      btn.classList.toggle('active', isPreview);
    }
    if (window.showToast) {
      window.showToast(isPreview ? 'เข้าสู่โหมดพรีวิว (ซ่อนเครื่องมือทั้งหมด)' : 'กลับสู่โหมดแก้ไข');
    }
  }

  // Setup Toolbar Events
  function setupToolbarEvents() {
    // Zoom buttons
    document.getElementById('btnCompZoomIn')?.addEventListener('click', () => setZoom(state.zoom + 0.1));
    document.getElementById('btnCompZoomOut')?.addEventListener('click', () => setZoom(state.zoom - 0.1));
    document.getElementById('btnCompZoomFit')?.addEventListener('click', autoFitCanvas);

    // Snap toggle
    const btnSnap = document.getElementById('btnCompSnap');
    if (btnSnap) {
      const paintSnap = () => {
        btnSnap.classList.toggle('active', state.snapGuides);
        btnSnap.setAttribute('aria-pressed', state.snapGuides ? 'true' : 'false');
        btnSnap.textContent = '🧲 Smart Grid';
        btnSnap.title = 'Smart Grid: ลาก/ย่อขยายแล้ววิดเจ็ตจะดูดเข้าหากึ่งกลางจอ ขอบจอ และวิดเจ็ตอื่น พร้อมเส้นสีแดงนำทาง';
      };
      paintSnap();
      btnSnap.addEventListener('click', () => {
        state.snapGuides = !state.snapGuides;
        paintSnap();
        if (!state.snapGuides) clearSnapGuides();
        if (window.showToast) {
          window.showToast(state.snapGuides ? 'เปิด Smart Grid แล้ว' : 'ปิด Smart Grid แล้ว');
        }
      });
    }

    // Background toggle
    document.querySelectorAll('.composer-bg-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.composer-bg-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const mode = btn.dataset.bg;
        const stage = document.getElementById('composerCanvasStage');
        if (stage) {
          stage.className = `composer-canvas-stage bg-${mode}`;
        }
      });
    });

    // Chat appearance chooser stays attached to Composer but renders above clipping.
    const btnChatMenu = document.getElementById('btnCompAddChatMenu');
    const menuChat = document.getElementById('compChatDropdownMenu');
    if (btnChatMenu && menuChat) {
      menuChat.setAttribute('popover','auto');menuChat.setAttribute('role','menu');
      btnChatMenu.setAttribute('aria-haspopup','menu');btnChatMenu.setAttribute('aria-expanded','false');
      const items=[...menuChat.querySelectorAll('.comp-chat-menu-item')];
      items.forEach(item=>{item.tabIndex=0;item.setAttribute('role','menuitem');});
      const close=()=>{if(menuChat.matches(':popover-open'))menuChat.hidePopover();menuChat.style.display='none';btnChatMenu.setAttribute('aria-expanded','false');};
      const open=()=>{const rect=btnChatMenu.getBoundingClientRect(),view=menuChat.ownerDocument.defaultView;menuChat.style.cssText='position:fixed;inset:auto;margin:0;display:block;left:'+Math.max(8,Math.min(rect.left,view.innerWidth-336))+'px;top:'+Math.min(rect.bottom+6,Math.max(8,view.innerHeight-340))+'px;max-height:calc(100vh - 24px);overflow-y:auto';menuChat.showPopover();btnChatMenu.setAttribute('aria-expanded','true');};
      let wasOpen=false;btnChatMenu.addEventListener('pointerdown',()=>{wasOpen=menuChat.matches(':popover-open');});
      btnChatMenu.addEventListener('click',e=>{e.stopPropagation();if(wasOpen || menuChat.matches(':popover-open'))close();else open();wasOpen=false;});
      menuChat.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close();btnChatMenu.focus();}});
      btnChatMenu.addEventListener('keydown',e=>{if(e.key==='ArrowDown'){e.preventDefault();e.stopPropagation();open();items[0]?.focus();}});
      items.forEach((item,index)=>{item.addEventListener('click',e=>{e.stopPropagation();close();checkAndAddWidget('chat',item.dataset.chatMode || 'default');});item.addEventListener('keydown',e=>{if(['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();e.stopPropagation();items[(index+(e.key==='ArrowDown'?1:items.length-1))%items.length].focus();}else if(['Enter',' '].includes(e.key)){e.preventDefault();item.click();}});});
      menuChat.addEventListener('toggle',()=>{btnChatMenu.setAttribute('aria-expanded',String(menuChat.matches(':popover-open')));});
    }

    // Add Widget Buttons (Excluding the chat dropdown trigger)
    document.querySelectorAll('.btn-add-widget').forEach(btn => {
      if (btn.id === 'btnCompAddChatMenu') return;
      btn.addEventListener('click', () => {
        checkAndAddWidget(btn.dataset.widgetType);
      });
    });

    // Align Buttons
    document.querySelectorAll('.composer-btn-align').forEach(btn => {
      btn.addEventListener('click', () => {
        alignWidget(btn.dataset.align);
      });
    });

    // Transform Inspector inputs (clamped to canvas bounds)
    const bindProp = (id, key, minVal) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener('change', () => {
        const widget = getSelectedWidget();
        if (!widget || widget.locked) return;
        const val = parseInt(el.value, 10);
        if (!isNaN(val)) {
          if (key === 'x') {
            widget.x = Math.max(0, Math.min(CANVAS_WIDTH - widget.width, val));
          } else if (key === 'y') {
            widget.y = Math.max(0, Math.min(CANVAS_HEIGHT - widget.height, val));
          } else if (key === 'width') {
            widget.width = Math.max(50, Math.min(CANVAS_WIDTH - widget.x, val));
          } else if (key === 'height') {
            widget.height = Math.max(30, Math.min(CANVAS_HEIGHT - widget.y, val));
          } else {
            widget[key] = Math.max(minVal, val);
          }
          renderCanvasWidgets();
          updateTransformInspector();
          saveState();
        }
      });
    };

    bindProp('compPropX', 'x', 0);
    bindProp('compPropY', 'y', 0);
    bindProp('compPropW', 'width', 50);
    bindProp('compPropH', 'height', 30);
    document.getElementById('compPropScale')?.addEventListener('change', (e) => {
      const widget = getSelectedWidget();
      if (!widget || isFullscreenWidget(widget) || NO_CONTENT_SCALE.has(widget.type)) return;
      const v = Math.max(10, Math.min(1000, parseInt(e.target.value, 10) || 100));
      if (v === 100) delete widget.contentScale; else widget.contentScale = v / 100;
      renderCanvasWidgets();
      updateTransformInspector();
      saveState();
    });

    // Preview Mode Button
    document.getElementById('btnCompPreview')?.addEventListener('click', togglePreviewMode);

    // Export Profile Button
    document.getElementById('btnCompExport')?.addEventListener('click', exportProfile);

    // Import Profile Button & File Input
    const btnImport = document.getElementById('btnCompImport');
    const fileInput = document.getElementById('fileCompImportProfile');
    if (btnImport && fileInput) {
      btnImport.addEventListener('click', () => fileInput.click());
      fileInput.addEventListener('change', (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = (evt) => {
          importProfile(evt.target.result);
          fileInput.value = '';
        };
        reader.readAsText(file);
      });
    }

    // Save Button
    // Passing saveState directly made the click event its `silent` argument, so no confirmation ever showed.
    document.getElementById('btnCompSave')?.addEventListener('click', saveFromButton);

    // Copy OBS URL Button
    document.getElementById('btnCompCopyObs')?.addEventListener('click', copyComposerObsUrl);

    // Test in Browser Button
    document.getElementById('btnCompTestBrowser')?.addEventListener('click', openComposerTestInBrowser);
  }

  // Copy OBS URL
  function copyComposerObsUrl() {
    const host = (window.location.origin && window.location.origin.startsWith('http')) ? window.location.origin : 'http://localhost:8801';
    const activePage = getActivePage();
    const pageIndex = state.pages.findIndex(p => p.id === state.activePageId) + 1;
    const url = `${host}/?p=${pageIndex}`;
    saveState(true);

    const en = !!(window.BP3I18N && window.BP3I18N.lang === 'en');
    const done = () => {
      compBtnDone(document.getElementById('btnCompCopyObs'), en ? '✅ Copied' : '✅ คัดลอกแล้ว');
      compToast(en ? `📋 OBS link for page ${pageIndex} copied: paste it into a Browser Source` : `📋 คัดลอกลิงก์ OBS หน้า ${pageIndex} แล้ว นำไปวางใน Browser Source ได้เลย`, url);
    };
    const fallback = () => {   // no clipboard access: copy through a hidden text box, else show the link to copy by hand
      try {
        const ta = document.createElement('textarea'); ta.value = url; ta.style.cssText = 'position:fixed;opacity:0;left:-9999px';
        document.body.appendChild(ta); ta.select(); const ok = document.execCommand('copy'); ta.remove();
        if (ok) return done();
      } catch (e) { /* fall through */ }
      prompt(en ? 'Copy your OBS link:' : 'คัดลอกลิงก์ OBS ของคุณ:', url);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done).catch(fallback);
    else fallback();
  }

  // Open live test preview in browser
  function openComposerTestInBrowser() {
    const host = (window.location.origin && window.location.origin.startsWith('http')) ? window.location.origin : 'http://localhost:8801';
    const pageIndex = state.pages.findIndex(p => p.id === state.activePageId) + 1;
    const url = `${host}/?p=${pageIndex}&test=1`;
    saveState(true);
    window.open(url, '_blank');
    if (window.showToast) {
      window.showToast(`🧪 เปิดหน้าต่างทดสอบ Overlay (หน้า ${pageIndex}) ในเบราว์เซอร์แล้ว`);
    }
  }

  // Expose Global Helper
  window.initComposerStudio = initComposerStudio;
  window.autoFitCanvas = autoFitCanvas;
  window.renderWidgetInnerHtml = renderWidgetInnerHtml;
  window.isFullscreenWidget = isFullscreenWidget;
  window.openComposerTestInBrowser = openComposerTestInBrowser;
  window.copyComposerObsUrl = copyComposerObsUrl;
  function bindComposerPopoutWindow(popWindow) {
    if (!popWindow || popWindow.closed) return;
    try {
      popWindow.addEventListener('resize', autoFitCanvas);
      popWindow.addEventListener('keydown', handleKeyDown);
      bindSpacebarPanning(popWindow);
      setTimeout(autoFitCanvas, 80);
    } catch (e) {
      console.warn('Could not bind composer popout window:', e);
    }
  }

  window.ComposerStudio = {
    init: initComposerStudio,
    autoFitCanvas: autoFitCanvas,
    bindWindow: bindComposerPopoutWindow,
    selectWidget: selectWidget,
    openWidgetSettings: openWidgetSettings,
    openWidgetCustomizer: openWidgetCustomizer,
    getState: () => state,
    getActivePage: getActivePage,
    state: state,
    addWidget: addWidget,
    checkAndAddWidget: checkAndAddWidget,
    deleteWidget: deleteWidget,
    duplicateWidget: duplicateWidget,
    renderCanvasWidgets: renderCanvasWidgets,
    renderLayersList: renderLayersList,
    updateTransformInspector: updateTransformInspector,
    alignWidget: alignWidget,
    demoManager: ComposerDemoManager,
    moveLayerByOne: moveLayerByOne,
    addNewPage: addNewPage,
    duplicateCurrentPage: duplicateCurrentPage,
    renameCurrentPage: renameCurrentPage,
    deletePage: deletePage,
    switchPage: switchPage,
    exportProfile: exportProfile,
    importProfile: importProfile,
    togglePreviewMode: togglePreviewMode,
    normalizeWidget: normalizeWidget,
    saveState: saveState,
    renderWidgetInnerHtml: renderWidgetInnerHtml,
    isFullscreenWidget: isFullscreenWidget,
    openTestInBrowser: openComposerTestInBrowser,
    copyObsUrl: copyComposerObsUrl
  };
  window.composerStudio = window.ComposerStudio;

  // Auto-init
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initComposerStudio);
  } else {
    initComposerStudio();
  }

})();


// ----------------------------------------------------
// ATTACH REAL-TIME BP3_BUS LISTENERS TO CANVAS STUDIO
// ----------------------------------------------------
function initStudioBusListener() {
  if (document.getElementById('obsCanvasStage') || window._studioBusReady) return;
  if (typeof window === 'undefined') return;
  const bus = window.BP3_BUS;
  if (!bus) {
    setTimeout(initStudioBusListener, 200);
    return;
  }

  
  window._studioBusReady = true;
  bus.on('REPLIE_DISMISS',()=>window.BP3LegacyReplie?.dismiss());
  let _csRandomizerTimer = null;
  let _csRandomizerManager = null;
  bus.on('RANDOMIZER_SPIN', (data) => {
    if (!data) return;
    const isSpin = !data.action || data.action === 'spin';
    const curPage = !isSpin ? null : window.ComposerStudio?.getActivePage?.() || window.ComposerStudio?.state?.pages?.[0];
    if (curPage) {
      curPage.widgets.forEach(w => {
        if (w.type === 'randomizer') {
          const card = document.getElementById(`compRandomizerCard_${w.id}`);
          const res = document.getElementById(`compRandomizerResult_${w.id}`);
          const hint = document.getElementById(`compRandomizerHint_${w.id}`);
          if (card && res) {
            card.style.display = 'block';
            card.style.animation = 'none';
            void card.offsetHeight;
            card.style.animation = 'randCardPopIn 0.35s cubic-bezier(0.16, 1, 0.3, 1)';

            const items = (data.items && data.items.length) ? data.items : ['1', '2'];
            let ticks = 0;
            const timer = setInterval(() => {
              ticks++;
              res.textContent = items[Math.floor(Math.random() * items.length)];
              res.style.color = '#fbbf24';
              if (ticks > 16) {
                clearInterval(timer);
                res.textContent = data.winner || items[0];
                res.style.color = '#38bdf8';
                if (hint) hint.textContent = 'สุ่มสำเร็จ 🎉';
                setTimeout(() => {
                  card.style.display = 'none';
                }, (data.duration || 5) * 1000);
              }
            }, Math.max(2, Math.min(7, Number(data.settings?.spin_duration) || 4)) * 1000 / 17);
          }
        }
      });
    }

    // On-demand overlay inside the Composer canvas only (shared renderer, same as OBS).
    // NEVER attach to document.body in main app window (which would cover Live Chat)!
    const canvas = document.getElementById('composer-canvas');
    if (!canvas || !window.BP3RandomizerVisual) return;
    if (!_csRandomizerManager) {
      _csRandomizerManager = window.BP3RandomizerVisual.createManager({getHost: () => document.getElementById('composer-canvas'), position: 'absolute', id: 'on-demand-randomizer-overlay-cs'});
    }
    const compWin = document.getElementById('win-composer');
    if (compWin && !compWin.classList.contains('active')) { _csRandomizerManager.clear(); return; }
    _csRandomizerManager.handle(data);
  });

  bus.on('ASK_UPDATE', (data) => {
    if(data?.demo && window._liveAskState?.active)return;
    if(!data?.demo)window._liveAskState = data;
    const curPage = window.ComposerStudio?.getActivePage?.() || window.ComposerStudio?.state?.pages?.[0];
    if (curPage) {
      curPage.widgets.forEach(w => {
        if (w.type === 'ask') {
          const panel = document.getElementById(`compAskPanel_${w.id}`);
          const isAskActive = data && data.active === true && (data.phase === 'voting' || data.phase === 'paused' || data.phase === 'ended');
          if (panel) {
            panel.style.display = isAskActive ? 'block' : 'none';
          }
          const qEl = document.getElementById(`compAskQ_${w.id}`);
          if (qEl) qEl.textContent = data.phase === 'ended' ? `🏆 สรุปผล: ${data.question}` : `📊 ${data.question}`;
          const timerEl = document.getElementById(`compAskTimer_${w.id}`);
          if (timerEl) {
            if (data.phase === 'ended') {
              timerEl.textContent = '🏆 สรุปผล';
              timerEl.style.color = '#fbbf24';
            } else if (data.phase === 'paused') {
              timerEl.textContent = '⏸ พักโหวต';
              timerEl.style.color = '#f59e0b';
            } else if (data.remainingSec != null) {
              timerEl.textContent = `⏱ ${data.remainingSec}s`;
              timerEl.style.color = data.remainingSec <= 10 ? '#f43f5e' : '#94a3b8';
            } else {
              timerEl.textContent = '🗳️ โหวตสด';
              timerEl.style.color = '#34d399';
            }
          }
          const listEl = document.getElementById(`compAskChoicesList_${w.id}`);
          if (listEl && data.choices) {
            const isEnded = (data.phase === 'ended');
            const choices = isEnded ? [...data.choices].sort((a,b) => (b.votes || 0) - (a.votes || 0)) : data.choices;
            listEl.innerHTML = choices.map((c, idx) => {
              const isWinner = isEnded && idx === 0 && (c.votes || 0) > 0;
              return `
              <div style="background:${isWinner ? 'rgba(251,191,36,0.15)' : 'rgba(255,255,255,0.05)'}; border:${isWinner ? '1.5px solid #fbbf24' : '1px solid rgba(255,255,255,0.06)'}; border-radius:6px; padding:6px 10px; position:relative; overflow:hidden;">
                <div style="position:absolute; inset:0; width:${c.pct}%; background:${isWinner ? '#f59e0b' : (c.color || '#38bdf8')}; opacity:${isWinner ? '0.35' : '0.25'}; border-radius:6px; transition:width 0.4s ease;"></div>
                <div style="position:relative; z-index:1; display:flex; justify-content:space-between; font-size:12px; font-weight:600; color:#ffffff;">
                  <span>${isWinner ? '👑 ' : ''}${c.label}: ${c.text}</span>
                  <span style="color:${isWinner ? '#fbbf24' : (c.color || '#38bdf8')}; font-weight:700;">${c.pct}% (${c.votes || 0})</span>
                </div>
              </div>
            `;
            }).join('');
          }
        }
      });
    }
  });

  bus.on('GIVEAWAY_UPDATE', (data) => {
    if(data?.demo && window._liveGwState?.active)return;
    if(!data?.demo)window._liveGwState = data;
    window.BP3LegacyGiveaway?.render(data);
  });

  bus.on('REPLIE_ACTION', (data) => {
    if(window.BP3LegacyReplie){window.BP3LegacyReplie.render(data);return;}
    const curPage = window.ComposerStudio?.getActivePage?.() || window.ComposerStudio?.state?.pages?.[window.ComposerStudio?.state?.activePageIndex];
    if (curPage) {
      curPage.widgets.forEach(w => {
        if (w.type === 'character' || w.type === 'avatar' || w.type === 'replie') {
          const bubble = document.getElementById(`compCharBubble_${w.id}`);
          const bubbleText = document.getElementById(`compCharBubbleText_${w.id}`);
          const img = document.getElementById(`compCharImg_${w.id}`);
          if (bubble && bubbleText) {
            bubbleText.textContent = data.text || 'สวัสดีครับ!';
            bubble.style.display = 'block';
            bubble.style.opacity = '1';
            if (img) {
              img.style.transform = 'scale(1.15) translateY(-8px)';
              setTimeout(() => { img.style.transform = 'scale(1)'; }, 350);
            }
            setTimeout(() => {
              bubble.style.opacity = '0';
              setTimeout(() => { bubble.style.display = 'none'; }, 300);
            }, 5000);
          }
        }
      });
    }
  });

  bus.on('PLAYROOM_PLAY_CLIP', (data) => {
    const curPage = window.ComposerStudio?.getActivePage?.() || window.ComposerStudio?.state?.pages?.[window.ComposerStudio?.state?.activePageIndex];
    if (curPage) {
      curPage.widgets.forEach(w => {
        if (w.type === 'playroom') {
          const stage = document.getElementById(`compPlayroomStage_${w.id}`);
          const idle = document.getElementById(`compPlayroomIdle_${w.id}`);
          const title = document.getElementById(`compPlayroomTitle_${w.id}`);
          const tag = document.getElementById(`compPlayroomTag_${w.id}`);
          const bar = document.getElementById(`compPlayroomBar_${w.id}`);
          if (stage && idle && title && tag && bar) {
            title.textContent = data.name;
            tag.textContent = `คำสั่ง ${data.trigger}`;
            idle.style.display = 'none';
            stage.style.display = 'flex';
            bar.style.transition = 'none';
            bar.style.width = '100%';
            setTimeout(() => {
              bar.style.transition = `width ${data.duration || 5}s linear`;
              bar.style.width = '0%';
            }, 50);

            try {
              const audio = new Audio(data.url);
              audio.volume = (data.vol || 80) / 100;
              audio.play().catch(() => {});
            } catch (e) {}

            setTimeout(() => {
              stage.style.display = 'none';
              idle.style.display = 'flex';
            }, (data.duration || 5) * 1000);
          }
        }
      });
    }
  });
}

if (typeof window !== 'undefined') {
  window.addEventListener('DOMContentLoaded', initStudioBusListener);
  setTimeout(initStudioBusListener, 500);
}

// Text marquee: position is a pure function of the wall clock, so the Composer and every OBS window show the letters at the same spot at the same time.
(function(){
  const NAMES = new Set(['compMarqueeRun', 'bp3MarqueeFullRun']);
  function syncMarquee() {
    if (document.hidden) return;
    const now = Date.now();
    document.querySelectorAll('.widget-text-ticker span').forEach(sp => {
      if (!sp.getAnimations) return;
      sp.getAnimations().forEach(a => {
        if (!NAMES.has(a.animationName) || a.playState !== 'running') return;
        const t = a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming() : null;
        const dur = t ? Number(t.duration) : 0;
        if (!(dur > 0) || !isFinite(dur) || (Number(t.delay) || 0) !== 0) return;
        const target = now % dur, cur = (Number(a.currentTime) || 0) % dur, diff = Math.abs(cur - target);
        if (diff > 20 && diff < dur - 20) a.currentTime = target;
      });
    });
  }
  let raf = 0;
  const kick = () => {if (!raf) raf = requestAnimationFrame(() => {raf = 0; syncMarquee();});};
  const start = () => {
    syncMarquee();
    setInterval(syncMarquee, 1000);
    try {new MutationObserver(kick).observe(document.body, {childList: true, subtree: true});} catch (_) {}
  };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
})();
