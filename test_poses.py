"""Test the offline pose replay with Node.js, including exact recorded headings."""
import subprocess
from pathlib import Path
from test_replay import mock

checks = r"""
let seen=0;
for(const d of runs){
 $('mode').value=d.mode;$('mode').onchange();
 check(data===d && tick===0 && starts.length===6);
 for(let i=0;i<6;i++){
   $('batches').children[i].onclick();
   check(batch===i && tick===starts[i]);
   for(const row of data.records.slice(3*i,3*i+3)){
      $('slider').oninput({target:{value:starts[i]+row.total_ticks}});
      check($('scene').attrs['aria-label'].includes('R'+row.i+' done'));
      check(!$('scene').innerHTML.match(/undefined|Infinity|NaN/));
      check($('jobs').innerHTML.includes('>'+row.total_ticks+'</td>'));
      const p=data.poses[tick][row.i];
      const expected='translate('+X(p[0])+' '+Y(p[1])+') rotate('+(-p[2]*180/Math.PI)+')';
      check($('scene').innerHTML.includes(expected));
      seen++;
   }
 }
 go(0);$('previous').onclick();check(tick===0);
 $('next').onclick();check(tick===1);$('rate').value=1;
 $('play').onclick();frame(previous+67);check(active&&tick===3);
 frame(previous+100000);check(!active&&tick===data.poses.length-1);
 $('play').onclick();check(active&&tick===0);play(false);
 if(d.mode!=='baseline')check($('phases').textContent.includes('hold'));
}
check(seen===54);
console.log('All 54 simulated returns, pose/heading values and playback controls verified');
"""
if __name__ == "__main__":
    code = Path("output/robotarium.html").read_text().split("<script>")[1].split("</script>")[0]
    subprocess.run(["node"], input=mock+code+checks, text=True, check=True)
