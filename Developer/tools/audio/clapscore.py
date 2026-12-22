"""CLAP zero-shot sound classes for game voice clips.
Module: score(list of float32 48k arrays) -> (N, len(LABELS)) softmax over labels."""
import sys
sys.path.insert(0, r'C:\NPC-Work\stage2\clap\deps')
import numpy as np, torch
from transformers import ClapModel, ClapProcessor
M = r'C:\NPC-Work\stage2\clap\model'
LABELS = [
    ('sex', 'a woman moaning with sexual pleasure'),
    ('sex', 'a man moaning with sexual pleasure'),
    ('sex', 'passionate moans and heavy breathing during sex'),
    ('sex', 'wet kissing sounds'),
    ('pain', 'a person groaning in pain after being hurt'),
    ('pain', 'a person screaming in pain'),
    ('effort', 'a person grunting while lifting something heavy'),
    ('fear', 'a person screaming in fear'),
    ('laugh', 'a person laughing'),
    ('cheer', 'a person cheering and shouting with excitement'),
    ('speech', 'a person talking'),
    ('sigh', 'a person sighing'),
    ('cough', 'a person coughing'),
    ('sing', 'a person singing'),
    ('eat', 'a person eating and saying mmm delicious'),
]
torch.set_num_threads(8)
def feat(o):
    return o if torch.is_tensor(o) else o.pooler_output
model = ClapModel.from_pretrained(M).eval(); proc = ClapProcessor.from_pretrained(M)
with torch.no_grad():
    t = proc(text=[l[1] for l in LABELS], return_tensors='pt', padding=True)
    TE = feat(model.get_text_features(**t)); TE = TE / TE.norm(dim=-1, keepdim=True)
def score(clips):
    with torch.no_grad():
        a = proc(audio=[c[:48000 * 10] for c in clips], sampling_rate=48000, return_tensors='pt')
        AE = feat(model.get_audio_features(**a)); AE = AE / AE.norm(dim=-1, keepdim=True)
        logits = (AE @ TE.T) * model.logit_scale_a.exp() if hasattr(model, 'logit_scale_a') else (AE @ TE.T) * 100
        return torch.softmax(logits, dim=-1).numpy()
def groups(p):
    out = {}
    for j, (g, _) in enumerate(LABELS): out[g] = out.get(g, 0) + p[j]
    return out
