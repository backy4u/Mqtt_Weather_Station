"""Network-architecture figures for Articles 1 and 2, drawn from the code.

Every size and count below was measured from research/sim (fedglio.make_unet,
fl.add_adapters, a2_model.MGMTFusion) on 7 Dec 2026:
  U-Net without adapters 16,673,513 parameters; with rank-16 adapters (chosen by the
  search, 12 Dec 2026) 16,699,113; encoder 8,621,248; adapters (r = 16) 25,600;
  encoder instance-norm scale/shift 4,800; feature maps for a 128^3 patch:
  32x128^3, 64x64^3, 128x32^3, 256x16^3, 320x8^3; output 3x128^3.
  MGMT fusion model total 8,653,505.
Style follows Figure 2 of each article (white, light grey boxes, blue highlight).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = Path(__file__).parent
INK, SUB, EDGE = "#1a1a1a", "#555555", "#c8c8c2"
BLUE_E, BLUE_F = "#2f6fd6", "#e3ecf8"
GREY_F = "#ecebe7"
ORANGE_E, ORANGE_F = "#d9822b", "#fbeedd"
plt.rcParams.update({"font.family": "DejaVu Sans"})


def box(ax, x, y, w, h, title, lines=(), fc="white", ec=EDGE, lw=1.4, tsize=10.5, lsize=8.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=fc, ec=ec, lw=lw))
    ax.text(x + 0.15, y + h - 0.2, title, fontsize=tsize, weight="bold", color=INK, va="top")
    for i, l in enumerate(lines):
        ax.text(x + 0.15, y + h - 0.55 - i * 0.3, l, fontsize=lsize, color=SUB, va="top")


def arrow(ax, x0, y0, x1, y1, text=None, color="#9a9a94", ls="-", tx=0, ty=0.12, rad=0.0):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=11,
                                 color=color, lw=1.2, ls=ls, connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((x0 + x1) / 2 + tx, (y0 + y1) / 2 + ty, text, fontsize=8.3, color=SUB, ha="center")


def article1():
    fig, ax = plt.subplots(figsize=(13.6, 8.9)); ax.set_xlim(0, 13.6); ax.set_ylim(0, 8.9); ax.axis("off")
    ax.text(0.2, 8.75, "Residual 3D U-Net with local adapters and normalisation (16,699,113 parameters)",
            fontsize=13, weight="bold", color=INK, va="top")
    enc = [("Input block", "32 × 128³"), ("Down 1", "64 × 64³"), ("Down 2", "128 × 32³"),
           ("Down 3", "256 × 16³"), ("Bottleneck", "320 × 8³")]
    dec = [("Up 4", "256 × 16³"), ("Up 3", "128 × 32³"), ("Up 2", "64 × 64³"), ("Up 1", "32 × 128³")]
    w, h, ex = 2.3, 0.85, 0.35
    ys = [6.35, 5.15, 3.95, 2.75, 1.55]
    box(ax, ex, 7.55, w, 0.7, "MRI patch  4 × 128³", ("T1, T1-Gd, T2, FLAIR",), fc=GREY_F, tsize=9.8, lsize=8.3)
    arrow(ax, ex + w / 2, 7.55, ex + w / 2, ys[0] + h)
    ax_ = ex + w + 0.3; aw = 2.2
    for i, ((t, sz), y) in enumerate(zip(enc, ys)):
        box(ax, ex, y, w, h, t, (sz,), fc=BLUE_F, ec=BLUE_E, lw=1.6, tsize=10)
        box(ax, ax_, y + 0.07, aw, h - 0.14, "LoRA adapter, r = 16", ("x + B(A(x)), 1×1×1 convs",),
            fc=ORANGE_F, ec=ORANGE_E, tsize=8.8, lsize=7.9)
        arrow(ax, ex + w, y + h / 2, ax_, y + h / 2, color=ORANGE_E)
        if i < 4:
            arrow(ax, ex + w / 2, y, ex + w / 2, ys[i + 1] + h)
    dx = 8.2
    dys = [2.75, 3.95, 5.15, 6.35]
    for (t, sz), y in zip(dec, dys):
        box(ax, dx, y, w, h, t, (sz,), fc="white", tsize=10)
    arrow(ax, ax_ + aw, ys[4] + h / 2, dx + w / 2, dys[0], rad=0.25)
    for a, b in zip(dys[:-1], dys[1:]):
        arrow(ax, dx + w / 2, a + h, dx + w / 2, b)
    for y_e, y_d in zip(ys[:4][::-1], dys):
        arrow(ax, ax_ + aw, y_e + h / 2, dx, y_d + h / 2, color="#b5b5ae", ls="--")
    ax.text((ax_ + aw + dx) / 2, 7.4, "skip connections (concatenated)", fontsize=8.5, color=SUB, ha="center")
    ox = dx + w + 0.45
    box(ax, ox, 6.15, 2.45, 1.15, "Output", ("3 sigmoid maps, 128³", "ET, TC, WT"), fc=GREY_F, tsize=10, lsize=8.5)
    arrow(ax, dx + w, dys[3] + h / 2, ox, 6.78)
    box(ax, ox, 3.95, 2.45, 2.05, "Deep supervision", ("extra 1×1×1 heads on the", "64³ and 32³ decoder levels",
        "(training only)", "loss: Dice + BCE"), fc="white", tsize=10, lsize=8.5)
    arrow(ax, dx + w, dys[2] + h / 2, ox, 5.4)
    arrow(ax, dx + w, dys[1] + h / 2, ox, 4.5)
    notes = ["Input, Down, Bottleneck: residual blocks (Down and Bottleneck use stride 2).  Up: transposed convolution (×2), concatenate the skip, two plain convolutions (no residual).",
             "Every block: 3×3×3 convolutions, instance normalisation with learnable scale and shift, LeakyReLU (0.01).",
             "Bottleneck mean and variance per channel (640 numbers) are clipped, noised and sent with each update."]
    for k, t in enumerate(notes):
        ax.text(0.35, 1.2 - k * 0.27, t, fontsize=8.4, color=SUB)
    leg = [(BLUE_F, BLUE_E, "Encoder: shared, averaged across hospitals (8,621,248 parameters)"),
           ("white", EDGE, "Decoder: similarity-weighted average across hospitals"),
           (ORANGE_F, ORANGE_E, "Stays in the hospital: adapters (25,600) + encoder instance-norm scale and shift (4,800)")]
    for k, (fc, ec, t) in enumerate(leg):
        xx, yy = 0.35 + (k % 2) * 6.6, 0.12 - (k // 2) * 0.0
        if k == 2:
            xx, yy = 0.35, -0.28
        ax.add_patch(FancyBboxPatch((xx, yy), 0.32, 0.22, boxstyle="round,pad=0.01,rounding_size=0.04", fc=fc, ec=ec, lw=1.4))
        ax.text(xx + 0.45, yy + 0.11, t, fontsize=8.6, color=INK, va="center")
    ax.set_ylim(-0.45, 8.9)
    fig.savefig(OUT / "article1_model_architecture.png", dpi=300, bbox_inches="tight", facecolor="white")


def article2():
    fig, ax = plt.subplots(figsize=(13.2, 6.6)); ax.set_xlim(0, 13.2); ax.set_ylim(0, 6.6); ax.axis("off")
    ax.text(0.2, 6.4, "Gated multimodal MGMT model (8,653,505 parameters)", fontsize=13, weight="bold",
            color=INK, va="top")
    # image path
    box(ax, 0.3, 4.6, 2.6, 1.05, "MRI crop  4 × 128³", ("T1, T1-Gd, T2, FLAIR", "centred on the tumour"), fc=GREY_F)
    box(ax, 3.3, 4.6, 2.9, 1.05, "Image encoder", ("Article 1 encoder, 5 levels", "→ 320 × 8³ (8,621,248)"),
        fc=BLUE_F, ec=BLUE_E, lw=1.6)
    box(ax, 6.6, 4.6, 2.6, 1.05, "Pool + project", ("global average → 320", "dropout 0.3 → linear 64"))
    arrow(ax, 2.9, 5.12, 3.3, 5.12); arrow(ax, 6.2, 5.12, 6.6, 5.12)
    # clinical path
    box(ax, 0.3, 2.3, 2.6, 1.05, "Clinical input  (4)", ("age, sex", "+ missing-value flags"), fc=GREY_F)
    box(ax, 3.3, 2.3, 2.9, 1.05, "Clinical MLP", ("4 → 32 → 32, ReLU", "dropout 0.2"))
    box(ax, 6.6, 2.3, 2.6, 1.05, "Project + token", ("linear 32 → 64; learned", "token if data absent"))
    arrow(ax, 2.9, 2.82, 3.3, 2.82); arrow(ax, 6.2, 2.82, 6.6, 2.82)
    # fusion
    box(ax, 9.65, 3.15, 3.25, 1.75, "Gated fusion",
        ("g = σ(W [h_img ; h_clin])  (128 → 64)", "h = g·h_img + (1 − g)·h_clin",
         "planned: clinical branch dropped", "with p = 0.3 in training"), fc=BLUE_F, ec=BLUE_E, lw=1.6)
    arrow(ax, 9.2, 5.12, 9.65, 4.55)
    arrow(ax, 9.2, 2.82, 9.65, 3.45)
    ax.text(9.75, 5.2, "h_img (64)", fontsize=8.3, color=SUB, ha="left")
    ax.text(9.75, 2.65, "h_clin (64)", fontsize=8.3, color=SUB, ha="left")
    box(ax, 9.65, 0.95, 3.25, 1.2, "Head", ("linear 64 → 1 → sigmoid", "P(MGMT methylated)"), fc=GREY_F)
    arrow(ax, 11.27, 3.15, 11.27, 2.15)
    # explanations
    box(ax, 0.3, 0.55, 8.9, 1.25, "Explanations computed on this model",
        ("Where in the scan: 3D Grad-CAM++ and integrated gradients (IG)",
         "Which MRI sequence: occlusion and IG per input channel  ·  Which clinical variable: KernelSHAP on age and sex"),
        fc="white", lsize=8.4)
    fig.savefig(OUT / "article2_model_architecture.png", dpi=300, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    article1(); article2(); print("written")
