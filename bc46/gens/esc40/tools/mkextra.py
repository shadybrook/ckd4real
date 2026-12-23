"""Ties, weights and faces for tools/place_anneal.c. python3 mkextra.py > extra.txt"""
import sys
o=[]
MCU={1:'U18',2:'U20',3:'U22',4:'U24'}
C={1:('C95','C96','C97'),2:('C110','C111','C112'),3:('C125','C126','C127'),4:('C140','C141','C142')}
for n,u in MCU.items():
    a,b,c=C[n]
    o+=["TIE %s 1 %s 1 2 2.6"%(a,u),"TIE %s 1 %s 17 2 2.6"%(b,u),"TIE %s 1 %s 17 1 3.6"%(c,u)]
    o+=["W E%d_VDDA 1.6"%n,"W E%d_NRST 1.0"%n,"W E%d_BOOT0 0.8"%n]
o+=["TIE C1 1 U1 3 2 2.5","TIE U1 4 @15.9,31.65 - 1.2 5","TIE U1 5 @19.0,31.65 - 0.8 6"]
o+=["TIE C5 1 U2 2 2 4","TIE C4 1 U2 3 1.5 4.5","TIE C6 1 U2 2 2 2.8","TIE C15 1 U4 1 1.5 3.2","TIE C16 1 U4 1 1.5 3.6","TIE C14 1 U4 6 1.5 3.2"]
o+=["TIE C9 1 L1 2 0.8 6","TIE C10 1 L1 2 0.8 6","TIE C11 1 L1 2 0.8 7"]
o+=["TIE C137 1 @4.7,31.0 - 1.5 4.5","TIE C122 1 @35.3,9.0 - 1.5 4.5"]
# bulk: two more 10 uF per ESC, near its FETs' VBAT rows and the centre column
o+=["TIE C139 1 @8,27 - 0.25 14","TIE C138 1 @5,30 - 0.25 14","TIE C109 1 @32,27 - 0.25 14","TIE C124 1 @32,13 - 0.25 14","TIE C123 1 @35,10 - 0.25 14","TIE C154 1 @8,13 - 0.25 14"]
o+=["TIE D1 1 @19.8,30 - 0.4 14"]
o+=["TIE %s 1 @20,20 - 0.01 40"%r for r in('P41','P52','P53')]
o+=["W *SWDIO 0.35","W *SWCLK 0.35","W *DSHOT 0.6","W CURR_OUT 0.4","W BUCK_BOOT 3","W BUCK_SW 2.5","W BUCK_FB 2","W BUCK_VCC 3","W V5 0.8","W *_PH_ 0.5","W *_NTC 0.7","W *_CUR 0.5"]
o+=["FACE U2 F","FACE L1 F","RING 0.75 5"]
o+=["VIAROOM %s"%__import__("os").environ.get("VR","0.7")]
o+=["KEEP F 17.5 27.8 22.1 30.4","KEEP B 17.5 27.8 22.1 34.8"]      # VBAT pours and extra vias in front of the shunt
print("\n".join(o))
import re
G=float(sys.argv[1]) if len(sys.argv)>1 else 0.08
for l in open('model.txt'):
    if l.startswith('PART'):
        r,v=l.split()[1:3]
        print('GROW %s %.3f'%(r, G if not v.startswith(('AT32',)) else 0.0))
