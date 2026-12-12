"""Offline JS unit test. No browser, network or third-party dependencies."""
from pathlib import Path
import subprocess

mock = """
const elements = {};
const element=()=>({children:[],add(x){this.children.push(x)},replaceChildren(){this.children=[]},append(x){this.children.push(x)}});
const document={getElementById(id){return elements[id]??=element()},createElement:element};
function Option(name,key){this.name=name;this.key=key}
function requestAnimationFrame(){}
function check(ok){if(!ok)throw Error("viewer invariant failed")}
"""
test = """
check(idx===3 && $('policy').children.length===7);
for(const i of samples.keys()){
 $('policy').onchange({target:{value:i}});
 for(let k=0;k<24;k++){
   $('rail').children[k].onclick();
   check(idx===k && $('rail').children.length===24);
   for(let v of [0,125,500,750,1000]){
     $('seek').oninput({target:{value:v}});
     check(!$('map').innerHTML.match(/NaN|undefined|Infinity/));
     check(($('map').innerHTML.match(/<circle/g)||[]).length===6);
     check($('clock').textContent.startsWith(fmt(data.rounds[k].duration*v/1000)));
   }
 }
}
$('prev').onclick();check(idx===22);$('next').onclick();check(idx===23);
$('speed').value=3;$('play').onclick();frame(last+100);check(active && f>0);
frame(last+10000);check(!active && f===1);
$('play').onclick();check(active && idx===0);
console.log("7 cases x 24 rounds x 5 positions, time mapping and control callbacks verified")
"""
script = Path('output/replay.html').read_text().split('<script>')[1].split('</script>')[0]
if __name__=='__main__':
    subprocess.run(['node'],input=mock+script+test,text=True,check=True)
