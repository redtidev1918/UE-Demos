// One viewport-sized field behind all HTML. No capture or filtering of the video.
import {Renderer, Mesh, Plane, Program} from '../vendor/ogl/ogl.js';

const vertex = `
attribute vec2 position,uv;
varying vec2 st;
void main(){ st=vec2(uv.x,1.-uv.y); gl_Position=vec4(2.*position,0.,1.); }`;

const fragment = `
precision highp float;
varying vec2 st;
uniform vec3 cursor,theme;
uniform vec2 stage;
uniform float t,aspect,pulse;

float gauss(float x){return exp(-x*x);}
float hash(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711,.00584))));}

// A folded sheet of light. The transverse coordinate also drives the fine strands.
vec3 fold(vec2 p,float seed,vec3 a,vec3 b){
  float x=p.x;
  float phi=seed+t*.57;
  float rise=.50+.28*sin(4.5*x+phi)+.14*cos(8.*x-phi*.76+seed);
  float width=.028+.13*abs(sin(5.1*x-phi*.61));
  float d=p.y-rise;
  float f=d/width;
  // Moving tracers travel along the sheet rather than across the footage.
  vec2 lanes=vec2(x*19.-t*4.+seed,f*6.);
  float lane=hash(vec2(floor(lanes.y),seed));
  lanes.x+=lane*18.;
  vec2 cell=fract(lanes)-.5;
  float streak=gauss(cell.y*8.)*gauss(cell.x*(18.-14.*theme.z))
              *smoothstep(.64,.98,hash(floor(lanes)))*gauss(f*.62);
  float shade=clamp(.5+.44*sin(phi+x*6.+f*.73),0.,1.);
  vec3 pigment=mix(a,b,shade);
  float silk=.5+.5*cos(63.*f+4.*sin(f*7.+x*5.-t)+phi);
  float veins=.5+.5*sin(14.*f+sin(6.*x+t)*2.);
  float body=gauss(f-.4)*(.17+.29*veins+.09*silk);
  float rim=.55*gauss(d*80.)+.64*gauss(d*245.);
  float halo=.13*gauss(d*4.5);
  return pigment*(body+rim+halo)+vec3(.36,.56,.7)*rim*rim
         +(pigment+.7)*streak;
}

void main(){
  vec2 p=vec2(st.x,(st.y-stage.x)/stage.y);
  vec2 delta=(st-cursor.xy)*vec2(aspect,1.);
  float reach=exp(-dot(delta,delta)*13.)*cursor.z;
  float front=gauss((length(delta)-pulse*1.55)*9.)*(1.-pulse);
  p+=vec2(delta.y,-delta.x)*(.85*reach+front*.9);
  p.y+=.045*sin(p.x*10.+p.y*5.-t*.8)+.026*cos(p.y*8.-p.x*6.+t);
  vec3 a=theme.x*vec3(.055,.48,1.)+theme.y*vec3(.32,.14,1.)+theme.z*vec3(.92,.04,.23);
  vec3 b=theme.x*vec3(.37,1.,.52)+theme.y*vec3(.12,.93,1.)+theme.z*vec3(1.,.54,.12);
  vec3 c=vec3(.019,.027,.052);
  c+=fold(vec2(p.x,p.y+.40-.38*p.x),.27,a,b);
  c+=fold(vec2(p.x+.1,p.y-.46+.1*p.x),3.25,b,a)*.9;
  c+=fold(vec2(1.-p.x,p.y-1.08),1.8,a,b)*.54;
  // HexKingdom reveals its map grid in the light; RingCraft picks up
  // diagonal speed lines where the pulse crosses the pointer.
  vec2 coord=vec2(st.x*aspect,st.y);
  if(theme.y>.01){
    vec2 grid=vec2(1.,1.73205);
    vec2 h=coord*21.;
    vec2 h1=mod(h,grid)-grid*.5, h2=mod(h+grid*.5,grid)-grid*.5;
    vec2 q=abs(dot(h1,h1)<dot(h2,h2)?h1:h2);
    float edge=max(dot(q,vec2(.5,.866025)),q.x);
    c+=b*smoothstep(.46,.5,edge)*theme.y*(.055+.22*reach+.23*front);
  }
  if(theme.z>.01){
    vec2 hit=vec2(coord.x,coord.y+coord.x*.37);
    float line=gauss((fract(hit.y*92.)-.5)*8.);
    float dash=gauss((fract(hit.x*.9+hash(vec2(floor(hit.y*92.),1.))-t*.6)-.5)*6.);
    c+=b*theme.z*line*dash*(.16+.42*reach+.6*front);
  }
  c+=mix(a,b,st.x)*(.21*reach+.3*front);
  // Protect the title and controls as the waves travel behind them.
  float shade=gauss((p.y-.52)*3.6)*(1.-smoothstep(.18,.52,p.x));
  c*=1.-.72*shade;
  c+=.022*(hash(gl_FragCoord.xy)-.5);
  gl_FragColor=vec4(c,1.);
}`;

