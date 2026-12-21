"""Capability probe. Only uses isolated local model and synthetic text."""
from lab import *
items=[dict(type='message',role=r,content=[dict(type=k,text=v)]) for r,k,v in
       [('user','input_text','USER-005'),('assistant','output_text','ANSWER-005')]]
for mode in ['paginated','legacy','resume-history']:
    c=Client()
    try:
        if mode=='resume-history':
            tid=c.call('thread/resume',dict(threadId=str(uuid.uuid4()),history=items,cwd=str(work),modelProvider='lab'))['thread']['id']
        else:
            tid=start(c,mode)['id']
            c.call('thread/inject_items',dict(threadId=tid,items=items))
        def display():
            return markers(c.call('thread/turns/list',dict(threadId=tid,itemsView='full')))
        warm=display()
        c.close()
        c=Client()
        c.call('thread/resume',dict(threadId=tid,excludeTurns=True,modelProvider='lab'))
        cold=display()
        model=c.turn(tid,'PROBE')[0]['ordered']
        print(mode,'turns',warm,cold,'model',model)
        assert model==[('user','USER-005'),('assistant','ANSWER-005')]
    finally:c.close()
