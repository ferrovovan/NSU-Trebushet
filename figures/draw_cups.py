# -*- coding: utf-8 -*-
"""Рис. 3 (§2) — отражён по Y: метание влево, ось X в сторону метания.
Рис. 6 (§6) — без изменений ориентации, чаша-бочка (узкая)."""
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle, Circle, Polygon, PathPatch
from matplotlib.path import Path
plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 11})
LW = 1.5; C = "#1a1a1a"; G = "#bdbdbd"; GF = "#ececec"
BW, BH, BBULGE = 24, 56, 4          # бочонок: узкий, как бочка


def vbarrel(ax, bx, by, w, h, bulge, ec, fc, z, ang=0.0, lw=LW, rim=4.0):
    """Бочонок: дно в (bx,by), ось наклонена на ang° от вертикали ( counter-clockwise + ).
    Ось перпендикулярна рычагу: ang = ±36° (по модели FreeCAD)."""
    import numpy as _np
    t=_np.radians(ang)
    u=_np.array([-_np.sin(t),_np.cos(t)]); v=_np.array([_np.cos(t),_np.sin(t)])
    C=_np.array([bx,by],float)
    def P(s_,w_): return C+u*s_+v*w_
    verts=[P(0,-w/2),P(h*0.3,-w/2-bulge),P(h*0.7,-w/2-bulge),P(h,-w/2),
           P(h,-w/2-rim),P(h,w/2+rim),P(h,w/2),
           P(h*0.7,w/2+bulge),P(h*0.3,w/2+bulge),P(0,w/2),P(0,-w/2)]
    codes=[Path.MOVETO]+[Path.CURVE4]*3+[Path.LINETO]*2+[Path.LINETO]+[Path.CURVE4]*3+[Path.LINETO]
    ax.add_patch(PathPatch(Path(verts,codes),ec=ec,fc=fc,lw=lw,zorder=z))
    ax.plot(*zip(P(h,-w/2-rim),P(h,w/2+rim)),color=ec,lw=lw+0.9,zorder=z,solid_capstyle="butt")
    return P


def arrowto(ax, xa, ya, xb, yb, lw=LW, ms=14, double=False, col=C):
    ax.annotate("", xy=(xb, yb), xytext=(xa, ya),
                arrowprops=dict(arrowstyle="<|-|>" if double else "-|>",
                                lw=lw, color=col, mutation_scale=ms))


# ═════════════ рис. 3 (§2): метание ВЛЕВО ═════════════
fig, ax = plt.subplots(figsize=(7.2, 5.6)); ax.set_aspect("equal"); ax.axis("off")
ax.add_patch(Rectangle((103.8, 0), 136.2, 12, ec=C, fc="none", lw=LW))
ax.plot([224, 186], [12, 150], color=C, lw=LW); ax.plot([122, 158], [12, 150], color=C, lw=LW)
ax.plot([136, 210], [60, 60], color=C, lw=1.2)
ax.add_patch(Rectangle((152, 113), 40, 57, ec=C, fc="none", lw=LW))
x0, y0, x1, y1 = 248.0, 220.0, 41.0, 57.0        # кольцо → чаша
a = math.atan2(y1 - y0, x1 - x0); ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux; t = 6
ax.add_patch(Polygon([(x0 + t * vx, y0 + t * vy), (x1 + t * vx, y1 + t * vy),
                      (x1 - t * vx, y1 - t * vy), (x0 - t * vx, y0 - t * vy)],
                     closed=True, ec=C, fc="none", lw=LW))
ax.add_patch(Circle((248, 222), 9, ec=C, fc="none", lw=LW))
ax.annotate("кольцо", (248, 236), ha="center", fontsize=10)
ax.plot([-1.7, 166.2], [160, 160], color=C, lw=0.6, ls=(0, (6, 3)), zorder=4)
ax.add_patch(Circle((171.7, 160), 5.5, ec=C, fc="white", lw=1.4, zorder=5))
ax.plot([171.7], [160], marker="+", color=C, ms=7, zorder=6)
ax.text(162, 168, "ось O", fontsize=10, ha="right", zorder=7,
        bbox=dict(fc="white", ec="none", pad=0.5))
