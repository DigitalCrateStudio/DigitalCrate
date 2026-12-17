"""Generated accents follow audible note and gate starts across the variation cycle."""
from test_slicer_feel import STATIC, _js, needs_jsc


@needs_jsc
def test_generate_feel_uses_sounding_attacks(tmp_path):
    got = _js(tmp_path, f"""
      const window=this,document={{addEventListener(){{}}}},L=document;
      window.addEventListener=()=>{{}};
      load({str(STATIC / 'mx-slicer.js')!r});
      load({str(STATIC / 'mx-chopper.js')!r});
    """ + """
      const TR={P:{}}, kinds={},GEN={kind:(key,o)=>kinds[key]=o},MX={},isSk=()=>true;
      const slice=MASHUP.slicer({L,TR,MX,GEN,isSk,skIsVC:p=>p.from==='vocals',
        vcConds:p=>chop.vcConds(p),vcFeel:(...a)=>chop.vcFeel(...a)});
      const chop=MASHUP.chopper({...slice,L,TR,MX,GEN,isSk,skFrom:x=>x});
      const feel=STEPGEN.feel, out=[];
      STEPGEN.feel=o=>{
        out.push([...new Set(o.attacks)].sort((a,b)=>a-b));
        return feel(o);
      };
      for(const from of ['drums','vocals']){
        const p={n:1,res:8,from,seq:[-1,0,0,0,1,1,-1,0],nst:[0,1,0,1,0,0,0,0],
          loops:[{track:1},{track:2}],chops:[[0,.5],[.5,1]]};
        const generate=kinds[from==='vocals'?'chop':'slice'].feel;
        generate(p,97);
        p.seq=[-1,-1,0,0,-1,-1,-1,-1];
        p.nst=null;
        p.cond=[null,null,{ab:[2,2]},{ab:[2,2]}];
        generate(p,97);
        p.seq=Array(8).fill(-1);
        generate(p,97);
        out.push(p.acc);
      }
      print(JSON.stringify(out));
    """)
    assert got == [[1, 4, 7], [2], [], [0] * 8, [1, 3, 4, 7], [2], [], [0] * 8]
