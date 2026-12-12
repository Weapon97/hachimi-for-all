from cast import Track
s=Track(1)
# Opening call, lower answer and the lift into the chorus.
s.line(0,'hjmMB',[(.025,68,.875),(1.48,75,.446),(2,74,.475),(2.63,75,.385),(3.098,70,.675)],dbl=.15)
s.line(4,'DODOJ',[(.04,68,.837),(1.49,75,.436),(2,74,.388),(2.6,75,.32),(3.044,74,.598)],dbl=.17)
for b in (0,4):
    s.line(b,'dutny',[(.063,56,.82),(1.527,63,.385),(2.045,62,.353),(2.625,63,.305),(3.094,58 if b==0 else 62,.57)],vol=.41,pan=.27,back=True)
s.line(8,'dudutny',[(.11,56,.31),(.507,58,.411),(1,59,.339),(1.493,58,.433),(2.017,59,.846),(3.377,59,.45),(4.02,58,.401)])
s.line(12,'hjm',[(.47,71,.486),(1.446,70,.486),(2.03,68,.664,dict(curve=((0,.9),(.25,.2),(.61,0),(1,-2.9))))],dbl=.093)
# High lead, low octave reinforcement, and a separate answer.
for rep in (0,1):
    b=16+rep*16
    trio='hjm' if rep==0 else 'DOJ'
    for j in (0,2):
        s.line(b+j,trio,[(.516,71,.412),(.994,70,.334),(1.475,66,.704)],dbl=.175)
        s.line(b+j,trio,[(.528,59,.398),(1.015,58,.312),(1.487,54,.668)],vol=.30,back=True,pan=-.23)
    s.line(b+4,'MBaxg' if rep==0 else 'cccef',[(.355,66,.39),(.922,66,.351),(1.456,63,.356),(1.958,64,.372),(2.47,63,.78)],dbl=.139)
    s.line(b+7,'hjm',[(.482,64,.576),(1.182,64,.537),(2.501,66,1.149,dict(curve=((0,-.32),(.131,.37),(.32,0),(.70,0),(1,-1.79)),dbl=.235))],dbl=.17)
    s.line(b+7,'hjm',[(.49,59,.563),(1.204,59,.515),(2.523,59,1.1)],vol=.33,pan=.38,back=True)
    s.line(b+11,'dudutny',[(.973,58,.36),(1.452,59,.331),(1.969,58,.325),(2.493,54,.344),(2.99,58,.335),(3.452,59,.41),(3.964,58,.896,dict(curve=((0,.1),(.40,0),(.65,-3.7),(1,-4))))],dbl=.133)
# Sixteen eighth-note slots. Leave the open end of each line to the bass voice.
for b,w in [(48,'hhhhjmhhhjm'),(56,'DDDDOJDDDOJ')]:
    for j,c in enumerate(w):
        s.put(b+.473+j*.5,c,71 if j not in [1,3,7] else 70.83,.358 if j!=10 else .572,vol=(.92 if j<3 else 1),pan=((j%2)-.5)*.13,dbl=.133 if j in [5,10] else 0)
    s.line(b,'MMMB',[(6.36,56,.244),(6.712,56,.241),(7.061,56,.269),(7.418,56,.486)],vol=.98)
s.finish()