# чаша-бочка (узкая) СТРОГО перпендикулярно рычагу:
# ось бочки = нормаль к линии рычага кольцо(248,220)→чаша(41,57), дно у среза рычага
import numpy as _np
_ez=_np.array([(x1-x0),(y1-y0)],float); _ez/=_np.linalg.norm(_ez)   # у кол-а к чаше (вниз-влево)
_nup=_np.array([_ez[1],-_ez[0]])                                     # нормаль вверх-влево (от рычага наружу)
_ang=_np.degrees(_np.arctan2(-_nup[0],_nup[1]))                      # уклон оси от вертикали = наклону рычага
_u=_np.array([-_np.sin(_np.radians(_ang)),_np.cos(_np.radians(_ang))]); _v=_np.array([_np.cos(_np.radians(_ang)),_np.sin(_np.radians(_ang))])
_B=_np.array([x1,y1]); _P=lambda s_,w_: _B+_u*s_+_v*w_
vbarrel(ax, x1, y1, BW, BH, BBULGE, C, "white", 8, ang=float(_ang), rim=4.0)
p1,p2=_P(6,-11),_P(6,11)
ax.plot([p1[0],p2[0]],[p1[1],p2[1]],color=C,lw=1.1,zorder=9)
_bc=_P(16,0); ax.add_patch(Circle(tuple(_bc),11,ec=C,fc="none",lw=1.2,zorder=9))
ax.text(56, 10, "чаша-бочка", fontsize=9, ha="left")
ax.text(56, 0, "со снарядом", fontsize=9, ha="left")
# крюк справа
ax.add_patch(Rectangle((228, 2), 14, 80, ec=C, fc="none", lw=1.2))
ax.add_patch(Circle((235, 86), 6, ec=C, fc="none", lw=1.3))
ax.text(252, 40, "крюк", ha="left", fontsize=10)
ax.plot([248, 235], [213, 92], color=C, lw=1.2, ls=(0, (4, 3)))
# направление метания — в сторону крюка (чаша проходит вверх и раскрывается к крюку)
# чаша вращается по дуге вокруг O (171.7; 160) и раскрывается к крюку:
P=np.array([171.7,160.0]); R=166.0
ang0,ang1=218.2,72.0
ts=[math.radians(ang0+(ang1-ang0)*i/48) for i in range(49)]
bx=[P[0]+R*math.cos(t) for t in ts]; by=[P[1]+R*math.sin(t) for t in ts]
ax.plot(bx,by,color=C,lw=1.0,ls=(0,(5,3)),zorder=2)
ve=(math.sin(math.radians(ang1)),-math.cos(math.radians(ang1)))
ax.annotate("",xy=(bx[-1]+38*ve[0],by[-1]+38*ve[1]),xytext=(bx[-1],by[-1]),
    arrowprops=dict(arrowstyle="-|>",lw=1.2,color=C,mutation_scale=9))
ax.text(244,318,"направление метания",ha="center",fontsize=10)
# 251 мм вдоль рычага
ox, oy = -18 * vx, -18 * vy
arrowto(ax, x0 + ox + 30 * ux, y0 + oy + 30 * uy, x1 + ox - 30 * ux, y1 + oy - 30 * uy,
        lw=0.9, ms=8, double=True)
ax.text(196, 234, "251 мм", fontsize=10, rotation=38, ha="center", va="bottom")


def vdim(x, y0_, y1_, txt, dx=-8):
    arrowto(ax, x, y0_, x, y1_, lw=0.9, ms=8, double=True)
    ax.text(x + dx, (y0_ + y1_) / 2, txt, fontsize=10, rotation=90, va="center", ha="right")


vdim(-8, 0, 160, "160 мм"); vdim(-28, 0, 220, "220 мм")
arrowto(ax, 103.8, -14, 240, -14, lw=0.9, ms=8, double=True)
ax.text(172, -20, "136,2 мм", ha="center", fontsize=10)
ax.plot([240, 240], [-2, -16], color=C, lw=0.5); ax.plot([103.8, 103.8], [-2, -16], color=C, lw=0.5)
# оси координат у крюка (справа), X — влево, в сторону метания
arrowto(ax, 262, -26, 214, -26); ax.text(209, -31, "X", fontsize=13, style="italic")
arrowto(ax, 262, -26, 262, 26); ax.text(268, 28, "Y", fontsize=13, style="italic")
ax.text(266, -40, "O (0; 0)", fontsize=10, ha="center")
ax.set_xlim(-46, 312); ax.set_ylim(-50, 335)
fig.savefig("figures/sketch_scheme.png", dpi=150, bbox_inches="tight"); plt.close(fig)

# ═════════════ рис. 6 (§6): центры тяжести ═════════════
fig, ax = plt.subplots(figsize=(8.2, 5.0)); ax.set_aspect("equal"); ax.axis("off")


def rrect(Xi, Yi, w, h, ang, ec, fc, z, lw=1.7):
    aa = math.radians(ang); uu, vv = math.cos(aa), math.sin(aa); ww, zz = -vv, uu
    P = [(Xi + w / 2 * uu + h / 2 * ww, Yi + w / 2 * vv + h / 2 * zz),
         (Xi + w / 2 * uu - h / 2 * ww, Yi + w / 2 * vv - h / 2 * zz),
         (Xi - w / 2 * uu - h / 2 * ww, Yi - w / 2 * vv - h / 2 * zz),
         (Xi - w / 2 * uu + h / 2 * ww, Yi - w / 2 * vv + h / 2 * zz)]
    ax.add_patch(Polygon(P, closed=True, ec=ec, fc=fc, lw=lw, zorder=z))


