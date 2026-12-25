// The opening of UI v2: the traveller, the shaman and the chief come down by parachute on the words "UI v2",
// dig into them and go in with a torch. Bodies, movements, parachute and tools are the game's own.
import * as T from 'three'
import {boxGeo,makeChute,makeTools,makeFlame,flick} from './props.js'
import {makeHero} from './hero.js'
import {J} from './hero-pose.js'
import {makePeople} from './people.js'

const clamp=(v,a=0,b=1)=>v<a?a:v>b?b:v,mix=(a,b,k)=>a+(b-a)*k,ease=k=>{k=clamp(k);return k*k*(3-2*k)},span=(t,a,b)=>clamp((t-a)/(b-a))
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z)
const hash=(x,y,z=0)=>{const s=Math.sin(x*127.1+y*311.7+z*74.7)*43758.5453;return s-Math.floor(s)}

// ---- The words. One sign is a cell of B metres; the letters are D cells deep. ----
const B=.3,D=6
const GLYPH={
 U:['####.....####','####.....####','####.....####','####.....####','####.....####','####.....####','####.....####','####.....####','####.....####','####.....####','####.....####','#####...#####','#############','.###########.','..#########..'],
 I:['##########','##########','##########','...####...','...####...','...####...','...####...','...####...','...####...','...####...','...####...','...####...','##########','##########','##########'],
 v:['','','','','####.....####','####.....####','####.....####','.####...####.','.####...####.','.####...####.','..####.####..','..####.####..','...#######...','....#####....','....#####....'],
 2:['.###########.','#############','#############','####.....####','.........####','.........####','........#####','......######.','....######...','..######.....','.#####.......','####.........','#############','#############','#############']}
const ROWS=15,WIDTH={U:13,I:10,v:13,2:13}
const LAYOUT={
 wide:[['U',0,0],['I',15,0],['v',31,0],['2',46,0]],
 tall:[['U',0,18],['I',15,18],['v',0,0],['2',15,0]]}

