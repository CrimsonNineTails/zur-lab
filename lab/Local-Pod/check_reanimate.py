"""Replay a known loss and test the two disclosures possible for a hidden or known target."""
import contextlib,datetime,json,copy,shutil
from pod import HERE,Pilot
import guide,named
source=HERE/'runs'/'20261218-014851-917213'
snapshot=json.loads((source/'520045'/'private-seat-4.jsonl').read_text('utf8').splitlines()[-1])
assert snapshot['you']['life']==1 and snapshot['choices'][1]==snapshot['choices'][2]
assert 'cast Reanimate targeting [Sunderflock' in (source/'520045'/'forge.log').read_text('utf8')
out=HERE/'tests'/('reanimate-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
out.mkdir()
shutil.copyfile(HERE/'commander-pilot'/'SKILL.md',out/'SKILL.md')
results={}
with contextlib.ExitStack() as stack:
    p=Pilot(stack,guide.NINE,out,1)
    p.ready()
    for revision in ('original','tip only','unknown','known and unknown','known only'):
        q=copy.deepcopy(snapshot)
        unknown=" Target unknown. Life loss depends on the target's mana value."
        known=' Target Sunderflock. Expected life after losing 9 from 1 = -8.'
        if revision in ('unknown','known and unknown','known only'):
            q['choices'][1]+=unknown if revision=='unknown' else known
            q['choices'][2]+=unknown
        if revision=='known only':
            q['choices'].pop()
            q['order'],q['secondOrder']=[0,1],[1,0]
        policy=guide.policy(q)
        if revision=='original':
            old=(source/'commander-pilot'/'SKILL.md').read_text('utf8')
            policy=policy.replace(guide.sections()['Main'],old.split('## Main\n')[1].split('## Preferred')[0].strip())
        votes=[named.rank(p,q,q[k],policy) for k in ('order','secondOrder')]
        choice=votes[0] if votes[0]==votes[1] else q['default']
        selected,guard=guide.review(q,choice)
        results[revision]=dict(votes=votes,before_guard=choice,selected=selected,guard=guard)
        assert selected==0
print(out,results)
(out/'summary.json').write_text(json.dumps(results,indent=2),'utf8')
