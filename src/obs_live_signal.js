/* Only inside OBS: OBS tells its browser pages when the stream starts and stops, this passes it on to the app
   (Stream summary). Works without the OBS WebSocket connection. Outside OBS nothing runs. */
(() => {
  const obs = window.obsstudio;
  if (!obs) return;
  let on = null, timer = 0;
  const send = (streaming) => {
    on = streaming; clearInterval(timer);
    if (on) timer = setInterval(post, 30000);   // "still streaming", only during a stream
    post();
  };
  function post() {
    fetch('/api/stream-summary', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: 'signal', streaming: on }) })
      .then((r) => r.text()).catch(() => {});
  }
  window.addEventListener('obsStreamingStarted', () => send(true));
  window.addEventListener('obsStreamingStopped', () => send(false));
  try { obs.getStatus?.((s) => { if (s && typeof s.streaming === 'boolean') send(s.streaming); }); } catch (_) {}
})();
