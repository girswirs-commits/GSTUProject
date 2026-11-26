// Сцены запускаются только после подтверждённого POST /api/bookings/.
let cleanup = () => {};
export function stopDinoAnimation() {
  const stop = cleanup;
  cleanup = () => {};
  stop();
}
export function playDinoAnimation(modal) {
  stopDinoAnimation();
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  if (!modal.open || motion.matches) return;

  // Потомки native dialog уже находятся в top layer. Отдельный popover не нужен.
  const layer = document.createElement('div');
  layer.id = 'dino-layer';
  layer.setAttribute('aria-hidden', 'true');
  layer.innerHTML = '<div id="dino-container"><img src="image/animation/Dino.gif" alt=""></div><div id="final-dino-container" hidden><img src="image/animation/Dino_with_Button.png" alt=""></div>';
  modal.append(layer);
  const dino = layer.querySelector('#dino-container');
  const final = layer.querySelector('#final-dino-container');
  const finalImage = final.querySelector('img');
  const animations = new Set();
  const originalStyle = modal.getAttribute('style');
  let active = true;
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
  };
  motion.addEventListener('change', stopDinoAnimation);
  window.addEventListener('resize', stopDinoAnimation);
  modal.addEventListener('keydown', stopForKeyboard);
  modal.addEventListener('focusin', stopForFocus);
  modal.dataset.bookingAnimation = 'success';
  modal.dataset.dinoPhase = 'loading';

  const animate = (element, frames, duration, easing = 'linear') => {
    const animation = element.animate(frames, {duration, easing, fill:'forwards'});
    animations.add(animation);
    return animation.finished;
  };
  const phase = name => { modal.dataset.dinoPhase = name; };
  async function run() {
    // Не расходуем время сцены на загрузку картинки, особенно на телефоне.
    const finalGif = new Image();
    finalGif.src = 'image/animation/Dino_with_Button.gif';
    await Promise.all([dino.querySelector('img').decode(), finalImage.decode(), finalGif.decode()]);
    if (!active) return;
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
    if (!active) return;
    phase('carry');
    await Promise.all([
      animate(modal, [{left:`${rect.x}px`}, {left:`${outside}px`}], 3000),
      animate(dino, [runFrame(contact), runFrame(contact + outside - rect.x)], 3000)
    ]);
    if (!active) return;
    phase('return');
    dino.classList.add('face-left');
    await Promise.all([
      animate(modal, [{left:`${outside}px`}, {left:`${rect.x}px`}], 2500),
      animate(dino, [runFrame(innerWidth), runFrame(-width)], 2500)
    ]);
    if (!active) return;
    dino.hidden = true;
    final.hidden = false;
    phase('final-enter');
    await animate(final, [{transform:'translateY(calc(100% + 50px))'}, {transform:'translateY(0)'}], 1500, 'ease-out');
    if (!active) return;
    phase('final');
    finalImage.src = finalGif.src;
    await animate(final, [{opacity:1}, {opacity:1}], 2500);
    if (!active) return;
    phase('final-exit');
    await animate(final, [{transform:'translateY(0)'}, {transform:'translateY(calc(100% + 50px))'}], 1500, 'ease-in');
    if (active) stopDinoAnimation();
  }
  // Отмена закрытием окна нормальна; при ошибке картинки остаётся результат API.
  run().catch(() => { if (active) stopDinoAnimation(); });
}
