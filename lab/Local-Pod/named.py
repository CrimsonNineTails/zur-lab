"""Select a card or player by name, without numbering the menu."""
import json,re
def labels(q):
    result=[]
    for i,desc in enumerate(q['choices']):
        label=re.split(r' \{| no cost',desc,maxsplit=1)[0][:100]
        if label in result:label+=' (variant '+str(i+1)+')'
        result.append(label)
    return result
def rank(pilot,q,order,policy):
    assert all('hand' not in o for o in q['opponents'])
    prompt={k:q[k] for k in ['you','opponents','turn','kind']}
    if q.get('recentAttacks'):prompt['recentAttacks']=q['recentAttacks']
    names=labels(q)
    prompt['options']=[{'name':names[i],'description':q['choices'][i]} for i in order]
    if 'projections' in q:
        prompt['strategy']=q['advice']
        for opt,i in zip(prompt['options'],order):
            if q['projections'][i]:opt['forecast']=q['projections'][i]
    prompt['task']='Reply with the exact name of your chosen option.'
    body={'messages':[{'role':'system','content':policy.split('Select the best numbered')[0]},
      {'role':'user','content':json.dumps(prompt,separators=(',',':'))}],
      'temperature':0,'max_tokens':64,'cache_prompt':False,'chat_template_kwargs':{'enable_thinking':False},
      'grammar':'root ::= '+' | '.join(json.dumps(n,ensure_ascii=False) for n in sorted(names[i] for i in order))}
    if getattr(pilot,'structured',False):
        prompt['task']='Select the option that best satisfies the decision above. Reply with JSON containing the exact option name in the choice field.'
        body['messages'][-1]['content']=json.dumps(prompt,separators=(',',':'))
        body['grammar']='root ::= '+ ' | '.join(json.dumps(json.dumps({'choice':n},ensure_ascii=False),ensure_ascii=False) for n in sorted(names[i] for i in order))
    if getattr(pilot,'budget',0):
        body.pop('grammar')
        body['max_tokens']+=pilot.budget
        body['chat_template_kwargs']['enable_thinking']=True
    answer=pilot.request('/v1/chat/completions',body)['choices'][0]['message']['content'].strip()
    if getattr(pilot,'structured',False):answer=json.loads(answer)['choice']
    if getattr(pilot,'budget',0) and answer not in names:
        match=[i for i,n in enumerate(names) if n.casefold()==answer.strip(' "*` .').casefold()]
        if len(match)!=1:raise ValueError('No unique legal model reply')
        return match[0]
    return names.index(answer)
if __name__=='__main__':
    import sys,contextlib,concurrent.futures
    from pathlib import Path
    from pod import Pilot,POLICY
    folder=Path(sys.argv[1]);out=folder/'named-replay';out.mkdir(exist_ok=True)
    with contextlib.ExitStack() as stack:
        def replay(job):
            seat,p,rows=job
            p.ready()
            trials=[]
            for q in rows:
                a=rank(p,q,q['order'],POLICY)
                b=rank(p,q,q['secondOrder'],POLICY)
                trials.append(dict(kind=q['kind'].split()[0],turn=q['turn'],numeric=q['stable'],named=a==b,first=a,second=b))
            (out/f'{seat}.json').write_text(json.dumps(trials,indent=2),'utf8')
            print(seat,len(rows),sum(t['numeric'] for t in trials),sum(t['named'] for t in trials),flush=True)
        jobs=[]
        for seat,f in enumerate(sorted(folder.glob('private-seat-*.jsonl')),1):
            rows=[json.loads(s) for s in f.read_text('utf8').splitlines()][:20]
            jobs.append((seat,Pilot(stack,rows[0]['model'],out,seat),rows))
        with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(replay,jobs))
