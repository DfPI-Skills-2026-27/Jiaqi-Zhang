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
    <button id="hand-close" type="button">Back to gallery</button>
  </div>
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
  const pulled = new Map();
  let depth = .5, targetDepth = .5;
  let opened = false, fistAt = null, swapping = false, lastHand = 0;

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
    const sizes = shuffle([.58,.67,.75,.85,.96,1.06,1.16,1.26,1.42,1.55]);
    cards = batch.map((work,i) => {
      const image = new Image();
      image.src = work.image;
      const angle = i*2.399963 + (Math.random()-.5)*.7;
      const radius = .95 + Math.random()*2.05;
      return {work,image,scale:sizes[i],tilt:(Math.random()-.5)*.48,
              phase:Math.random()*6.28,
              x:Math.cos(angle)*radius,
              y:Math.sin(angle)*radius*.48+(Math.random()-.5)*.35,
              z:(Math.random()-.5)*3.7};
    });
  }

  function project(x,y,z) {
    const zz=z*(1+spread*(.25+1.55*depth));
    const xTurn=x*Math.cos(yaw)+zz*Math.sin(yaw);
    const zTurn=-x*Math.sin(yaw)+zz*Math.cos(yaw);
    const vertical=y*Math.cos(.14)-zTurn*Math.sin(.14);
    const front=y*Math.sin(.14)+zTurn*Math.cos(.14);
    const retreat=spread*(1-depth)*1.65;
    const ratio=9/Math.max(4.1,9-front+retreat);
    const scale=Math.min(width/11.8,height/6.15);
    return {x:width*.5+xTurn*scale*ratio,
            y:height*.51-vertical*scale*ratio,ratio,depth:front};
  }

  function reveal(side,x,y) {
    if (spread<.14) return;
    const occupied=new Set(Array.from(pulled.values()).map(mark=>mark.card));
    const available=cards.filter(c=>c.projected && c.image.naturalWidth && !occupied.has(c));
    const near=c=>Math.hypot(c.projected.x-x*width,c.projected.y-y*height);
    const card=available.sort((a,b)=>near(a)-near(b))[0];
    if(card) pulled.set(side,{card,x,y,amount:0});
  }

  const distance = (a,b) => Math.hypot(a.x-b.x,a.y-b.y);
  function readHands(time) {
    if (!stream || !recognizer || video.readyState<2 || time-lastCheck<48 ||
        video.currentTime===lastVideo) return;
    lastCheck = time;
    lastVideo = video.currentTime;
    const hands = recognizer.detectForVideo(video,time).landmarks;
    if (!hands.length) { held.clear(); fistAt=null; return; }
    lastHand=time;
    const current = new Set();
    let maxSpread = 0, turns = 0, palmSum = 0, fists = 0;
    for (const hand of hands) {
      const palm = Math.max(.015,distance(hand[0],hand[9]));
      palmSum += palm;
      const open = [8,12,16,20].filter(tip=>
        distance(hand[tip],hand[0]) > 1.23*distance(hand[tip-2],hand[0])
      ).length;
      const x = 1-(hand[4].x+hand[8].x)*.5;
      const y = (hand[4].y+hand[8].y)*.5;
      const side = x<.5 ? 'left' : 'right';
      const pinch = distance(hand[4],hand[8])/palm;
      if(open<=1) fists++;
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
    held=current;
    if(held.size) maxSpread=Math.max(maxSpread,.62);
    if(maxSpread>.3) opened=true;
    if(opened && fists===hands.length && !held.size) {
      if(fistAt===null) fistAt=time;
    } else fistAt=null;
    targetSpread=maxSpread;
    targetDepth=Math.max(0,Math.min(1,(.24-palmSum/hands.length)/.16));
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
    if(time-lastHand>250) { held.clear(); fistAt=null; }
    spread+=(targetSpread-spread)*.08;
    depth+=(targetDepth-depth)*.065;
    for(const [side,mark] of pulled) {
      const target=held.has(side)?1:0;
      mark.amount+=(target-mark.amount)*.14;
      if(!target && mark.amount<.012) pulled.delete(side);
    }
    if(fistAt!==null && time-fistAt>450 && spread<.12 && !pulled.size && !swapping) {
      opened=false; fistAt=null; swapping=true;
      nextBatch().catch(error=>{status.textContent=error.message;})
                 .finally(()=>{swapping=false;});
    }
    yaw+=(targetYaw-yaw)*.09;

    const items=balls.map(ball=>({...project(
      ball.x+ball.dx*spread,
      ball.y+(ball.dy+Math.sin(time*.0008+ball.phase)*.09)*spread,
      ball.z+ball.dz*spread
    ), ball}));
    for(const card of cards) {
      const field=.35+.65*spread;
      const drift=.07*Math.sin(time*.0009+card.phase);
      const p=project(card.x*field,(card.y+drift)*field,card.z*field);
      card.projected=p;
      const mark=Array.from(pulled.values()).find(m=>m.card===card);
      const t=mark?mark.amount:0;
      if((spread>.14 || t>.015) && card.image.naturalWidth) {
        const x=mark?Math.max(.22,Math.min(.78,mark.x))*width:p.x;
        const y=mark?Math.max(.31,Math.min(.65,mark.y))*height:p.y;
        items.push({...p,card,t,x:p.x+(x-p.x)*t,y:p.y+(y-p.y)*t,
                    depth:p.depth+(16-p.depth)*t});
      }
    }
    items.sort((a,b)=>a.depth-b.depth);
    for (const item of items) {
      if(item.card) {
        const {card,t}=item;
        const image=card.image;
        const small=Math.min(68,width*.085)*item.ratio*card.scale;
        const large=Math.min(width*.26,height*.40,350);
        const size=small+(large-small)*t;
        const aspect=image.naturalWidth/image.naturalHeight;
        const w=size*Math.min(1,aspect), h=size*Math.min(1,1/aspect);
        const rim=1.5+t*2;
        ctx.save();
        ctx.globalAlpha=Math.max(t,Math.min(1,(spread-.14)*3.5));
        ctx.translate(item.x,item.y);
        ctx.rotate(card.tilt*(1-t));
        ctx.fillStyle='#ad986e';
        ctx.shadowColor='#050805';
        ctx.shadowBlur=5+14*t;
        ctx.fillRect(-w/2-rim,-h/2-rim,w+rim*2,h+rim*2);
        ctx.shadowBlur=0;
        ctx.drawImage(image,-w/2,-h/2,w,h);
        ctx.restore();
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
    held.clear(); pulled.clear(); opened=false; fistAt=null;
    lastVideo=-1; targetSpread=0; targetYaw=0; targetDepth=.5;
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

  byId('hand-close').onclick=()=>gallery.close();
  gallery.addEventListener('close',()=>{
    cancelAnimationFrame(animation);
    stopCamera();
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
