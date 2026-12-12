from cast import Track
s=Track(0)
# 50.58: pickups, the upward turn and the release share a single syllable.
rise=((0,-.35),(.13,.15),(.27,2),(.52,2),(.66,1.65),(.72,0),(.96,0),(1,-.45))
lead=[(.57,62,.38),(1,62,.426),(1.51,62,.407),(2,65,.424),(2.5,67,.392),(3.02,65,.364),(3.51,67,1.66,dict(curve=rise,dbl=.185))]
answer=[(5.4,65,.61),(6.125,67,.4),(6.71,62,.36),(7.403,65,.263),(7.755,62,.904,dict(dbl=.168))]
s.line(0,'MBMBhjm',lead)
s.line(0,'axgMB',answer)
s.line(8,'DODOJ',lead[2:])
s.line(8,'dutny',[(b,p-12,l) for b,p,l,*_ in answer])
s.line(16,'MBhjm',lead[2:],dbl=.1)
s.line(16,'DOJMB',answer,dbl=.13)
# Four calls before the pitch-cut break.
s.line(24,'axgg',[(1.49,62,.4),(2,65,.38),(2.5,67,.47),(3.49,67,1.28,dict(curve=((0,1.9),(.22,2),(.34,0),(.84,0),(1,-.7)),dbl=.23))])
s.line(28,'dutny',[(1.39,53,.51),(2.05,55,.33),(2.53,50,.44),(3.369,53,.36),(3.82,50,1.13,dict(dbl=.17))])
s.line(32,'HLQ',[(1.518,60,.391),(2,60,.328),(2.492,60,.55)],dbl=.11)
s.put(35.55,'K',62,1.61,curve=((0,2.85),(.13,0),(.68,0),(.82,1.56),(1,4.64)),dbl=.235)
# Track the octave-spliced calls. Short repeated cuts keep the drum gaps clear.
for r in (0,8):
    s.line(36+r,'hjm',[(1.5,74,.34),(2.02,72,.51),(2.74,69,.5)],dbl=.17)
    s.line(36+r,'MB',[(3.53,62,.74),(4.5,62,.82,dict(curve=((0,0),(.49,.35),(.9,1.9),(1,2.1))))],dbl=.135)
    s.line(36+r,'DOJ',[(5.51,74,.36),(6,72,.495),(6.734,69,.804,dict(dbl=.22))])
    if not r:
        s.put(43.82,'d',50,.72,.91)
        s.put(44.61,'u',50,.695,.91)
    else:
        s.put(50.756,'m',57,.838,.46,pan=.3,back=True)
s.finish()
