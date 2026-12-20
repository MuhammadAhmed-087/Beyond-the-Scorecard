// Decorative cricket illustrations. Each scene settles on its final frame.
const playing = new WeakMap();
export function playScene(canvas, scene) {
  cancelAnimationFrame(playing.get(canvas));
  const home = scene === "home";
  const w = home ? 660 : 300, h = home ? 430 : 106;
  const scale = Math.min(devicePixelRatio || 1, 2);
  canvas.width = w * scale; canvas.height = h * scale;
  const c = canvas.getContext("2d");
  if (!c) return;
  c.scale(scale, scale);
  const light = "#eaf1cf", mint = "#8dd5ad", orange = "#ff8059";
  function ellipse(x,y,rx,ry,fill,stroke) {
    c.beginPath(); c.ellipse(x,y,rx,ry,0,0,2*Math.PI);
    if(fill){c.fillStyle=fill;c.fill()} if(stroke){c.strokeStyle=stroke;c.stroke()}
  }
  function line(points,color,width=2) {
    c.beginPath();points.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));
    c.lineWidth=width;c.strokeStyle=color;c.stroke();
  }
  function ball(x,y,r,t) {
    c.save();c.translate(x,y);c.rotate(t*8-.5);
    const g=c.createRadialGradient(-r*.35,-r*.5,0,0,0,r);
    g.addColorStop(0,"#ffb088");g.addColorStop(.55,orange);g.addColorStop(1,"#bc4535");
    ellipse(0,0,r,r,g);c.beginPath();c.arc(0,0,r,0,2*Math.PI);c.clip();
    for(const offset of [-1,1])line([[offset-r*.3,-r],[offset+r*.3,r]],light,Math.max(1,r*.09));
    c.restore();
  }
  function wickets(x,y,k) {
    for(const i of [-1,0,1])line([[x+i*5*k,y],[x+i*5*k,y-21*k]],light,2.5*k);
    line([[x-6*k,y-22*k],[x+6*k,y-22*k]],mint,2*k);
  }
  function stadium(t) {
    c.lineWidth=1;
    ellipse(342,298,280,88,"#092e32");
    for(let i=0;i<5;i++)ellipse(340,277-i*3,279-i*3,86-i*2,"#22564e",i%2?"#659580":"#3c7464");
    ellipse(340,258,264,76,"#488d67","#c6d5a4");
    c.save();c.beginPath();c.ellipse(340,258,260,73,0,0,2*Math.PI);c.clip();
    for(let i=-2;i<10;i++){c.fillStyle="#51996d";c.beginPath();c.moveTo(i*68,176);c.lineTo(i*68+32,176);c.lineTo(i*68+126,340);c.lineTo(i*68+94,340);c.fill()}
    c.restore();ellipse(340,258,237,62,null,"#bfd4a3");ellipse(340,258,129,34,null,"#87b18b");
    c.fillStyle="#d1b881";c.beginPath();[[270,266],[286,279],[413,246],[397,235]].forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.fill();
    line([[280,263],[298,277]],light);line([[385,236],[405,249]],light);
    wickets(282,269,.75);wickets(403,241,.65);
    for(const [x,y] of [[214,242],[363,208],[188,278],[481,259],[425,289],[519,237]]) {
      ellipse(x+3,y,6,2,"#396a56");line([[x,y],[x,y-6]],light,3);ellipse(x,y-8,2,2,orange);
    }
    for(const [x,y] of [[104,205],[528,197]]) {
      line([[x,y],[x-9,y-99]],"#85a99a",3);
      c.save();c.translate(x-9,y-100);c.rotate(-.1);
      c.shadowBlur=12;c.shadowColor="#eaffbf";for(let i=-2;i<=2;i++)ellipse(i*6,0,2.3,2.3,light);c.restore();
    }
    const flight=u=>[278+263*u,263-125*u-113*Math.sin(Math.PI*u)];
    const trail=Array.from({length:45},(_,i)=>flight(t*i/44));
    c.setLineDash([4,5]);line(trail,"#d8ebaf",1.7);c.setLineDash([]);
    const [x,y]=flight(t);ball(x,y,5+14*t,t);
  }
  function section(t) {
    c.lineCap="round";c.lineJoin="round";
    if(scene==="competition"){
      ellipse(151,54,42,42,null,mint);ellipse(151,54,18,42,null,mint);ellipse(151,54,42,15,null,mint);
      const a=t*Math.PI*1.45+.5;ball(151+59*Math.cos(a),54+29*Math.sin(a),6,t);
    }else if(scene==="batting"){
      wickets(105,88,1.25);c.save();c.translate(125,48);c.rotate(.85-t*2);
      line([[0,-15],[0,5]],mint,5);line([[0,7],[0,38]],"#ddbd89",12);c.restore();
      ball(128+t*125,80-50*t-20*Math.sin(t*Math.PI),6,t);
    }else if(scene==="pressure"){
      for(let i=0;i<6;i++)ellipse(48+i*39,58,12,12,i<=t*5?(i===5?orange:mint):null,light);
      c.fillStyle="#14393b";c.textAlign="center";c.font="bold 14px Arial";
      for(let i=0;i<=Math.floor(t*5);i++)c.fillText(i===5?"W":"•",48+i*39,63);
    }else if(scene==="bowling"){
      line([[34,80],[270,80]],"#72a491");wickets(241,79,1.8);
      const x=38+t*201,y=t<.65?14+63*(t/.65)**2:77-35*(t-.65)/.35;
      ball(x,y,7,t);
    }else if(scene==="adaptation"){
      c.font="bold 13px Arial";c.fillStyle=light;c.fillText("ODI",38,41);c.fillText("T20I",38,76);
      for(let i=0;i<2;i++){line([[90,36+35*i],[251,36+35*i]],"#527c72",3);
        ball(90+(i?157:116)*t,36+35*i,7,t);}
    }else{
      c.save();c.translate(155,62-9*t);c.strokeStyle=light;c.lineWidth=3;
      for(const x of [-24,24])ellipse(x,-13,12,11,null,mint);
      c.fillStyle="#e2c884";c.beginPath();c.moveTo(-23,-28);c.lineTo(23,-28);c.quadraticCurveTo(22,5,0,9);c.quadraticCurveTo(-22,5,-23,-28);c.fill();
      line([[0,8],[0,23]],"#e2c884",5);line([[-15,25],[15,25]],"#e2c884",5);c.restore();
      for(let i=0;i<14;i++){let x=64+(i*37)%178,y=6+(i*19+t*41)%78;line([[x,y],[x+2,y+4]],i%2?mint:orange,2);}
    }
  }
  const start=performance.now(), reduced=matchMedia("(prefers-reduced-motion: reduce)");
  function draw(now){
    const p=reduced.matches?1:Math.min(1,(now-start)/(home?2100:1450));
    c.clearRect(0,0,w,h);(home?stadium:section)(1-(1-p)**2);
    if(p<1)playing.set(canvas,requestAnimationFrame(draw));
  }
  draw(start);
}
