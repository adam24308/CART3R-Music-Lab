const $ = id => document.getElementById(id);
let tracks = [];
const audio = {a:$("audio-a"), b:$("audio-b")};
const ctx = new (window.AudioContext || window.webkitAudioContext)();
const bands = [60,250,1000,4000,12000];
const chains = {};
for (const deck of ["a","b"]) {
  const source = ctx.createMediaElementSource(audio[deck]);
  const filters = bands.map((frequency,i)=>{
    const f=ctx.createBiquadFilter(); f.type="peaking"; f.frequency.value=frequency; f.Q.value=1; f.gain.value=0;
    return f;
  });
  const gain=ctx.createGain(); gain.gain.value=.85;
  source.connect(filters[0]); filters.forEach((f,i)=>{if(i<filters.length-1)f.connect(filters[i+1]);else f.connect(gain)});
  gain.connect(ctx.destination);
  chains[deck]={filters,gain};
}
function renderEQ(){
  $("eq").innerHTML=bands.map((f,i)=>`<label class="band"><b>${["60","250","1k","4k","12k"][i]} Hz</b><input aria-label="Equalizer ${f} hertz" data-band="${i}" type="range" min="-12" max="12" value="0" step="1"><small>0 dB</small></label>`).join("");
  $("eq").querySelectorAll("input").forEach(input=>input.addEventListener("input",()=>{
    const v=Number(input.value); for(const deck of ["a","b"]) chains[deck].filters[Number(input.dataset.band)].gain.value=v;
    input.nextElementSibling.textContent=`${v} dB`;
  }));
}
function safeText(value){return String(value??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
async function loadTracks(q=""){
  $("tracks").innerHTML='<p class="muted">Searching…</p>';
  try{
    const response=await fetch(`/api/tracks?q=${encodeURIComponent(q)}`);
    if(!response.ok) throw new Error("Library request failed");
    tracks=await response.json(); $("track-count").textContent=`${tracks.length} TRACKS`;
    $("tracks").innerHTML=tracks.length?tracks.map(t=>`<div class="track">
      <div class="track-info"><b>${safeText(t.title)}</b><small>${safeText(t.artist)}${t.album?" · "+safeText(t.album):""}</small></div>
      <div class="track-actions"><button data-load="a" data-id="${t.id}">LOAD A</button><button data-load="b" data-id="${t.id}" class="ghost">LOAD B</button>${t.downloadable?`<button class="ghost" data-download="${t.id}">DOWNLOAD</button>`:""}</div></div>`).join(""):'<p class="muted">No tracks found. Add authorized audio using the admin upload endpoint.</p>';
    $("tracks").querySelectorAll("[data-load]").forEach(b=>b.addEventListener("click",()=>loadDeck(b.dataset.load,b.dataset.id)));
    $("tracks").querySelectorAll("[data-download]").forEach(b=>b.addEventListener("click",()=>{location.href=`/api/tracks/${b.dataset.download}/download`}));
  }catch(e){$("tracks").innerHTML=`<p class="muted">${safeText(e.message)}</p>`}
}
function loadDeck(deck,id){
  const t=tracks.find(x=>x.id===id); if(!t)return;
  audio[deck].src=t.stream_url; audio[deck].load();
  $(`${deck}-title`).textContent=`${t.title} — ${t.artist}`;
  $(`${deck}-state`).textContent="LOADED";
}
async function play(deck){
  await ctx.resume();
  if(!audio[deck].src){$(`${deck}-state`).textContent="LOAD A TRACK";return}
  if(audio[deck].paused){try{await audio[deck].play();$(`${deck}-state`).textContent="PLAYING"}catch(e){$(`${deck}-state`).textContent="PLAYBACK ERROR"}}
  else{audio[deck].pause();$(`${deck}-state`).textContent="PAUSED"}
}
for(const d of ["a","b"]){
  $(`${d}-play`).addEventListener("click",()=>play(d));
  $(`${d}-stop`).addEventListener("click",()=>{audio[d].pause();audio[d].currentTime=0;$(`${d}-state`).textContent="STOPPED"});
  $(`${d}-volume`).addEventListener("input",e=>{chains[d].gain.gain.value=Number(e.target.value)*(d==="a"?Math.cos(Number($("crossfade").value)*Math.PI/2):Math.sin(Number($("crossfade").value)*Math.PI/2))});
}
$("crossfade").addEventListener("input",e=>{
  const x=Number(e.target.value);
  chains.a.gain.gain.value=Number($("a-volume").value)*Math.cos(x*Math.PI/2);
  chains.b.gain.gain.value=Number($("b-volume").value)*Math.sin(x*Math.PI/2);
});
$("search-btn").addEventListener("click",()=>loadTracks($("search").value));
$("search").addEventListener("keydown",e=>{if(e.key==="Enter")loadTracks(e.target.value)});
$("eq-reset").addEventListener("click",()=>{$("eq").querySelectorAll("input").forEach(i=>{i.value=0;i.dispatchEvent(new Event("input"))})});
renderEQ(); loadTracks();
