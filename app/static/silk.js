"use strict";
/* A cloth of real threads. In a plan, 2,000 threads leave the budget, pass through the creators in ribbons as wide as their payments, and each
   ends at one of the 2,000 simulated results. Money handed back is drawn with threads of its own. Lit like silk, added up in high range, toned down once. */
const Silk = (() => {
  const canvas = document.getElementById("silk"), gl = canvas.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "high-performance" });
  const still = matchMedia("(prefers-reduced-motion:reduce)"), lite = matchMedia("(max-width:767px),(pointer:coarse)"), MAX = 12, POINTS = 170;
  const S = { scene: 0, to: 0, calm: 0, calmTo: 0, morph: 1, rew: 0, rewTo: 0, hover: -1, target: 0, real: .5, clock: 0, wipe: 0, pulse: 2, press: 0, pressTo: 0, mx: 0, my: 0, px: 0, py: 0, back: 0, backTo: 0, a: null, b: null, la: null, lb: Array(MAX).fill(400) };
  let W = 1, H = 1, V = 1, tall = 0, fresh = true, N = 0, M = 0, on = true, buf, off = 0, box = { vert: 0, gap: 40, cl: 300, cr: 600, fut: 1100, lo: 700, hi: 300, y0: 300, beam: 500, thick: 60, rest: 700, gut: 16, wide: 60 };
  S.a = S.b = Array.from({ length: MAX + 1 }, (_, i) => i / MAX); S.la = S.lb;
  let draw = () => {}, resize = () => {};
  const flat = () => tall > 0 && box.vert === 1;          // the upright plan on a phone is drawn once in its final shape and then only scrolled, like a picture
  const cover = h => { if (!lite.matches) h = 0; if (h !== tall) { tall = h; resize(); } };          // on a phone the cloth is as tall as the plan and scrolls with the page, so scrolling needs no drawing
  const api = { state: S, supported: !!gl, lite,
    layout(b, jump) { const { lanes, stage, ...rest } = b; cover(stage); Object.assign(box, rest); S.lb = Array.from({ length: MAX }, (_, i) => lanes[Math.min(i, lanes.length - 1)] ?? H / 2); if (jump || S.morph >= 1) S.la = S.lb; draw(); },
    scene(v, calm = 0) { if (!v) cover(0); S.to = v; S.calmTo = calm; draw(); }, hover(i) { S.hover = i; draw(); }, target(v) { S.target = v; draw(); }, visible(v) { on = v; if (!flat() || fresh) draw(); }, scroll(y) { off = tall ? 0 : y; if (!flat()) draw(); },
    plan(shares, outcomes, back) {                                 // shares sum to 1; outcomes are heights 0..1, worst first; back: how much of the returned band to show, 0..1
      let c = 0; const cum = [0]; for (let i = 0; i < MAX; i++) cum.push(c = i < shares.length ? c + shares[i] : 1.0001); cum[shares.length] = 1.0001;
      S.a = S.b; S.b = cum; S.la = S.lb; S.morph = 0; S.rewTo = 0; S.backTo = back;
      if (gl) { const d = new Float32Array(N * 2); for (let i = 0; i < N; i++) { d[2 * i] = buf.now[i]; d[2 * i + 1] = buf.now[i] = i < M ? outcomes[(i * 7919) % outcomes.length] : .5; } gl.bindBuffer(gl.ARRAY_BUFFER, buf.out); gl.bufferData(gl.ARRAY_BUFFER, d, gl.DYNAMIC_DRAW); }
      draw();
    },
    pulse() { if (S.pulse > 1.3) S.pulse = -.3; draw(); },              // one line of light along the cloth
    rewind(y) { S.real = y ?? S.real; S.rewTo = y == null ? 0 : 1; draw(); } };
  if (!gl) { canvas.hidden = true; return api; }
  gl.getExtension("EXT_color_buffer_float"); gl.getExtension("EXT_color_buffer_half_float");
  const VS = `#version 300 es
precision highp float;
layout(location=0) in vec4 a;            // place across the cloth, then three random numbers; the last is above 1 for returned money
layout(location=1) in vec2 o;            // result height in the old and the new plan
uniform vec2 size,mouse; uniform float press,wipe,pulse,t,scene,calm,morph,rew,hover,target,real,narrow,off,back; uniform float view,vert,gap,cl,cr,fut,lo,hi,y0,beam,thick,rest,gut,wide; uniform float ca[13],cb[13],la[12],lb[12];
out vec3 col;
float ease(float x){x=clamp(x,0.,1.);return x*x*x*(x*(x*6.-15.)+10.);}
vec3 dye(float g){
  vec3 c0=vec3(.10,.19,.52),c1=vec3(.36,.52,.86),c2=vec3(.98,.90,.77),c3=vec3(.93,.52,.27),c4=vec3(.60,.22,.10);
  float x=g*4.; return x<1.?mix(c0,c1,x):x<2.?mix(c1,c2,x-1.):x<3.?mix(c2,c3,x-2.):mix(c3,c4,x-3.);
}
bool gone;
vec3 at(float s,float g,float ly,float u,float part,float out_,float k){
  float W=size.x,H=view;
  // one long cloth, turning over itself; when nothing should be spent it lies flat and barely moves
  float w=H*mix(.56,.31,narrow), tw=s*4.1-1.15+.30*sin(t*.16+s*2.4)+(g-.5)*(.75+.35*sin(t*.11+s*3.));
  float mid=H*mix(mix(1.16,.34,ease(s*.97)),mix(1.03,.80,s),narrow)+H*.035*sin(s*5.+t*.21);
  vec3 p0=vec3(mix(-.08,1.08,s)*W+w*.10*sin(tw*1.3), mid+(g-.5)*w*cos(tw)+H*.022*sin(g*11.+s*7.+t*.33), (g-.5)*w*sin(tw)+H*.05*sin(g*7.-s*5.+t*.27));
  float q=(g-.5), turn=.5+.42*sin(s*2.6-.5+t*.06);
  vec3 pc=vec3(mix(-.06,1.06,s)*W, H*mix(.74,.90,narrow)+q*H*.17*turn+H*.016*sin(s*4.+t*.12), q*H*.17*(1.-turn)+H*.02*sin(s*6.+g*3.+t*.15));
  p0=mix(p0,pc,calm);
  // the plan: budget, creators, results
  vec3 p1; float wave=sin(s*6.+t*.35+g*5.), z=mix(34.,20.,narrow)*sin(s*5.+g*4.+t*.2);
  if(vert<.5){
    float end=gone?cr:fut, x=mix(-.02*W,end,s), e1=ease((x+.02*W)/(cl+.02*W)), e2=gone?0.:ease((x-cr)/(fut-cr));
    float y=gone?mix(beam+thick*(.62+g*.5),rest+(g-.5)*gap*.62,e1):mix(beam+(g-.5)*thick,ly+(u-.5)*gap*.84*part,e1);
    p1=vec3(x,mix(y,out_,e2)+wave*3.*(1.-e1)+sin(s*9.+t*.5+a.y*6.)*3.*e2*(1.-e2)*4.,z);
  }else{
    float end=gone?rest:fut, y=mix(y0,end,s), e1=ease((y-y0)/max(cl-y0,1.)), e2=gone?0.:ease((y-cr)/(fut-cr));
    float x=gone?mix(W*.80+g*W*.16,gut+wide*(1.08+g*.22),e1):mix(W*(.06+g*.70),gut+g*wide,e1);
    p1=vec3(mix(x,out_,e2)+wave*1.5*(1.-e1),y,z);
  }
  p1.y-=off;
  return mix(p0,p1,k);
}
// threads part around the pointer, as if combed by a finger
vec3 comb(vec3 p,float k){
  vec2 d=p.xy-mouse; float r=view*.15, near=exp(-dot(d,d)/(r*r));
  return p+vec3(d*vec2(.10,.42)*near*k*(.55+.9*a.y),near*k*view*.05);
}
void main(){
  gone=a.w>1.;
  float s=float(gl_VertexID)/${(POINTS - 1).toFixed(1)}, g=a.x; int L=11; float x0=0.,x1=1.,big=.0001;
  float m=ease(morph*1.35-a.y*.35);
  for(int i=0;i<12;i++){float x=mix(ca[i],cb[i],m),y=mix(ca[i+1],cb[i+1],m); big=max(big,min(y,1.)-min(x,1.)); if(g>=x&&g<y){L=i;x0=x;x1=y;}}
  float u=(g-x0)/max(x1-x0,1e-4), part=(x1-x0)/big, ly=mix(la[L],lb[L],m);
  float k=ease(clamp(scene,0.,1.)*1.4-a.z*.4);
  float h=mix(o.x,o.y,m); bool star=!gone&&a.w<.035; float fall=ease(rew*1.2-.2*a.z);
  if(star) h=mix(h,real+(a.y-.5)*.008,fall);
  float out_=mix(lo,hi,h);
  vec3 p=at(s,g,ly,u,part,out_,k), q=at(s+.004,g,ly,u,part,out_,k), T; float held=press*mix(1.,.22,k); p=comb(p,held); q=comb(q,held); T=normalize(q-p);
  float along=vert<.5?p.x:p.y+off, fan=k*smoothstep(cr,mix(cr,fut,.55),along);
  float shine=pow(sqrt(max(0.,1.-pow(dot(T,normalize(vec3(.35,.75,.55))),2.))),26.), soft=.5+.5*abs(T.z);
  float tint=mix(g,1.-h,fan);
  vec3 c=dye(tint*.96+.02)*(.34+.5*soft)+vec3(1.,.95,.86)*shine*mix(.42,.20,k);
  c*=mix(mix(.24,1.,smoothstep(0.,.75,abs(cos(s*4.1-1.15+.30*sin(t*.16+s*2.4))))),1.,max(k,calm));
  float f=mix(1.,.62,calm);
  f*=mix(1.,mix(.22,1.,step(target,h+.0005)),fan*(1.-fall)); f*=mix(1.,star?3.4:.20,fall*fan);
  float ray=exp(-pow((s-pulse+(a.y-.5)*.10)*8.,2.)); c+=vec3(1.,.93,.82)*ray*.6; f*=1.+ray*.5;
  f*=1.-smoothstep(wipe-.22,wipe,s+a.y*.18);
  if(star) c=mix(c,vec3(1.,.96,.88),fall*fan);
  if(hover>-.5) f*=mix(1.,!gone&&abs(float(L)-hover)<.5?1.9:.14,k);
  // a dark channel behind the creators' names, so every amount can be read
  if(vert<.5) f*=1.-.965*k*smoothstep(cl-26.,cl+6.,along)*(1.-smoothstep(cr-6.,cr+30.,along));
  else{ f*=mix(1.,smoothstep(0.,.09,s),k); if(!gone) f*=1.+1.5*k*exp(-pow((along-ly)/(gap*.75),2.)); }          // on a phone each ribbon lights up beside its own name
  if(gone){ c=mix(c,vec3(.42,.46,.58)*(.5+.6*soft),k); f*=mix(1.,.75*step(fract(a.w),back),k); }
  f*=mix(1.,.45+.55*smoothstep(0.,.12,s),k); f*=1.-.55*k*smoothstep(.955,1.,s); f*=.55+.9*a.z;
  col=c*f*mix(1.,.54,k);
  float d=1.+p.z*(1.-k)/(view*3.2); vec2 mid=vec2(size.x,view)*.5, v=(p.xy-mid)*d+mid;
  gl_Position=vec4(v.x/size.x*2.-1.,1.-v.y/size.y*2.,0.,1.);
}`;
  const FS = `#version 300 es
precision highp float; in vec3 col; uniform float power; out vec4 c; void main(){c=vec4(col*power,1.);}`;
  const VQ = `#version 300 es
void main(){vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);gl_Position=vec4(p,0.,1.);}`;
  const FQ = `#version 300 es
precision highp float; uniform sampler2D x; uniform float veil; out vec4 c;
void main(){vec3 v=texelFetch(x,ivec2(gl_FragCoord.xy),0).rgb*veil; v=1.-exp(-v*1.25); v=pow(v,vec3(.92));
  float n=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453); c=vec4(vec3(.031,.035,.047)+v*.965+(n-.5)/255.,1.);}`;
  const program = (v, f) => { const p = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const h = gl.createShader(k); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(h)); gl.attachShader(p, h); } gl.linkProgram(p); return p; };
  const P = program(VS, FS), Q = program(VQ, FQ), at = {}, u = (p, n) => at[n] ??= gl.getUniformLocation(p, n);
  const va = gl.createVertexArray(), empty = gl.createVertexArray();
  let seed = 11; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  M = innerWidth < 760 ? 1000 : 2000; N = M * 1.25;
  { const d = new Float32Array(N * 4); for (let i = 0; i < N; i++) d.set(i < M ? [(i + rnd()) / M, rnd(), rnd(), rnd()] : [(i - M + rnd()) / (N - M), rnd(), rnd(), 2 + rnd() * .999], i * 4);
    buf = { out: gl.createBuffer(), now: Float32Array.from({ length: N }, () => .1 + .7 * rnd()) }; const b = gl.createBuffer(); gl.bindVertexArray(va);
    gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 0, 0); gl.vertexAttribDivisor(0, 1);
    const o = new Float32Array(N * 2); for (let i = 0; i < N; i++) o[2 * i] = o[2 * i + 1] = buf.now[i];
    gl.bindBuffer(gl.ARRAY_BUFFER, buf.out); gl.bufferData(gl.ARRAY_BUFFER, o, gl.DYNAMIC_DRAW); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 0, 0); gl.vertexAttribDivisor(1, 1); }
  let ms, msb, tex, fb, D = 1, sharp = 1, slow = 0, seen = 0;
  resize = () => {
    if (!lite.matches) tall = 0;
    canvas.style.height = ""; canvas.classList.toggle("scrolls", tall > 0); W = innerWidth; H = V = lite.matches ? canvas.clientHeight : innerHeight;          // 100vh on a phone, which the address bar does not change
    if (tall) { H = Math.max(V, tall); canvas.style.height = H + "px"; }
    D = Math.min(devicePixelRatio || 1, lite.matches ? 1.5 : 2) * (tall ? 1 : sharp); fresh = true; const w = canvas.width = Math.round(W * D), h = canvas.height = Math.round(H * D);
    for (const [x, f] of [[msb, "deleteRenderbuffer"], [ms, "deleteFramebuffer"], [fb, "deleteFramebuffer"], [tex, "deleteTexture"]]) if (x) gl[f](x);
    ms = gl.createFramebuffer(); msb = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, msb); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, Math.min(4, gl.getParameter(gl.MAX_SAMPLES)), gl.RGBA16F, w, h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, ms); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, msb);
    tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, w, h); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0); draw();
  };
  let last = 0, wait = 0, rest = 0;
  function frame(now) {
    wait = 0; if (lite.matches && !fresh && now - last < 30) return draw();          // about 30 frames a second on a phone
    fresh = false; const dt = Math.min((now - last) / 1000, .05), took = now - last; last = now; const quiet = still.matches || flat(), near = (x, y, k) => quiet || Math.abs(x - y) < .0004 ? y : x + (y - x) * (1 - Math.exp(-dt * k));
    if (took > 4 && took < 90) { slow += took; if (++seen === 45) { if (slow / seen > (lite.matches ? 42 : 21) && sharp > .5) { sharp = Math.max(.5, sharp * .8); setTimeout(resize); } slow = seen = 0; } }   // a slower machine gets a softer picture, not a jerky one
    S.wipe = quiet ? 1.5 : Math.min(1.5, S.wipe + dt * (1.6 - S.wipe) * 1.15); S.pulse = quiet ? 2 : Math.min(2, S.pulse + dt * 1.05); S.press = quiet ? 0 : near(S.press, S.pressTo, 4); S.mx = near(S.mx, S.px, 9); S.my = near(S.my, S.py, 9);
    if (!quiet) S.clock += dt; S.scene = near(S.scene, S.to, 3.2); S.calm = near(S.calm, S.calmTo, 2.6); S.back = near(S.back, S.backTo, 3); S.morph = quiet ? 1 : Math.min(1, S.morph + dt / 1.5); if (S.morph === 1) S.la = S.lb; S.rew = quiet ? S.rewTo : S.rew + Math.sign(S.rewTo - S.rew) * Math.min(Math.abs(S.rewTo - S.rew), dt / 1.8);
    gl.bindFramebuffer(gl.FRAMEBUFFER, ms); gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.useProgram(P); gl.bindVertexArray(va);
    const { ...f } = box, small = W < 760; Object.assign(f, { press: S.press, wipe: S.wipe, pulse: S.pulse, t: S.clock + 20, scene: S.scene, calm: S.calm, morph: S.morph, rew: S.rew, hover: S.hover, target: S.target, real: S.real, back: S.back, off, narrow: small ? 1 : 0, power: .30 * (2400 / N) * (V / 900) * (D / 2) * (small ? .55 : 1) });
    for (const k in f) gl.uniform1f(u(P, k), f[k]); gl.uniform1f(u(P, "view"), V); gl.uniform2f(u(P, "size"), W, H); gl.uniform2f(u(P, "mouse"), S.mx, S.my); for (const [k, v] of [["ca", S.a], ["cb", S.b], ["la", S.la], ["lb", S.lb]]) gl.uniform1fv(u(P, k), v);
    gl.drawArraysInstanced(gl.LINE_STRIP, 0, POINTS, N);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, ms); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, fb); gl.blitFramebuffer(0, 0, canvas.width, canvas.height, 0, 0, canvas.width, canvas.height, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.disable(gl.BLEND); gl.useProgram(Q); gl.bindVertexArray(empty); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1f(gl.getUniformLocation(Q, "veil"), 1); gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (on && !quiet && !document.hidden) draw();
  }
  draw = () => { if (!wait && on && (!rest || fresh)) wait = requestAnimationFrame(frame); };
  addEventListener("pointermove", e => { if (e.pointerType !== "mouse") return; S.px = e.clientX; S.py = e.clientY; if (!S.pressTo) { S.mx = S.px; S.my = S.py; S.pressTo = 1; } }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => S.pressTo = 0);
  addEventListener("scroll", () => { if (!lite.matches || flat()) return; clearTimeout(rest); rest = setTimeout(() => { rest = 0; draw(); }, 180); if (wait && !fresh) { cancelAnimationFrame(wait); wait = 0; } }, { passive: true, capture: true });          // still while the page, or a panel over it, is scrolled
  addEventListener("resize", () => { if (!lite.matches || innerWidth !== W) resize(); });          // the address bar changes only the height
  document.addEventListener("visibilitychange", () => draw()); canvas.addEventListener("webglcontextlost", e => { e.preventDefault(); on = false; canvas.hidden = true; }); resize();
  return api;
})();