export function installFlow(canvas, toggle, initial, motion){
  if (!canvas.getContext('webgl2',{alpha:false,antialias:false})) return;
  const renderer=new Renderer({canvas,alpha:false,depth:false,antialias:false});
  const {gl}=renderer;
  const theme=[0,0,0],cursor=[.55,.46,0];
  theme[initial]=1;
  const uniforms={theme:{value:theme},cursor:{value:cursor},stage:{value:[0,1]},
    t:{value:0},aspect:{value:1},pulse:{value:1}};
  const program=new Program(gl,{vertex,fragment,uniforms,depthTest:false});
  if(!gl.getProgramParameter(program.program,gl.LINK_STATUS)) return;
  const scene=new Mesh(gl,{geometry:new Plane(gl),program,frustumCulled:false});
  const stage=document.querySelector('#stage');
  let enabled=true, target=initial, frame, last=0, moved=-5000, start=-5000;
  let x=.55,y=.46,dirty=true,quality=1,slow=0;
  const dialogs=[...document.querySelectorAll('dialog')];
  const blocked=()=>document.hidden || dialogs.some(dialog=>dialog.open) || !enabled;
  function refresh(){
    const w=innerWidth,h=innerHeight;
    const scale=Math.min(1,Math.sqrt(780000/(w*h)))*quality;
    const width=Math.round(w*scale),height=Math.round(h*scale);
    if(canvas.width!==width || canvas.height!==height){
      renderer.setSize(width,height);
      canvas.style.width=canvas.style.height='100%';
    }
    const box=stage.getBoundingClientRect();
    uniforms.stage.value=[box.top/h,box.height/h];
    uniforms.aspect.value=w/h;
    dirty=false;
  }
  function animate(now){
    if(blocked()) return;
    frame=requestAnimationFrame(animate);
    const dt=now-last;
    if(dt<32 && !dirty) return;
    if(dt>78 && dt<500 && ++slow===8){quality=.62;dirty=true;}
    if(dirty) refresh();
    last=now;
    const ease=1-Math.exp(-Math.min(dt,100)*.008);
    cursor[0]+=(x-cursor[0])*ease;
    cursor[1]+=(y-cursor[1])*ease;
    cursor[2]+=((now-moved<1200?1:0)-cursor[2])*ease;
    for(let i=0;i<3;i++) theme[i]+=((i===target?1:0)-theme[i])*ease*.65;
    uniforms.t.value+=Math.min(dt,70)*.00057;
    uniforms.pulse.value=Math.min(1,(now-start)/900);
    renderer.render({scene});
    if(!document.body.classList.contains('flowing')){
      document.body.classList.add('flowing');
    }
  }
  function resume(){
    cancelAnimationFrame(frame);
    dirty=true;
    if(!blocked()) frame=requestAnimationFrame(animate);
  }
  function disable(){
    enabled=false;
    document.body.classList.remove('flowing');
    toggle.setAttribute('aria-pressed','false');
    resume();
  }
  toggle.hidden=false;
  try { if(localStorage.getItem('portfolio-motion')==='off') disable(); } catch {}
  toggle.onclick=()=>{
    try { localStorage.setItem('portfolio-motion',enabled?'off':'on'); } catch {}
    if(enabled) return disable();
    enabled=true;
    toggle.setAttribute('aria-pressed','true');
    resume();
  };
  canvas.addEventListener('webglcontextlost',()=>{disable();toggle.hidden=true;});
  motion.addEventListener('change',()=>{if(motion.matches)disable();});
  window.addEventListener('pointermove',e=>{
    x=e.clientX/innerWidth;y=e.clientY/innerHeight;moved=performance.now();
  },{passive:true});
  document.addEventListener('visibilitychange',resume);
  window.addEventListener('scroll',()=>dirty=true,{passive:true});
  window.addEventListener('resize',()=>dirty=true);
  new ResizeObserver(()=>dirty=true).observe(stage);
  for(const dialog of dialogs){
    dialog.addEventListener('close',()=>{start=performance.now();resume();});
  }
  resume();
  return i=>{target=i;start=performance.now();};
}
