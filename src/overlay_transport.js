(() => {
  'use strict';
  // Pop-out windows share the main window's relay; tell it which window published so the Composer preview isn't sent its own events back.
  try {const main=window.opener?.BP3Transport;if(main){window.BP3Transport={publish(event,payload){main.publish(event,payload,window);}};return;}} catch (_) {}
  if (!/^https?:$/.test(location.protocol)) return;
  const client = (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`);
  let cursor = null, epoch = null, stopped = false;
  const pending = new Map();
  let flushing = null;
  function flush() {
    if (flushing) return flushing;
    flushing = (async () => {
      while (pending.size) {
        // what piled up goes in one request (up to 100 events, well under the relay's 1 MB limit): a burst of chat
        // used to queue one request per message and kept OBS seconds behind
        const batch = []; let bytes = 0;
        for (const item of pending.values()) {
          const n = JSON.stringify(item).length;
          if (batch.length && (batch.length >= 100 || bytes + n > 600000)) break;
          batch.push(item); bytes += n;
        }
        // same 8 s limit: a resend after a timeout is safe, the relay ignores an event id it already has
        const body = batch.length === 1 ? JSON.stringify(batch[0]) : JSON.stringify({items: batch});
        const response = await fetch('/api/overlay/events', {method:'POST',headers:{'Content-Type':'application/json'},body,signal:(typeof AbortSignal !== 'undefined' && AbortSignal.timeout) ? AbortSignal.timeout(8000) : undefined});
        // Always read the reply: an unread reply keeps the request alive in the browser (memory grows).
        try { await response.text(); } catch (_) {}
        if (!response.ok) break;
        batch.forEach((item) => pending.delete(item.id));
      }
    })().finally(() => {flushing = null;});
    return flushing;
  }
  const supported = new Set(['UI_LANG','ASK_UPDATE','GIVEAWAY_UPDATE','CHAT_MESSAGE','CHAT_CLEAR','CHAT_DELETE','RANDOMIZER_SPIN','REPLIE_ACTION','REPLIE_DISMISS','AVATAR_STATE','VIEWERS_UPDATE','DOCK_CONTROL','CANVAS_LAYOUT_SAVED','EVENT_ALERT','EVENT_ALERT_CONFIG','EVENT_ALERT_SPEAK','EVENT_ALERT_START','EVENT_ALERT_SPOKEN','POPUP_INFO']);
  // The Composer pop-out previews the overlay but shares this relay (it never polls): Replie events never reached it.
  function composerWindow() {try {const w=window._popoutWindows&&window._popoutWindows.composer;return w&&!w.closed?w:null;} catch (_) {return null;}}
  // What the Composer preview is missing: the main window draws its own (and server) events into the Composer itself,
  // except Replie; events published by another pop-out (Giveaway, ASK, Replie windows) never reached it.
  // Alerts stay with the OBS page, which times the alert sound and the main window's read-aloud.
  function composerNeeds(item, fromPopout) {
    if (item.event === 'EVENT_ALERT_CONFIG') return true;   // alert settings changed (pages too): the Composer reloads them, nothing plays
    if (String(item.event).startsWith('EVENT_ALERT')) return false;
    return fromPopout || item.event === 'REPLIE_ACTION' || item.event === 'REPLIE_DISMISS' || item.event === 'GACHA_PLAY';
  }
  function deliverTo(w, item) {
    try {
      w.dispatchEvent(new w.CustomEvent('bp3:remote-event', {detail:item}));
      const bus = w.BP3_BUS;
      if (bus && bus.listeners && bus.listeners[item.event]) bus.listeners[item.event].forEach(fn => {try {fn(item.payload);} catch (error) {console.error(error);}});
    } catch (_) {}
  }
  window.BP3Transport = {
    publish(event, payload, source) {
      if (!supported.has(event)) return;
      const item = { id: `${client}:${Date.now()}:${Math.random()}`, client, event, payload };
      pending.set(item.id, item);
      flush().catch(() => {});
      const comp = composerWindow();
      if (comp && comp !== source && composerNeeds(item, !!source && source !== window)) deliverTo(comp, item);

    }
  };
  async function poll() {
    try {
      // Retain failed sends for a bounded retry window, preserving event order.
      if (pending.size > 200) pending.delete(pending.keys().next().value);
      await flush();
      const query = cursor === null ? '' : `?after=${cursor}&epoch=${encodeURIComponent(epoch || '')}`;
      // a reply that never comes must not stop the overlay for good: give up after 8 s and poll again
      const response = await fetch('/api/overlay/events' + query, {cache:'no-store', signal: (typeof AbortSignal !== 'undefined' && AbortSignal.timeout) ? AbortSignal.timeout(8000) : undefined});
      if (!response.ok) { try { await response.text(); } catch (_) {} throw new Error('Overlay relay unavailable'); }
      const data = await response.json();
      epoch = data.epoch;
      cursor = data.cursor;
      for (const item of data.events || []) {
        // A reset snapshot contains old chat, not a new live message.
        if (data.reset && item.event === 'CHAT_MESSAGE') continue;
        if (item.client === client) continue;
        const comp = composerWindow();
        if (comp && composerNeeds(item, false)) deliverTo(comp, item);
        window.dispatchEvent(new CustomEvent('bp3:remote-event', {detail:item}));
        const bus = window.BP3_BUS;
        if (bus && bus.listeners && bus.listeners[item.event]) {
          bus.listeners[item.event].forEach(fn => {try {fn(item.payload);} catch (error) {console.error(error);}});
        }
      }
    } catch (_) {}
    if (!stopped) setTimeout(poll, 250);
  }
  window.addEventListener('pagehide', () => {stopped = true;});
  window.addEventListener('pageshow', () => {if (stopped) {stopped = false;poll();}});
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', poll, {once:true});
  else poll();
})();