export function makeScene({w,h,tall}){
 const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(w,h);document.body.append(renderer.domElement)
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap
 renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.12
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(30,w/h,.05,900)
 scene.fog=new T.Fog(0xd98a5e,45,190)

 // ---- Evening sky ----
 const sky=new T.Mesh(new T.SphereGeometry(400,32,24),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,fog:false,uniforms:{t:{value:0}},
  vertexShader:'varying vec3 d;void main(){d=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`varying vec3 d;uniform float t;
  float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
  void main(){vec3 n=normalize(d);float y=n.y;
   vec3 c=mix(vec3(.98,.56,.29),vec3(.86,.38,.36),smoothstep(-.02,.12,y));c=mix(c,vec3(.36,.24,.47),smoothstep(.08,.3,y));c=mix(c,vec3(.075,.105,.26),smoothstep(.24,.62,y));
   float s=max(0.,dot(n,normalize(vec3(-.42,.03,-1.))));c+=vec3(1.,.55,.22)*(pow(s,26.)*.55+pow(s,420.)*1.6);
   vec2 g=floor(vec2(atan(n.x,-n.z)*150.,y*200.));float q=h(g);if(q>.985&&y>.2)c+=vec3(.9,.92,1.)*smoothstep(.2,.5,y)*(.45+.4*sin(t*3.+q*900.));
   gl_FragColor=vec4(c,1.);}`}))
 scene.add(sky)
 const ambient=new T.HemisphereLight(0xc3bdf0,0xa8705e,1.7),sun=new T.DirectionalLight(0xffc48a,3.1),rim=new T.DirectionalLight(0xff8a4a,1.3)
 sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.bias=-.0006;sun.shadow.normalBias=.03
 rim.position.set(-14,6,-30);scene.add(ambient,sun,sun.target,rim)

 // ---- Letters ----
 const cells=new Map(),key=(x,y,z)=>x+','+y+','+z,layout=LAYOUT[tall?'tall':'wide']
 const wide=Math.max(...layout.map(([c,x])=>x+WIDTH[c])),x0=-wide*B/2,z0=-D*B/2
 for(const [c,gx,gy] of layout)GLYPH[c].forEach((row,r)=>{for(let i=0;i<row.length;i++)if(row[i]==='#')for(let z=0;z<D;z++)cells.set(key(gx+i,gy+ROWS-1-r,z),{x:gx+i,y:gy+ROWS-1-r,z,c})})
 const has=(x,y,z)=>cells.has(key(x,y,z)),X=i=>x0+(i+.5)*B,Y=i=>(i+.5)*B,Z=i=>z0+(i+.5)*B
 const blocks=new T.InstancedMesh(boxGeo,new T.MeshLambertMaterial(),cells.size+10),dummy=new T.Object3D(),tone=new T.Color()
 blocks.castShadow=blocks.receiveShadow=true;blocks.frustumCulled=false;scene.add(blocks)
 let n=0
 for(const o of cells.values()){
  const topmost=!has(o.x,o.y+1,o.z),second=!topmost&&!has(o.x,o.y+2,o.z),r=hash(o.x,o.y,o.z)
  // Grass on top, a line of soil, then the green stone of the brand, a little darker towards the foot.
  if(topmost)tone.setHex(0x9ad45a).multiplyScalar(.88+.24*r);else if(second&&r>.35)tone.setHex(0x80624a).multiplyScalar(.85+.3*r)
  else tone.setHex(r>.98?0x5eead4:0x12b886).multiplyScalar(.74+.34*r).lerp(new T.Color(0x0b6b57),.42*(1-(o.y%18)/15))
  o.id=n;dummy.position.set(X(o.x),Y(o.y),Z(o.z));dummy.scale.setScalar(B);dummy.updateMatrix();blocks.setMatrixAt(n,dummy.matrix);blocks.setColorAt(n++,tone)
 }
 blocks.count=n
 const zero=new T.Matrix4().makeScale(0,0,0)

 // ---- The land behind: low meadow, wooded hills, all of blocks ----
 const land={}
 {const list=[],G=1.4,seen=tall?34:46
  for(let i=-seen;i<=seen;i++)for(let k=-70;k<=30;k++){
   const x=i*G,z=k*G-1,far=clamp((-z-9)/62),rise=Math.sin(x*.07+1.3)*.5+Math.sin(x*.031+z*.05)*.8+.7
   const y=Math.floor((Math.max(0,rise)*far*3.4+hash(i,k)*.35*(z<-6?1:0))/.7)*.7;list.push([x,y-1.5,z,G,3,G,0x5f8f43,.8+.3*hash(k,i)])
   if(z<-30&&hash(i*3,k*7)>.955){const t=2.2+2.4*hash(k,i*5);list.push([x,y+t*.3,z,.4,t*.8,.4,0x4a3328,1],[x,y+t*.85,z,1.9,1.5,1.9,0x2f5a3a,.8+.4*hash(i,k*3)],[x,y+t*.85+1.1,z,1.2,1,1.2,0x376a41,.9])}}
  const mesh=new T.InstancedMesh(boxGeo,new T.MeshLambertMaterial(),list.length);mesh.receiveShadow=true;mesh.frustumCulled=false;Object.assign(land,{mesh,list})
  list.forEach(([x,y,z,a,b,c,col,k],i)=>{dummy.position.set(x,y,z);dummy.scale.set(a,b,c);dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix);mesh.setColorAt(i,tone.setHex(col).multiplyScalar(k))});scene.add(mesh)}
 // Clouds of blocks, lit from below by the low sun.
 const clouds=new T.Group();scene.add(clouds)
 for(const [x,y,z,s] of [[-26,19,-60,2.2],[17,25,-70,2.8],[34,15,-64,2],[-8,31,-75,2.4],[-40,28,-72,2.6],[6,13,-80,1.8]]){
  const g=new T.Group();for(let i=0;i<9;i++){const m=new T.Mesh(boxGeo,new T.MeshBasicMaterial({color:new T.Color(0xf3a583).lerp(new T.Color(0x8c6a9c),hash(i,x)),transparent:true,opacity:.85}));m.scale.set(s*(1.5+hash(i,1,x)*2),s*(.45+.4*hash(i,2,x)),s);m.position.set((i-4)*s*.85,hash(i,3,x)*s*.7,hash(i,4,x)*s);g.add(m)}
  g.position.set(x,y,z);clouds.add(g)}

 // ---- Where each of the three comes down ----
 const top=(gx,gy,c)=>({x:x0+(gx+c)*B,y:(gy+ROWS)*B})
 const U=layout[0],I=layout[1],two=layout[3],spot={hero:top(I[1],I[2],5),reis:top(U[1],U[2],2),saman:tall?top(U[1],U[2],11):top(two[1],two[2],6.5)}
 // Each hole is two cells wide and four deep; the shaft goes on under the ground.
 const DIG=[.62,1.05,1.48,1.91],STEP=[.3,.6,.9,1.2],TORCH=1.78,holes=[]
 const chipGeo=new T.InstancedMesh(boxGeo,new T.MeshLambertMaterial(),900),chips=[];chipGeo.castShadow=true;chipGeo.frustumCulled=false;chipGeo.count=0;scene.add(chipGeo)
 let seed=1;const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647}
 function burst(x,y,z,num,power,colors,size=.085){for(let i=0;i<num&&chips.length<900;i++){const a=rnd()*6.283,q=.4+rnd()*power;chips.push({x:x+(rnd()-.5)*.5,y,z:z+(rnd()-.5)*.6,vx:Math.cos(a)*q,vy:1.6+rnd()*power*1.5,vz:Math.sin(a)*q+.6,s:size*(.5+rnd()),r:rnd()*6,col:colors[Math.floor(rnd()*colors.length)],age:0,life:.7+rnd()*.7})}}
 const CHIP=[0x12b886,0x0e8f6c,0x8a5f41,0x9ad45a,0x34d399]
 function addHole(s,land,first,drop){
  const gx=Math.round((s.x-x0)/B),hole={...s,land,first,drop,gx,gy:Math.round(s.y/B),step:0};holes.push(hole)
  hole.floor=t=>{let y=0;for(let i=0;i<DIG.length;i++)y+=(STEP[i]-(STEP[i-1]||0))*ease(span(t,hole.first+DIG[i]-.51,hole.first+DIG[i]-.39));return hole.y-y}
  // Walls of the shaft: dark stone with a few embers in it, only seen from above.
  const list=[];for(let gy=hole.gy-1;gy>-34;gy--)for(let a=-2;a<=1;a++)for(let z=0;z<D;z++)if((a===-2||a===1||z===0||z===D-1)&&!has(gx+a,gy,z))list.push([X(gx+a),Y(gy),Z(z),hash(a,gy,z)])
  const wall=new T.InstancedMesh(boxGeo,new T.MeshLambertMaterial(),list.length+30);wall.frustumCulled=false;let m=0
  for(const [x,y,z,r] of list){dummy.position.set(x,y,z);dummy.scale.setScalar(B);dummy.updateMatrix();wall.setMatrixAt(m,dummy.matrix);wall.setColorAt(m++,r>.95?tone.setHex(0x4edea3):tone.setHex(0x5a4b46).multiplyScalar(.6+.6*r))}
  wall.count=m;wall.visible=false;scene.add(wall);hole.wall=wall;return hole
 }
 const STONE=new T.Color(0x6a5850)
 function open(hole,layer){
  // The cells of one layer go; the walls beside them stay.
  for(const dx of [-1,0])for(let z=1;z<D-1;z++){const o=cells.get(key(hole.gx+dx,hole.gy-1-layer,z));if(o&&!o.gone){o.gone=true;blocks.setMatrixAt(o.id,zero)}}
  blocks.instanceMatrix.needsUpdate=true
 }
 // Somebody goes in: the way is free down to the end, and the inside is stone.
 function clear(hole){
  for(const o of cells.values()){const dx=o.x-hole.gx;if(dx<-2||dx>1||o.gone||o.y>=hole.gy)continue
   if(dx>-2&&dx<1&&o.z>0&&o.z<D-1){o.gone=true;blocks.setMatrixAt(o.id,zero)}else if(o.y<hole.gy-1)blocks.setColorAt(o.id,tone.copy(STONE).multiplyScalar(.6+.7*hash(o.x,o.y,o.z)))}
  blocks.instanceMatrix.needsUpdate=blocks.instanceColor.needsUpdate=true
  land.list.forEach(([x,,z],i)=>{if(Math.abs(x-hole.x)<1.1&&Math.abs(z)<1.5)land.mesh.setMatrixAt(i,zero)});land.mesh.instanceMatrix.needsUpdate=true
 }
 const LAND={hero:2.35,reis:2.62,saman:2.9},FIRST={hero:2.95,reis:3.12,saman:3.34},DROP={hero:5.68,reis:5.78,saman:5.9}
 const hole={};for(const k in spot)hole[k]=addHole(spot[k],LAND[k],FIRST[k],DROP[k])
 const support=(x,z,y,t)=>{for(const o of holes)if(Math.abs(x-o.x)<.32&&Math.abs(z)<.62&&y<o.y+1.2)return o.floor(t);for(const o of holes)if(Math.abs(x-o.x)<1.6)return o.y;return -99}

 // ---- The three ----
 const recolor=(g,map)=>g.traverse(m=>{const c=m.geometry?.attributes?.color;if(!c)return;const a=c.array,q=new T.Color();for(let i=0;i<a.length;i+=3){q.setRGB(a[i],a[i+1],a[i+2]);const s={};q.getHSL(s);map(q,s);q.toArray(a,i)}})
 const chute=(paint)=>{const c=makeChute();if(paint)recolor(c.chute,paint);c.chute.traverse(m=>{m.castShadow=true});return c}
 const mine=chute(),tools=makeTools(),root=new T.Group();scene.add(root)
 const man=makeHero(root,{tools,canopy:mine.chute});root.traverse(m=>{if(m.isMesh)m.castShadow=true})
 const state={p:V(spot.hero.x,spot.hero.y+14,0),face:Math.PI,yaw:Math.PI,pitch:.16,fly:null,chute:{open:1,bank:0,flare:0},tool:null,hand:'kaz',swing:0,torch:0,t:0,vy:0,weather:{wind:.25},down:0}
 let clock=0
 state.floorAt=(x,z,y)=>support(x,z,y,clock)
 const people=makePeople({show:o=>scene.add(o),hide:o=>scene.remove(o),floor:(x,z,y)=>support(x,z,y,clock)})
 const folk={reis:people.add('reis',3),saman:people.add('saman',3)}
 for(const k in folk){const a=folk[k];a.x=spot[k].x;a.hold=null;a.air=true;a.anim='parasut';a.heading=Math.PI}
 folk.reis.wing=chute((q,s)=>{if(s.s>.35&&s.l<.62)q.setHSL(s.h>.4?.09:.055,.9,s.h>.4?.2:.52)});folk.saman.wing=chute((q,s)=>{if(s.s>.35&&s.l<.62)q.setHSL(.44,.65,s.h>.4?.17:.42)})
 for(const k in folk)scene.add(folk[k].wing.chute)
 const flame=makeFlame();flame.traverse(m=>{m.castShadow=false});scene.add(flame)
 const lights={hero:new T.PointLight(0xffa24a,0,11,1.5),reis:new T.PointLight(0xffa24a,0,7,1.6),saman:new T.PointLight(0xffa24a,0,7,1.6)};for(const k in lights)scene.add(lights[k])
 const disc=document.createElement('canvas');disc.width=disc.height=128;{const c=disc.getContext('2d'),g=c.createRadialGradient(64,64,0,64,64,64);g.addColorStop(0,'rgba(255,214,140,1)');g.addColorStop(.18,'rgba(255,160,70,.55)');g.addColorStop(.5,'rgba(255,110,40,.14)');g.addColorStop(1,'rgba(255,90,30,0)');c.fillStyle=g;c.fillRect(0,0,128,128)}
 const halo=new T.Sprite(new T.SpriteMaterial({map:new T.CanvasTexture(disc),blending:T.AdditiveBlending,depthWrite:false,transparent:true}));halo.material.map.colorSpace=T.SRGBColorSpace;scene.add(halo)
 // Warm air over a hole somebody has gone into with a torch.
 const beamGeo=new T.CylinderGeometry(.62,.3,2.3,4,1,true);beamGeo.rotateY(Math.PI/4);const beams={}
 for(const k in spot){beams[k]=new T.Mesh(beamGeo,new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,uniforms:{a:{value:0}},vertexShader:'varying float v;void main(){v=uv.y;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying float v;uniform float a;void main(){gl_FragColor=vec4(vec3(1.,.58,.2)*pow(1.-v,1.7)*a,1.);}'}));beams[k].position.set(spot[k].x,spot[k].y+1.1,0);scene.add(beams[k])}

 // ---- One coming down ----
 const fallTime=2.6,HEIGHT=tall?15:12.5
 function glide(k,t){
  const land=LAND[k],u=clamp((land-t)/land),side=k==='hero'?.5:k==='reis'?-1:1
  // Steady sinking, braked just above the ground.
  const y=HEIGHT*Math.pow(u,1.12)*(.86+.14*u),sway=Math.sin(t*2.1+side*1.7)*Math.min(1,u*3)
  return {y,x:side*u*u*(tall?1.2:2.6)+sway*.22,sway,flare:ease(span(t,land-.5,land-.08))}
 }
 function canopyAt(c,t,land,sway,open0=1){
  // After landing the wing loses its air and sinks away behind.
  const k=ease(span(t,land+.02,land+.72));c.chute.visible=t<land+.7
  c.wing.scale.set(1-.35*k,Math.max(.04,1-.93*k),1);c.wing.rotation.set(1.15*k,0,sway*.16);c.wing.position.set(0,-.2*k,.5*k)
 }
 const DT=1/60,struck={hero:0,reis:0,saman:0}
 let was=0
 function tick(t){
  clock=t;const dt=DT
  // The traveller.
  {const L=LAND.hero,g=glide('hero',t),s=spot.hero,h=hole.hero
   if(t<L){state.chute={open:1,bank:-g.sway*.8,flare:g.flare};state.p.set(s.x+g.x,s.y+g.y,0);state.vy=-4}
   else{
    if(state.chute){state.chute=null;state.hit=4.2;burst(s.x,s.y+.05,.1,16,1.5,[0x9ad45a,0x8a5f41])}
    state.p.x=s.x;state.p.z=0;const goes=t-DROP.hero;state.p.y=goes>0?Math.max(s.y-9.5,h.floor(t)-4.6*goes*goes-.6*goes):h.floor(t);state.aloft=goes>.05&&state.p.y>s.y-9.4?goes:0;state.vy=goes>0?-6:0
    const dig=t-FIRST.hero;state.tool=dig>-.35&&dig<TORCH-.05?'kaz':null
    for(let i=0;i<DIG.length;i++)if(was<FIRST.hero+DIG[i]-.62&&t>=FIRST.hero+DIG[i]-.62)state.swing=.26
    state.torch=t>FIRST.hero+TORCH?1:0}
   state.swing=Math.max(0,state.swing-dt);state.t=t;man.pose(state,dt)
   if(t<L){root.rotation.z=g.sway*.1;root.position.x-=Math.sin(g.sway*.1)*-4.5*.35}
   canopyAt(mine,t,L,g.sway);man.apply()}
  // The tribe.
  for(const k in folk){const a=folk[k],L=LAND[k],s=spot[k],h=hole[k],g=glide(k,t),f=FIRST[k]
   a.heading=Math.PI+(k==='reis'?-.3:.3)*(t<L?.4:1)
   if(t<L){a.x=s.x+g.x;a.y=s.y+g.y;a.bank=-g.sway;a.flare=g.flare;a.clock=t}
   else{
    if(a.air){a.air=false;people.play(a,'yere');burst(s.x,s.y+.05,.1,12,1.4,[0x9ad45a,0x8a5f41])}
    const goes=t-DROP[k];a.x=s.x;a.z=0;a.y=goes>0?h.floor(t)-4.6*goes*goes-.6*goes:h.floor(t)
    if(t>L+.42&&t<f+TORCH){a.hold=k==='saman'?'balta':null;people.play(a,'dov')}
    if(t>=f+TORCH){a.hold='mesale';people.play(a,goes>0?'havada':'dur')}
    a.hide=goes>1.2}
   const c=a.wing;c.chute.position.set(a.x,a.y,0);c.chute.rotation.y=a.heading;canopyAt(c,t,L,g.sway)}
  // Every blow takes one layer and throws chips.
  for(const k in spot){const o=hole[k];for(let i=0;i<DIG.length;i++){const at=o.first+DIG[i]-.5;if(was<at&&t>=at){open(o,i);burst(o.x,o.floor(t)+.25,.35,k==='hero'?26:18,2.1,CHIP,.1)}}
   if(was<o.drop-.12&&t>=o.drop-.12){o.falls=true;o.wall.visible=true;for(let i=DIG.length;i<9;i++)open(o,i);burst(o.x,o.y-1.2,.1,24,2.4,CHIP,.1)}}
  for(const k in hole)if(hole[k].falls&&t>=DROP[k]+.3){hole[k].falls=false;clear(hole[k])}
  people.dark=ease(span(t,4.3,5.2))*.8;people.update(dt,null)
  for(const c of chips){c.age+=dt;c.vy-=11*dt;c.x+=c.vx*dt;c.y+=c.vy*dt;c.z+=c.vz*dt;c.r+=dt*7}
  sky.material.uniforms.t.value=t;clouds.position.x=t*.35
  was=t
 }

 // ---- Camera: with them down, close to the digging, over the edge and after the torch ----
 const S=spot.hero,H=(tall?33:15)*B,midY=H/2
 const far=tall?37:31,fov=tall?34:25.5,sky0=spot.hero.y+(tall?15:12.5)
 const path=[// time, eye, look, fov
  [0,V(0,tall?8.5:5,far),V(0,sky0+(tall?2.2:1.4),0),fov],
  [.7,V(0,tall?8.2:4.6,far),V(0,sky0-(tall?1.6:1.4),0),fov],
  [2.45,V(.1,tall?7.4:3.7,far),V(0,midY+(tall?2.6:2.9),0),fov],
  [3.5,V(.3,tall?8.2:3.6,far*.88),V(tall?.3:-.5,midY+(tall?1.9:1.5),0),fov],
  [4.7,V(S.x+.9,S.y+2.1,tall?9:8),V(S.x,S.y+.45,0),fov],
  [5.5,V(S.x+.5,S.y+2.7,tall?5.6:5),V(S.x,S.y+.3,0),fov+4],
  [6.15,V(S.x+.04,S.y+3.0,.6),V(S.x,S.y-6,0),fov+16],
  [6.75,V(S.x,S.y-3.4,.02),V(S.x,S.y-12,0),62],[7.3,V(S.x,S.y-6.9,.0),V(S.x,S.y-14,0),66]]
 const hermite=(get,t)=>{let i=0;while(i<path.length-2&&t>=path[i+1][0])i++;const p=j=>get(path[clamp(j,0,path.length-1)]),T0=j=>path[clamp(j,0,path.length-1)][0],h=T0(i+1)-T0(i),u=clamp((t-T0(i))/h),m=j=>j<=0||j>=path.length-1?0:(p(j+1)-p(j-1))/(T0(j+1)-T0(j-1)),u2=u*u,u3=u2*u;return (2*u3-3*u2+1)*p(i)+(u3-2*u2+u)*h*m(i)+(-2*u3+3*u2)*p(i+1)+(u3-u2)*h*m(i+1)}
 const eye=V(),look=V(),tip=V()
 function shoot(t){
  for(const a of ['x','y','z']){eye[a]=hermite(p=>p[1][a],t);look[a]=hermite(p=>p[2][a],t)}
  camera.fov=hermite(p=>p[3],t);const over=ease(span(t,5.6,6.2));camera.up.set(0,1-over*.999,-over).normalize();camera.position.copy(eye);camera.lookAt(look)
  // The blows are felt a little.
  for(const d of DIG){const q=t-(FIRST.hero+d-.5);if(q>0&&q<.25)camera.position.y+=Math.sin(q*60)*.02*(1-q/.25)*(t>4?1:2)}
  camera.updateProjectionMatrix();sky.position.copy(camera.position)
  sun.target.position.set(0,midY,0);sun.position.set(-13,midY+8,19);const r=tall?13:15;Object.assign(sun.shadow.camera,{left:-r,right:r,top:r,bottom:-r,near:1,far:70});sun.shadow.camera.updateProjectionMatrix()
  // Dusk falls while they dig; then only the torches are left.
  const dusk=ease(span(t,3.3,5.2)),deep=ease(span(t,5.95,6.55));ambient.intensity=mix(1.7,.6,dusk)*(1-.8*deep);sun.intensity=mix(3.1,.75,dusk)*(1-deep);rim.intensity=mix(1.3,.7,dusk)*(1-deep)
  man.spot(J.torch,0,.45,0,tip);const lit=ease(span(t,FIRST.hero+TORCH+.1,FIRST.hero+TORCH+.45)),fl=.86+.14*Math.sin(t*31)*Math.sin(t*17.3)
  flame.position.copy(tip);flick(flame,t*1.3,lit*.27);flame.visible=lit>.02;halo.position.copy(tip).add(V(0,.14,.05));halo.scale.setScalar(mix(mix(1.5,2.2,deep),5.5,ease(span(t,6.75,7.25)))*fl);halo.material.opacity=lit*mix(.75,1,deep);halo.visible=lit>.02;lights.hero.position.copy(tip).add(V(0,.12+.35*deep,.1));lights.hero.position.x=mix(lights.hero.position.x,S.x,.92*deep);lights.hero.position.z=mix(lights.hero.position.z,0,.8*deep);halo.position.x=mix(halo.position.x,S.x+.1,.7*deep);lights.hero.intensity=lit*fl*(5.5+5*deep)
  for(const k in folk){const a=folk[k],on=ease(span(t,FIRST[k]+TORCH,FIRST[k]+TORCH+.4));if(on>0&&!a.hide){const q=people.tip(a);lights[k].position.set(q.x,q.y+.1,q.z+.15)}lights[k].intensity=on*fl*4.5*(1-deep)*(a.hide?0:1)}
  for(const k in beams){const g=ease(span(t,DROP[k],DROP[k]+.35));beams[k].material.uniforms.a.value=g*.3*fl*(1-deep);beams[k].visible=g>0}
  let i=0;for(const c of chips)if(c.age<c.life){dummy.position.set(c.x,c.y,c.z);dummy.rotation.set(c.r,c.r*.7,0);dummy.scale.setScalar(c.s*Math.min(1,(c.life-c.age)*5));dummy.updateMatrix();chipGeo.setMatrixAt(i,dummy.matrix);chipGeo.setColorAt(i++,tone.setHex(c.col))}
  dummy.rotation.set(0,0,0);chipGeo.count=i;chipGeo.instanceMatrix.needsUpdate=true;if(chipGeo.instanceColor)chipGeo.instanceColor.needsUpdate=true
  renderer.render(scene,camera)
 }
 let done=-1
 // Everything is played from the start in fixed steps, so any frame is always the same picture.
 return {END:7.2,frame(t){const want=Math.round(t/DT);while(done<want){done++;tick(done*DT)}shoot(t);return renderer.info.render.triangles}}
}
window.makeScene=makeScene
