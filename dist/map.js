"use strict";
// Display only visible tiles, letting the browser respect the tile server's HTTP cache.
function mountMap(el, rows, open, price, focus) {
  const points=rows.filter(r=>Housing.known(r.u.lat)&&Housing.known(r.u.lng)&&Math.abs(r.u.lat)<=85&&Math.abs(r.u.lng)<=180);
  let zoom=points.length?11:7, center=focus || (points.length?[points[0].u.lat,points[0].u.lng]:[36.55,127.8]);
  function project(lat,lng,z) {
    const size=256*2**z, sin=Math.sin(Math.min(85,Math.max(-85,lat))*Math.PI/180);
    return [(lng+180)/360*size,(.5-Math.log((1+sin)/(1-sin))/(4*Math.PI))*size];
  }
  function unproject(x,y) {
    const size=256*2**zoom;
    return [Math.max(-85,Math.min(85,Math.atan(Math.sinh(Math.PI*(1-2*y/size)))*180/Math.PI)),((x/size*360)%360+360)%360-180];
  }
  const tiles=document.createElement("div"), markers=document.createElement("div");
  el.replaceChildren(tiles,markers);
  const control=document.createElement("div"); control.className="zoom";
  for(const [label,delta] of [["확대",1],["축소",-1]]) {const b=document.createElement("button");b.textContent=label;b.onclick=()=>{zoom=Math.min(18,Math.max(4,zoom+delta));draw()};control.append(b);}
  const credit=document.createElement("a");credit.className="credit";credit.textContent="© OpenStreetMap contributors";credit.href="https://www.openstreetmap.org/copyright";credit.target="_blank";credit.rel="noopener";
  const note=document.createElement("span");note.className="mapnote";note.textContent=points.length?"확인된 좌표 "+points.length+"개":"현재 조건에 확인된 단지 좌표가 없습니다.";
  el.append(control,note,credit);
  function draw() {
    const w=el.clientWidth,h=el.clientHeight;if(!w||!h)return;
    const [cx,cy]=project(...center,zoom),left=cx-w/2,top=cy-h/2,world=2**zoom;
    const used=new Set();
    for(let y=Math.max(0,Math.floor(top/256));y<=Math.min(world-1,Math.floor((top+h-1)/256));y++)
      for(let x=Math.floor(left/256);x<=Math.floor((left+w-1)/256);x++){
        const key=zoom+"_"+x+"_"+y;used.add(key);
        let img=tiles.querySelector('[data-tile="'+key+'"]');
        if(!img){img=document.createElement("img");img.alt="";img.draggable=false;img.className="tile";img.dataset.tile=key;img.src="https://tile.openstreetmap.org/"+zoom+"/"+((x%world+world)%world)+"/"+y+".png";tiles.append(img);}
        img.style.left=x*256-left+"px";img.style.top=y*256-top+"px";
      }
    for(const child of [...tiles.children])if(!used.has(child.dataset.tile))child.remove();
    markers.replaceChildren();const seen=new Set(), placed=[];
    for(const row of points){
      const [x,y]=project(row.u.lat,row.u.lng,zoom);
      if(x<left-40||x>left+w+40||y<top-30||y>top+h+30)continue;
      const key=row.u.lat+":"+row.u.lng;if(seen.has(key))continue;seen.add(key);
      if(placed.some(p=>Math.abs(p[0]-x)<90 && Math.abs(p[1]-y)<38))continue;
      placed.push([x,y]);
      const b=document.createElement("button");b.className="marker";b.style.left=x-left+"px";b.style.top=y-top+"px";
      b.textContent=Housing.natural(row.u.deposit)?price(row.u.deposit):"조건 확인";b.title=row.n.title;b.onclick=()=>open(row);markers.append(b);
    }
  }
  let drag;
  el.onpointerdown=e=>{if(e.target.closest("button,a"))return;drag={x:e.clientX,y:e.clientY,c:project(...center,zoom)};el.setPointerCapture(e.pointerId)};
  el.onpointermove=e=>{if(!drag)return;center=unproject(drag.c[0]+drag.x-e.clientX,drag.c[1]+drag.y-e.clientY);draw()};
  el.onpointerup=el.onpointercancel=()=>{drag=null};
  const observer=new ResizeObserver(draw);observer.observe(el);draw();
  return {close:()=>observer.disconnect(),focus:(lat,lng)=>{center=[lat,lng];zoom=Math.max(zoom,13);draw()}};
}
