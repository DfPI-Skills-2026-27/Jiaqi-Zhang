import encounter_activate as encounter

hand_exhibit = r'''
<style>
#hand-entry, #hand-gallery button {
  color: #eee6d2; background: #1a241e; border: 1px solid #b9a57880;
  padding: 8px 13px; font: inherit; cursor: pointer; border-radius: 3px;
}
#hand-gallery {
  position: fixed; inset: 0; width: 100%; height: 100%; max-width: none;
  max-height: none; margin: 0; padding: 0; border: 0;
  background: #0b110e; color: #f1e8d7; overflow: hidden;
}
#hand-stage { position: absolute; inset: 0; width: 100%; height: 100%; }
#hand-bar {
  position: absolute; inset: 0 0 auto; z-index: 2; display: flex;
  flex-wrap: wrap; align-items: center; gap: 10px; padding: 16px 22px;
  background: linear-gradient(#0b110e, transparent);
}
#hand-bar strong { margin-right: auto; font: 23px Georgia, serif; }
#hand-info {
  position: absolute; bottom: 18px; left: 20px; right: 155px;
  margin: 0; z-index: 2; font-size: 13px;
}
#hand-camera {
  position: absolute; bottom: 16px; right: 16px; z-index: 2;
  width: 124px; border: 1px solid #b9a57880; transform: scaleX(-1);
}
.hand-picture {
  position: absolute; z-index: 1; top: 20%; width: min(30vw, 360px);
  height: 59%; margin: 0; background: #101712; padding: 8px;
  border: 1px solid #b9a578aa; box-shadow: 0 14px 55px #000a;
  animation: hand-reveal .25s ease-out;
}
.hand-picture img { width: 100%; height: 100%; object-fit: contain; }
@keyframes hand-reveal { from { opacity: 0; transform: scale(.8); } }
#hand-left { left: 5%; }
#hand-right { right: 5%; }
</style>

<dialog id="hand-gallery" aria-label="Encounter hand-controlled gallery">
  <canvas id="hand-stage"></canvas>
  <div id="hand-bar">
    <strong>Encounter</strong>
    <button id="hand-enable" type="button">Enable camera</button>
    <button id="hand-next" type="button">Next 10</button>
    <button id="hand-close" type="button">Back to gallery</button>
  </div>
  <figure class="hand-picture" id="hand-left" hidden><img alt=""></figure>
  <figure class="hand-picture" id="hand-right" hidden><img alt=""></figure>
  <p id="hand-info" role="status">Enable the camera to control the gallery.</p>
  <video id="hand-camera" autoplay playsinline muted hidden></video>
</dialog>

<script>
(() => {
  const byId = id => document.getElementById(id);
  const gallery = byId('hand-gallery'), canvas = byId('hand-stage');
  const video = byId('hand-camera'), toggle = byId('hand-enable');
  const status = byId('hand-info'), ctx = canvas.getContext('2d');
  const entry = document.createElement('button');
  entry.id = 'hand-entry';
  entry.type = 'button';
  entry.textContent = 'Hand Control';
  document.querySelector('header').append(entry);

  const palette = ['#e9dbac','#cba56d','#ece3cb','#789b90','#b46e57','#7892ae'];
  const sprites = palette.map(color => {
    const tile = document.createElement('canvas');
    tile.width = tile.height = 48;
    const pen = tile.getContext('2d');
    const light = pen.createRadialGradient(17,15,1,24,24,24);
    light.addColorStop(0,'#fff9e6');
    light.addColorStop(.32,color);
    light.addColorStop(.75,color);
    light.addColorStop(1,'#101410');
    pen.fillStyle = light;
    pen.beginPath();
    pen.arc(24,24,23,0,Math.PI*2);
    pen.fill();
    return tile;
  });

  let index = 0, deck = [], catalogue = [], cards = [];
  let stream, recognizer, pending = false, generation = 0, animation;
  let yaw = 0, spread = 0, targetYaw = 0, targetSpread = 0;
  let lastCheck = 0, lastVideo = -1, held = new Set(), lastPinch = {};
  let width = 1, height = 1;
  const balls = [];

  function ball(x,y,z) {
    const a = Math.random()*Math.PI*2;
    const d = .5+Math.random()*1.9;
    balls.push({
      x,y,z, dx:Math.cos(a)*d, dy:Math.sin(a)*d*.65,
      dz:(Math.random()-.5)*2.6, r:.85+Math.random()*2.3,
      color:Math.random()<.86 ? Math.floor(Math.random()*3) : 3+Math.floor(Math.random()*3),
      phase:Math.random()*Math.PI*2
    });
  }
  function box(n,cx,cy,cz,w,h,d) {
    for (let i=0; i<n; i++)
      ball(cx+(Math.random()-.5)*w,cy+(Math.random()-.5)*h,cz+(Math.random()-.5)*d);
  }

  // Steps, wings, roof, triangular pediment and rows of stone columns.
  for (let i=0; i<4; i++) box(105,0,-1.35+i*.13,0,6.8-i*.35,.10,2.1-i*.20);
  for (const side of [-1,1]) box(245,side*2.53,-.30,.13,1.65,1.55,1.16);
  box(230,0,.68,.02,6.55,.21,1.55);
  box(125,0,-.26,-.55,3.5,1.6,.18);
  for (let col=0; col<8; col++) {
    for (let i=0; i<90; i++) {
      const a=Math.random()*Math.PI*2;
      ball((col-3.5)*.48+.08*Math.cos(a),-.93+Math.random()*1.52,.67+.08*Math.sin(a));
    }
  }
  for (let i=0; i<220; i++) {
    const x=(Math.random()-.5)*4.1;
    ball(x,.81+Math.random()*.62*(1-Math.abs(x)/2.05),.69+Math.random()*.10);
  }

  function shuffle(items) {
    const out = items.slice();
    for (let i=out.length-1;i>0;i--) {
      const j=Math.floor(Math.random()*(i+1));
      [out[i],out[j]]=[out[j],out[i]];
    }
    return out;
  }

  async function nextBatch() {
    if (!catalogue.length) {
      const response = await fetch('/catalog');
      if (!response.ok) throw Error('Could not load the catalogue');
      catalogue = await response.json();
      deck = shuffle(catalogue);
    }
    if (catalogue.length < 10) throw Error('The catalogue needs at least ten works.');
    const batch = deck.slice(index,index+10);
    index += batch.length;
    if (batch.length < 10) {
      const used = new Set(batch.map(work=>work.id));
      deck = shuffle(catalogue.filter(work=>!used.has(work.id)));
      index = 10-batch.length;
      batch.push(...deck.slice(0,index));
    }
    cards = batch.map((work,i) => {
      const image = new Image();
      image.src = work.image;
      const a = i*Math.PI*2/10 + (Math.random()-.5)*.42;
      return {work,image,x:Math.cos(a)*(2.2+Math.random()*1.2),
              y:Math.sin(a)*(1.05+Math.random()*.55),z:(Math.random()-.5)*2.6};
    });
    byId('hand-left').hidden = byId('hand-right').hidden = true;
  }

  function project(x,y,z) {
    const a = x*Math.cos(yaw)+z*Math.sin(yaw);
    const depth = -x*Math.sin(yaw)+z*Math.cos(yaw);
    const ratio = 8/(8-depth*.72);
    const size = Math.min(width/10.8,height/5.7);
    return {x:width*.5+a*size*ratio,y:height*.51-y*size*ratio,ratio,depth};
  }

  function reveal(side, x, y) {
    const visible = cards.filter(c=>c.projected && c.image.naturalWidth);
    const distance = c => Math.hypot(c.projected.x-x*width,c.projected.y-y*height);
    const sameSide = visible.filter(c=>(c.projected.x < width/2) === (side==='left'));
    const work = (sameSide.length ? sameSide : visible)
      .sort((a,b)=>distance(a)-distance(b))[0];
    if (!work) return;
    const frame = byId('hand-'+side);
    const picture = frame.querySelector('img');
    picture.src = work.work.image;
    picture.alt = work.work.title;
    frame.hidden = true;
    requestAnimationFrame(()=>{ if(gallery.open) frame.hidden=false; });
  }

  const distance = (a,b) => Math.hypot(a.x-b.x,a.y-b.y);
  function readHands(time) {
    if (!stream || !recognizer || video.readyState<2 || time-lastCheck<48 ||
        video.currentTime===lastVideo) return;
    lastCheck = time;
    lastVideo = video.currentTime;
    const hands = recognizer.detectForVideo(video,time).landmarks;
    if (!hands.length) { held.clear(); return; }
    const current = new Set();
    let maxSpread = 0, turns = 0;
    for (const hand of hands) {
      const palm = Math.max(.015,distance(hand[0],hand[9]));
      const open = [8,12,16,20].filter(tip=>
        distance(hand[tip],hand[0]) > 1.23*distance(hand[tip-2],hand[0])
      ).length;
      const x = 1-(hand[4].x+hand[8].x)*.5;
      const y = (hand[4].y+hand[8].y)*.5;
      const side = x<.5 ? 'left' : 'right';
      const pinch = distance(hand[4],hand[8])/palm;
      if (open>=3) maxSpread=Math.max(maxSpread,Math.max(.37,Math.min(1,1.35-4*palm)));
      else if (open>=2 && pinch<.45) maxSpread=Math.max(maxSpread,.64);
      turns += 1-hand[9].x-.5;
      if ((open>=2 && pinch<.29) || (held.has(side) && pinch<.46)) {
        current.add(side);
        if (!held.has(side) && time-(lastPinch[side]||-1000)>450) {
          reveal(side,x,y);
          lastPinch[side]=time;
        }
      }
    }
    held = current;
    targetSpread=maxSpread;
    targetYaw=turns/hands.length*2.6;
    status.textContent = current.size ? 'Artwork in focus' :
      maxSpread ? 'Move to turn  -  Pinch near an artwork' : 'Open your hand to unfold the museum';
  }

  function paint(time) {
    if (!gallery.open) return;
    width=canvas.clientWidth; height=canvas.clientHeight;
    const dpr=Math.min(2,window.devicePixelRatio||1);
    if(canvas.width!==Math.floor(width*dpr)||canvas.height!==Math.floor(height*dpr)) {
      canvas.width=width*dpr; canvas.height=height*dpr;
    }
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.clearRect(0,0,width,height);
    try { readHands(time); }
    catch (error) { stopCamera(); status.textContent='Tracking stopped: '+error.message; }
    spread+=(targetSpread-spread)*.08;
    yaw+=(targetYaw-yaw)*.09;

    const items=balls.map(ball=>({...project(
      ball.x+ball.dx*spread,
      ball.y+(ball.dy+Math.sin(time*.0008+ball.phase)*.09)*spread,
      ball.z+ball.dz*spread
    ), ball}));
    for (const card of cards) {
      card.projected=project(card.x*spread,card.y*spread,card.z*spread);
      if (spread>.14 && card.image.naturalWidth) items.push({...card.projected,card});
    }
    items.sort((a,b)=>a.depth-b.depth);
    for (const item of items) {
      if(item.card) {
        const image=item.card.image;
        const s=Math.min(66,width*.095)*item.ratio;
        const aspect=image.naturalWidth/image.naturalHeight;
        const w=s*Math.min(1,aspect), h=s*Math.min(1,1/aspect);
        ctx.globalAlpha=Math.min(1,(spread-.14)*3.5);
        ctx.fillStyle='#b29c72';
        ctx.fillRect(item.x-w/2-2,item.y-h/2-2,w+4,h+4);
        ctx.drawImage(image,item.x-w/2,item.y-h/2,w,h);
        ctx.globalAlpha=1;
      } else {
        const r=item.ball.r*item.ratio*(1+.55*spread);
        ctx.drawImage(sprites[item.ball.color],item.x-r,item.y-r,r*2,r*2);
      }
    }
    animation=requestAnimationFrame(paint);
  }

  function stopCamera() {
    generation++;
    if (stream) stream.getTracks().forEach(track=>track.stop());
    stream=null; video.srcObject=null; video.hidden=true;
    toggle.textContent='Enable camera';
    held.clear(); lastVideo=-1; targetSpread=0; targetYaw=0;
  }

  toggle.onclick=async()=>{
    if(stream) { stopCamera(); status.textContent='Camera off.'; return; }
    if(pending) return;
    pending=true;
    const version=++generation;
    toggle.disabled=true;
    status.textContent='Opening camera and loading hand tracking - ';
    try {
      const input=await navigator.mediaDevices.getUserMedia({
        video:{width:{ideal:640},height:{ideal:480},facingMode:'user'},audio:false
      });
      if(!gallery.open || generation!==version) {
        input.getTracks().forEach(track=>track.stop());
        return;
      }
      stream=input; video.srcObject=input; video.hidden=false;
      await video.play();
      if(!recognizer) {
        const root='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21';
        const {FilesetResolver,HandLandmarker}=await import(root+'/vision_bundle.mjs');
        const wasm=await FilesetResolver.forVisionTasks(root+'/wasm');
        recognizer=await HandLandmarker.createFromOptions(wasm,{
          baseOptions:{modelAssetPath:'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'},
          runningMode:'VIDEO',numHands:2
        });
      }
      if(gallery.open && generation===version) {
        toggle.textContent='Turn Off Camera';
        status.textContent='Show your palm to unfold the museum.';
      }
    } catch(error) {
      if(generation===version) {
        stopCamera();
        status.textContent='Camera or tracking unavailable: '+error.message;
      }
    } finally {
      pending=false;
      toggle.disabled=false;
    }
  };

  byId('hand-next').onclick=async event=>{
    const button=event.currentTarget;
    button.disabled=true;
    try { await nextBatch(); }
    catch(error) { status.textContent=error.message; }
    finally { button.disabled=false; }
  };
  byId('hand-close').onclick=()=>gallery.close();
  gallery.addEventListener('close',()=>{
    cancelAnimationFrame(animation);
    stopCamera();
    byId('hand-left').hidden=byId('hand-right').hidden=true;
  });
  entry.onclick=async()=>{
    gallery.showModal();
    animation=requestAnimationFrame(paint);
    if(!cards.length) {
      try { await nextBatch(); }
      catch(error) { status.textContent=error.message; }
    }
  };
})();
</script>
'''

encounter.site.HTML = encounter.site.HTML.replace(
    "</body>", hand_exhibit + "\n</body>", 1
)

if __name__ == "__main__":
    encounter.site.main()
