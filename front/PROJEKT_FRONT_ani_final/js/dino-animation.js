// Успех и подтверждённая API блокировка имеют разные декоративные сцены.
let cleanup = () => {};
export function stopDinoAnimation() {
  const stop = cleanup;
  cleanup = () => {};
  stop();
}
function createScene(modal, kind, onComplete = () => {}) {
  stopDinoAnimation();
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  if (!modal.open || motion.matches) { onComplete(); return null; }

  // Потомки native dialog уже находятся в top layer. Отдельный popover не нужен.
  const layer = document.createElement('div');
  layer.id = 'dino-layer';
  layer.setAttribute('aria-hidden', 'true');
  layer.innerHTML = kind === 'success'
    ? '<div id="dino-container"><img src="image/animation/Dino.gif" alt=""></div>'
    : '<div id="final-dino-container"><img src="image/animation/Dino_with_Button.png" alt=""></div>';
  modal.append(layer);
  const animations = new Set();
  const originalStyle = modal.getAttribute('style');
  let active = true;
  const resources = [];
  const stopForKeyboard = event => { if (event.key === 'Tab') stopDinoAnimation(); };
  const stopForFocus = () => stopDinoAnimation();
  cleanup = () => {
    active = false;
    animations.forEach(animation => animation.cancel());
    layer.remove();
    if (originalStyle === null) modal.removeAttribute('style');
    else modal.setAttribute('style', originalStyle);
    delete modal.dataset.bookingAnimation;
    delete modal.dataset.dinoPhase;
    motion.removeEventListener('change', stopDinoAnimation);
    window.removeEventListener('resize', stopDinoAnimation);
    modal.removeEventListener('keydown', stopForKeyboard);
    modal.removeEventListener('focusin', stopForFocus);
    resources.forEach(url => URL.revokeObjectURL(url));
    onComplete();
  };
  motion.addEventListener('change', stopDinoAnimation);
  window.addEventListener('resize', stopDinoAnimation);
  modal.addEventListener('keydown', stopForKeyboard);
  modal.addEventListener('focusin', stopForFocus);
  modal.dataset.bookingAnimation = kind;
  modal.dataset.dinoPhase = 'loading';

  const animate = (element, frames, duration, easing = 'linear') => {
    const animation = element.animate(frames, {duration, easing, fill:'forwards'});
    animations.add(animation);
    return animation.finished;
  };
  const phase = name => { modal.dataset.dinoPhase = name; };
  return {layer, animate, phase, resources, get active() { return active; }};
}

export function playDinoAnimation(modal) {
  const scene = createScene(modal, 'success');
  if (!scene) return;
  const {layer, animate, phase} = scene;
  const dino = layer.querySelector('#dino-container');
  async function run() {
    await dino.querySelector('img').decode();
    if (!scene.active) return;
    const rect = modal.getBoundingClientRect();
    // left двигает настоящее окно. transform сделал бы его containing block
    // для fixed-сцены и увёз бы вместе с окном самого динозавра.
    Object.assign(modal.style, {left:`${rect.x}px`, top:`${rect.y}px`, right:'auto', bottom:'auto', margin:'0', width:`${rect.width}px`, boxSizing:'border-box'});
    const width = dino.getBoundingClientRect().width;
    const contact = rect.x + 24 - width * .9;
    const outside = innerWidth + width;
    const runFrame = x => ({transform:`translate(${x}px, -50%)`});
    phase('approach');
    await animate(dino, [runFrame(-width), runFrame(contact)], 2000, 'ease-in');
    if (!scene.active) return;
    phase('carry');
    await Promise.all([
      animate(modal, [{left:`${rect.x}px`}, {left:`${outside}px`}], 3000),
      animate(dino, [runFrame(contact), runFrame(contact + outside - rect.x)], 3000)
    ]);
    if (!scene.active) return;
    phase('return');
    dino.classList.add('face-left');
    await Promise.all([
      animate(modal, [{left:`${outside}px`}, {left:`${rect.x}px`}], 2500),
      animate(dino, [runFrame(innerWidth), runFrame(-width)], 2500)
    ]);
    if (scene.active) stopDinoAnimation();
  }
  // Отмена закрытием окна нормальна; при ошибке картинки остаётся результат API.
  run().catch(() => { if (scene.active) stopDinoAnimation(); });
}

// В исходном GIF 10 кадров по 30 ms, без loop-extension.
const BUTTON_PRESS_MS = 300;
export function playBlockedDinoAnimation(modal, onComplete) {
  const scene = createScene(modal, 'blocked', onComplete);
  if (!scene) return;
  const {layer, animate, phase, resources} = scene;
  const final = layer.querySelector('#final-dino-container');
  const image = final.querySelector('img');
  async function run() {
    // Загружаем байты заранее, но не запускаем однократный GIF за пределами экрана.
    const response = await fetch('image/animation/Dino_with_Button.gif');
    if (!response.ok) throw new Error('Dino image unavailable');
    const blob = await response.blob();
    await image.decode();
    if (!scene.active) return;
    phase('blocked-enter');
    await animate(final, [{transform:'translateY(calc(100% + 50px))'}, {transform:'translateY(0)'}], 1500, 'ease-out');
    if (!scene.active) return;
    // Новый URL на каждую попытку перезапускает одноразовый GIF из браузерного кеша.
    const url = URL.createObjectURL(blob);
    resources.push(url);
    image.src = url;
    await image.decode();
    if (!scene.active) return;
    phase('blocked-press');
    await animate(final, [{opacity:1}, {opacity:1}], BUTTON_PRESS_MS);
    if (scene.active) stopDinoAnimation();
  }
  // При отмене, reduced-motion или ошибке картинки запрет остаётся доступен.
  run().catch(() => { if (scene.active) stopDinoAnimation(); });
}
