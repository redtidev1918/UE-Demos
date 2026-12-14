import { Renderer, Mesh, Plane, Program, Texture } from '../vendor/ogl/ogl.js';

// Three diagonal cuts echo the brand. Blur only the moving fronts.
const vertex = `
attribute vec2 uv, position;
varying vec2 st;
void main(){
  st = uv;
  gl_Position = vec4(position*2.,0.,1.);
}`;
const fragment = `
precision highp float;
uniform sampler2D previous, nextImage;
uniform vec2 cropA, cropB;
uniform float progress;
varying vec2 st;
void main(){
  float x = st.x - .17*(st.y-.5);
  float edge = 1.46*progress-.23-x;
  float k = smoothstep(-.115,-.095,edge)*.24
          + smoothstep(-.014,.014,edge)*.52
          + smoothstep(.095,.115,edge)*.24;
  vec2 offset = vec2(k*(1.-k)*.14,0.);
  vec3 color = vec3(0.);
  for(int i=0;i<5;i++){
    vec2 uv = st-.5 + offset*(float(i)*.5-1.);
    vec3 a = texture2D(previous,uv*cropA+.5).rgb;
    vec3 b = texture2D(nextImage,uv*cropB+.5).rgb;
    color += mix(a*a,b*b,k)*.2;
  }
  gl_FragColor = vec4(sqrt(color),1.);
}`;

export function createTransition(canvas) {
  if (!canvas.getContext('webgl2')) return;
  const renderer = new Renderer({canvas,depth:false});
  const {gl} = renderer;
  const uniforms = {
    previous:{value:new Texture(gl)}, nextImage:{value:new Texture(gl)},
    cropA:{value:[1,1]}, cropB:{value:[1,1]}, progress:{value:0}
  };
  const program = new Program(gl,{vertex,fragment,uniforms,depthTest:false});
  if (!gl.getProgramParameter(program.program,gl.LINK_STATUS)) return;
  const scene = new Mesh(gl,{geometry:new Plane(gl),program,frustumCulled:false});
  let frame;
  function stop(){
    cancelAnimationFrame(frame);
    canvas.hidden = true;
  }
  canvas.addEventListener('webglcontextlost',stop);
  document.addEventListener('visibilitychange',stop);
  return (from,to,animate) => {
    stop();
    const {clientWidth:w,clientHeight:h} = canvas.parentElement;
    if (!animate || w<700 || !from.naturalWidth || !to.naturalWidth || gl.isContextLost()) return;
    const width = Math.min(w,1100);
    renderer.setSize(width,Math.round(width*h/w));
    canvas.style.width = canvas.style.height = '100%';
    function crop(img){
      const ratio = w/h*img.naturalHeight/img.naturalWidth;
      return [Math.min(1,ratio),Math.min(1,1/ratio)];
    }
    uniforms.previous.value.image = from;
    uniforms.nextImage.value.image = to;
    uniforms.cropA.value = crop(from);
    uniforms.cropB.value = crop(to);
    let start;
    function draw(now){
      start ??= now;
      const t = (now-start)/420;
      if (t>=1) return stop();
      uniforms.progress.value = t*t*(3-2*t);
      renderer.render({scene});
      canvas.hidden = false;
      frame = requestAnimationFrame(draw);
    }
    draw(performance.now());
    start = undefined;
  };
}
