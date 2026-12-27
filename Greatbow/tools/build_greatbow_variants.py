"""Build monster greatbows on the planted six-joint Greatbow rig (GU 1.4)."""
import argparse

import sys
from pathlib import Path

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vendor"))
import arcpack

import tex
from greatbow_parts import PARTS
from greatbow_fittings import FINALS, COLORS, paint_materials, sculpt

# Shadow, midtone, highlight. Keep the cutout alpha and the original relief map.
PALETTES = {
    **{key: tuple(tuple(bytes.fromhex(colors[i])) for i in (0,2,4))
       for key,colors in COLORS.items() if key>=33},
    11: ((40, 26, 19), (150, 106, 68), (244, 218, 162)),
    24: ((15, 24, 61), (37, 99, 153), (218, 179, 70)),
    25: ((13, 16, 24), (44, 49, 69), (116, 88, 103)),
    27: ((43, 63, 76), (169, 191, 192), (240, 182, 80)),
}

def paint(data, model):
    h = tex.parse(data)
    image = tex.decode_gu(h)
    light = image[:,:,:3] @ np.array([.299, .587, .114])
    ramp = np.array(PALETTES[model])
    for channel in range(3):
        image[:,:,channel] = np.interp(light, [0, 113, 255], ramp[:,channel])

    return tex.encode_gu(image, tex.FMT_GU[h['fmt']], h['mips'])

def build(template, output):
    entries=arcpack.read(template.read_bytes())[1]
    for model in PALETTES:
        number=f'{model:03d}'
        result=[]
        for name,kind,data in entries:
            if name.startswith(r'weapon\w10\bow107'):
                name=name.replace('107',number)
                if '_BM' in name:
                    header=tex.parse(data)
                    skin=tex.decode_gu(header)
                    if model in PARTS or model in FINALS:
                        skin=np.empty((512,512,4),dtype=np.uint8)
                    paint_materials(skin,model)
                    folder, filename=name.rsplit(chr(92),1)
                    result.append((folder+chr(92)+filename.replace('bow','arm'),kind,
                                   tex.encode_gu(skin,tex.FMT_GU[header['fmt']],header['mips'])))
                if name.endswith('_BM'):
                    data=paint(data,model)
            elif name.startswith(r'weapon\w10\bow002'):
                name=name.replace('002',number)
                if kind==0x2749c8a8:
                    data=data.replace(b'bow107',f'bow{number}'.encode())
                    if name.endswith(f'bow{number}'):
                        data=data.replace(f'bow{number}_BM'.encode(),f'arm{number}_BM'.encode())
                if kind==0x58a15856 and name.endswith(f'bow{number}'):
                    data=sculpt(data,model)
            result.append((name,kind,data))
        packed=arcpack.build(result)
        assert arcpack.read(packed)[1]==result
        output.mkdir(parents=True,exist_ok=True)
        (output/f'{number}.arc').write_bytes(packed)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('template',type=Path)
    parser.add_argument('output',type=Path)
    build(**vars(parser.parse_args()))


