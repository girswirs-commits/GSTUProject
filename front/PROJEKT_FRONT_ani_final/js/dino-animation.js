// Декоративный сценарий получает только уже подтверждённый результат бронирования.
let cleanup = () => {};
export function stopDinoAnimation() { cleanup(); cleanup = () => {}; }
export function playDinoAnimation(modal, result) {
  stopDinoAnimation();
  if (!modal.open || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const layer=document.createElement('div');layer.id='dino-layer';layer.setAttribute('popover','manual');layer.setAttribute('aria-hidden','true');
  layer.innerHTML='<div id="dino-container"><img src="image/animation/Dino.gif" alt=""></div><div id="final-dino-container"><img src="image/animation/Dino_with_Button.png" alt=""></div>';
  document.body.append(layer);layer.showPopover();
  const dino=layer.querySelector('#dino-container'),final=layer.querySelector('#final-dino-container');
  const timers=[];const later=(fn,delay)=>timers.push(setTimeout(fn,delay));
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  modal.dataset.bookingAnimation='success';
  cleanup=()=>{timers.forEach(clearTimeout);result.getAnimations().forEach(animation=>animation.cancel());layer.remove();delete modal.dataset.bookingAnimation;motion.removeEventListener('change',stopDinoAnimation);};
  motion.addEventListener('change',stopDinoAnimation);
  // Исходные сцены: подбегает, уносит подтверждённую карточку, возвращается справа.
  requestAnimationFrame(()=>{if(layer.isConnected)dino.classList.add('run-to-modal');});
  later(()=>{dino.classList.replace('run-to-modal','run-away');result.animate([{transform:'translateX(0)'},{transform:'translateX(130vw)'},{transform:'translateX(130vw)'},{transform:'translateX(0)'}],{duration:3000,easing:'ease-in-out'});},2000);
  later(()=>{dino.classList.remove('run-away');dino.classList.add('face-left','run-from-right');},5000);
  later(()=>{dino.hidden=true;final.style.display='block';final.classList.add('show-up');final.querySelector('img').src='image/animation/Dino_with_Button.gif';},7500);
  later(()=>final.classList.remove('show-up'),10000);
  later(stopDinoAnimation,11500);
}
