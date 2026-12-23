"""Aletas: las dos grandes de lona bajo la popa, con costillas y grapas de acero; el lastre de la quilla con su esfera rayada y la aleta central."""
from lines import *
from castle import horn
from stern import slit


# ================================================================================================ aletas de popa (px del perfil: canto de popa y canto de proa)
TRAIL = [(675, 750), (677, 753), (679, 756), (681, 759), (683, 763), (685, 768), (688, 782), (688, 800), (682, 819), (668, 841), (650, 855), (651, 866), (653, 879), (656, 918), (658, 950), (659, 976), (659, 999), (659, 1018)]
LEAD = [(766, 734), (760, 740), (758, 746), (762, 752), (771, 756), (782, 758), (783, 772), (781, 789), (770, 824), (745, 856), (741, 865), (739, 873), (737, 882), (732, 917), (727.5, 951), (724, 979), (722, 1005), (728, 1040)]
CORNER = 10                                                # esquina viva del canto de popa
SP = table([(100, 183), (108, 187.6), (115, 188.6), (124, 190), (135, 194), (165, 200), (195, 206), (229, 214), (254, 221), (290, 228), (324, 235), (352, 240), (378, 244), (425, 248)])
PER = 3

def ctrl(q): return catmull(q[:CORNER + 1], PER) + catmull(q[CORNER:], PER)[1:]
T_, L_ = ctrl(TRAIL), ctrl(LEAD)

def fin(v, u):
    """Punto de la superficie media: v = posición a lo largo (índice de LEAD/TRAIL), u = 0 canto de popa, 1 canto de proa."""
    x = clamp(v / (len(TRAIL) - 1)) * (len(T_) - 1); i = min(int(x), len(T_) - 2); f = x - i; t = (lerp(T_[i][0], T_[i + 1][0], f), lerp(T_[i][1], T_[i + 1][1], f)); l = (lerp(L_[i][0], L_[i + 1][0], f), lerp(L_[i][1], L_[i + 1][1], f))
    px_, py_ = lerp(t[0], l[0], u), lerp(t[1], l[1], u); h = 620 - py_ + 7.4; s = SP(-h) + (1 - u) * 7 * sstep(130, 235, -h); return P(px_ + .09 * s + 6, s, 620 - py_ + .035 * s)

def fin_n(v, u):
    n = (fin(v, min(1, u + .04)) - fin(v, max(0, u - .04))).cross(fin(min(17, v + .2), u) - fin(max(0, v - .2), u)).normalized(); return n if n.x > 0 else -n

