"""Exercise every offline scenario, dispatch and playback control with Node.js."""
from pathlib import Path
import subprocess

mock = """
const elements = {};
const element=()=>({children:[],attrs:{},setAttribute(k,v){this.attrs[k]=v},add(x){this.children.push(x)},replaceChildren(){this.children=[]},append(x){this.children.push(x)}});
const document={getElementById(id){return elements[id]??=element()},createElement:element};
function Option(name,key){this.name=name;this.key=key}
function requestAnimationFrame(){}
function check(ok,msg="viewer invariant failed"){if(!ok)throw Error(msg)}
"""
test = """
check(idx===3 && $('policy').children.length===6 && samples.length===14);
check($('cut').textContent==='Cut 4 / need 3' && $('result').textContent==='Robot 2');
check($('flags').textContent.includes('Round 4, R0 → T1'));
check($('truth').textContent.includes('log R0 → T1'));
$('show').checked=false;$('show').onchange();
check(!$('truth').textContent.includes('log')&&!$('jobs').innerHTML.includes('alert'));
check($('flags').textContent.includes('R0 → T1'));
check(!$('rail').children.some(b=>b.title.includes('correct')));
$('show').checked=true;$('show').onchange();
for(const sample of samples){
 $('scenario').value=sample.scenario;$('scenario').onchange();
 $('policy').value=sample.policy;$('policy').onchange();
 check(data===sample);
 check($('policy').disabled===['interaction','clean'].includes(sample.scenario));
 for(let k=0;k<24;k++){
   $('rail').children[k].onclick();
   check(idx===k && $('rail').children.length===24);
   check($('rail').children.filter(b=>b.attrs['aria-current']==='true').length===1);
   const d=data.rounds[k].decoded;
   check($('cut').textContent==='Cut '+d.cut+' / need 3');
   check(d.crossing.length===d.cut);
   check($('matrix').innerHTML.includes('×'));
   for(let el of ['note','totals','truth','cost','effect','windowText','known','flags']){
     check(!/NaN|Infinity|undefined/.test($(el).textContent));
   }
   if(k===3&&sample.scenario==='interaction')check($('result').textContent==='Model rejected');
   if(k===3&&sample.policy==='passive')check($('result').textContent==='Insufficient coverage');
   for(const v of [0,125,500,750,1000]){
     $('seek').oninput({target:{value:v}});
     check(!$('map').innerHTML.match(/NaN|undefined|Infinity/));
     check(($('map').innerHTML.match(/<circle/g)||[]).length===6);
     check($('clock').textContent.startsWith(fmt(data.rounds[k].duration*v/1000)));
     if(v===1000)check(!/Outbound|Return|Service/.test($('map').attrs['aria-label']));
   }
 }
}
$('prev').onclick();check(idx===22);$('next').onclick();check(idx===23);
$('speed').value=3;$('play').onclick();frame(last+100);check(active && f>0);
frame(last+10000);check(!active && f===1);
$('play').onclick();check(active && idx===0);
const elapsed=data.rounds[0].duration+1;
frame(last+elapsed*1000/3);check(idx===1 && Math.abs(f*data.rounds[1].duration-1)<1e-7);
$('rail').children[3].onclick();check(!active && idx===3);
console.log("14 runs × 24 rounds × 5 positions, attribution, charge and playback controls passed");
"""
if __name__ == "__main__":
    code = Path("output/replay.html").read_text().split("<script>")[1].split("</script>")[0]
    subprocess.run(["node"], input=mock + code + test, text=True, check=True)
