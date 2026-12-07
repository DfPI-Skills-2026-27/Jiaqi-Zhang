from pathlib import Path

path = Path("encounter_hands.py")
code = path.read_text(encoding="utf-8-sig")


def change(old, new):
    global code
    if code.count(old) != 1:
        raise SystemExit("No changes saved. Expected code missing: " + old[:65])
    code = code.replace(old, new, 1)


def section(start, end, replacement):
    global code
    a = code.index(start)
    b = code.index(end, a + len(start))
    code = code[:a] + replacement + code[b:]


change('    <button id="hand-next" type="button">Next 10</button>\n', "")
for side in ("left", "right"):
    change(f'  <figure class="hand-picture" id="hand-{side}" hidden><img alt=""></figure>\n', "")
change("    byId('hand-left').hidden = byId('hand-right').hidden = true;\n", "")
change("    byId('hand-left').hidden=byId('hand-right').hidden=true;\n", "")
section("  byId('hand-next').onclick=", "  byId('hand-close').onclick=", "")

change("  const balls = [];", """  const balls = [];
  const pulled = new Map();
  let depth = .5, targetDepth = .5;
  let opened = false, fistAt = null, swapping = false, lastHand = 0;""")

section("    cards = batch.map(", "\n  function project", """    const sizes = shuffle([.58,.67,.75,.85,.96,1.06,1.16,1.26,1.42,1.55]);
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
""")

section("  function project(x,y,z) {", "  const distance = (a,b)", """  function project(x,y,z) {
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

""")

change("    if (!hands.length) { held.clear(); return; }",
       "    if (!hands.length) { held.clear(); fistAt=null; return; }\n    lastHand=time;")
change("    let maxSpread = 0, turns = 0;",
       "    let maxSpread = 0, turns = 0, palmSum = 0, fists = 0;")
change("      const palm = Math.max(.015,distance(hand[0],hand[9]));",
       "      const palm = Math.max(.015,distance(hand[0],hand[9]));\n"
       "      palmSum += palm;")
change("      const pinch = distance(hand[4],hand[8])/palm;",
       "      const pinch = distance(hand[4],hand[8])/palm;\n"
       "      if(open<=1) fists++;")
change("    held = current;\n    targetSpread=maxSpread;", """    held=current;
    if(held.size) maxSpread=Math.max(maxSpread,.62);
    if(maxSpread>.3) opened=true;
    if(opened && fists===hands.length && !held.size) {
      if(fistAt===null) fistAt=time;
    } else fistAt=null;
    targetSpread=maxSpread;
    targetDepth=Math.max(0,Math.min(1,(.24-palmSum/hands.length)/.16));""")

change("    spread+=(targetSpread-spread)*.08;", """    if(time-lastHand>250) { held.clear(); fistAt=null; }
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
    }""")

section("    for (const card of cards) {", "    items.sort(", """    for(const card of cards) {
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
""")

section("      if(item.card) {", "      } else {", """      if(item.card) {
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
""")

change("    held.clear(); lastVideo=-1; targetSpread=0; targetYaw=0;",
       "    held.clear(); pulled.clear(); opened=false; fistAt=null;\n"
       "    lastVideo=-1; targetSpread=0; targetYaw=0; targetDepth=.5;")

compile(code, str(path), "exec")
backup = path.with_suffix(".before-gallery-update.py")
if not backup.exists():
    backup.write_bytes(path.read_bytes())
path.write_text(code, encoding="utf-8")
print("Hand gallery updated")