def big_fins():
    nv, nu = 17 * PER, 10; vs = [i / PER for i in range(nv + 1)]; TH = lambda u: lerp(1.0, 2.5, sstep(0, .92, u))
    A = [[fin(v, k / nu) + fin_n(v, k / nu) * TH(k / nu) for k in range(nu + 1)] for v in vs]; B = [[fin(v, k / nu) - fin_n(v, k / nu) * TH(k / nu) for k in range(nu + 1)] for v in vs]
    emit('Fin_Canvas', grid([a + list(reversed(b)) for a, b in zip(A, B)], closed_u=True), 'canvas', 'Fins', mirror=True, sharp=40)
    g = Geo()                                                               # orlas doradas de los cantos y de la uña de arriba
    e = [v for v in vs if v <= 12]; q = [fin(v, .02) for v in e]; g.join(sweep(q, pbar(5.6, 5.2, 1.2), [fin_n(v, .02) for v in e], scale=lambda t: 1 - .35 * t ** 4))
    e = [v for v in vs if v >= 5]
    for sg in (1, -1): q = [fin(v, .925) + fin_n(v, .925) * (sg * 2.5) for v in e]; g.join(sweep(q, pbar(5.4, 2.0, .7), [fin_n(v, .925) * sg for v in e]))
    e = [v for v in vs if v <= 5]; g.join(sweep([fin(v, .985) for v in e], pbar(4.6, 6.6, 1.2), [fin_n(v, .985) for v in e])); g.join(tube([fin(17, k / 8) for k in range(9)], 1.7, 6)); e = [v for v in vs if v >= 11]; g.join(tube([fin(v, 0) for v in e], 1.5, 6))
    ribs = [(5.6, 0), (8.05, 1), (9.4, 2), (11.95, 3), (13, 3), (14, 3), (15, 3), (16, 3)]
    for v, k in ribs:
        for sg in (1, -1): q = [fin(v, u / 12) + fin_n(v, u / 12) * (sg * (TH(u / 12) + .3)) for u in range(1, 12)]; g.join(tube(q, .95, 6))
    emit('Fin_Gold', g, 'gold', 'Fins', mirror=True)
    g = Geo(); e = [v for v in vs if v >= 9]; g.join(tube([fin(v, 1.0) for v in e], 3.1, 8, scale=lambda t: .5 + .5 * min(1, t * 6))); e = [v for v in vs if 5 <= v <= 9.4]; g.join(tube([fin(v, 1.0) for v in e], 2.0, 8))
    def clamp_(v, u0, u1, out, r):                                           # grapa en U que abraza el canto
        d = (fin(v, u1) - fin(v, u0)).normalized(); n = fin_n(v, u1); c = fin(v, u1); a = 3.9; back = (fin(v, u1) - fin(v, u0)).length; q = [c - d * back + n * (a - .8), c - d * back * .4 + n * a, c + d * (out * .35) + n * a, c + d * out, c + d * (out * .35) - n * a, c - d * back * .4 - n * a, c - d * back - n * (a - .8)]
        q = [p + V((0, 0, 1.6 * abs(i - 3) / 3)) for i, p in enumerate(q)]; return tube(catmull(q, 4), r, 8, scale=lambda t: taper(.05, .05, .45, .45)(t))
    for v, k in ribs[1:]: g.join(clamp_(v, .86 if v < 10 else .80, 1.0, 5.6, 2.1))
    for v, k in ribs:
        if k in (1, 3): g.join(clamp_(v, .16 if k == 3 else .12, 0.0, 6.0 if k == 3 else 2.8, 1.7))
    c = fin(17, 1.0); d = (fin(17, 1) - fin(16.2, 1)).normalized(); prof = [(2.6, -6)]
    for k in range(4): z = -5 + 3.1 * k; prof += [(3.0, z), (4.4 - .3 * k, z + .7), (4.4 - .3 * k, z + 2.0), (3.0, z + 2.6)]
    g.join(revolve(prof + [(3.4, 8), (3.4, 9), (.01, 9)], 14, c, d)); g.join(horn([c - d * 1, c - d * 8 - V((0, 6, 0)), c - d * 13 - V((0, 15, 0))], (1, 0, 0), 4.0, 2.6, 4))
    a1 = fin(5.6, .88); a2 = P(815, hull_s(812, -140) - 2, -140); d = (a2 - a1).normalized(); g.join(tube([a1, a2], 2.3, 10)); g.join(revolve([(2.4, -5), (3.4, -4), (3.4, 4), (2.4, 5)], 12, a1 + d * 8, d)); emit('Fin_Steel', g, 'steel', 'Fins', mirror=True)
    g = Geo(); p = a1.lerp(a2, .80); g.join(revolve([(.01, -5.4), (3.4, -4.4), (5, -1.6), (5, 1.6), (3.4, 4.4), (.01, 5.4)], 14, p, d)); emit('Fin_Hinge', g, 'gold', 'Fins', mirror=True)
    c2 = c + (fin(17, 1) - fin(16.2, 1)).normalized() * 9; dd = ((fin(17, 1) - fin(16.2, 1)).normalized() + V((0, .35, 0))).normalized(); g = Geo(); g.join(revolve([(3.2, 0), (3.9, 3), (2.3, 9.5), (.01, 16)], 6, c2, dd)); emit('Fin_Crystal', g, 'energy', 'Fins', mirror=True, sharp=10)