rrect(37, 56.5, 22, 119, -18.6, G, GF, 1)
rrect(115, 56.5, 22, 119, 18.6, G, GF, 1)
ax.add_patch(Rectangle((66, 0), 20, 113, ec=G, fc=GF, lw=1.3, zorder=1))
ax.add_patch(Rectangle((56, 113), 40, 57, ec=G, fc=GF, lw=1.3, zorder=1))
a6 = math.radians(-32.2); u6, v6 = math.cos(a6), math.sin(a6)
rrect(104, 140.5, 251, 26, -32.2, G, GF, 2)
ex, ey = 104 - 125.5 * u6, 140.5 - 125.5 * v6
ax.add_patch(Circle((ex + 2, ey - 6), 8, ec=G, fc="none", lw=1.7, zorder=3))
ax.plot([ex + 2, 16], [ey - 14, 87], color=G, lw=1.7, ls=(0, (4, 3)), zorder=1)
ax.add_patch(Rectangle((6, 2), 20, 80, ec=G, fc=GF, lw=1.3, zorder=1))
ax.add_patch(Circle((16, 84), 7, ec=G, fc="none", lw=1.5, zorder=2))
vbarrel(ax, 197, 37, BW, BH, BBULGE, G, GF, 2, ang=-36.0, lw=1.4, rim=4.0)
ax.add_patch(Circle((205.3, 48.1), 11, ec=G, fc="none", lw=1.2, zorder=3))


def num(Xi, Yi, w, h, ang, N, dx, dy):
    rrect(Xi, Yi, w, h, ang, C, "none", 4)
    ax.add_patch(Circle((Xi, Yi), 4, ec=C, fc=C, zorder=5))
    ax.text(Xi + dx, Yi + dy, str(N), fontsize=15, zorder=5,
            bbox=dict(fc="white", ec="none", pad=0.5))


num(37, 56.5, 22, 119, -18.6, 1, -13, 0)
num(115, 56.5, 22, 119, 18.6, 2, 10, 0)
num(76, 56.5, 20, 113, 0, 3, 7, 2)
num(76, 141.5, 40, 57, 0, 4, 7, 3)
num(104, 140.5, 251, 26, -32.2, 5, 8, 6)
ax.add_patch(Rectangle((196, 45), 36, 30, ec=C, fc="none", lw=1.7, zorder=4))
ax.add_patch(Circle((214, 60), 4, ec=C, fc=C, zorder=5))
ax.text(244, 56, "6", fontsize=15, zorder=5, bbox=dict(fc="white", ec="none", pad=0.5))
ax.add_patch(Rectangle((6, 2), 20, 85, ec=C, fc="none", lw=1.7, zorder=4))
ax.add_patch(Circle((16, 44.5), 4, ec=C, fc=C, zorder=5))
ax.text(4, 47, "7", fontsize=15, zorder=5, bbox=dict(fc="white", ec="none", pad=0.5))
ax.add_patch(Circle((76, 160), 5.5, ec=C, fc="white", lw=1.4, zorder=6))
ax.plot([76], [160], marker="+", color=C, ms=7, zorder=7)
ax.text(58, 176, "ось O", fontsize=10, ha="right", zorder=6,
        bbox=dict(fc="white", ec="none", pad=0.5))
ax.annotate("", xy=(36, -20), xytext=(-14, -20),
            arrowprops=dict(arrowstyle="-|>", lw=1.7, color=C, mutation_scale=14))
ax.text(41, -26, "X", fontsize=15, style="italic")
ax.annotate("", xy=(-14, 36), xytext=(-14, -20),
            arrowprops=dict(arrowstyle="-|>", lw=1.7, color=C, mutation_scale=14))
ax.text(-23, 38, "Y", fontsize=15, style="italic")
ax.text(-24, -33, "O (0; 0)", fontsize=10)
ax.annotate("", xy=(240, -46), xytext=(0, -46),
            arrowprops=dict(arrowstyle="<|-|>", lw=1.0, color=C, mutation_scale=9))
ax.plot([0, 0], [-8, -48], color=C, lw=0.6); ax.plot([240, 240], [42, -48], color=C, lw=0.6)
ax.text(120, -50, "240 мм", ha="center", va="top", fontsize=10)
ax.set_xlim(-42, 262); ax.set_ylim(-64, 226)
fig.savefig("figures/cg_scheme.png", dpi=150, bbox_inches="tight"); plt.close(fig)
print("mirror fig3 + narrow barrel ok")
