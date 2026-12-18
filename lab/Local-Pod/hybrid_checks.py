"""Checks for hybrid decisions. Objective labels stay outside the pilot request."""
import contextlib,datetime,json,random,shutil,sys
from pathlib import Path
import hybrid,guide,scenarios
from pod import Pilot,HERE

def verify():
    pay=hybrid.payable
    assert pay(['WU','W'],(['U','W'],0))
    assert not pay(['WU','B'],(['U','W'],0))
    assert not pay(['W','U'],(['U','W'],1))
    assert pay(['W','U','B'],(['W','B'],1))
    assert not pay(['W',''],(['W','B'],0))
    def battle(life,hits,loses=True):
        return hybrid.damage({'canLose':loses,'hits':hits},life)
    x={'damage':5,'blocks':[1,2]}
    y={'damage':3,'blocks':[2]}
    z={'damage':4,'blocks':[1]}
    assert battle(3,[x,y,z])['estimatedAfterSingleBlocks']==3
    assert not battle(3,[x,y,z])['potentialKnockout']
    assert battle(31,[dict(damage=2,prior=19,blocks=[])])['potentialKnockout']
    assert not battle(2,[dict(damage=2,blocks=[])],False)['potentialKnockout']
    r=HERE/'runs'/'20261218-014851-917213'/'520045'
    q=json.loads((r/'private-seat-4.jsonl').read_text().splitlines()[-1])
    assert hybrid.assess(q)[0]==[0]
    q['choices']=['Cast Reanimate {B} Target X. Expected life after losing 1 from 1 = 0.']
    assert hybrid.assess(q)[0]==[]
    q['canLose']=False
    assert hybrid.assess(q)[0]==[0]
    q['canLose']=True
    q['choices']=['Cast Reanimate {B} Target X. Expected life after losing 0 from 1 = 1.']
    assert hybrid.assess(q)[0]==[0]
    opening=scenarios.cases()[0][1]
    assert hybrid.assess(opening)[0]==[1]
    opening['hand']=[] # unrelated top-level fields cannot change hand quality
    opening['you']['hand'][0]='Lotus Petal {0} Artifact'
    assert hybrid.assess(opening)[0]==[0,1]
    print('mechanics checks passed',flush=True)

def run():
    folder=HERE/'tests'/('hybrid-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    folder.mkdir()
    for f in ['hybrid.py','scenarios.py','named.py','pod.py','hybrid_checks.py']:shutil.copyfile(HERE/f,folder/f)
    print(folder,flush=True)
    records=[]
    with contextlib.ExitStack() as stack:
        p=Pilot(stack,guide.NINE,folder,1)
        p.ready();p.hybrid=True;p.guided=False;p.numeric=False
        for title,q,expected in scenarios.cases():
            p.memory=None
            q['default']=-1
            i,order=hybrid.choose(p,q,random.Random(0),q['order'])
            correct=(i==expected and (q['stable'] is True or q['route']=='mechanical'))
            records.append(dict(case=title,correct=correct,expected=expected,selection=i,route=q['route'],reason=q['filterReason'],votes=q['votes']))
    result=dict(total=len(records),correct=sum(x['correct'] for x in records),mechanical=sum(x['route']=='mechanical' for x in records),decisions=records)
    (folder/'summary.json').write_text(json.dumps(result,indent=2),'utf8')
    print(result['correct'],result['total'],result['mechanical'],[x['case'] for x in records if not x['correct']])
if __name__=='__main__':
    verify()
    if '--local' in sys.argv:run()

