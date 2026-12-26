/* BlocTag UI v2 — Opening film: the characters of Yaban land on the words "UI v2", dig in and light a torch.
   Plays once per device when the app opens on its start page. Shared links open at once. No inline handlers. */
(function (global) {
  'use strict';

  const KEY = 'locktrace_uiv2_intro_v1';
  const doc = global.document;
  const root = doc.getElementById('v2-intro');
  const film = root && root.querySelector('video');
  if (!film) return;

  const WAIT_MS = 3500;   // A slow connection never holds up the wallet.
  const LEAVE_MS = 750;   // As long as the opening in v2-app.css.
  const LONGEST_MS = 12000;
  let open = false, timer = 0, lastFocus = null;

  const seen = () => { try { return global.localStorage.getItem(KEY) === '1'; } catch (_) { return true; } };
  const remember = () => { try { global.localStorage.setItem(KEY, '1'); } catch (_) { /* It may play again next time. */ } };
  const matches = query => Boolean(global.matchMedia && global.matchMedia(query).matches);
  const after = (ms, task) => { global.clearTimeout(timer); timer = global.setTimeout(task, ms); };
  // While the film covers the app, nothing behind it can be reached by keyboard or screen reader.
  const lockApp = on => { const shell = doc.querySelector('.v2-shell'); if (shell) shell.inert = on; };

  function close() {
    if (!open) return;
    open = false;
    global.clearTimeout(timer);
    root.hidden = true;
    root.classList.remove('leaving');
    film.pause();
    film.removeAttribute('src');
    film.load();
    lockApp(false);
    if (lastFocus && lastFocus.isConnected) lastFocus.focus({ preventScroll: true });
    lastFocus = null;
  }

  function leave() {
    if (!open || root.classList.contains('leaving')) return;
    film.pause();
    root.classList.add('leaving');
    lockApp(false);
    after(LEAVE_MS, close);
  }

  function play() {
    if (open) return;
    open = true;
    lastFocus = doc.activeElement && doc.activeElement !== doc.body ? doc.activeElement : null;
    root.hidden = false;
    lockApp(true);
    root.focus({ preventScroll: true });
    after(WAIT_MS, close);
    film.muted = true;
    film.src = '/uiv2/media/intro-' + (matches('(min-aspect-ratio: 5/4)') ? 'wide' : 'tall') + '.mp4?v=1';
    const started = film.play();
    if (started && started.catch) started.catch(close);
  }

  film.addEventListener('playing', () => { if (open) { remember(); after(LONGEST_MS, leave); } });
  film.addEventListener('ended', leave);
  film.addEventListener('error', () => { if (film.hasAttribute('src')) close(); });
  root.addEventListener('click', leave);
  doc.addEventListener('keydown', ev => {
    if (!open || !['Escape', 'Enter', ' '].includes(ev.key)) return;
    ev.preventDefault();
    ev.stopPropagation();
    leave();
  }, true);
  doc.addEventListener('visibilitychange', () => { if (doc.hidden) close(); });
  doc.addEventListener('DOMContentLoaded', () => { if (open && !root.classList.contains('leaving')) lockApp(true); });

  global.LTv2Intro = { play };

  const ua = String((global.navigator && global.navigator.userAgent) || '');
  const isMob = /iPhone|iPad|iPod|Android|IEMobile|Opera Mini|Mobile Safari/i.test(ua) || (/\bMacintosh\b/i.test(ua) && Number((global.navigator && global.navigator.maxTouchPoints) || 0) > 1);
  const isStandalone = matches('(display-mode: standalone)') || matches('(display-mode: fullscreen)') || Boolean(global.navigator && global.navigator.standalone === true);
  const mobileBrowser = Boolean(isMob && !isStandalone);
  const page = String(global.location.hash || '').replace(/^#/, '');
  const saveData = Boolean(global.navigator.connection && global.navigator.connection.saveData);
  if (!mobileBrowser && ['', 'home', 'wallet'].includes(page) && !seen() && !saveData && !doc.hidden && !matches('(prefers-reduced-motion: reduce)')) play();
})(window);
