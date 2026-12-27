"""Frontier melee conversion. Column order follows the equipment element IDs.
Source: https://xl3lackout.github.io/MHFZ-Ferias-English-Project/koneta/doc-sword.htm
"""
import json

RULES = [
    ("None",(0,0,0,0,0)), ("Fire",(100,0,0,0,0)), ("Water",(0,100,0,0,0)),
    ("Thunder",(0,0,100,0,0)), ("Dragon",(0,0,0,100,0)), ("Ice",(0,0,0,0,100)),
    ("Blaze",(70,0,0,70,0)), ("Light",(70,0,70,0,0)), ("Thunder Pole",(0,0,70,70,0)),
    ("Tenshou",(30,100,70,0,0)), ("Okiko",(80,0,0,40,80)), ("Black Flame",(50,0,0,150,0)),
    ("Music",(0,100,0,0,100)), ("Darkness",(0,0,0,80,80)), ("Crimson Demon",(150,0,0,50,0)),
    ("Wind",(0,0,80,0,80)), ("Sound",(0,100,0,100,0)), ("Burning Zero",(125,0,0,0,125)),
    ("Emperor's Roar",(0,0,150,50,0)),
]
AILMENTS = ("", "Poison", "Paralysis", "Sleep", "Blast")

def write_rules(module, combinations):
    rows=[]
    for element,(name,weights) in enumerate(RULES):
        texts=[]
        for ailment,status in enumerate(AILMENTS):
            text="0"
            if (element,ailment) in combinations and (element>5 or (element and ailment)):
                components=" / ".join(f"{RULES[i+1][0]} {w}%" for i,w in enumerate(weights) if w)
                caption=name+(" + "+status if status else "")
                text=json.dumps(caption+("\r\n"+components if element>5 else ""))
            texts.append(text)
        rows.append("    {{"+",".join(map(str,weights))+"},{"+",".join(texts)+"}},")
    (module/"frontier_attributes.inc").write_text("\n".join(rows)+"\n",encoding="utf8")
