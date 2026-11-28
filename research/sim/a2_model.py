"""Article 2 model: Article 1 image encoder + clinical MLP + gated fusion.

Follows the Article 2 "Model" table exactly; parameter counts in the article
are measured from this file (python a2_model.py)."""
import torch
import torch.nn as nn
from fedglio import make_unet


class ImageEncoder(nn.Module):
    """Encoder half of the Article 1 network (input block -> bottleneck)."""
    def __init__(self):
        super().__init__()
        u = make_unet()
        self.input_block, self.downsamples, self.bottleneck = u.input_block, u.downsamples, u.bottleneck

    def forward(self, x):
        x = self.input_block(x)
        for d in self.downsamples:
            x = d(x)
        return self.bottleneck(x)            # (B, 320, 8, 8, 8) for a 128^3 crop


class MGMTFusion(nn.Module):
    def __init__(self, p_img=0.3, p_clin=0.2, d=64):
        super().__init__()
        self.enc = ImageEncoder()
        self.img_drop = nn.Dropout(p_img)
        self.img_proj = nn.Linear(320, d)
        self.clin = nn.Sequential(nn.Linear(4, 32), nn.ReLU(), nn.Dropout(p_clin),
                                  nn.Linear(32, 32), nn.ReLU(), nn.Dropout(p_clin))
        self.clin_proj = nn.Linear(32, d)
        self.missing = nn.Parameter(torch.zeros(d))     # learned missing-clinical token
        self.gate = nn.Linear(2 * d, d)
        self.head = nn.Linear(d, 1)

    def forward(self, x, c, clin_present):
        f = self.enc(x)                                   # bottleneck features
        h_img = self.img_proj(self.img_drop(f.mean((2, 3, 4))))
        h_clin = self.clin_proj(self.clin(c))
        m = clin_present.float().unsqueeze(1)
        h_clin = m * h_clin + (1 - m) * self.missing      # token when clinical data are absent
        g = torch.sigmoid(self.gate(torch.cat([h_img, h_clin], 1)))
        h = g * h_img + (1 - g) * h_clin
        return self.head(h).squeeze(1), f


if __name__ == "__main__":
    m = MGMTFusion()
    count = lambda mod: sum(p.numel() for p in mod.parameters())
    parts = {"image encoder": m.enc, "image projection": m.img_proj, "clinical MLP": m.clin,
             "clinical projection": m.clin_proj, "gate": m.gate, "head": m.head}
    for k, v in parts.items():
        print(f"{k:20s} {count(v):>10,d}")
    print(f"{'missing token':20s} {m.missing.numel():>10,d}")
    print(f"{'total':20s} {count(m):>10,d}")
    logit, f = m(torch.zeros(2, 4, 128, 128, 128), torch.zeros(2, 4), torch.tensor([1, 0]))
    print("logit", tuple(logit.shape), "bottleneck", tuple(f.shape))
