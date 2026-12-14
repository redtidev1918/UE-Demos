// Paper Shaders, Mesh Gradient — https://shaders.paper.design/mesh-gradient
import {ShaderMount, meshGradientFragmentShader, getShaderColorFromString} from '../vendor/paper-shaders/mesh.js';

export function mount(reduce, modal) {
  const layer = document.querySelector('#ambient');
  const controls = document.querySelector('#motion-control');
  const button = controls.querySelector('button');
  const colors = ['#192c4d','#6a9ebc','#091731','#434478','#83afc3','#0d1633'];
  if (reduce.matches) return;
  const mesh = new ShaderMount(layer, meshGradientFragmentShader, {
    u_originX:.5, u_originY:.5, u_scale:1.1, u_rotation:25,
    u_offsetX:0, u_offsetY:0, u_fit:2, u_worldWidth:0, u_worldHeight:0,
    u_colors:colors.map(color => getShaderColorFromString(color)), u_colorsCount:colors.length,
    u_distortion:.52, u_swirl:.4, u_grainMixer:.04, u_grainOverlay:.085,
  }, {alpha:false, antialias:false}, 0, 6200, 1, 195000);
  let paused = false;
  try { paused = localStorage.getItem('portfolio-motion') === 'off'; } catch {}
  function update() {
    const still = paused || reduce.matches;
    mesh.setSpeed(still || modal.open || document.hidden ? 0 : .17);
    controls.hidden = reduce.matches;
    button.textContent = still ? '▶' : 'Ⅱ';
    button.title = still ? '播放背景动画' : '暂停背景动画';
    button.setAttribute('aria-label', button.title);
  }
  button.onclick = () => {
    paused = !paused;
    try { localStorage.setItem('portfolio-motion', paused ? 'off' : 'on'); } catch {}
    update();
  };
  new MutationObserver(update).observe(modal,{attributes:true,attributeFilter:['open']});
  reduce.addEventListener('change',update);
  document.addEventListener('visibilitychange',update);
  update();
}