# ================================================================================================ lastre de la quilla
Msh = lambda s: Matrix(((0, 0, 1, s), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
def ventral():
    K = lambda h: lerp(1.0, .72, clamp((h + 200) / -57))
    def slab(o, w, bev, m, holes=()):
        g = Geo(); g.join(plate(o, 0, w, bev, holes, m), Msh(0)); g.map(lambda v: V((v.x * K(v.z), v.y, v.z))); return g
    lo = [(1003, -217), (1040, -218.5), (1056, -221), (1068, -226.5), (1075.5, -238), (1081, -252), (1088, -256.5), (1131, -256.5)]; fr = [(1133, -250), (1134.5, -238), (1142, -224), (1154, -211.5), (1172, -200)]
    o = [(1003, -188)] + lo + fr + [(1172, -188)]; emit('Keel_Pod', slab(o, 25, 2.0, 0), 'red', 'Fins', mirror=True)
    inn = [(1008, -190), (1008, -212.5), (1041, -214), (1057, -216.4), (1071, -223), (1080, -236), (1085, -249), (1090, -252), (1128, -252)]; g = Geo(); g.join(slab([(1002, -190)] + [(1002, -217.6), (1040, -219.6), (1056, -222.2), (1067, -227.8), (1074.4, -239), (1080, -253.4), (1087.4, -258), (1132, -258)] + list(reversed(inn)), 26.6, .8, 0))
    g.join(slab([(1057, -190), (1062, -190), (1064, -220), (1059, -218)], 26.4, .7, 0)); w = lambda h: 26.2 * K(h)
    for q in ([(1010, -204), (1016, -212), (1024, -203), (1031, -212.6), (1039, -203), (1046, -213.6), (1054, -204)], [(1010, -211), (1018, -203), (1027, -212), (1036, -204), (1043, -212), (1050, -204), (1056, -214)]): g.join(sweep([P(a, w(h) + .4, h) for a, h in q], pbar(1.8, 1.8, .4), (1, 0, 0)))
    g.join(slab([(1003, -217), (1014, -217), (1013, -222), (1004, -222)], 24, .6, 0)); emit('Keel_Pod_Gold', g, 'bronze', 'Fins', mirror=True)
    g = Geo(); g.join(slab([(1009, -191), (1009, -213), (1041, -214.6), (1058, -217), (1058, -191)], 25.8, .3, 0))
    for a0, a1, h0, h1 in ((1072, 1100, -205.6, -209.6), (1102, 1112, -204.4, -209)): g.join(slab([(a0, h1), (a1, h1), (a1, h0), (a0, h0)], 25.8, .4, 0))
    emit('Keel_Pod_Dark', g, 'dark', 'Fins', mirror=True)
    g = Geo(); s = 25 * K(-241); g.join(slit(P(1095.5, s, -241), V((1, 0, -.12)), (0, 1, 0), 21, 4.0, 0, 1)); g.join(slit(P(1110, s, -241), V((1, 0, -.12)), (0, 1, 0), 4.4, 4.0, 0, 1)); emit('Keel_Pod_Light', g, ['dark', 'ember'], 'Fins', mirror=True)
    q = [P(a + 1.5, 0, h) for a, h in [(1131, -256)] + fr]; up_ = [V((0, .8, -.6))] * len(q); g = Geo(); g.join(grid([[P(a + dx, sg * 26.4 * K(h), h) for a, h in [(1131, -256)] + fr] for sg, dx in ((0, -7), (1, -7), (1, 1.6), (0, 1.6))])); emit('Keel_Pod_Rim', g, 'red', 'Fins', mirror=True)
    # esfera rayada, medio embutida
    r = 38.5; c = P(1153.5, 0, -220.5); ax = V((0, .16, 1)).normalized(); band_ = lambda z: 1 if (z < -26 or -12.6 < z < -5 or 11.4 < z < 14.6) else 0; zs = sorted(set([r * sin(rad(t)) for t in range(-90, 91, 6)] + [z + d for z in (-26, -12.6, -5, 11.4, 14.6) for d in (-.3, .3)])); prof, ms = [], []
    for z in zs: prof.append((max(.01, sqrt(max(0, r * r - z * z)) - (1.3 if band_(z) and z > -26 else .7 if band_(z) else 0)), z))
    emit('Keel_Sphere', revolve(prof, 56, c, ax, (0, 1, 0), m=lambda i: band_((prof[i][1] + prof[i + 1][1]) / 2)), ['steel', 'dark'], 'Fins', sharp=50)
    # aleta central
    out = [(1046, -200), (1049, -222), (1050, -236), (1047, -246), (1040, -255), (1028, -261.5), (1031, -280), (1036, -320), (1041, -372.5), (1079, -390.5), (1076, -365), (1074, -340), (1075, -320), (1080, -305), (1090, -280), (1101, -256), (1101, -200)]
    o = [out[0]] + catmull(out[1:6], 4) + out[6:9] + catmull(out[9:16], 4) + [out[16]]; g = Geo(); g.join(plate(o, 0, 2.7, .7), Msh(0)); emit('Keel_Fin', g, 'canvas', 'Fins', mirror=True)
    lead = resample([P(a, 0, h) for a, h in catmull(out[9:16], 6)], 26); top_, bot_ = lead[-1].z, lead[0].z; W_ = lambda h: 18.5 * max(0.0, (h - bot_) / (top_ - bot_)) ** .5 + 2.0; bar_ = lambda a: -372.6 - (a - 1040) * .4667; rows = []
    for p in lead: w = W_(p.z); rows.append([V((0, p.y + 2.6, p.z)), V((w * .55, p.y + .2, p.z)), V((w, p.y - 4.4, p.z)), V((w * .8, p.y - 7.4, p.z)), V((2.4, p.y - 10.4, p.z)), V((0, p.y - 10.4, p.z))])
    low = [V((v.x, v.y, bar_(v.y))) for v in rows[0]]; rows = [low] + [r for r in rows if min(v.z - bar_(v.y) for v in r) > .4]; g = Geo(); g.join(grid(rows)); g.join(cap(rows[0], 0, flip=True)); g.join(cap(rows[-1], 0)); emit('Keel_Fin_Edge', g, 'red', 'Fins', mirror=True, sharp=24)
    g = Geo(); g.join(sweep([p + V((0, 2.4, 0)) for p in lead], pbar(1.8, 2.0, .5), (1, 0, 0), m=0)); g.join(sweep([P(1040, 0, -372), P(1082, 0, -391.6)], pbar(4.4, 7.4, 1.2), (1, 0, 0), m=0)); g.join(sweep([P(1079, 0, -256), P(1090, 0, -268), P(1097, 0, -258)], pbar(2.6, 6.6, .8), (1, 0, 0), m=0)); g.join(sweep([P(a, 0, h) for a, h in [(1028.6, -261.5), (1031.6, -280), (1036.6, -320), (1041.4, -372)]], pbar(2.2, 6.0, .6), (1, 0, 0), m=0))
    for sg in (1, -1):
        g.join(sweep([P(a, sg * 3.0, h) for a, h in ((1034, -278), (1047, -286), (1050.6, -290.5), (1057, -378))], pbar(1.6, 1.8, .4), (sg, 0, 0), m=0)); g.join(sweep([P(a, sg * 2.9, h) for a, h in ((1034, -267), (1045, -275), (1061, -278), (1061, -310))], pbar(1.0, 1.4, .3), (sg, 0, 0), m=0)); g.join(horn([P(1080, sg * 3.6, -322.6), P(1073, sg * 4.0, -319.6), P(1062, sg * 3.2, -312)], (sg, 0, 0), 2.6, 3.0, 5, m=0))
        g.join(sweep([P(a, sg * 2.8, h) for a, h in ((1046, -308), (1048.6, -308), (1051.6, -340), (1049, -340))], pbar(.9, 1.2, .2), (sg, 0, 0), closed=True, m=0))
    emit('Keel_Fin_Gold', g, 'gold', 'Fins')


def build():
    big_fins(); ventral()
