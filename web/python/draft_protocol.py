"""Tournament 20-action order. First pick is independent of map side.

2026 First Selection: https://lolesports.com/en-GB/news/season-start-2026-lol-esports
Tournament sequence: verified against complete GRID draftActions, not solo queue.
"""
ORDER = [('ban',i%2,1) for i in range(6)]
ORDER += [('pick',i,1) for i in (0,1,1,0,0,1)]
ORDER += [('ban',i,2) for i in (1,0,1,0)]
ORDER += [('pick',i,2) for i in (1,0,0,1)]


def replay(actions, first_pick, teams, champions, prior):
    if first_pick not in teams or len(teams)!=2:
        raise ValueError('Choose a valid first-pick team.')
    if not isinstance(actions,list) or len(actions)>20:
        raise ValueError('A draft has at most 20 actions.')
    order=[first_pick,next(t for t in teams if t!=first_pick)]
    bans=set(); picks={t:[] for t in teams}; used=set()
    for index,action in enumerate(actions):
        kind,who,_=ORDER[index]
        tid=order[who]; cid=action.get('champion')
        if action.get('kind')!=kind or action.get('team')!=tid:
            raise ValueError(f'Action {index+1}: {teams[tid]} must {kind}.')
        if cid is None and kind=='ban':
            continue
        if cid not in champions:
            raise ValueError('Choose a valid champion.')
        if cid in used:
            raise ValueError('This champion has already been picked or banned.')
        if kind=='pick' and cid in prior[tid]:
            raise ValueError('This champion is excluded by prior-game rules.')
        if kind=='ban' and all(cid in prior[t] for t in teams):
            raise ValueError('This champion is already excluded for both teams.')
        used.add(cid)
        if kind=='ban': bans.add(cid)
        else: picks[tid].append(cid)
    next_action=None
    if len(actions)<20:
        kind,who,phase=ORDER[len(actions)]
        next_action={'kind':kind,'team':order[who],'phase':phase,'number':len(actions)+1}
    return {'bans':bans,'picks':picks,'next':next_action,'complete':len(actions)==20}
