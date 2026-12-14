import { Renderer, Mesh, Program, Plane } from '../vendor/ogl/ogl.js';

const vertex = `
attribute vec2 uv,position;
varying vec2 st;
void main(){st=uv;gl_Position=vec4(position*2.,0.,1.);}`;

const fragment = `
precision highp float;
varying vec2 st;
uniform vec2 path[24];
uniform float time,aspect;
uniform int count;
float hash(vec2 p){
  vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
  q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
float noise(vec2 p){
  vec2 i=floor(p),f=fract(p);
  f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
             mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
void main(){
  vec2 scale=vec2(aspect,1.);
  vec2 p=st*scale;
  // Distance to the recent flight path. Older sections spread and dissipate.
  float dist=5., age=1.;
  vec2 delta=vec2(0.);
  for(int i=0;i<23;i++){
    if(i+1>=count) break;
    vec2 a=path[i]*scale, ab=path[i+1]*scale-a;
    float u=clamp(dot(p-a,ab)/max(.000001,dot(ab,ab)),0.,1.);
    vec2 d=p-a-u*ab;
    float r=length(d);
    if(r<dist){dist=r; age=(float(i)+u)/23.;delta=d;}
  }
  float t=time*.18;
  float chop=noise(p*11.+t)+.48*noise(p*27.-t)+.23*noise(p*65.+t);
  float radius=.012+age*.24;
  float front=dist-radius+.033*(chop-.85);
  float decay=1.-smoothstep(.14,1.,age);
  float waves=sin(122.*front)*exp(-17.*abs(front))*decay;
  vec2 n=delta/max(.001,dist);
  vec2 q=p+n*waves*.026+.044*vec2(chop,noise(p*8.-t));
  // Refract a shallow-water caustic pattern through the wake.
  float a=noise(q*6.+t),b=noise(q*9.-t);
  float caustic=pow(max(0.,1.-abs(a-b)),18.);
  vec3 water=mix(vec3(.012,.072,.17),vec3(.015,.66,.7),
                 clamp(.12+.56*st.x+.36*st.y-.22*a+.14*waves,0.,1.));
  water+=vec3(.1,.5,.56)*(.26*caustic+.19*chop+.4*waves);
  float crest=exp(-68.*abs(front));
  float churn=exp(-dist*15.)*exp(-age*3.);
  float spray=noise(p*170.+t*3.);
  float foam=smoothstep(.65,1.3,(crest+churn)*decay*1.5+spray*.6+chop*.14);
  water=mix(water,vec3(.88,1.,1.),foam);
  // A small directional marker follows the leading sample.
  vec2 v=(path[0]-path[1])*scale;
  vec2 dir=normalize(v+vec2(.00001,0.));
  vec2 r=p-path[0]*scale;
  float x=dot(r,dir),y=abs(dot(r,vec2(-dir.y,dir.x)));
  float ship=max(y+.48*x-.014,-x+.55*y-.022);
  water=mix(water,vec3(.02,.085,.12),1.-smoothstep(.003,.006,ship));
  water=mix(water,vec3(.79,1.,.27),1.-smoothstep(0.,.002,ship));
  gl_FragColor=vec4(water,1.);
}`;

export function wake(canvas, motion){
  if(!canvas.getContext('webgl2')) throw new Error('WebGL 2 unavailable');
  const renderer=new Renderer({canvas,depth:false});
  const {gl}=renderer;
  const path=Array(48).fill(0);
  const uniforms={path:{value:path},time:{value:0},aspect:{value:1},count:{value:24}};
  const program=new Program(gl,{vertex,fragment,uniforms,depthTest:false});
  if(!gl.getProgramParameter(program.program,gl.LINK_STATUS)) throw new Error('Shader failed');
  const scene=new Mesh(gl,{geometry:new Plane(gl),program,frustumCulled:false});
  let frame,last=0,lastInput=-Infinity,manual=false,auto=false;
  function point(i,t){
    path[i*2]=.5+.38*Math.sin(t);
    path[i*2+1]=.5+.235*Math.sin(2*t+.6);
  }
  function draw(now){
    const aspect=canvas.clientWidth/canvas.clientHeight;
    if(!aspect) return;
    if(aspect!==uniforms.aspect.value || canvas.width!==Math.round(Math.min(960,canvas.clientWidth*1.2))){
      const w=Math.min(960,canvas.clientWidth*1.2);
      renderer.setSize(Math.round(w),Math.round(w/aspect));
      canvas.style.width='100%';
      canvas.style.height='auto';
      uniforms.aspect.value=aspect;
    }
    uniforms.time.value=now*.001;
    renderer.render({scene});
  }
  function loop(now){
    if(!canvas.closest('dialog').open || document.hidden) return;
    if(now-last>32){
      if(now-lastInput>2800 && !manual && !motion.matches) auto=true;
      if(auto){
        for(let i=0;i<24;i++) point(i,now*.00085-i*.047);
        uniforms.count.value=24;
      }
      draw(now);
      last=now;
    }
    if(!motion.matches && !manual) frame=requestAnimationFrame(loop);
  }
  function steer(e){
    const box=canvas.getBoundingClientRect();
    const x=(e.clientX-box.left)/box.width,y=1-(e.clientY-box.top)/box.height;
    const now=performance.now();
    if(auto || now-lastInput>650){
      uniforms.count.value=1;
      path[0]=x; path[1]=y;
    }
    auto=false;
    lastInput=now;
    if(Math.hypot(x-path[0],y-path[1])>.009 || uniforms.count.value===1){
      path.copyWithin(2,0,46);
      uniforms.count.value=Math.min(24,uniforms.count.value+1);
      path[0]=x; path[1]=y;
    }
    if(manual || motion.matches) draw(now);
  }
  canvas.addEventListener('pointerdown',steer);
  canvas.addEventListener('pointermove',steer);
  function start(paused=false){
    cancelAnimationFrame(frame);
    manual=paused;
    if(!paused){
      for(let i=0;i<24;i++) point(i,.65-i*.047);
      uniforms.count.value=24;
      lastInput=-Infinity;
      auto=!motion.matches;
    }
    draw(performance.now());
    if(!manual && !motion.matches) frame=requestAnimationFrame(loop);
  }
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden && canvas.closest('dialog').open) start(manual);
  });
  return start;
}
