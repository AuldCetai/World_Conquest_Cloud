"""Read center segments from rendered Ming road ribbons without SciPy."""
import struct
import zlib
import numpy as np


def rendered_axes(path):
    blocks = []
    with path.open('rb') as file:
        version, step, halo, count = struct.unpack('<8sIII', file.read(20))
        if version != b'MINGR001' or count > 100000:
            raise ValueError('Invalid Ming road ribbon header')
        rows = np.frombuffer(file.read(count*24), '<i4').reshape(count, 6)
        for x, y, vertices, indices, towns, length in rows:
            raw = zlib.decompress(file.read(int(length)))
            if len(raw) != vertices*24 + indices*4 + towns*20:
                raise ValueError('Invalid road ribbon block')
            points = np.frombuffer(raw, '<f4', vertices*2).reshape(-1, 2).astype(float)
            quads = np.frombuffer(raw, '<i4', indices, vertices*24).reshape(-1, 6)
            # Five bands are a road; six are bridge furniture, excluded here.
            starts = quads[quads[:, 2]-quads[:, 0] == 5, 0][::4]
            if len(starts):
                blocks.append(np.stack([.5*(points[starts+j]+points[starts+j+4]) for j in [0, 5]], 1))
        if file.read(1):
            raise ValueError('Trailing road ribbon data')
    return np.vstack(blocks) if blocks else np.empty((0, 2, 2))
