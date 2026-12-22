from agent import *
from collections import Counter
import sys

def replay(x):
    day=dt.date(2026,12,21)
    x.setdefault('cod_amount','—'); c=dict(x,status='open',action='no_reply')
    replies=[turn(c,t,day) for t in x['customer_turns']]
    result=dict(c.get('proposal') or {},action=c['action'])
    if 'date' in result: result['day_offset']=(dt.date.fromisoformat(result['date'])-day).days
    return dict(result=result,replies=replies)

if __name__=='__main__':
    total,passed=Counter(),Counter()
    for line in open(sys.argv[1],encoding='utf8'):
        x=json.loads(line)
        g=x.pop('gold')
        y=replay(x)
        a=g['action']
        total[a]+=1
        if all(y['result'].get(k)==v for k,v in g.items() if k not in ('must_reject_pincode','expected_behaviour')) and (not g.get('must_reject_pincode') or y['replies'][0]==say(x,'pin')): passed[a]+=1
        else: print(x['conversation_id'],y['result'],str(x['customer_turns'])[:55])
    print('Offline policy replay / Monday 21 Dec 2026 IST')
    for k in total: print(k,passed[k],'/',total[k])
    print(sum(passed.values()),'/',sum(total.values()))
